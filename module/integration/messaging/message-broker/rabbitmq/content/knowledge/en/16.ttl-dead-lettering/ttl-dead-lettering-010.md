# Vòng lặp dead lettering và cách thiết kế đường đi hữu hạn trong RabbitMQ

## 1. Bối cảnh: message đi mãi mà không hoàn thành

Order Service phát sự kiện `order.created` vào RabbitMQ. Billing Consumer gặp lỗi database tạm thời, từ chối message để đưa vào retry queue. Retry queue chờ 5 giây rồi dead-letter message trở lại work queue. Billing lại lỗi và tiếp tục dead-letter.

~~~text
orders.work.queue
    -- consumer reject, requeue=false -->
orders.retry.5s
    -- message TTL expires -->
orders.work.queue
    -- consumer reject, requeue=false -->
orders.retry.5s
    -- message TTL expires -->
... lặp vô hạn nếu không có điểm dừng
~~~

Một vòng như vậy có thể tồn tại trong khi mọi exchange, binding và queue đều khai báo đúng. Không có ngoại lệ `PRECONDITION_FAILED`, và publisher gốc thậm chí đã nhận confirm ACK từ lâu. Nhưng ứng dụng vẫn chưa hoàn thành việc xử lý đơn hàng.

Vấn đề có thể tạo ra:

- Độ trễ nghiệp vụ không giới hạn.
- Message bị chuyển đi chuyển lại qua hai queues và hai exchanges.
- Tăng disk writes, network traffic, quorum replication và DLX republishing.
- Poison message chiếm công suất consumer; hàng đợi khác bị ảnh hưởng bởi resource alarms.
- Quá nhiều lần thử một tác vụ không thể thành công.
- Khó phân biệt lỗi tạm thời, lỗi dữ liệu vĩnh viễn và một topology vô tình tự quay lại.
- Nếu dead-letter ở chế độ at-most-once và đích unavailable, còn có thể **mất message** giữa các chặng.

Bài thuộc chương **TTL và dead lettering** của module RabbitMQ, gắn với exchange, queue, binding/routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retry, DLX, quorum queue, giới hạn tải, bảo mật và vận hành cluster.

### Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Mô tả chính xác thế nào là **dead-letter cycle**, khác với consumer `basicNack(requeue=true)`.
2. Giải thích cơ chế RabbitMQ **phát hiện và loại bỏ một số cycles** và điều kiện quan trọng “không có rejection trong toàn bộ vòng”.
3. Hiểu default exchange, original routing key, `x-dead-letter-routing-key` và sự hình thành self-loop.
4. Mô hình hóa topology thành **đồ thị có hướng** và nhận biết self-loop, cycle hai queue và cycle nhiều queue.
5. Thiết kế tuyến **hữu hạn không có chu trình** với các retry stages và parking-lot DLQ.
6. Thiết kế retry **có đường quay lại** nhưng giới hạn attempts bằng state machine/idempotency.
7. Phân biệt `x-death`, `x-first-death-*` và `x-last-death-*` với business retry counter.
8. Áp dụng Java Client, Spring AMQP, TTL, publisher confirms và manual consumer ACK theo cách tránh hot loop.
9. Hiểu giới hạn mặc định của DLX, tùy chọn **at-least-once dead-lettering** và **native delayed retry** trên quorum queue.
10. Kiểm thử và vận hành flow hữu hạn với metrics, cảnh báo, runbook và rollback.

> **Nguyên tắc chính:** Một retry workflow đáng tin cậy phải có **giới hạn được kiểm chứng ở cấp thiết kế hoặc trạng thái ứng dụng**. Đừng coi cơ chế tự phát hiện dead-letter cycle của broker là retry budget hay là công cụ bảo đảm không mất message.

## 2. Dead-lettering thực sự là gì?

RabbitMQ có thể **republish một message từ queue hiện tại sang dead-letter exchange (DLX)** trong các tình huống:

| Nguyên nhân | Sự kiện | Giá trị reason thường gặp |
| --- | --- | --- |
| Consumer rejection | `basicReject(tag,false)` hoặc `basicNack(tag,false,false)` | `rejected` |
| Message expiration | Message quá `x-message-ttl`/`expiration` trước khi được giao | `expired` |
| Queue overflow | Message bị loại do giới hạn queue length/bytes theo policy | `maxlen` |
| Quorum delivery limit | Quorum message vượt giới hạn deliveries theo semantics version | `delivery_limit` |

**Queue TTL `x-expires` không phải nguyên nhân dead-letter message:** nếu **cả queue** bị xóa vì unused TTL, messages trong queue không được dead-letter. Không dùng queue TTL để tạo retry delay.

DLX thực chất là **exchange bình thường**, có exchange type, bindings và routing keys. DLX không phải một “queue lỗi thần kỳ” được broker tự tạo. Nếu exchange hoặc binding đích không tồn tại, những messages được dead-letter có thể mất tùy cơ chế/queue type.

### 2.1. DLX khác consumer requeue

~~~java
channel.basicNack(deliveryTag, false, true);
~~~

`requeue=true` đưa **delivery hiện tại trở lại queue**, không tạo một dead-letter event hay bắt buộc đi qua DLX.

~~~java
channel.basicNack(deliveryTag, false, false);
~~~

`requeue=false` từ chối delivery; nếu queue có DLX, broker chuyển message sang exchange đã cấu hình. Vì vậy vòng lặp `work → retry → work` là **DLX cycle**, còn một poison message bị `nack(requeue=true)` liên tục là **redelivery/hot requeue loop**. Cả hai cần budget, nhưng cách theo dõi và giới hạn khác nhau.

### 2.2. Vòng lặp có thể xuất hiện không cần consumer

~~~text
Queue Q (x-message-ttl=2000)
  x-dead-letter-exchange = ""
  không đặt x-dead-letter-routing-key

Publisher dùng default exchange:
  routing key = Q
~~~

Khi message hết TTL, broker dead-letter qua default exchange với **routing key gốc Q**. Default exchange route theo đúng tên queue, nên message có thể quay **về chính Q** mà không có consumer reject nào. Đây là ví dụ RabbitMQ dùng để giải thích automatic dead-letter cycle detection.

## 3. Đồ thị topology: queue là đỉnh, dead-letter route là cạnh

Hãy biểu diễn mỗi **queue** thành một đỉnh. Một cạnh `A → B` tồn tại nếu message dead-letter từ A qua DLX/routing key có thể được route tới B.

Ví dụ:

~~~mermaid
flowchart LR
    PUB["Publisher"] --> X["orders.exchange"]
    X --> W["orders.work"]
    W -->|"rejected"| DX["orders.dlx"]
    DX --> R["orders.retry.5s"]
    R -->|"expired"| RX["orders.route"]
    RX --> W
~~~

**Cycle:** `orders.work → orders.retry.5s → orders.work`. Dù RabbitMQ đi qua exchanges ở giữa, cycle được xác định bằng việc **cùng message có thể quay lại cùng queue**.

### 3.1. Ba dạng cycle thường gặp

| Loại | Đồ thị | Nguyên nhân |
| --- | --- | --- |
| Self-loop | `Q → Q` | DLX default exchange giữ routing key bằng tên queue |
| Two-queue cycle | `work → retry → work` | Reject và TTL dead-letter trở lại |
| Multi-stage cycle | `A → B → C → A` | Policies/bindings thay đổi, route giữa nhiều queues |
| Fanout cycle | `A → {B,C} → A` | DLX fanout hoặc topic binding rộng tạo nhiều nhánh quay lại |
| Application-level loop | `consumer → republish → work` | Ứng dụng phát bản mới sau lỗi, không nhất thiết có RabbitMQ DLX cycle detection |

**Đồ thị DLX có cycle không tự chứng minh “bất kỳ message nào cũng sẽ lặp vô hạn”.** Để một message thật sự đi qua cycle, nó phải gặp các điều kiện dead-letter ở từng chặng. Nhưng topology có cycle làm **nguy cơ tồn tại**, đặc biệt khi TTL/retry luôn xảy ra và không có terminal path.

### 3.2. Không chỉ xem tên queue

Muốn biết DLX từ queue A dẫn tới đâu, phải đi đủ các bước:

1. A có effective `dead-letter-exchange` nào?
2. Có effective `dead-letter-routing-key` không? Nếu không, broker dùng routing keys của message.
3. DLX là `direct`/`topic`/`fanout`/`headers` hay default exchange?
4. DLX có binding hoặc alternate exchange nào?
5. Những queue đích có DLX riêng không?
6. Có message TTL/length limit hay consumer rejection trên queue đích không?
7. Có nhiều đích cho cùng routing key không (fanout/topic)?

Một DLX có tên `orders.dlx` **không có nghĩa** message chắc chắn vào `orders.dlq`. Phải xác nhận bindings, effective policy và vhost.

## 4. Default exchange tạo self-loop như thế nào?

Trong AMQP 0-9-1, **default exchange** có tên rỗng `""`. Queue tự được binding vào default exchange bằng routing key bằng tên queue.

Giả sử queue tên `lab.loop.q` được khai báo:

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 1000);
args.put("x-dead-letter-exchange", "");
// Cố ý KHÔNG đặt x-dead-letter-routing-key.

channel.queueDeclare(
    "lab.loop.q", true, false, false, args
);
~~~

Publisher gửi:

~~~java
channel.basicPublish(
    "",                       // default exchange
    "lab.loop.q",             // routing key trùng queue name
    MessageProperties.PERSISTENT_BASIC,
    "cycle-test".getBytes(StandardCharsets.UTF_8)
);
~~~

~~~mermaid
flowchart TD
    P["Publish to default exchange"] --> Q["lab.loop.q<br/>TTL=1s"]
    Q -->|"expires"| E["Default exchange<br/>routing key=lab.loop.q"]
    E --> Q
~~~

Khi message expire, DLX rỗng vẫn là **một exchange hợp lệ**: default exchange. Nếu broker giữ original routing key, message có thể trở về cùng queue. Đây là self-loop **chỉ dành cho lab**, không nên tạo trên queue nghiệp vụ thật.

### 4.1. Routing key override chặn được self-loop sai

Khi A muốn dead-letter tới queue B thông qua default exchange, đặt `x-dead-letter-routing-key="B"` sẽ định tuyến tới B thay vì tự quay lại A:

~~~java
args.put("x-dead-letter-exchange", "");
args.put("x-dead-letter-routing-key", "lab.parking");
~~~

Tuy nhiên cần **tạo queue B** và bảo đảm B không có DLX tự quay lại A. Chỉ sửa một routing key mà không xem toàn bộ đường đi vẫn có thể tạo cycle ở chặng sau.

### 4.2. DLX không có routing key riêng

Nếu queue không cấu hình dead-letter routing key, RabbitMQ dùng **routing keys gốc** (và các routing keys phù hợp từ sender-selected distribution). Với direct exchange, key có thể khiến message trở về work queue; với topic/fanout, nó có thể vào nhiều đích.

**Khuyến nghị:** Những topology retry/parking cần quyết định rõ **exchange + dead-letter-routing-key + binding** cho từng chặng, không để routing vô tình phụ thuộc publish key ban đầu.

## 5. Cơ chế broker phát hiện dead-letter cycle và giới hạn của nó

Theo RabbitMQ DLX documentation, broker có khả năng phát hiện một **dead-letter cycle khi cùng message quay lại cùng queue**. RabbitMQ sẽ **drop message nếu không có rejection trong toàn bộ cycle**.

Đọc chính xác điều kiện:

> Nếu message quay lại một queue và không có lần consumer rejection nào trong vòng dead-letter đó, RabbitMQ có thể ngăn self-loop bằng cách loại message.

**Điều này không phải cam kết broker sẽ xóa mọi message đi qua mọi vòng retry.**

### 5.1. Cycle chỉ do TTL

~~~text
Q  -- TTL expired --> default exchange --> Q
Q  -- TTL expired --> default exchange --> Q
~~~

Không có consumer rejection; broker có cơ chế phát hiện và loại để không lặp tự động vô hạn.

### 5.2. Cycle có consumer reject

~~~text
work -- consumer rejects (requeue=false) --> retry
retry -- TTL expired --> work
work -- consumer rejects (requeue=false) --> retry
...
~~~

Trong mỗi vòng có **rejection**, nên điều kiện “không có rejection trong toàn bộ cycle” không thỏa. **Không thể dựa vào broker để tự dừng mọi lần retry.** Nếu business error là permanent và không có budget, cycle có thể tồn tại rất lâu.

### 5.3. Vì sao không lấy cycle detector làm cơ chế nghiệp vụ?

- Nó không phân biệt lỗi tạm và lỗi dữ liệu vĩnh viễn.
- Nó có thể **drop message** khiến bạn mất bằng chứng lỗi nếu không có outbox/parking.
- Nó không cung cấp business retry budget hay lịch backoff mong muốn.
- Application republish tạo message mới có thể nằm ngoài cách broker nhận diện cùng message đi trong DLX.
- Khả năng phát hiện cycle không chứng minh mỗi DLX hop đã **được lưu bền an toàn**.
- Đường có consumer rejection có thể tránh điều kiện drop tự động và lặp tiếp.

Cần có **terminal state** do hệ thống quy định: `SUCCEEDED`, `PARKED`, `DEAD` hoặc `EXPIRED` kèm nguồn dữ liệu đủ để đối soát.

## 6. Xây dựng đường đi hữu hạn: mô hình số lần thử

Không chỉ giới hạn “số giây chờ” hoặc “số vòng đã thấy log”. Một retry flow phải quy định **giới hạn số attempts**, hành động cho từng loại lỗi và trạng thái kết thúc.

Ví dụ policy:

| Business attempt | Trạng thái | Hành động nếu lỗi tạm |
| ---: | --- | --- |
| 1 | `work.0` | Chuyển sang `retry.1`, chờ 2 giây |
| 2 | `work.1` | Chuyển sang `retry.2`, chờ 8 giây |
| 3 | `work.2` | Chuyển sang `parking` để điều tra |
| Sau đó | `parking` | **Không tự dead-letter trở về work** |

~~~mermaid
flowchart LR
    P["Publisher"] --> W0["work.0<br/>attempt 1"]
    W0 -->|"reject"| R1["retry.1<br/>TTL 2s"]
    R1 -->|"expire"| W1["work.1<br/>attempt 2"]
    W1 -->|"reject"| R2["retry.2<br/>TTL 8s"]
    R2 -->|"expire"| W2["work.2<br/>attempt 3"]
    W2 -->|"reject"| PK["parking-lot DLQ<br/>terminal"]
    W0 -.->|"success ACK"| DONE["DONE"]
    W1 -.->|"success ACK"| DONE
    W2 -.->|"success ACK"| DONE
~~~

Đây là một **directed acyclic graph (DAG)** trên các queue: không có cạnh quay lại queue đã đi qua. Mỗi message chỉ có tối đa ba business delivery stages nếu tất cả các lần thử được xử lý và settle theo sơ đồ; không phụ thuộc cơ chế tự drop cycle của RabbitMQ.

**Giới hạn:** Connection crash, consumer ACK loss và redelivery có thể tạo thêm delivery attempts **trong cùng stage**. DAG giới hạn **số lần chuyển chặng dead-letter**, không tự giới hạn tuyệt đối số lần consumer callback bị gọi khi channel cứ chết. Nếu cần upper bound chặt cho số business side effects, phải thêm durable event state/idempotency/delivery-limit và kiểm soát shutdown/recovery.

## 7. Hai cách thiết kế hợp lệ: không cycle hoặc cycle có budget

| Cách | Sơ đồ | Điểm mạnh | Điểm yếu |
| --- | --- | --- | --- |
| **DAG nhiều stages** | `work.0 → retry.1 → work.1 → retry.2 → work.2 → parking` | Hữu hạn ngay trên topology, dễ audit | Nhiều queues/exchanges/bindings |
| **Retry cycle có budget** | `work ↔ retry → parking` | Ít queue, có thể đổi delay linh hoạt | Phải quản lý số attempts và terminal decision chính xác |
| **Durable outbox scheduler** | `DB pending → publish attempt → success/parking` | Retry state bền vững, linh hoạt policy | Cần DB/job worker và atomic/idempotent transitions |
| **Quorum native delayed retry** | Message được trì hoãn trong cùng quorum queue | Không phải đi qua chu trình DLX cho retry | Phụ thuộc version/policy và delivery-count semantics |

Cách 1 thích hợp để minh họa **topology hữu hạn không có vòng**. Cách 2 thường gặp ở production nhưng **chỉ an toàn khi có budget**. Không thể đơn giản nối `work.DLX → retry.TTL.DLX → work` rồi tin rằng RabbitMQ tự dừng.

### 7.1. Bất biến dành cho tất cả chiến lược

1. Mọi message có business `eventId` ổn định.
2. Có nguồn dữ liệu bền nếu nghiệp vụ không chấp nhận mất event.
3. Một attempt được **ACK chỉ sau xử lý thành công hoặc sau khi chuyển giao bền vững** sang hệ thống có trách nhiệm tiếp theo.
4. Mọi lỗi phải có nhánh: retry, parking, hoặc business compensation.
5. Message đã vào parking **không tự quay lại work**.
6. Có upper bound time/attempts và monitoring cho message chưa terminal.
7. Consumer idempotency chống xử lý lặp khi publish/ACK/connection gặp sự cố.

## 8. Thiết kế DAG: routing key là “số chặng”

Thay vì một DLX quay về cùng work queue, dùng **một direct exchange** với các keys riêng:

~~~text
Exchange: lab.orders.route (direct)

routing key    -> queue
--------------------------------
work.0         -> lab.orders.work.0
retry.1        -> lab.orders.retry.1
work.1         -> lab.orders.work.1
retry.2        -> lab.orders.retry.2
work.2         -> lab.orders.work.2
parking        -> lab.orders.parking
~~~

Cấu hình effective DLX cho từng queue:

| Source queue | Dead-letter exchange | Dead-letter routing key | Kết quả |
| --- | --- | --- | --- |
| `work.0` | `lab.orders.route` | `retry.1` | Chặng retry 1 |
| `retry.1` | `lab.orders.route` | `work.1` | Sau TTL về work 1 |
| `work.1` | `lab.orders.route` | `retry.2` | Chặng retry 2 |
| `retry.2` | `lab.orders.route` | `work.2` | Sau TTL về work 2 |
| `work.2` | `lab.orders.route` | `parking` | Hết budget, parking |
| `parking` | **Không cấu hình** | — | Terminal (không tự replay) |

Retry queues dùng `x-message-ttl`, **không dùng `x-expires`**. Queue TTL sẽ xóa cả queue khi unused và **không** dead-letter contents.

### 8.1. Lợi ích của một exchange với keys tường minh

- Mọi cạnh đều rõ; một routing key chỉ map tới **một destination queue** trong sơ đồ.
- Có thể kiểm tra DAG bằng phân tích graph tĩnh trước deploy.
- Không cần consumer đọc `x-death` để quyết định stage tiếp theo.
- Không cần republish từ ứng dụng khi consumer reject: RabbitMQ xử lý theo effective DLX.
- Terminal queue giữ message để điều tra và replay có kiểm soát.

**Giới hạn:** Một exchange type khác hoặc binding bổ sung có thể tạo fanout/multiple destinations. Vì vậy khi vận hành, xem **effective bindings** chứ không chỉ copy bảng config trong tài liệu.

## 9. Chu trình có budget: cần đồng hồ nghiệp vụ riêng

Với topology:

~~~mermaid
flowchart LR
    W["work"] -->|"consumer reject"| R["retry: TTL=5s"]
    R -->|"expire"| W
    W -->|"after MAX attempts"| PK["parking"]
~~~

Một **quy tắc hữu hạn** là:

~~~text
eventId=evt-42
businessAttempt=1
maxBusinessAttempts=3

receive -> validate eventId/idempotency
  if success:
      commit -> ACK
  else if temporary && businessAttempt < max:
      schedule next attempt durably -> ACK only after handoff
  else:
      park durably -> ACK only after handoff
~~~

Khi work queue đã có DLX cố định chỉ về retry queue, `basicNack(requeue=false)` ở **attempt cuối** vẫn đi vào retry queue. Nếu muốn chuyển tới parking, consumer phải có **cách chuyển giao khác**: chẳng hạn ghi một outbox row bền vững rồi ACK, hoặc publish vào parking với publisher confirms/mandatory route rồi mới ACK.

**Không thể dùng một DLX static của queue tự động rẽ nhánh dựa trên business attempt count** nếu không có consumer logic hoặc các stage queues/bindings/phần mở rộng phù hợp.

### 9.1. Vì sao thêm header retryCount không đủ?

- Dead-lettering nội bộ broker không tự tăng custom `retryCount` của ứng dụng.
- Consumer muốn tăng header thường phải **republish** message mới, không sửa message đang tồn tại.
- Republish rồi ACK hai thao tác không atomic; có cửa sổ mất/nhân đôi message.
- Publisher timeout có thể là UNKNOWN, không phải chắc chắn failed.
- Application restart phải khôi phục retry budget từ durable source, không từ map RAM.

Vì vậy header chỉ là **metadata hữu ích**, không phải trạng thái sự thật duy nhất cho workflow tài chính/đơn hàng quan trọng.

## 10. `x-death`: lịch sử dead-letter chứ không phải business retry counter

Trong AMQP 0-9-1, RabbitMQ thêm header `x-death` vào message khi nó được dead-letter. Đây là **danh sách các entries**, mỗi entry phản ánh lịch sử đã được nén theo cặp `{queue, reason}`, sắp xếp theo **mức độ gần đây**, entry gần nhất đứng đầu.

Ví dụ một message đi qua:

~~~text
work.0 -- rejected --> retry.1
retry.1 -- expired --> work.1
work.1 -- rejected --> retry.2
retry.2 -- expired --> work.2
work.2 -- rejected --> parking
~~~

Tới parking, message có thể mang các entries đại diện cho:

| Queue | Reason | Count thông thường |
| --- | --- | ---: |
| `work.0` | `rejected` | 1 |
| `retry.1` | `expired` | 1 |
| `work.1` | `rejected` | 1 |
| `retry.2` | `expired` | 1 |
| `work.2` | `rejected` | 1 |

Đây là **5 dead-letter events** qua **3 business attempts**, không phải 5 lần Billing Service xử lý nghiệp vụ. Khi cùng queue/reason xảy ra nhiều lần, RabbitMQ **gộp count vào entry** thay vì append không giới hạn.

### 10.1. Các trường đáng quan sát

| Header/trường | Dùng để làm gì? |
| --- | --- |
| `x-death[].queue` | Queue nơi death event xảy ra |
| `x-death[].reason` | `rejected`, `expired`, `maxlen`, `delivery_limit` |
| `x-death[].count` | Số events của **cặp queue/reason** |
| `x-death[].exchange` | Exchange trước lần dead-letter được ghi |
| `x-death[].routing-keys` | Routing keys liên quan |
| `x-death[].time` | Thời gian death event đầu tiên của cặp trên AMQP 0-9-1 |
| `x-death[].original-expiration` | TTL gốc ở trường hợp có per-message expiration |
| `x-first-death-queue/reason/exchange` | Lần dead-letter đầu tiên |
| `x-last-death-queue/reason/exchange` | Lần dead-letter mới nhất |

`x-first-death-*` không thay đổi sau lần đầu; `x-last-death-*` được cập nhật qua các lần dead-letter tiếp theo.

### 10.2. Không chọn entry `x-death[0]` rồi coi là retryCount

Nếu entry gần nhất là `{queue=retry.2, reason=expired, count=1}`, đó **không phải** số consumer attempts. Ngay cả một vòng có thể tạo hai reasons ở hai queues. Tùy lần đọc, entry `x-death[0]` có thể là `expired` ở retry queue hoặc `rejected` ở work queue.

Nếu chỉ cần chẩn đoán số lần từ chối từ **work queue** trong một topology ổn định, có thể lọc entries theo **queue + reason=rejected**. Tuy nhiên việc này vẫn không bao quát:

- Consumer crash với unacked deliveries (không tạo cùng `x-death` entry).
- `basicNack(requeue=true)` (không phải dead-letter).
- Republish bằng ứng dụng thành message mới.
- Thay đổi topology tên queue qua migrations.
- Việc hợp nhất các entries và những khác biệt theo AMQP protocol version.

Để bảo đảm ngân sách xử lý nghiệp vụ, dùng **event ID + attempt state lưu bền**, không chỉ suy luận từ broker metadata.

### 10.3. Java Client đọc `x-death` để chẩn đoán

~~~java
import com.rabbitmq.client.AMQP;
import java.util.List;
import java.util.Map;

public final class DeadLetterHistory {
    public static void printHistory(AMQP.BasicProperties props) {
        Map<String, Object> headers = props.getHeaders();
        if (headers == null) {
            return;
        }
        Object raw = headers.get("x-death");
        if (!(raw instanceof List<?> entries)) {
            return;
        }

        for (Object entry : entries) {
            if (!(entry instanceof Map<?, ?> death)) {
                continue;
            }
            Object queue = death.get("queue");
            Object reason = death.get("reason");
            Object count = death.get("count");

            System.out.println(
                "dead-letter: queue=" + queue
                + " reason=" + reason
                + " count=" + count);
        }
    }
}
~~~

Đây là đoạn **Java 17+** vì dùng pattern matching với `instanceof`. Nếu dự án dùng Java 11, thay bằng các `instanceof` và casts truyền thống. `LongString`/numeric types do Java Client cung cấp cần được xử lý theo schema dữ liệu thực tế. Không sửa/giả mạo broker-owned `x-death` để ép retry budget.

## 11. TTL và dead-letter cycles: những điều rất dễ hiểu nhầm

Message TTL là **thời gian message nằm trong queue**, không phải số lần consumer xử lý. Khi message đã đến hạn TTL, broker có thể dead-letter sang exchange nếu cấu hình đúng.

| Cấu hình | Điều xảy ra | Có phải finite retry? |
| --- | --- | --- |
| `work.DLX=retry`, `retry.TTL=5s`, `retry.DLX=work` | Vòng DLX với delay | **Không**, nếu không có budget |
| `work.DLX=parking`, `parking` không DLX | Một chặng rồi terminal | Có, khi route đúng |
| `work.0 → retry.1 → work.1 → retry.2 → work.2 → parking` | Hữu hạn bằng các stage | Có, với giới hạn về redeliveries ngoài graph |
| `retry.x-expires=5000` | Xóa **queue retry** khi unused | **Không**: xóa dữ liệu, không dead-letter |
| `retry.x-message-ttl=5000` | Message hết TTL rồi được DLX | Có thể là một chặng delay |
| `basicNack(...,requeue=true)` | Message trở lại queue hiện tại | Không đi qua DLX, cần budget khác |

### 11.1. Dead-lettering gỡ TTL gốc

RabbitMQ AMQP 0-9-1 **gỡ property `expiration`** khi dead-letter, nhằm ngăn cùng per-message TTL hết hạn lặp lại ở mọi queue đích; thông tin cũ có thể xuất hiện trong `x-death[].original-expiration`.

Điều này có nghĩa:

- Một publication có `expiration="1000"` khi đến retry queue sau dead-letter **không nhất thiết mang lại cùng 1 giây TTL**.
- Delay retry nên dựa trên **`x-message-ttl` của retry queue** nếu thiết kế kiểu TTL buckets.
- Một chu kỳ requeue trong cùng queue và một lần dead-letter sang queue khác **không có cùng semantics expiry**.

### 11.2. Expiration không chạy như scheduler chính xác mili giây

RabbitMQ có thể chỉ dead-letter message expired khi nó tới đầu queue, tùy queue type/policy. Với per-message TTL khác nhau, một message TTL ngắn ở phía sau message TTL dài có thể bị chậm cleanup. Cần lập **delay buckets** hoặc dùng native delayed retry/scheduler khi SLA cần kiểm soát kỹ.

**Một event hết TTL trong work queue** có thể có business consequence khác với một message hết TTL trong retry queue. Đừng dùng một DLX policy giống nhau cho tất cả queues nếu không định nghĩa rõ hai trường hợp.

## 12. Java Client: topology DAG đầy đủ bằng sáu queues

Lab dưới đây tạo một topology nhỏ **không có chu trình**:

~~~text
exchange=lab.dlx.<id>.route       (direct, durable)

work.0   -(reject)-> retry.1
retry.1  -(TTL 2s)-> work.1
work.1   -(reject)-> retry.2
retry.2  -(TTL 4s)-> work.2
work.2   -(reject)-> parking
parking  -(no DLX)-> terminal
~~~

Tất cả queues đều durable, non-exclusive, non-auto-delete. Message gửi persistent, publisher confirm enabled. Consumer của ba work stages **cố ý từ chối** message để minh họa ba lần xử lý kết thúc ở parking.

### 12.1. Chương trình Java 11+ có thể chạy trên RabbitMQ lab

Cần dependency Maven/Gradle `com.rabbitmq:amqp-client` phù hợp phiên bản đang dùng. Broker lab ở `localhost:5672`; tài khoản qua `RABBITMQ_USER` / `RABBITMQ_PASSWORD`.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class FiniteDeadLetterRouteLab {

    private static final String[] KEYS = {
        "work.0", "retry.1", "work.1",
        "retry.2", "work.2", "parking"
    };

    private static final String[] NEXT = {
        "retry.1", "work.1", "retry.2",
        "work.2", "parking", null
    };

    private static final Integer[] TTL = {
        null, 2_000, null, 4_000, null, null
    };

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER / RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        // Mỗi lần chạy có exchange/queue riêng, chỉ dùng lab.
        String suffix = UUID.randomUUID()
            .toString().replace("-", "");
        String exchange = "lab.dlx." + suffix + ".route";
        String[] queues = new String[KEYS.length];

        try (Connection pubConn =
                 factory.newConnection("finite-route-publisher");
             Connection consumerConn =
                 factory.newConnection("finite-route-consumer");
             Channel pub = pubConn.createChannel();
             Channel con = consumerConn.createChannel()) {

            pub.exchangeDeclare(
                exchange, BuiltinExchangeType.DIRECT, true);

            for (int i = 0; i < KEYS.length; i++) {
                String queue = "lab.dlx." + suffix + "." + KEYS[i];
                queues[i] = queue;
                Map<String, Object> config = new HashMap<>();
                config.put("x-queue-type", "classic");

                if (TTL[i] != null) {
                    config.put("x-message-ttl", TTL[i]);
                }
                if (NEXT[i] != null) {
                    config.put("x-dead-letter-exchange", exchange);
                    config.put("x-dead-letter-routing-key", NEXT[i]);
                }

                pub.queueDeclare(
                    queue, true, false, false, config);
                pub.queueBind(queue, exchange, KEYS[i]);
            }

            // Consumer chỉ nhận tại work.0 / work.1 / work.2.
            con.basicQos(1);
            for (int i : new int[]{0, 2, 4}) {
                final String stageName = KEYS[i];
                final String workQueue = queues[i];

                con.basicConsume(
                    workQueue, false,
                    (consumerTag, delivery) -> {
                        String body = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8);
                        System.out.println(
                            "ATTEMPT stage=" + stageName
                            + " body=" + body);

                        // Lab: cố ý reject để đi sang chặng sau.
                        // Không dùng requeue=true vì như vậy
                        // message KHÔNG đi qua DLX.
                        con.basicReject(
                            delivery.getEnvelope()
                                .getDeliveryTag(),
                            false);
                    },
                    tag -> System.err.println(
                        "Consumer cancelled: " + tag)
                );
            }

            AtomicBoolean returned = new AtomicBoolean(false);
            pub.addReturnListener(returnMessage -> {
                returned.set(true);
                System.err.println(
                    "UNROUTABLE: " + returnMessage.getReplyText());
            });

            pub.confirmSelect();
            String eventId = "evt-" + UUID.randomUUID();
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .deliveryMode(2)
                    .contentType("text/plain")
                    .build();

            pub.basicPublish(
                exchange, "work.0", true, props,
                eventId.getBytes(StandardCharsets.UTF_8)
            );

            pub.waitForConfirmsOrDie(10_000L);
            if (returned.get()) {
                throw new IllegalStateException(
                    "Initial publication was not routed");
            }

            // Không có consumer của parking.
            // Quan sát message đến terminal trong tối đa 25s.
            GetResponse terminal = null;
            long until = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(25);

            while (System.nanoTime() < until) {
                terminal = pub.basicGet(queues[5], false);
                if (terminal != null) {
                    break;
                }
                Thread.sleep(250L);
            }

            if (terminal == null) {
                throw new IllegalStateException(
                    "Parking message not observed; "
                    + "inspect lab queues " + suffix);
            }

            String parkedEvent = new String(
                terminal.getBody(), StandardCharsets.UTF_8);
            System.out.println(
                "TERMINAL PARKING event=" + parkedEvent);
            System.out.println(
                "x-death="
                + terminal.getProps().getHeaders().get("x-death")
            );

            pub.basicAck(
                terminal.getEnvelope().getDeliveryTag(), false);

            // Sau khi terminal đã được đọc/ACK thành công,
            // mới cleanup CHỈ tài nguyên lab unique.
            for (String queue : queues) {
                pub.queueDelete(queue);
            }
            pub.exchangeDelete(exchange);
            System.out.println("PASS: finite route, no cycle");
        }
    }
}
~~~

### 12.2. Điều gì xảy ra ở từng chặng?

1. `pub.basicPublish(exchange,"work.0",...)` route message vào work.0.
2. Consumer work.0 `basicReject(requeue=false)`, broker dead-letter theo key `retry.1`.
3. Retry.1 giữ message **ít nhất theo message TTL khoảng 2 giây trước khi được cleanup/dead-letter**. Queue chưa có consumer, nên message được route tới work.1 sau khi expire.
4. Consumer work.1 reject; broker dead-letter tới retry.2.
5. Retry.2 có message TTL 4 giây, sau đó route tới work.2.
6. Consumer work.2 reject; broker gửi tới parking.
7. Parking **không có DLX**, nên message không tự quay về đầu vòng.

Tổng delay logic khoảng 6 giây, cộng thời gian xử lý và scheduling. **Không** cam kết terminal xuất hiện đúng ở mili giây thứ 6.000.

### 12.3. Vì sao code dùng publisher và consumer connections riêng?

- Publisher channel có `confirmSelect`, return callback và polling terminal queue.
- Consumer channel có ba consumer tags và manual rejection.
- Callback chỉ thực hiện `basicReject` trên **consumer channel** đã nhận delivery.
- Không dùng shared channel để vừa publish từ nhiều threads vừa ACK, giảm nguy cơ race của Java Client channel.
- Lab giữ messages persistent ở các durable queues. Trong production còn cần DLX safety và outbox/idempotency, không chỉ flags.

### 12.4. Giới hạn thực hành

- Program **cố ý làm mọi attempt thất bại**: đây là mô phỏng kiểm thử, không có business database.
- Dùng **classic queues** để tập trung vào DLX finite routing. Với quorum queue, có thêm delivery-limit, replication, dead-letter strategy và delayed retry semantics.
- Không thực hiện I/O failure injection hoặc test lost confirms.
- Nếu lab không thấy terminal trước timeout, code để nguyên các queues UUID để người học có thể kiểm tra và xử lý thủ công. Đừng xóa queue bất kỳ trên production.
- Chương trình chỉ xóa tài nguyên của **chính lần chạy thành công**, sau khi kiểm tra terminal.
- Lịch consumer delivery/cleanup có thể khác; nguyên tắc test là **terminal message xuất hiện, không quay về work.0**.
- Việc nhận terminal qua `basicGet` rồi ACK chỉ là demo; parking service thật cần lưu exception/attempt state bền vững và reconciliation.

## 13. Xác thực hữu hạn bằng số thứ tự stage

Với DAG, mỗi lần dead-letter có một chỉ số stage tăng:

~~~text
stage(work.0)  = 0
stage(retry.1) = 1
stage(work.1)  = 2
stage(retry.2) = 3
stage(work.2)  = 4
stage(parking) = 5
~~~

Mọi cạnh hợp lệ đều có:

\[
stage(destination) > stage(source)
\]

Do stage bị giới hạn trên bởi 5, **không thể có DLX cycle trong graph này**. Đây là một chứng minh hữu hạn bằng **hàm thứ bậc tăng nghiêm ngặt**.

### 13.1. Quy trình rà soát topology trước deploy

Tạo inventory:

~~~text
queueName, effectiveDlx, effectiveDeadLetterRoutingKey,
effectiveMessageTtl, bindingsOfDlx
~~~

Sau đó:

1. Truy ra toàn bộ destination queues cho mỗi dead-letter route.
2. Liệt kê các cạnh queue → queue có thể xảy ra.
3. Chạy DFS/topological sort hoặc kiểm tra stage strictly increasing.
4. Báo lỗi nếu có self-loop, back-edge hoặc fanout tới queue stage thấp.
5. Kiểm tra parking queue không có outgoing DLX.
6. Xác minh exchanges/bindings đích tồn tại và không đưa message ra ngõ cụt.
7. Đánh giá policies và operator policies thực tế, không chỉ code.

### 13.2. Pseudocode kiểm tra cycle

~~~text
graph = buildQueueDeadLetterAdjacency(queues, exchanges, bindings)

color[node] in {WHITE, GRAY, BLACK}

visit(node):
    color[node] = GRAY
    for neighbor in graph[node]:
        if color[neighbor] == GRAY:
            report "CYCLE", node, neighbor
        if color[neighbor] == WHITE:
            visit(neighbor)
    color[node] = BLACK

for queue in graph:
    if color[queue] == WHITE:
        visit(queue)
~~~

Đây là **phân tích cấu trúc**: nó phát hiện **cycle tiềm năng** chứ không chứng minh mọi message sẽ thực sự đi trọn cycle. Với retry loops có budget, đánh dấu cycle được chấp nhận **chỉ khi** có state machine terminal kiểm chứng được.

## 14. Những thay đổi topology nào phá DAG?

Ban đầu sơ đồ an toàn:

~~~text
work.0 -> retry.1 -> work.1 -> retry.2 -> work.2 -> parking
~~~

Một operator thêm binding:

~~~text
exchange lab.orders.route
routing key parking -> queue work.0
~~~

Khi work.2 dead-letter với key `parking`, message có thể được route vào **cả parking và work.0**, tạo một nhánh quay lại stage 0. Broker có thể bắt đầu một flow trùng hoặc lặp dù code khai báo của app không thay đổi.

### 14.1. Những thay đổi cần kiểm tra

- Binding mới ở DLX, đặc biệt topic `#` hoặc fanout.
- Exchange type bị migration hoặc alternate exchange được thêm.
- Policies đổi DLX/routing key trên work/retry/parking queues.
- Spring RabbitAdmin redeclare bindings trong lúc rollout.
- Queue mới được tạo có tên trùng routing key của default exchange.
- Một consumer/bridge republish messages vào stage cũ.
- DLQ replay script đưa toàn bộ messages về work.0 không giới hạn.

**Bài học:** Đồ thị an toàn là **effective topology ở broker**, không chỉ source code hoặc một sơ đồ cũ. Mọi thay đổi cần lặp lại kiểm tra graph và quan sát live routing.

## 15. Spring AMQP: khai báo DAG bằng `Declarables`

Trong Spring Boot với `spring-boot-starter-amqp`, có thể dùng một bean `Declarables` chứa exchange, 6 queues và 6 bindings. Bài lab giữ cùng exchange và keys như Java Client ở mục 12.

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FiniteDeadLetterTopology {

    private static final String X =
        "lab.spring.orders.route";

    @Bean
    Declarables finiteDeadLetterRoutes() {
        DirectExchange exchange =
            new DirectExchange(X, true, false);

        Queue work0 = QueueBuilder
            .durable("lab.spring.orders.work.0")
            .deadLetterExchange(X)
            .deadLetterRoutingKey("retry.1")
            .build();

        Queue retry1 = QueueBuilder
            .durable("lab.spring.orders.retry.1")
            .ttl(2_000) // MESSAGE TTL, không phải queue TTL
            .deadLetterExchange(X)
            .deadLetterRoutingKey("work.1")
            .build();

        Queue work1 = QueueBuilder
            .durable("lab.spring.orders.work.1")
            .deadLetterExchange(X)
            .deadLetterRoutingKey("retry.2")
            .build();

        Queue retry2 = QueueBuilder
            .durable("lab.spring.orders.retry.2")
            .ttl(8_000)
            .deadLetterExchange(X)
            .deadLetterRoutingKey("work.2")
            .build();

        Queue work2 = QueueBuilder
            .durable("lab.spring.orders.work.2")
            .deadLetterExchange(X)
            .deadLetterRoutingKey("parking")
            .build();

        Queue parking = QueueBuilder
            .durable("lab.spring.orders.parking")
            // KHÔNG có deadLetterExchange về work.
            .build();

        return new Declarables(
            exchange,
            work0, retry1, work1, retry2, work2, parking,
            BindingBuilder.bind(work0)
                .to(exchange).with("work.0"),
            BindingBuilder.bind(retry1)
                .to(exchange).with("retry.1"),
            BindingBuilder.bind(work1)
                .to(exchange).with("work.1"),
            BindingBuilder.bind(retry2)
                .to(exchange).with("retry.2"),
            BindingBuilder.bind(work2)
                .to(exchange).with("work.2"),
            BindingBuilder.bind(parking)
                .to(exchange).with("parking")
        );
    }
}
~~~

### 15.1. Điều gì làm DAG hữu hạn?

- `work.0` có cạnh DLX duy nhất đến `retry.1`.
- `retry.1` có TTL riêng và cạnh duy nhất đến `work.1`.
- `work.1` dẫn tới `retry.2`; `retry.2` dẫn tới `work.2`.
- `work.2` dẫn tới `parking`.
- `parking` không có DLX/TTL chuyển lại vào work stages.

Nếu Spring `RabbitAdmin` được bật và có quyền, framework có thể khai báo các resources. Trên production phải có **chủ sở hữu topology**, tránh nhiều services tự thay đổi hoặc tạo bindings không kiểm soát.

### 15.2. Không sửa queue arguments tại chỗ bằng cách redeclare

`deadLetterExchange`/`deadLetterRoutingKey` và `ttl` được khai báo dưới dạng x-arguments. Nếu queues cùng tên đã tồn tại với arguments khác, redeclare có thể gây `PRECONDITION_FAILED`. Production thường nên dùng **RabbitMQ policies** cho dead-lettering và TTL để đổi không cần xóa queue; với topology mới và code lab, x-arguments giúp người học nhìn rõ.

**Đừng xóa queue có backlog để sửa một tham số trên production.** Nếu phải đổi queue type hoặc cấu trúc không tương thích, dùng expand–migrate–contract và đối soát message IDs.

## 16. Spring listener: reject ở đúng stage, ACK sau nghiệp vụ

DAG có ba work queues, nên listener chỉ đăng ký vào `work.0`, `work.1` và `work.2`. **Không** đặt consumer ở các retry queues: chúng cần giữ message đợi TTL rồi dead-letter.

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: lab-password-change
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        prefetch: 1
        acknowledge-mode: manual
        concurrency: 1
        max-concurrency: 1
~~~

Credentials này **chỉ dành cho lab**. Production dùng secrets/TLS và quyền vhost tối thiểu.

### 16.1. Listener xử lý work stages

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class FiniteOrdersListener {

    private final OrderBusinessHandler handler;

    public FiniteOrdersListener(OrderBusinessHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
        queues = {
            "lab.spring.orders.work.0",
            "lab.spring.orders.work.1",
            "lab.spring.orders.work.2"
        },
        ackMode = "MANUAL",
        concurrency = "1"
    )
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties()
            .getDeliveryTag();
        String eventId = message.getMessageProperties()
            .getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Lab: route qua stage sau rồi terminal.
            // Production: có thể cần phân loại riêng.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Trong service thật: inbox/idempotency + DB commit.
            handler.applyOnce(eventId, message.getBody());
        } catch (RuntimeException businessError) {
            // Reject KHÔNG requeue => theo DLX của queue
            // hiện tại sang next stage. Ở work.2 sẽ parking.
            channel.basicReject(tag, false);
            return;
        }

        // Không đặt basicAck trong try/catch business phía trên,
        // tránh ACK lỗi rồi lại reject cùng delivery tag.
        channel.basicAck(tag, false);
    }

    public interface OrderBusinessHandler {
        void applyOnce(String eventId, byte[] payload);
    }
}
~~~

Một triển khai `OrderBusinessHandler` thực tế phải được đăng ký thành Spring bean. Ví dụ trên tập trung vào contract ACK/reject, không tự cung cấp business database.

### 16.2. Tại sao dùng `basicReject(false)` trong lab?

`basicReject(tag,false)` ở work.0, work.1 hoặc work.2 kích hoạt DLX configured của **queue hiện tại**. Nếu dùng `basicNack(tag,false,true)`, message được requeue **cùng queue**, bỏ qua stage graph.

Nếu app có **invalid event cần parking ngay lập tức**, DAG tĩnh ở trên không làm được bằng một `basicReject(false)` ở work.0 — nó sẽ đi qua retry.1. Khi yêu cầu phân loại lỗi:

- Ghi durable parking/outbox record rồi ACK, hoặc
- Dùng topology/route riêng cho permanent errors, hoặc
- Dùng một retry coordinator thay static DAG.

Đừng giả vờ mọi lỗi nên trải đủ retry stages. Lỗi schema không thể phục hồi không nên tiêu tốn nhiều lần retry vô ích nếu hợp đồng hệ thống có cách terminal ngay.

### 16.3. Spring `AcknowledgeMode.AUTO` khác AMQP autoAck

Spring listener `AUTO` thông thường ACK sau khi method hoàn thành thành công; AMQP `autoAck=true` là broker coi message accepted trước khi business xử lý. Trong ví dụ này dùng `MANUAL` để điều khiển rõ `basicAck`/`basicReject`.

Nếu listener ném exception ngoài nhánh xử lý, container/error handler phải được cấu hình tránh requeue nóng vô hạn. Khi dùng `defaultRequeueRejected=false`, cần DLX đầy đủ để tránh drop message; với MANUAL, tốt nhất đảm bảo mọi code path settle delivery hoặc có shutdown/recovery rõ ràng.

## 17. Cycle có budget: durable state machine thay vì chỉ `x-death`

Với nhu cầu retry nhiều mức delay nhưng không muốn sáu queues, có thể dùng **một work queue và một retry queue**; đây là một cycle vật lý, nhưng **không được** là vòng trạng thái vô hạn.

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> PROCESSING: Consumer receives event
    PROCESSING --> SUCCEEDED: Commit business, ACK
    PROCESSING --> WAITING: Retryable error & attempt < MAX
    WAITING --> PROCESSING: Retry scheduled and delivered
    PROCESSING --> PARK_PENDING: Permanent error or attempt >= MAX
    PARK_PENDING --> PARKED: Durable parking handoff
    PARKED --> [*]
    SUCCEEDED --> [*]
~~~

Các trạng thái nằm trong **database/outbox hoặc một durable store tương đương**, không chỉ trong message header hoặc ConcurrentHashMap.

### 17.1. Bảng attempt bền vững

~~~sql
CREATE TABLE message_processing_state (
    consumer_name   VARCHAR(100) NOT NULL,
    event_id        VARCHAR(100) NOT NULL,
    attempt_count   INTEGER NOT NULL,
    state           VARCHAR(30) NOT NULL,
    next_attempt_at TIMESTAMP NULL,
    updated_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Mỗi khi consumer **thực sự bắt đầu xử lý** một event và transaction được commit, tăng `attempt_count` bằng update có concurrency control. Nếu event đã `SUCCEEDED` hoặc `PARKED`, không chạy business effect lần nữa.

### 17.2. Transition có giới hạn

~~~text
MAX_ATTEMPTS = 3

OnDelivery(eventId, payload):
  BEGIN TRANSACTION
    lock processing row by (consumerName, eventId)
    if state in {SUCCEEDED, PARKED}:
        COMMIT; ACK as duplicate; STOP

    if state is currently PROCESSING by another owner:
        choose backoff/defer, not parallel business effect
    else:
        attempt_count += 1
        set state=PROCESSING
    COMMIT

  try apply business idempotently:
      save result / state SUCCEEDED durably
      ACK delivery

  on retryable exception:
      if attempt_count < MAX_ATTEMPTS:
          durably persist WAITING + next_attempt_at
          ACK only after durable retry ownership is recorded
      else:
          durably persist PARK_PENDING + payload/reference
          ACK only after durable parking ownership is recorded

  on permanent exception:
      durable parking handoff, no more retry
~~~

Đây là **pseudocode về trạng thái**: production cần fencing/leases để recovery khi process chết ở `PROCESSING`, transactional database updates và idempotency cho side effects ngoài DB. Không diễn giải “gửi retry rồi ACK” như một giao dịch AMQP nguyên tử.

### 17.3. Publish-then-ACK có hai cửa sổ rủi ro

Nếu consumer trực tiếp republish retry/parking:

~~~text
1. Publish retry copy / parking copy.
2. Đợi publisher confirm và kiểm tra mandatory returns.
3. ACK delivery gốc.
~~~

Nếu publisher confirm thất lạc, copy có thể đã tới; nếu ACK gốc thất lạc, cả hai copies có thể tồn tại. Cần **stable business event ID + consumer idempotency**. Dùng **publisher connection/channel riêng** nếu blocking wait; đừng deadlock callback bằng cách chờ confirm trên channel client đang xử lý cùng I/O theo cách không phù hợp.

Với nghiệp vụ cần an toàn qua process crash, ưu tiên **transactional outbox** ghi retry/parking intent cùng state vào DB, rồi dispatcher gửi đi có confirms. Original delivery được ACK sau durable handoff theo chính sách, không phải sau khi nhét task vào một in-memory executor.

### 17.4. Đếm attempts không phải đếm deliveries của broker

Một `basicNack(requeue=true)`, một channel crash hoặc một duplicate publish có thể làm callback chạy thêm mà không phải một **business attempt mới** được transaction ghi nhận. Có thể áp dụng upper bound theo **cả business attempts và broker delivery attempts** tùy failure model, nhưng phải định nghĩa rõ mỗi bộ đếm.

Nếu có multiple consumer replicas, dùng row locking/unique constraints/fencing để tránh hai instances cùng tiêu thụ ngân sách và gây side effect đôi.

## 18. Quorum queue: giới hạn retry không hoàn toàn giống classic

Quorum queue có poison-message handling, delivery counters và tùy chọn DLX an toàn hơn. Tuy nhiên những tính năng này **không tự tạo một business retry policy đúng**.

### 18.1. Delivery limit theo phiên bản RabbitMQ

RabbitMQ **4.0+** đặt default `delivery-limit=20` cho quorum queue; những message vượt giới hạn bị drop hoặc dead-letter nếu có DLX phù hợp.

Từ RabbitMQ **4.3+**:

| Tín hiệu | `x-acquired-count` | `x-delivery-count` |
| --- | :---: | :---: |
| Consumer được broker gán delivery | Tăng theo acquired semantics | Không nhất thiết |
| AMQP 0-9-1 `basic.nack` | Tăng | **Không tăng** |
| AMQP 0-9-1 `basic.reject` | Tăng | **Tăng** |
| Channel/connection crash | Tăng | **Tăng** |

`delivery-limit` đánh giá **delivery-count**, không còn dựa vào acquired-count như trước 4.3.

Vì vậy một consumer cứ `basicNack(tag,false,true)` có thể requeue liên tục ở RabbitMQ 4.3+ mà **không** chạm limit 20. Nếu muốn broker ghi failed deliveries, cân nhắc `basicReject` theo policy hoặc dùng application retry budget, delayed retry và parking.

**Đừng nhầm `x-death.count` (dead-letter events) với `x-acquired-count` và `x-delivery-count` (quorum delivery history).** Cả ba không phải số lần business DB commit.

### 18.2. Native delayed retry cho quorum 4.3+

RabbitMQ 4.3+ hỗ trợ **delayed retry trực tiếp trong quorum queue**. Broker có thể giữ returned message đến thời điểm ready-at, **không cần tạo chu trình DLX work ↔ retry**.

Ví dụ policy (chỉ trên queues khớp prefix lab và được xác nhận là quorum queues):

~~~bash
rabbitmqctl set_policy lab-qq-delay \
  '^lab[.]qq[.]' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --apply-to quorum_queues \
  --priority 10
~~~

Các giá trị:

- `delayed-retry-type=all`: áp dụng cho messages được return, phù hợp ngữ nghĩa policy.
- `delayed-retry-min=1000`: delay tối thiểu 1.000 milliseconds.
- `delayed-retry-max=30000`: delay tối đa 30.000 milliseconds.
- Delay tuyến tính được tính dựa trên `delivery-count` và bị giới hạn bởi max; `basic.nack` **không tăng delivery-count ở 4.3+**, nên không mặc định mỗi lần NACK làm delay dài thêm.

**Native delay giảm DLX hop và rủi ro của at-most-once DLX**, nhưng vẫn cần terminal policy: successful ACK, permanent reject/parking hoặc durable state quyết định khi nào ngừng retry.

### 18.3. Vẫn cần DLX cho poison messages

Native delayed retry không thay thế DLX khi message cuối cùng phải được chuyển sang parking sau delivery limit hoặc lỗi không thể phục hồi. Hãy chọn cấu hình terminal DLX không đưa message quay ngược về work queue một cách tự động.

## 19. Quorum at-least-once dead-lettering và an toàn từng chặng

RabbitMQ dead-lettering mặc định về bản chất là **republishing nội bộ**, không phải một giao dịch nguyên tử giữa source queue và destination queue.

- Với **at-most-once** DLX mặc định, broker có thể xóa message khỏi source sau khi publish vào DLX, dù target queue chưa thực sự nhận bền; khi target không khả dụng có nguy cơ mất message.
- Với quorum queue được cấu hình **at-least-once dead-lettering**, source giữ message trong khi internal worker republish tới đích và đợi publisher confirms; thất bại có thể retry, nên có khả năng **duplicate ở target**.
- Message chưa confirm chuyển chặng có thể tiếp tục chiếm disk/memory ở source, ảnh hưởng queue limits và broker resource alarms.

### 19.1. Điều kiện cấu hình

Theo RabbitMQ quorum queue docs, nguồn quorum queue thường cần:

1. `dead-letter-strategy=at-least-once`.
2. `overflow=reject-publish`; không dùng default `drop-head` khi muốn at-least-once.
3. `dead-letter-exchange` được định nghĩa, có binding đến queues đích.
4. Các feature/capabilities bắt buộc của phiên bản RabbitMQ được bật (xem tài liệu `stream_queue` feature flag nếu môi trường cần).
5. Capacity/retention và monitoring cho messages đang đợi transfer confirmation.

Ví dụ policy cơ bản:

~~~bash
rabbitmqctl set_policy qq-safe-dlx \
  '^orders[.]qq[.]' \
  '{"dead-letter-strategy":"at-least-once","overflow":"reject-publish","dead-letter-exchange":"orders.parking.dlx"}' \
  --apply-to quorum_queues \
  --priority 10
~~~

**Chỉ là ví dụ cho quorum queues và topology đã được tạo.** Điều kiện phiên bản/feature flag, effects của default delivery limit, queue max-length và target quorum phải được kiểm tra trước khi áp dụng production.

### 19.2. Đừng đổi strategy để “thông” queue đang kẹt

Nếu đang có unconfirmed dead-letter messages ở source quorum queue, chuyển strategy từ at-least-once sang at-most-once (hoặc đổi overflow từ reject-publish về drop-head) có thể **xóa những messages chưa được target xác nhận**. Đây là thay đổi ảnh hưởng dữ liệu, không phải thao tác tuning vô hại.

Ngoài ra, at-least-once **không ngăn loop nghiệp vụ**: một vòng retry có thể vẫn luân chuyển messages giữa queues một cách bền vững hơn nhưng **không có terminal**. Hãy giải quyết retry budget/graph trước rồi mới chọn delivery guarantee.

## 20. Các failure windows phải quản lý dù topology đã hữu hạn

| Sự cố | Hệ quả có thể | Bảo vệ phù hợp |
| --- | --- | --- |
| DLX exchange không tồn tại | Message không có đường route; có thể mất với at-most-once | Provision DLX trước, policy validation |
| Routing key sai, DLX không có binding | Dead-letter unroutable | Effective topology audit, DLX alerts |
| Quorum target mất majority | Dead-letter transfer thất bại/chậm | Quorum health, at-least-once transfer, backpressure |
| Consumer commit xong rồi ACK thất lạc | Delivery bị giao lại cùng stage | Transactional inbox |
| Publisher gốc ACK thất lạc | Publisher có thể publish lại event | Stable `eventId` và idempotency |
| Parking publish ACK thất lạc | Terminal copy có thể đã nhận hoặc chưa | Outbox reconciliation, dedupe |
| Retry queue có `x-expires` | Cả retry queue bị xóa không dead-letter | Dùng `x-message-ttl`, không queue TTL |
| Work queue có TTL hết trước consumer | Message có thể đi qua DLX khác ý nghĩa retry | Business deadline, xem retention |
| Queue max-length/drop-head | Message bị loại theo policy, có thể DLX | Capacity/overflow review |
| DLQ có DLX quay lại work | Terminal không terminal nữa | Graph audit, bỏ outgoing edge |
| Consumer NACK requeue=true mãi | Không qua DLX graph, hot loop | Bounded attempts, delayed retry |
| Fanout DLX route tới hai queues | Hai copies, một nhánh có cycle | Graph multiedges + idempotency |
| Change policy khi queue có backlog | Routing/retry semantics đổi giữa đường | Canary, rollout, rollback |
| Source quorum at-least-once DLX chưa confirm | Messages bị giữ lâu ở source | Disk/heap alerts, target fixes |
| Bật retry quá nhanh sau incident | Traffic storm, lại gây disk alarm | Exponential backoff/jitter, token bucket |

**Finite topology không bảo đảm at-least-once hay exactly-once business effects.** Đồ thị chỉ kiểm soát các đường dead-letter có thể đi; durability của từng hop và idempotency/compensation cần lớp riêng.

## 21. Giới hạn tải: vòng lặp có thể khuếch đại chi phí

Giả sử 1.000 poison events/giây cứ lặp qua 2 queues mỗi 2 giây. Mỗi event có thể tạo nhiều lần routing, disk operations, headers và replica transfers, trong khi **không** tăng throughput nghiệp vụ thực.

### 21.1. Ước lượng chi phí

Nếu mỗi logical event bị thử tối đa `N` lần, tổng số **business deliveries** mong muốn bị giới hạn khoảng:

\[
deliveries \leq incomingEvents \times N
\]

Đây là ước lượng **trong điều kiện** không có extra redeliveries do crash/ACK loss, fanout hoặc republishing duplicates. Production phải chừa buffer và giám sát vượt ngưỡng này.

Với message body lớn, mỗi DLX hop có thể tạo thêm disk/network work, nhất là khi queue type là quorum. Nếu không có giới hạn N, “tải lỗi” có thể tiêu thụ nhiều tài nguyên hơn cả “tải thành công”.

### 21.2. Các chốt kiểm soát

- Giới hạn publish attempts/in-flight tại nguồn.
- Bounded retry budget per event và tổng retry rate.
- Backoff/jitter để tránh đồng bộ các đợt retry.
- Giới hạn message size, queue length/bytes phù hợp failure model.
- DLQ/parking retention và alert oldest age.
- Giới hạn concurrency/prefetch của consumers có side effects tốn tài nguyên.
- Quorum health/leader/replica disk I/O và broker memory/disk alarms.
- Outbox oldest age và retry scheduling lag.
- Không tự động replay toàn parking khi broker vừa phục hồi.

## 22. Giám sát retry hops và trạng thái cuối

Một retry flow hữu hạn phải có khả năng trả lời: **event này đang ở chặng nào, đã thử bao nhiêu lần, có đến trạng thái cuối hay chưa?**

| Metric/tín hiệu đề xuất | Vai trò |
| --- | --- |
| `retry_transitions_total{stage,reason}` | Các lần đi tiếp qua chặng |
| `work_attempts_total{stage,outcome}` | Lượt business processing, thành công/thất bại |
| `retry_stage_ready` | Message chờ tại retry.1/retry.2 |
| `parking_ready` / `parking_oldest_age` | Backlog cuối tuyến cần điều tra |
| `outbox_unknown_total` | Publisher chưa rõ attempt outcome |
| `dlx_transfer_failures_total` | Chặng dead-letter không tới được target |
| `quorum_dead_letter_pending` | Source giữ message chờ đích xác nhận |
| `consumer_redelivered_total` | Delivery lặp ngoài tuyến retry stage |
| `inbox_duplicate_total` | Business event ID đã xử lý |
| `business_terminal_total{state}` | Events kết thúc SUCCESS/PARKED/EXPIRED |
| `broker_disk_free_bytes` / `broker_memory_used_bytes` | Resource pressure do retry/DLQ |
| `queue_messages_ready/unacked` | Backlog và in-flight |

Các metric names trên là **gợi ý ứng dụng**, không khẳng định RabbitMQ export sẵn tất cả dưới đúng tên. Dùng Management API/Prometheus exporter, structured logs và tracing thích hợp.

### 22.1. Log cần tương quan nhiều chặng

~~~text
eventId=evt-42
queue=orders.work.2
stage=work.2
businessAttempt=3
brokerRedelivered=false
xLastDeathQueue=orders.retry.2
xLastDeathReason=expired
decision=REJECT_TO_PARKING
~~~

Tới parking:

~~~text
eventId=evt-42
queue=orders.parking
terminalState=PARKED
reason=retry_budget_exhausted
xFirstDeathQueue=orders.work.0
xLastDeathQueue=orders.work.2
action=human_review
~~~

`eventId` phù hợp cho log/tracing, nhưng không dùng nó làm **Prometheus label** vì cardinality cao. Không log payload chứa thông tin tài chính cá nhân, secrets hoặc tokens.

### 22.2. Các alert ưu tiên

- Retry count tăng liên tục nhưng success rate không tăng.
- Parking oldest age vượt SLA.
- Cùng một event quay lại cùng queue quá số lần cho phép.
- DLX destination không có consumer/binding hoặc quorum target unavailable.
- Source quorum giữ nhiều dead-letter messages chưa confirm.
- Retry/parking queues đầy disk hoặc vượt max-length.
- Một lần deploy policy/binding tạo thêm cạnh quay ngược stage.

## 23. Management UI và CLI: kiểm tra đường đi thực tế

Trong RabbitMQ Management UI ở môi trường lab:

1. Chọn đúng **virtual host**.
2. Mở **Exchanges**, xem exchange type, alternate exchange và bindings.
3. Kiểm tra keys `work.0`, `retry.1`, `work.1`, `retry.2`, `work.2`, `parking`.
4. Xem **Queues and Streams**: effective DLX/routing key, TTL, policies và queue type.
5. Xác minh `parking` **không có DLX route ngược về work**.
6. Kiểm tra Ready/Unacked, message ingress/egress, consumer counts.
7. Với quorum, xem delivery limit, delayed retry, dead-letter strategy và replica health.
8. Đối chiếu `x-death` của message trong parking.

CLI nếu Docker Compose service tên `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
docker compose exec rabbitmq rabbitmqctl list_policies
docker compose exec rabbitmq rabbitmq-diagnostics status
docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
~~~

Chọn đúng vhost và xem `rabbitmqctl ... --help` nếu tên field thay đổi theo phiên bản. Không dùng `rabbitmqctl purge_queue` như một cách “sửa loop” khi message còn cần đối soát.

### 23.1. Cấu hình effective có thể khác source code

RabbitMQ cho phép cấu hình DLX qua policies hoặc x-arguments. Nếu cùng một DLX/routing key được định nghĩa ở cả hai nơi, **x-arguments có precedence cao hơn**. Vì vậy sửa broker policy chưa chắc đổi được route đang được app hardcode tại `queueDeclare`.

Thêm một binding fanout/topic mới cũng có thể khiến message dead-letter tới **nhiều queues**, không còn DAG single-path như code. Audit effective topology sau mỗi thay đổi hạ tầng.

## 24. Runbook xử lý vòng dead-letter trên production

**Bước 1 — Xác định phạm vi.** Tìm event IDs, vhost, source queue, thời điểm bắt đầu, queues có backlog bất thường.

**Bước 2 — Giảm nguồn tải.** Rate-limit publishers/retry dispatchers; giữ events trong outbox, không xóa messages vì muốn giải tỏa disk nhanh.

**Bước 3 — Vẽ effective graph.** Với từng queue, đi theo DLX → routing key → binding → destinations. Kiểm tra self-loop, back-edge, fanout và parking.

**Bước 4 — Phân loại loop.** Phân biệt `basicNack(requeue=true)` (không DLX), reject+TTL cycle, default-exchange self-loop và application republish.

**Bước 5 — Kiểm tra rejection.** Nếu cycle không có rejection, RabbitMQ có thể auto-drop; không suy ra message đã vào DLQ. Nếu có rejection, đừng dựa vào cycle detector để dừng vòng.

**Bước 6 — Kiểm tra DLX safety.** Đích có tồn tại/routable/đủ quorum không? Nguồn dùng at-most-once hay at-least-once DLX? Có messages đang pending confirm trong source không?

**Bước 7 — Thêm đường terminal.** Sửa topology theo expand–migrate–contract hoặc triển khai budget/outbox; canary trước khi mở traffic rộng.

**Bước 8 — Replay có điều kiện.** Replay parking có approval, idempotency, stable event ID và rate limit. Không phát toàn bộ backlog cùng lúc.

**Bước 9 — Kiểm tra kết quả.** Xác nhận success/terminal counts, retries giảm, oldest age cải thiện, resource alarms hết và không có copies không dự kiến.

**Bước 10 — Postmortem.** Ghi binding/policy nào tạo cycle, failure window của DLX, cơ chế chặn tái diễn, chủ sở hữu topology và regression tests.

## 25. Lab A: self-loop qua default exchange, một message duy nhất

**Chỉ chạy trên broker/vhost lab disposable.** Tạo queue riêng với suffix ngẫu nhiên, một message nhỏ, không chạy load generator.

~~~java
// Đoạn nằm trong Java lab đã tạo channel.
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "classic");
args.put("x-message-ttl", 1000);
args.put("x-dead-letter-exchange", "");
// Không có x-dead-letter-routing-key.

channel.queueDeclare(
    labQueueName, true, false, false, args);

channel.confirmSelect();
channel.basicPublish(
    "", labQueueName,
    MessageProperties.PERSISTENT_BASIC,
    "SELF-LOOP-ONCE".getBytes(StandardCharsets.UTF_8)
);
channel.waitForConfirmsOrDie(5000);
~~~

Cần imports/biến `Map`, `HashMap`, `MessageProperties`, `StandardCharsets`, `labQueueName`, `channel` trong chương trình chính.

1. Không tạo consumer của queue này.
2. Chờ message hết TTL và broker xử lý dead-letter.
3. Broker sẽ có khả năng phát hiện self-loop không chứa rejection và drop message.
4. Ghi log/queue depth sau thời gian cleanup (không phải chính xác ở millisecond thứ 1000).
5. Chỉ xóa queue **lab do bạn tạo** sau khi quan sát xong.

**Bài học:** DLX có tên `""` là default exchange; giữ original key trùng queue name có thể tự route trở lại queue. Việc broker tự drop không phải bảo đảm retry thành công.

## 26. Lab B: kiểm chứng Java DAG kết thúc ở parking

Dùng `FiniteDeadLetterRouteLab` trong mục 12.

1. Khởi chạy RabbitMQ lab và truyền credentials qua environment variables.
2. Chương trình tạo một direct exchange và sáu queues tên UUID.
3. Publish một message persistent vào `work.0`, đợi publisher confirm.
4. Consumer work.0 cố ý reject, chuyển sang retry.1.
5. TTL retry.1 hết, message tới work.1; reject tiếp.
6. TTL retry.2 hết, message tới work.2; reject tiếp.
7. Message vào parking, chương trình đọc terminal copy và in `x-death`.
8. Xác minh không có edge từ parking về work.0.
9. Sau khi đọc/ACK terminal thành công, chương trình dọn resources của chính lượt lab.

Kỳ vọng logs:

~~~text
ATTEMPT stage=work.0 body=evt-...
ATTEMPT stage=work.1 body=evt-...
ATTEMPT stage=work.2 body=evt-...
TERMINAL PARKING event=evt-...
PASS: finite route, no cycle
~~~

Bảng kiểm:

| Chặng | Reason | Destination | Kết quả |
| --- | --- | --- | --- |
| work.0 | `rejected` | retry.1 | … |
| retry.1 | `expired` | work.1 | … |
| work.1 | `rejected` | retry.2 | … |
| retry.2 | `expired` | work.2 | … |
| work.2 | `rejected` | parking | … |
| parking | Không DLX | Terminal | … |

Nếu không thấy message ở parking, kiểm tra broker DLX/route, logs/quorum target và timeout; không tuyên bố thành công chỉ vì topology nhìn có vẻ đúng.

## 27. Lab C: state machine với retry budget

Thay vì tạo unbounded cycle thật, test bằng giả lập hữu hạn:

~~~text
MAX_ATTEMPTS = 3

Given eventId=evt-7, state=NEW:

Delivery1 -> TransientFail -> WAITING attempt=1
Delivery2 -> TransientFail -> WAITING attempt=2
Delivery3 -> TransientFail -> PARK_PENDING attempt=3
ParkingHandoffConfirmed -> PARKED

Any later delivery evt-7:
  ACK duplicate; no additional business side effect
~~~

Kiểm thử:

- Concurrent consumers không cùng tăng attempt count cho một event.
- `attempt_count` không vượt 3 trong durable DB.
- Parking publish timeout là `UNKNOWN`, không mặc định thất bại chắc chắn.
- Crash sau DB commit trước consumer ACK có thể redeliver, nhưng inbox idempotency chặn side effect.
- Republish mới có thể không giữ broker `x-death`; business counter vẫn được khôi phục.
- Không có transition tự động `PARKED → WAITING`.
- Retry rate/buffer có giới hạn khi broker bị block.

## 28. Lab D: thay đổi topology và fault injection

| Kịch bản | Thay đổi trên lab | Điều cần kiểm |
| --- | --- | --- |
| Missing DLX | Exchange đích không tồn tại | Alert, không nhận terminal giả |
| Missing binding | Exchange tồn tại nhưng không route | Thấy route sai, DLX safety |
| Back-edge | Binding key `parking` thêm work.0 | Graph validator tìm cycle |
| Consumer crash | Channel đóng khi unacked | Redelivery/inbox dedupe |
| Publisher ACK lost | Outbox attempt UNKNOWN | Retry stable event ID |
| Quorum target unavailable | Test cluster riêng với quorum majority loss | Source DLX pending/alerts |
| Policy change | Thay effective DLX key | Graph inventory phản ánh đường mới |
| Retry storm | N poison events với limit thời gian và bytes | Rate-limit, parking, alarms |
| Spring redeclare | Reconnect RabbitAdmin | Bindings không ngoài thiết kế |

**Không thực hiện fault injection, thay binding hoặc đổi policies trên broker production/staging dùng chung.** Mỗi test cần rollback và định danh resources tự tạo.

## 29. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `work ↔ retry` không có budget | Poison event lặp mãi | MAX_ATTEMPTS và terminal |
| Tin cycle detector bắt mọi loop | Vòng có rejection vẫn có thể tiếp diễn | Bounded retry |
| Coi auto-drop là bảo vệ message | Message có thể mất khi cycle được phát hiện | Durable outbox/parking |
| Dùng `basicNack(requeue=true)` để đi DLX | Message vẫn ở queue cũ | Reject/requeue=false |
| Dùng `x-expires` làm retry delay | Xóa cả retry queue | `x-message-ttl` |
| DLQ có DLX quay lại work | Parking không terminal | Bỏ outgoing edge |
| DLX default exchange nhưng không đặt key | Self-loop do original key | Explicit routing key |
| Không xem fanout bindings | Một hop tạo nhiều copies | Graph đầy đủ |
| Lấy `x-death[0].count` làm attempts | Đếm sai | Business attempt state |
| Republish rồi ACK không confirm | Loss/duplicate | Outbox, publisher confirms |
| Dùng counter trong JVM | Crash/race mất budget | Durable DB + locking |
| Quorum 4.3 `basic.nack` luôn tăng delivery count | Sai giả định về delivery limit | Version-aware policy |
| Không đo quorum DLX pending | Disk/memory pressure tăng | Resource alerts |
| Hạ at-least-once DLX về at-most-once để hết nghẽn | Có thể làm mất unconfirmed messages | Khắc phục target |
| Replay toàn parking ngay | Retry storm | Approval/rate-limit |
| Đổi policy không kiểm graph | Back-edge mới | Canary và graph check |
| Consumer ACK trước DB commit | Mất business work | Commit rồi ACK |

## 30. Câu hỏi ôn tập

1. Khi nào message được RabbitMQ dead-letter?
2. `basicNack(requeue=true)` có sinh `x-death` không?
3. Self-loop qua default exchange hình thành ra sao?
4. Nếu không đặt `x-dead-letter-routing-key`, key nào được dùng?
5. Broker tự drop dead-letter cycle trong điều kiện nào?
6. Vì sao cycle có consumer rejection có thể không bị drop tự động?
7. Lấy cycle detector làm retry budget có an toàn không?
8. Đồ thị DAG khác cycle ở điểm nào?
9. Tại sao thứ bậc stage tăng nghiêm ngặt chứng minh hữu hạn?
10. Sáu queue trong ví dụ finite route có vai trò gì?
11. Tại sao parking queue không nên có outgoing DLX về work?
12. Việc thêm binding `parking → work.0` tạo nguy cơ gì?
13. Vì sao `x-death` được nén theo cặp `queue/reason`?
14. `x-death.count` có bằng số lần DB transaction đã commit không?
15. Vì sao dead-lettering gỡ property `expiration`?
16. Khi nào dùng `x-message-ttl` thay `x-expires`?
17. Vì sao Spring `QueueBuilder.ttl()` không phải queue expiration?
18. Trong Spring MANUAL ACK, làm thế nào để trigger DLX?
19. Vì sao một DLX tĩnh không tự chọn parking theo retryCount mỗi message?
20. Publisher confirm ACK thất lạc có thể gây duplicate thế nào?
21. RabbitMQ 4.3 thay `basic.nack`/`delivery-count` ra sao?
22. Native delayed retry của quorum queue giúp tránh vòng DLX nào?
23. Điều kiện để bật quorum at-least-once dead-lettering là gì?
24. Vì sao at-least-once DLX vẫn có duplicate ở target?
25. Vì sao không đổi dead-letter strategy tùy tiện khi đang có pending messages?
26. Những metrics nào giúp phát hiện retry storm?
27. Tại sao graph hữu hạn không đồng nghĩa exactly-once business processing?
28. Khi replay parking, cần bảo vệ điều gì?

## 31. Checklist production

- [ ] Đã phân loại lỗi retryable, permanent và business-expired.
- [ ] Có `eventId` ổn định qua publish/retry/replay.
- [ ] Topology không có cycle ngoài ý muốn, hoặc intentional cycle có budget bền vững.
- [ ] Đã kiểm tra graph effective: queue, exchange, routing, bindings và alternate exchange.
- [ ] Không có self-loop default exchange vô ý.
- [ ] Parking queue terminal không dead-letter quay về work.
- [ ] Retry stage dùng `x-message-ttl`, không dùng `x-expires`.
- [ ] Có bounded attempts, delay, inflight count và retry bytes.
- [ ] Có source of truth/outbox cho important events.
- [ ] Có consumer inbox/idempotency, manual ACK sau commit.
- [ ] Có publisher confirms/mandatory returns khi ứng dụng republish.
- [ ] Không coi `x-death` là business counter duy nhất.
- [ ] Theo dõi quorum delivery-limit theo version, đặc biệt RabbitMQ 4.3+.
- [ ] Khi dùng quorum native delayed retry, xác nhận phiên bản hỗ trợ.
- [ ] Nếu dùng quorum at-least-once DLX, xác minh `overflow=reject-publish` và target readiness.
- [ ] Đã lập cảnh báo DLX transfer failures, pending, DLQ depth và oldest age.
- [ ] Có runbook xử lý broker memory/disk alarm và retry storm.
- [ ] Mọi thay đổi bindings/policies qua canary/graph validation.
- [ ] Có replay approval, rate limit và business reconciliation.
- [ ] Đã thử lab self-loop một message trên broker riêng.
- [ ] Đã thử finite DAG qua ba work stages tới parking.
- [ ] Đã thử crash, timeout, duplicate và lỗi routing.
- [ ] Có owner của topology, vhost permissions/TLS và audit changes.
- [ ] Không ghi payload nhạy cảm/secrets vào retry logs.

## 32. Kết luận

Dead-letter cycle xuất hiện khi một message có thể **quay lại cùng queue** sau một hoặc nhiều lần dead-letter. RabbitMQ phát hiện và loại **một số chu trình không có rejection**, nhưng không thể coi đó là chính sách giới hạn retry.

Thiết kế đường đi hữu hạn cần:

1. **Vẽ effective DLX graph**, bao gồm exchange type, bindings và routing keys thực tế.
2. **Ưu tiên DAG** khi phù hợp: mỗi stage chỉ đi tới stage kế tiếp, cuối cùng vào parking.
3. Nếu dùng **cycle có chủ đích**, lưu attempt budget ở durable store và có terminal state.
4. Dùng **message TTL** để trì hoãn retry, không dùng queue expiration.
5. Không nhầm **x-death history** với số lần xử lý nghiệp vụ.
6. Phối hợp publisher confirms, consumer ACK, outbox và inbox/idempotency để đối phó mất ACK/duplicate.
7. Với quorum, hiểu delayed retry, delivery-count và at-least-once dead-lettering theo RabbitMQ version.
8. Giám sát retry/parking backlog, hiệu lực routing và tài nguyên cluster.

Một hệ thống tin cậy không chỉ “đẩy message qua exchange thêm lần nữa” mà bảo đảm **mỗi event cuối cùng có trạng thái được giải thích, điều tra và đối soát được**.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Dead Letter Exchanges, Dead-letter Cycle and Safety](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Quorum Queues, Delayed Retry and Delivery Limits](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Monitoring and Health Checks](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Configuring Broker Resources](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
