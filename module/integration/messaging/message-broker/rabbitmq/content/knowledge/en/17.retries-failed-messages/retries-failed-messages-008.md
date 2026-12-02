# Delivery limit của quorum queue và xử lý khi vượt giới hạn trong RabbitMQ

## 1. Tình huống mở đầu: message “độc” làm consumer chạy vòng lặp

Hệ thống Order Service gửi event `OrderCreated` đến RabbitMQ. Billing Consumer đọc message, kiểm tra dữ liệu rồi luôn ném lỗi vì payload không hợp lệ. Consumer hoặc framework cứ trả message lại queue, nên một logical event có thể được giao hàng chục hoặc hàng trăm lần.

~~~text
Publisher -> orders.billing.qq -> Billing Consumer
                ^                      |
                |---- requeue/reject --|

Một poison event:
  receive -> fail -> redeliver -> fail -> redeliver -> ...
~~~

Nếu không có giới hạn, vòng lặp có thể gây:

- CPU, network và I/O bị tiêu tốn vào cùng một event không thể xử lý.
- Quorum queue ghi và duy trì trạng thái delivery/requeue, gây pressure lên replicated log.
- Consumer bận retry làm backlog của các event khỏe mạnh tăng.
- Khi nhiều instances cùng chết, hàng loạt messages chưa ACK có thể bị requeue lặp.
- Publisher/consumer phải đối phó memory/disk alarms và latency.
- Event có lỗi vĩnh viễn không bao giờ được chuyển cho người hoặc quy trình xử lý sự cố.

**Delivery limit** là hàng rào của **quorum queue** giúp RabbitMQ ngừng giao lại những message đã thất bại quá số lần quy định. Khi vượt giới hạn, broker **loại message khỏi queue nguồn** hoặc **dead-letter qua DLX nếu queue có cấu hình DLX**. Đây là một lớp bảo vệ, không phải retry policy hoàn chỉnh.

Bài thuộc chương **Thử lại và thông điệp lỗi** của module RabbitMQ, liên hệ trực tiếp với exchange, queue, binding, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, giới hạn tải, bảo mật và vận hành cluster.

## 2. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Giải thích poison message, delivery attempts và ý nghĩa của `delivery-limit` trong quorum queue.
2. Phân biệt behavior mặc định của RabbitMQ 3.13, 4.0–4.2 và 4.3+.
3. Đọc đúng `x-delivery-count` và `x-acquired-count`, nhất là sự khác biệt giữa `basic.reject` và `basic.nack`.
4. Xác định broker làm gì khi limit bị vượt: **drop** hoặc **dead-letter**, không ngộ nhận thành success.
5. Thiết lập limit qua `delivery-limit` policy hoặc `x-delivery-limit` queue argument.
6. Thiết kế DLX/DLQ có retention, quan sát và độ an toàn truyền message phù hợp.
7. Hiểu tác động của prefetch, consumer crash, network partition và channel recovery.
8. Viết Java Client lab tái hiện failed redeliveries và kiểm chứng terminal DLQ.
9. Cấu hình Spring AMQP manual ACK, reject/nack, listener retry và poison-message handling.
10. Kết hợp application retry budget, delayed retry, idempotency, inbox/outbox và runbook vận hành.

> **Nguyên tắc:** Delivery limit bảo vệ broker khỏi một số dạng poison-message loop, nhưng nó không nói rằng business đã thành công, không thay thế DLQ và không ngăn mọi dạng retry không giới hạn.

## 3. Quorum queue, delivery và consumer acknowledgement

Một quorum queue là queue **durable** dùng replication và consensus dựa trên Raft để lưu message trên một nhóm nodes RabbitMQ. Khi consumer nhận một delivery ở chế độ manual acknowledgements, broker giữ delivery ở trạng thái **unacknowledged** cho tới khi nhận ACK, NACK/reject hoặc xử lý tình huống channel/connection mất.

~~~mermaid
flowchart LR
    P["Publisher"] --> QQ["Quorum queue<br/>replicated log"]
    QQ --> C["Consumer"]
    C -->|"ACK sau commit"| OK["Hoàn tất"]
    C -->|"Return / failed delivery"| QQ
    QQ -->|"Vượt delivery-limit"| D{"Có DLX?"}
    D -->|"Có"| DLX["Dead-letter exchange"]
    DLX --> DLQ["Parking / DLQ"]
    D -->|"Không"| LOST["Drop message"]
~~~

Các khái niệm thường bị trộn:

| Khái niệm | Đơn vị/đối tượng | Ý nghĩa |
| --- | --- | --- |
| `delivery tag` | Một channel | Số để ACK/reject một delivery; không phải attempts |
| `consumer tag` | Một consumer subscription | Nhận diện consumer; không phải event identity |
| `redelivered` | Cờ trên delivery | Broker cho biết đây là lần giao lại; không đếm retries |
| `x-delivery-count` | Header quorum message | Số failed delivery events theo semantics phiên bản |
| `x-acquired-count` | Header quorum 4.3+ | Số lần broker gán message cho consumer, kể cả return không phải lỗi |
| `delivery-limit` | Queue policy/argument | Trần cho counter broker dùng để poison-message handling |
| `x-death` | Dead-letter history | Những lần message bị dead-letter theo queue và reason |
| `eventId` | Business-level ID | Dedupe/idempotency độc lập với AMQP metadata |

**Delivery limit đếm theo broker message đang ở một quorum queue**, không phải tổng số lần logic event được publish trên toàn hệ thống. Nếu publisher phát lại cùng `eventId` thành message mới sau mất confirm, message mới có delivery history riêng.

## 4. Ranh giới phiên bản: đừng áp dụng quy tắc 4.2 cho RabbitMQ 4.3

| RabbitMQ version | Default delivery limit của quorum queue | Cách tính liên quan |
| --- | --- | --- |
| **3.13.x** | Không có limit mặc định theo mô hình cũ | Có thể requeue không giới hạn nếu không cấu hình limit |
| **4.0–4.2** | **20** | Việc return/requeue, gồm `basic.nack`, được tính vào giới hạn theo semantics trước 4.3 |
| **4.3+** | **20** | `delivery-limit` dựa trên **failed delivery-count**, không phải acquired-count; `basic.nack` không tăng failed count |

Điểm thay đổi quan trọng nhất khi nâng từ RabbitMQ 4.2 lên 4.3:

~~~text
RabbitMQ <= 4.2:
  basic.nack(requeue=true) lặp lại
  -> có thể làm tăng counter dùng cho delivery-limit
  -> message cuối cùng vượt giới hạn, DLX/drop.

RabbitMQ >= 4.3:
  basic.nack(requeue=true) lặp lại
  -> x-acquired-count tăng
  -> x-delivery-count KHÔNG tăng vì đây là return không đánh dấu failed
  -> delivery-limit KHÔNG tự chặn vòng nack liên tục.
~~~

Nếu ứng dụng đang dùng `basicNack(tag,false,true)` với kỳ vọng quorum queue tự dead-letter poison message sau 20 lần, **phải rà lại trước khi nâng lên 4.3**. Với lỗi xử lý thực sự, cân nhắc `basicReject(tag,true)`, kết hợp **delayed retry** và budget cấp ứng dụng thay vì NACK vô hạn.

**Không phải mọi version flag đều tương thích ngược.** Tham khảo tài liệu đúng phiên bản broker trong môi trường deploy; các câu giải thích 4.3+ trong bài này không được máy móc áp dụng cho 4.0/4.1/4.2.

## 5. Hai counters cần hiểu trong RabbitMQ 4.3+

RabbitMQ 4.3 tách một phép đo cũ thành hai khái niệm:

- **`acquired-count`**: số lần message đã được broker **gán** cho consumer. Broker tăng khi message được acquired lại sau return. Được phản ánh ở header `x-acquired-count`.
- **`delivery-count`**: số lần delivery được xem là **thất bại** theo broker. Header `x-delivery-count` và `delivery-limit` dựa trên loại counter này.

### 5.1. Vì sao cần tách?

Một consumer có thể muốn trả message về queue vì **chưa sẵn sàng xử lý** mà không muốn broker coi đó là **failed business processing**, ví dụ một worker không còn capacity. Ngược lại, một handler đã thử nhưng phát hiện lỗi thật sự nên tăng failed count.

~~~mermaid
sequenceDiagram
    participant Q as Quorum queue 4.3+
    participant C as Consumer
    Q-->>C: Deliver M
    C->>Q: basic.nack(requeue=true)
    Note over Q: acquired-count tăng khi acquired lại
    Note over Q: delivery-count KHÔNG tăng vì nack
    Q-->>C: Redeliver M
    C->>Q: basic.reject(requeue=true)
    Note over Q: failed delivery-count tăng
    Q-->>C: Redeliver M nếu chưa vượt limit
~~~

**Cẩn trọng:** Broker tăng `x-acquired-count` khi **gán** message cho consumer, không bảo đảm callback ứng dụng đã thật sự nhận hoặc handler đã chạy. Một connection có thể chết sau khi broker dispatch nhưng trước khi chương trình nhìn thấy body.

### 5.2. Bảng các sự kiện theo tài liệu 4.3+

| Sự kiện | Acquired count | Failed delivery count | Nhận xét |
| --- | :---: | :---: | --- |
| AMQP 0-9-1 `basic.nack` | Có thể tăng ở lần acquired tiếp theo | **Không tăng** | Return, kể cả requeue=true |
| AMQP 0-9-1 `basic.reject` | Tăng theo acquisition | **Tăng** | Đánh dấu failed delivery |
| Client crash/connection loss với unacked | Tăng khi acquired lại | **Tăng** | Broker coi delivery bị thất bại |
| Network partition và nghi consumer node down | Tăng khi acquired lại | **Không tăng** | Không mặc định quy thành application failure |
| Consumer ack timeout | Tăng khi acquired lại | **Không tăng** | Khác với client crash |
| AMQP 1.0 `released` | Tăng khi acquired lại | **Không tăng** | Return không đánh dấu lỗi |
| AMQP 1.0 `rejected` | Tăng khi acquired lại | **Tăng** | Failed |
| AMQP 1.0 `modified(delivery-failed=false)` | Tăng khi acquired lại | **Không tăng** | Return |
| AMQP 1.0 `modified(delivery-failed=true)` | Tăng khi acquired lại | **Tăng** | Failed |

Bảng diễn tả **sự thay đổi counter của broker**, không có nghĩa mọi callback đều sẽ chứa hai headers ngay lần giao đầu tiên. Header có thể vắng mặt cho initial delivery; khi đọc cần xử lý null và numeric types phù hợp.

## 6. `basic.reject` khác `basic.nack` ở đâu?

AMQP 0-9-1 có hai thao tác dễ nhầm:

~~~java
channel.basicNack(tag, false, true);
channel.basicReject(tag, true);
~~~

Cả hai đều **yêu cầu trả message lại queue** khi dùng `requeue=true`, nhưng từ RabbitMQ **4.3**, chỉ `basicReject(tag,true)` đánh dấu **failed delivery**, còn `basicNack(tag,false,true)` không tăng `x-delivery-count`.

| API | Requeue? | Tăng failed count ở 4.3+? | Có thể đi DLX ngay? |
| --- | --- | --- | --- |
| `basicReject(tag,true)` | Có | **Có** | Nếu vượt delivery limit |
| `basicNack(tag,false,true)` | Có | **Không** | Không do chính NACK đó, trừ điều kiện broker khác |
| `basicReject(tag,false)` | Không | Rejection | **Có** nếu có DLX, không cần chờ limit |
| `basicNack(tag,false,false)` | Không | Return không đánh dấu failed theo count logic | **Có** nếu có DLX, không cần chờ limit |
| `basicAck(tag,false)` | Không | Không | Không, delivery hoàn tất |

### 6.1. Hai trường hợp xử lý phải khác nhau

**Trường hợp lỗi transient, cần broker tiếp tục tính failure budget:**

~~~java
// RabbitMQ 4.3+: báo delivery thất bại, yêu cầu requeue.
// Sau khi vượt x-delivery-limit, broker loại hoặc dead-letter.
channel.basicReject(deliveryTag, true);
~~~

**Trường hợp muốn dead-letter NGAY vì lỗi permanent:**

~~~java
// Không đợi hết delivery limit.
// Source queue phải có DLX hợp lệ nếu không muốn drop.
channel.basicReject(deliveryTag, false);
~~~

Nếu dùng `basicReject(tag,true)` liên tục với prefetch=1 và không có delayed retry, message có thể được giao lại rất nhanh trước khi limit bị vượt, tạo hot loop ngắn. Dùng delayed retry/backoff để giảm áp lực. **Delivery limit không phải cơ chế tự tạo thời gian chờ.**

### 6.2. `basic.nack(multiple=true)` và batch behavior

`basicNack(tag,true,true)` là NACK mọi deliveries unacked có tag ≤ tag trên **cùng channel**. Với RabbitMQ 4.3, đây vẫn là NACK return, không phải explicit failed counter increment. Trong các sự cố **connection crash**, nhiều unacked deliveries có thể bị coi failed cùng lúc và **cùng tiến gần limit**.

Đừng dùng `multiple=true` khi handlers chạy async mà không biết chắc mọi delivery trong dải đã hoàn thành. ACK/NACK batch nhầm gây mất hoặc nhân đôi công việc.

## 7. Khi vượt giới hạn, message đi đâu?

Quorum queue kiểm tra số lần failed redelivery theo effective limit. Khi giới hạn bị vượt, RabbitMQ **không gửi message đó tới consumer nữa như một delivery bình thường**; broker:

1. **Dead-letter** message nếu queue nguồn có DLX và route được theo cấu hình; hoặc
2. **Drop** message (loại khỏi queue) nếu không có DLX phù hợp.

~~~mermaid
flowchart TB
    Q["Quorum queue"] --> F{"Failed delivery count<br/>vượt limit?"}
    F -->|"Chưa"| R["Có thể redeliver"]
    F -->|"Rồi"| D{"Effective DLX configured?"}
    D -->|"Không"| DROP["Drop / mất message"]
    D -->|"Có"| X["Dead-letter exchange"]
    X -->|"Routable"| DLQ["Parking / dead-letter queue"]
    X -->|"Unroutable / unavailable"| WARN["DLX failure window<br/>phụ thuộc strategy"]
~~~

Không tự động chuyển business status thành `SUCCEEDED` hoặc `FAILED_PERMANENT` chỉ vì broker đã loại khỏi queue nguồn. Đây là **kết quả transport**, ứng dụng cần có owner của DLQ/parking hoặc business reconciliation.

### 7.1. Vì sao không tính “đúng ba callback thì DLQ” một cách máy móc?

Nếu `delivery-limit=3`, broker có thể quyết định loại message ở ranh giới một lần return/redelivery tùy semantics phiên bản, những acquisitions chưa thực sự callback, channel loss và policy changes. Cách mô tả chuẩn là **“vượt giới hạn số failed deliveries/redeliveries”**, không hứa một số callback cố định trong mọi hoàn cảnh.

Trong lab, phải **đo actual callback count và headers** rồi xác nhận cuối cùng có message trong DLQ; không chỉ assert vào số log lines.

### 7.2. Queue source vẫn còn sau khi vượt limit

Delivery limit xử lý **message cụ thể**, không phải xóa toàn quorum queue. Queue vẫn tồn tại, những messages hợp lệ khác vẫn có thể tiếp tục được consume. Đây là khác biệt với `x-expires` (queue TTL) có thể xóa cả queue unused.

## 8. Ba đường dẫn kết quả cần thiết kế trước

| Kết quả | Dấu hiệu | Cách quản trị |
| --- | --- | --- |
| **ACK success** | Consumer commit rồi `basicAck` | Lưu inbox/idempotency và business result |
| **Quá delivery limit → DLQ** | `x-death.reason=delivery_limit` nếu DLX thành công | DLQ durable, alert và replay có phê duyệt |
| **Quá delivery limit → drop** | Source không có DLX/transfer failure | Có nguy cơ mất event; cần outbox/reconciliation |

RabbitMQ khuyến nghị **quorum queues nên có dead-letter configuration** để giảm nguy cơ messages bị drop ngoài ý muốn. DLQ không chỉ là nơi “vứt message lỗi”; nó phải có retention, người phụ trách và chính sách bảo mật dữ liệu.

### 8.1. Parking queue có phải lúc nào cũng là quorum?

Không bắt buộc. Có thể dùng classic queue durable, quorum queue khác hoặc stream để lưu sự kiện lỗi theo yêu cầu throughput/capacity/retention. Tài liệu RabbitMQ gợi ý **một stream priority thấp** có thể là đích dead-letter tiết kiệm tài nguyên trong một số trường hợp; điều đó không có nghĩa queue nào cũng cần một quorum DLQ riêng.

### 8.2. Đừng đặt vòng dead-letter quay lại source

Nếu DLQ có DLX quay lại work queue tự động, message có thể tiếp tục vòng khác. Delivery limit source **không nên được hiểu là retry budget toàn cục** qua nhiều queues/publications. Parking phải là terminal hoặc chỉ được replay có kiểm soát.

## 9. Cấu hình `delivery-limit` bằng policy

RabbitMQ hỗ trợ policy key `delivery-limit` cho **quorum queues**. Đây thường là cách quản trị linh hoạt hơn hardcode queue arguments khi muốn thay giới hạn cho một nhóm queues.

Ví dụ Unix shell trên **vhost lab**, chỉ áp dụng prefix `lab.qq.billing.`:

~~~bash
rabbitmqctl set_policy qq-billing-poison \
  '^lab[.]qq[.]billing[.]' \
  '{"delivery-limit":5}' \
  --priority 10 \
  --apply-to quorum_queues
~~~

Các thành phần:

- `delivery-limit=5`: giới hạn thấp dành cho bài lab; không tự suy ra 5 hợp lý cho production.
- `--apply-to quorum_queues`: chính sách không áp dụng vào classic queues.
- Regex prefix phải được kiểm tra với tất cả queue names hiện có trên vhost.
- Nếu dùng nhiều vhosts, chỉ định đúng vhost bằng `-p <vhost>` theo CLI version.
- Mức policy priority có tác dụng khi nhiều policies matching.

### 9.1. Ghép delivery limit và DLX trong cùng policy

~~~bash
rabbitmqctl set_policy qq-billing-poison \
  '^lab[.]qq[.]billing[.]' \
  '{"delivery-limit":5,"dead-letter-exchange":"lab.qq.billing.dlx","dead-letter-routing-key":"poison"}' \
  --priority 10 \
  --apply-to quorum_queues
~~~

**Phải tạo DLX/bindings/target DLQ trước khi bật consumer**. Policy chỉ đặt metadata, không tự tạo exchange hoặc binding. Với thiếu destination, at-most-once dead-letter có thể mất messages.

**Không chạy câu lệnh này trên production** nếu chưa kiểm tra các queues match regex, retention và impact lên events đã có nhiều failed attempts.

## 10. Cấu hình bằng queue argument `x-delivery-limit`

AMQP 0-9-1 queue declaration:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-delivery-limit", 5);

channel.queueDeclare(
    "lab.qq.billing.work",
    true,   // quorum phải durable
    false,  // quorum không hỗ trợ exclusive
    false,
    args
);
~~~

- `x-queue-type=quorum` xác định queue type **khi khai báo**; không thể biến classic queue đã tồn tại thành quorum bằng policy.
- `x-delivery-limit` là optional argument ở queue declaration; thay cứng trên queue cùng tên có thể gây `PRECONDITION_FAILED` khi redeclare.
- `delivery-limit` là key cho **policy** (không có tiền tố `x-`).
- Với cả policy và argument, phải đọc **effective configuration** và precedence thực tế của broker, tránh nghĩ policy mới đã thắng argument cũ.

Production thường ưu tiên **policy** cho các tham số cần thay đổi trong vận hành; code quản lý queue type và những đặc điểm bất biến.

### 10.1. Thay limit của queue đang hoạt động

Policy RabbitMQ có thể được cập nhật động cho các quorum queues hiện có, nhưng việc đổi threshold có thể tác động tới messages đã có failed count tích lũy. Hạ limit đột ngột có thể khiến nhiều messages chạm ngưỡng rồi DLQ; nếu không có DLX, có thể drop.

Quy trình tối thiểu: kiểm tra phiên bản → đo hiệu lực policy → canary trên một queue → bật DLQ/alert → rollout từng nhóm → theo dõi DLQ và ready/unacked → có rollback.

## 11. Có nên đặt limit vô hạn (`-1`)?

RabbitMQ cho phép `delivery-limit=-1` hoặc optional argument `x-delivery-limit=-1` để **tắt giới hạn**. Điều này tương tự hành vi không có mặc định trong RabbitMQ 3.13.x.

~~~text
Không nên:
  delivery-limit=-1
  + consumer basic.reject(requeue=true) mãi
  + không delayed retry / không DLQ / không application budget
~~~

Khi không giới hạn, một poison message có thể được giao lại vô tận, tiêu tốn broker resources và làm tăng latency. Tài liệu RabbitMQ **không khuyến nghị tắt limit**, trừ những tình huống tương thích cũ được đánh giá kỹ.

Một đội có thể cần nhiều lần retry hơn 20 cho một workflow hợp lệ, nhưng giải pháp thường là **delayed retries có budget và terminal state**, không phải vô hiệu mọi hàng rào của broker.

### 11.1. Một limit nhỏ không tự động tốt hơn

Với message có transient error chỉ cần 30 giây để downstream phục hồi, limit=2 và requeue nhanh có thể chuyển vào DLQ **trước khi** downstream khỏe lại. Cần phối hợp:

- Số lần thử (`maxAttempts`).
- Thời gian chờ/backoff.
- Tổng tuổi event và business deadline.
- Recovery window của downstream.
- DLQ replay quy trình rõ.

## 12. Headers: đọc thế nào để không nhầm với business attempts?

Consumer Java Client có thể đọc:

~~~java
Map<String, Object> headers =
    delivery.getProperties().getHeaders();

Object failedCount =
    headers == null ? null : headers.get("x-delivery-count");

Object acquiredCount =
    headers == null ? null : headers.get("x-acquired-count");

boolean redelivered =
    delivery.getEnvelope().isRedeliver();

System.out.println(
    "redelivered=" + redelivered
    + " x-delivery-count=" + failedCount
    + " x-acquired-count=" + acquiredCount);
~~~

Một header có thể vắng mặt trên lần delivery đầu hoặc tùy phiên bản; vì vậy **null không đồng nghĩa business attempt=0** theo một hợp đồng toàn cục. Các counters thuộc **broker message**, có thể reset khi publisher tạo publication mới.

### 12.1. `x-death` khác `x-delivery-count`

Khi broker dead-letter một message vì vượt limit, DLQ copy có thể có:

~~~text
x-death:
  queue  = lab.qq.billing.work
  reason = delivery_limit
  count  = 1

x-first-death-reason = delivery_limit
x-first-death-queue  = lab.qq.billing.work
~~~

`x-death` ghi **lịch sử dead-letter** (nén theo queue/reason), không đếm mọi lần consumer nhận lại. Header `x-delivery-count` đếm broker failed deliveries theo version. Một logical event được publisher gửi lại có thể có cả hai bộ header mới, nhưng business `eventId` phải giữ nguyên.

### 12.2. Lý do dead-letter quan trọng cho triage

| Reason | Tình huống |
| --- | --- |
| `delivery_limit` | Quorum poison-message limit bị vượt |
| `rejected` | Consumer reject/nack với requeue=false |
| `expired` | Message TTL hết hạn |
| `maxlen` | Queue length overflow |
| Không có `x-death` | Có thể chưa DLX, hoặc publication mới; **không chứng minh event chưa từng retry** |

**Đừng lấy `redelivered=true` làm lý do ACK bỏ delivery**. Lần giao trước có thể chưa chạy business handler; ngược lại lần giao đầu của một duplicated publication có thể mang `redelivered=false`.
## 13. Prefetch lớn và consumer crash có thể ảnh hưởng cả nhóm message

Delivery limit không chỉ liên quan đến một poison message bị reject liên tục. Một batch các messages chưa ACK cũng có thể bị xử lý như failed deliveries khi application instance chết hoặc connection bị mất.

~~~text
Quorum queue:
  Consumer C1, prefetch=50
  broker đã dispatch 50 messages chưa ACK

C1 crash trước khi commit:
  50 deliveries chưa settle phải được xử lý lại
  broker có thể tăng failed-delivery history cho nhóm
  nhiều messages đồng thời tiến gần delivery-limit
~~~

RabbitMQ cảnh báo: với prefetch lớn hơn 1, **cả nhóm outstanding unacknowledged deliveries** có thể bị loại theo delivery-limit nếu chúng bị requeue cùng nhau nhiều lần, ví dụ do application cứ crash.

### 13.1. Không suy ra message lỗi là nguyên nhân crash

Giả sử A..J được prefetch, chỉ message A chứa payload làm application crash. Khi process chết, **cả B..J cũng bị mất connection trước ACK**. Nếu quá nhiều lần như vậy, B..J có thể chạm limit dù nội dung của chúng hoàn toàn bình thường.

**Poison-message policy không thay thế root-cause analysis.** Cần lưu crash stack trace, event ID cuối, in-flight count và broker counters để phân biệt một message hỏng với service-wide outage.

### 13.2. Cấu hình prefetch có chủ đích

~~~java
// RabbitMQ per-consumer QoS (global=false):
consumerChannel.basicQos(1);
~~~

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
~~~

Prefetch=1 giúp lab quan sát một message tại một thời điểm, hạn chế batch loss. Nhưng nó **có thể giảm throughput** khi handler chậm. Production cần tuning theo body size, handler latency, queue pressure và downstream capacity. Quorum queue không hỗ trợ **global QoS prefetch**; sử dụng per-consumer prefetch.

### 13.3. ACK sau commit, không ACK chỉ để tránh tăng counter

Nếu consumer nhận message, ghi DB thành công nhưng chết trước ACK, broker có thể redeliver. Đây là tình huống at-least-once delivery thông thường; không nên ACK sớm để “né limit”. Dùng **transactional inbox** với event ID ổn định để không lặp business side effects.

### 13.4. NACK hàng loạt không thay thế xử lý từng message

Với async handlers, `basicNack(tag,true,true)` có thể return nhiều deliveries chưa được xử lý/commit. Ở 4.3+ nó không làm tăng failed count theo bảng broker, nhưng có thể tạo **unbounded requeue loop**. Với lỗi application crash, nhóm deliveries chưa ACK vẫn có thể được coi failed. Hãy chọn semantics của ACK/NACK theo ownership của từng message.

## 14. Delivery-limit → DLX: tại sao “có DLX” chưa đủ an toàn?

Dead-lettering là một thao tác **republish bên trong broker** từ source queue tới dead-letter exchange. Các tình huống cần xét:

| Điều kiện | Hệ quả |
| --- | --- |
| Source không cấu hình DLX | Message vượt limit bị drop |
| DLX exchange không tồn tại | Dead-letter transfer có thể thất bại |
| DLX có nhưng binding không match routing key | Unroutable; destination không nhận |
| Target queue không tồn tại hoặc đang unavailable | Transfer thất bại/đợi, tùy strategy |
| Target là quorum mất majority | Không xác nhận acceptance ổn định |
| Source dùng at-most-once dead-letter strategy | Có failure window gây mất message |
| Source dùng at-least-once đúng điều kiện | Có thể retry internal transfer; có thể tạo duplicate ở target |

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant Q as Source quorum queue
    participant X as Dead-letter exchange
    participant D as Target DLQ
    C->>Q: Reject/requeue failed repeatedly
    Note over Q: delivery-count vượt delivery-limit
    Q->>X: Dead-letter, reason=delivery_limit
    X->>D: Route by DLX binding
    Note over D: Retain for inspection/reconciliation
~~~

Để message được lưu ở DLQ, cần **cả ba**: effective DLX ở source, binding route đúng và target queue durable/available theo yêu cầu. Policy `dead-letter-exchange` **không tự tạo** exchange hoặc target queue.

### 14.1. DLQ copy có thể chứa `x-death.reason=delivery_limit`

Ví dụ inspect headers:

~~~text
sourceQueue       = orders.billing.qq
deathReason       = delivery_limit
originalEventId   = evt-2042
queueTypeAtSource = quorum
consumerAction    = basic.reject(requeue=true) repeated
~~~

`x-death.reason` giúp phân biệt broker limit với `rejected` do consumer `basicReject(tag,false)` hoặc `expired` do message TTL. Không lấy `x-death.count` làm số failed deliveries; nó nén **dead-letter events**, không phải failed attempts.

### 14.2. Đừng làm DLQ tự quay lại work queue

~~~mermaid
flowchart LR
    Q["Source quorum queue"] -->|"Limit reached"| D["DLX"]
    D --> PARK["Parking DLQ"]
    PARK -.->|"Chỉ replay thủ công, có budget"| Q
~~~

Dotted arrow là **quy trình do operator/application thực hiện sau khi phê duyệt**, không phải binding DLX tự động. Nếu parking tự dead-letter vào queue ban đầu mà không có budget, hệ thống có thể tái tạo vòng lặp và khó biết logical event đã xử lý bao nhiêu lần.

## 15. Quorum at-least-once dead-lettering: bảo vệ đoạn chuyển sang DLQ

**Mặc định**, dead-letter strategy của quorum queue là `at-most-once`. Nó phù hợp khi dead-letter events có tính thông tin và có thể chấp nhận mất trong lỗi hiếm, nhưng **không đủ** nếu DLQ là nguồn duy nhất để khôi phục payment command quan trọng.

Quorum queue có thể bật `at-least-once` dead-lettering: một internal dead-letter consumer giữ message ở **source quorum queue** trong lúc republish tới target, dùng publisher confirms, chỉ dọn source khi các destinations xác nhận phù hợp.

### 15.1. Điều kiện bắt buộc và lưu ý

Theo RabbitMQ Quorum Queues Guide, để bật at-least-once:

1. Source phải là **quorum queue**.
2. `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish`, không dùng default `drop-head`.
4. Có effective `dead-letter-exchange` và route tới target queues.
5. Các feature flags cần thiết của broker đã sẵn sàng (`stream_queue` nếu version yêu cầu).
6. Nên có max-length/max-length-bytes, disk headroom và monitoring.

Ví dụ policy **chỉ dành cho những quorum queues prefix lab**:

~~~bash
rabbitmqctl set_policy qq-lab-safe-poison \
  '^lab[.]qq[.]billing[.]' \
  '{"delivery-limit":5,"dead-letter-strategy":"at-least-once","overflow":"reject-publish","dead-letter-exchange":"lab.qq.billing.dlx","dead-letter-routing-key":"poison"}' \
  --priority 10 \
  --apply-to quorum_queues
~~~

Đây là **ví dụ policy**, không phải câu lệnh nên dán lên production. Prefix, vhost, queue arguments và effective policies phải được đối chiếu trước.

### 15.2. Cái giá của at-least-once

- Internal DLX worker giữ dead-letter messages ở source tới khi target confirm.
- Source còn tính dead-letter chưa confirm vào resource limits; queue có thể chặn publish khi đầy.
- Worker tiêu tốn CPU/RAM; mặc định giới hạn prefetch cho internal consumer.
- Nếu target unavailable hoặc không còn binding, worker sẽ retry; **source có thể tăng disk usage**.
- Một confirmation bị thất lạc có thể tạo **duplicate** ở target do internal retry.

At-least-once **không phải exactly-once**. Consumer của DLQ hoặc replay job phải idempotent.

### 15.3. Thay đổi strategy có thể làm mất dữ liệu đang chờ

RabbitMQ cảnh báo: đổi từ `at-least-once` sang `at-most-once`, hoặc gián tiếp làm strategy không còn hợp lệ (ví dụ đổi `overflow=reject-publish` về `drop-head`), có thể **xóa những dead-letter messages chưa được target confirm**.

Không thay strategy chỉ để giải quyết queue bị blocked hoặc disk alarm. Cần sửa target quorum availability/bindings trước, và đánh giá risk/data retention khi thay policy.

## 16. Delivery limit khác delayed retry như thế nào?

Delivery limit trả lời: **“Từ lúc nào broker ngừng giao lại một message đã thất bại quá nhiều?”**

Delayed retry trả lời: **“Lần giao lại được phép tiếp theo sẽ đợi bao lâu?”**

| Cơ chế | Giới hạn attempts? | Có backoff? | Có terminal route? |
| --- | --- | --- | --- |
| `delivery-limit` | Có theo failed counter của quorum | Không | Có thể DLX hoặc drop |
| `basicReject(true)` lặp | Chỉ khi broker limit/ứng dụng có budget | Không mặc định | Nếu limit đủ và DLX |
| `basicNack(...,true)` trên 4.3+ | **Không** tăng failed count | Không mặc định | Không do chính NACK |
| Quorum delayed retry 4.3+ | Không tự giải quyết mọi business retry budget | **Có**, theo policy | Kết hợp limit/DLX/ứng dụng |
| TTL retry tiers/DLX | Giới hạn nếu có DAG/budget | **Có**, theo message TTL | Cần parking |
| Application scheduler/outbox | Theo durable attempt state | Tùy ý + jitter | Do ứng dụng thiết kế |

### 16.1. Native delayed retry từ RabbitMQ 4.3

Quorum queue 4.3+ hỗ trợ `delayed-retry-type`:

- `disabled`: tắt (mặc định).
- `all`: delay cho tất cả returned messages.
- `failed`: chỉ delay khi `delivery-count` tăng.
- `returned`: chỉ delay khi `delivery-count` không tăng.

Policy lab minh họa:

~~~bash
rabbitmqctl set_policy qq-lab-delays \
  '^lab[.]qq[.]billing[.]' \
  '{"delayed-retry-type":"failed","delayed-retry-min":1000,"delayed-retry-max":10000}' \
  --priority 20 \
  --apply-to quorum_queues
~~~

Chọn `failed` khi muốn delayed retry dành cho failures có counter tăng. Nếu muốn trì hoãn cả `basic.nack` return, chọn `all` hoặc `returned` theo policy — nhưng các lần NACK **không tạo tăng dần `delivery-count`**, nên không kỳ vọng mỗi lần NACK delay dài thêm.

### 16.2. Công thức delay trong docs 4.3+

\[
delay = \min(minDelay \times deliveryCount,\ maxDelay)
\]

Với `minDelay=1000ms` và `maxDelay=10000ms`, mỗi lần failed count tăng sẽ làm delay tăng dần 1s, 2s, 3s... đến cap. Với `basic.nack` không tăng failed count, delay sẽ theo bộ đếm hiện hành chứ không tăng chỉ nhờ số lần NACK.

### 16.3. Đừng cấu hình limit quá thấp khi chưa có backoff

Nếu limit=3 và consumer lập tức `basicReject(tag,true)` trong tight loop, broker có thể nhanh chóng DLQ message trước khi DB/downstream kịp phục hồi. Cần chọn **limit + min/max delay + retry age + business deadline** như một policy nhất quán.

## 17. Java Client lab: gửi một poison message và chờ DLQ

Lab dưới đây dùng **một quorum queue nguồn**, một **classic durable parking queue**, một direct DLX và **một message nhỏ**. Mục tiêu là cho thấy:

1. Publisher đã publish và nhận confirm.
2. Consumer manual-ACK nhận delivery và cố ý gọi `basicReject(tag,true)`.
3. RabbitMQ theo dõi failed deliveries và cuối cùng vượt `x-delivery-limit=3`.
4. Message không còn ở queue nguồn mà xuất hiện ở DLQ với `x-death.reason=delivery_limit`.
5. Những tài nguyên có tên **ngẫu nhiên do lab tự tạo** mới được dọn sau khi quan sát thành công.

Không dùng cluster/vhost production. Quorum queues không dành cho workload tạo-xóa queues liên tục: chạy một hoặc vài lần trong lab là đủ, không mở load generator.

### 17.1. Mã Java 11+ đầy đủ

Thư viện: `com.rabbitmq:amqp-client`. RabbitMQ lab ở `localhost:5672`, user/password qua `RABBITMQ_USER`/`RABBITMQ_PASSWORD`. Có thể chạy trên broker lab một node để minh họa semantics; điều đó **không chứng minh HA replication**.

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
import java.util.concurrent.atomic.AtomicInteger;

public final class QuorumPoisonDeliveryLimitLab {

    private static final int LIMIT = 3;

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");

        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        String id = UUID.randomUUID().toString().replace("-", "");
        String workQueue = "lab.qq.billing." + id;
        String dlx = "lab.qq.dlx." + id;
        String parking = "lab.qq.parking." + id;

        AtomicInteger consumerCallbacks = new AtomicInteger();
        AtomicBoolean returned = new AtomicBoolean(false);

        try (Connection pubConn =
                 factory.newConnection("qq-limit-publisher");
             Connection conConn =
                 factory.newConnection("qq-limit-consumer");
             Channel pub = pubConn.createChannel();
             Channel con = conConn.createChannel()) {

            // Đích parking: classic durable queue.
            // Phải khai báo đích trước nguồn và trước publish.
            pub.exchangeDeclare(
                dlx, BuiltinExchangeType.DIRECT, true);
            pub.queueDeclare(
                parking, true, false, false, null);
            pub.queueBind(parking, dlx, "poison");

            Map<String, Object> args = new HashMap<>();
            args.put("x-queue-type", "quorum");
            args.put("x-delivery-limit", LIMIT);
            args.put("x-dead-letter-exchange", dlx);
            args.put("x-dead-letter-routing-key", "poison");

            pub.queueDeclare(
                workQueue, true, false, false, args);

            // Không dùng global QoS trên quorum queue.
            con.basicQos(1);

            con.basicConsume(
                workQueue,
                false, // manual acknowledgements
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope()
                        .getDeliveryTag();

                    Map<String, Object> headers =
                        delivery.getProperties().getHeaders();

                    Object failed = headers == null
                        ? null : headers.get("x-delivery-count");
                    Object acquired = headers == null
                        ? null : headers.get("x-acquired-count");

                    System.out.println(
                        "delivery callback #"
                        + consumerCallbacks.incrementAndGet()
                        + " redelivered="
                        + delivery.getEnvelope().isRedeliver()
                        + " failed=" + failed
                        + " acquired=" + acquired);

                    // Chỉ dành cho lab poison message:
                    // basic.reject(requeue=true) là failed delivery
                    // trên quorum queue RabbitMQ 4.3+.
                    con.basicReject(tag, true);
                },
                consumerTag -> System.err.println(
                    "Consumer cancelled: " + consumerTag)
            );

            pub.confirmSelect();
            pub.addReturnListener(ret -> {
                returned.set(true);
                System.err.println(
                    "RETURN: " + ret.getReplyText());
            });

            String eventId = "evt-qq-limit-" + id;
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .deliveryMode(2)
                    .contentType("text/plain")
                    .build();

            pub.basicPublish(
                "", workQueue, true, props,
                "POISON-DEMO".getBytes(StandardCharsets.UTF_8));

            pub.waitForConfirmsOrDie(10_000L);
            if (returned.get()) {
                throw new IllegalStateException(
                    "Initial publication was not routed");
            }

            // Chỉ poll PARKING queue, không tác động đến work.
            GetResponse parked = null;
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(25);

            while (System.nanoTime() < deadline) {
                parked = pub.basicGet(parking, false);
                if (parked != null) {
                    break;
                }
                Thread.sleep(250L);
            }

            if (parked == null) {
                // Giữ resources lab để kiểm tra DLX,
                // effective delivery-limit và phiên bản.
                throw new IllegalStateException(
                    "No parking delivery observed for " + id);
            }

            String parkedId =
                parked.getProps().getMessageId();
            Map<String, Object> parkedHeaders =
                parked.getProps().getHeaders();

            System.out.println(
                "PARKED eventId=" + parkedId);
            System.out.println(
                "x-death=" + (parkedHeaders == null
                    ? null : parkedHeaders.get("x-death")));
            System.out.println(
                "callbacks=" + consumerCallbacks.get());

            pub.basicAck(
                parked.getEnvelope().getDeliveryTag(), false);

            // Chỉ dọn những resources duy nhất do lab tạo.
            pub.queueDelete(workQueue);
            pub.queueDelete(parking);
            pub.exchangeDelete(dlx);

            System.out.println(
                "PASS: poison message reached parking DLQ");
        }
    }
}
~~~

### 17.2. Vì sao lab không assert chính xác 4 lần callback?

Broker đánh giá delivery-limit theo failed deliveries, nhưng những acquired deliveries, callback scheduling, version behavior và channel lifecycle có thể khiến số callback application khác con số mong đợi. Kết quả quan trọng là **một event có cùng ID đến parking sau những failed deliveries**, không phải cố so log callback với số lần broker đã acquired message.

### 17.3. Những gì cần quan sát

~~~text
delivery callback #1 redelivered=false failed=null acquired=null
delivery callback #2 redelivered=true  failed=1    acquired=...
delivery callback #3 redelivered=true  failed=2    acquired=...
... (tùy broker/version)
PARKED eventId=evt-qq-limit-...
x-death=[..., reason=delivery_limit, ...]
PASS: poison message reached parking DLQ
~~~

Đây là **log minh họa**, không phải một contract byte-for-byte. Không phải mọi headers đều có mặt/được format giống nhau ở tất cả versions. Nếu broker chạy 4.2, NACK/REJECT counter semantics có thể khác, nhưng kết quả cuối vẫn có thể được kiểm chứng bằng DLQ.

### 17.4. Ý nghĩa của publisher confirm trong lab

Publisher confirm xác nhận publication ban đầu được broker xử lý theo AMQP confirm semantics. **Không phải confirm của dead-letter transfer**; nếu source dùng at-most-once DLX và destination gặp lỗi, message có thể không tới parking dù publish ban đầu đã confirm. Vì vậy lab timeout là signal cần điều tra, không nên tự xóa các queues trước khi biết chuyện gì đã xảy ra.

## 18. Lab so sánh: `basic.nack` và `basic.reject` trên RabbitMQ 4.3+

Trong **môi trường lab cô lập**, tạo hai quorum queues khác nhau, mỗi queue có delivery-limit thấp và một poison message.

| Kịch bản | Consumer action | Kỳ vọng tại RabbitMQ 4.3+ |
| --- | --- | --- |
| A — marked failed | `basicReject(tag,true)` có giới hạn | Failed count tăng; message chạm limit và vào DLQ nếu route đúng |
| B — returned only | `basicNack(tag,false,true)` có giới hạn số lượt app | Acquired count tăng, failed count không tăng do NACK; **không tự vượt limit chỉ vì các NACK** |

### 18.1. Đừng tạo vòng NACK vô hạn

Khi thử kịch bản B, đặt **giới hạn cứng** trong code:

~~~java
int call = nackCallbacks.incrementAndGet();
if (call <= 3) {
    // LAB: minh họa 3 returns không tính failed count.
    channel.basicNack(tag, false, true);
} else {
    // Dừng thử nghiệm có kiểm soát.
    channel.basicAck(tag, false);
}
~~~

Nếu ACK ở lần cuối, đó là **hành động kết thúc test có chủ đích**, không được dùng để bỏ poison message trong production. Sau lab, không còn message để vượt delivery-limit, nhằm tránh hot loop kéo dài.

### 18.2. Điều cần kết luận

- `basic.nack` và `basic.reject` **không còn tương đương về delivery-limit** từ RabbitMQ 4.3.
- `x-acquired-count` có thể tăng ngay cả khi không có thêm failed-delivery count.
- `x-delivery-count` không phải logical business attempts và không phải total callback count.
- Cần biết broker version **trước** khi khẳng định poison budget hoạt động.

## 19. Spring AMQP: khai báo quorum queue và parking/DLQ

Spring AMQP cung cấp `QueueBuilder.quorum()` và `QueueBuilder.deliveryLimit(int)`. Với dependency `spring-boot-starter-amqp`, một topology lab có thể gồm quorum work queue, direct DLX và classic durable parking queue.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumPoisonTopology {
    @Bean
    DirectExchange billingPoisonDlx() {
        return new DirectExchange(
            "lab.spring.billing.poison.dlx", true, false);
    }

    @Bean
    Queue billingQuorumWork() {
        return QueueBuilder.durable("lab.spring.billing.qq")
            .quorum()
            .deliveryLimit(5)
            .deadLetterExchange("lab.spring.billing.poison.dlx")
            .deadLetterRoutingKey("poison")
            .build();
    }

    @Bean
    Queue billingParkingQueue() {
        return QueueBuilder.durable(
            "lab.spring.billing.parking").build();
    }

    @Bean
    Binding poisonBinding(
            Queue billingParkingQueue,
            DirectExchange billingPoisonDlx) {
        return BindingBuilder.bind(billingParkingQueue)
            .to(billingPoisonDlx)
            .with("poison");
    }
}
~~~

### 19.1. Những điều cần lưu ý

- `quorum()` đặt queue argument `x-queue-type=quorum`. Queue type **không** thể thay đổi bằng policy sau khi tạo.
- `deliveryLimit(5)` thêm queue argument `x-delivery-limit=5`, chỉ có ý nghĩa với quorum queue.
- `deadLetterExchange()` và `deadLetterRoutingKey()` tạo **routing config**, không tự tạo target. Ví dụ đã khai báo DLX và binding riêng.
- `RabbitAdmin` có thể tự declare beans khi app kết nối/reconnect. Nếu cùng tên queue đã tồn tại với type/arguments khác, có thể bị `PRECONDITION_FAILED`.
- Production thường ưu tiên **policy** cho limit/DLX cần đổi runtime. Tránh vừa hardcode x-arguments vừa quản trị policy với giá trị xung đột.
- Classic DLQ ở demo không phải yêu cầu bắt buộc; production có thể dùng quorum queue hoặc stream làm destination nếu retention/HA cần.

**Không xóa quorum queue production có backlog chỉ để thay một giá trị delivery limit.** Thực hiện policy canary, migration và đối soát nếu topology cũ không tương thích.

## 20. Spring AMQP: listener manual ACK và failed delivery rõ ràng

Cấu hình Spring Boot cho lab:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: change-in-lab
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
~~~

Credentials này chỉ dùng ở lab; production dùng secrets/TLS và permissions tối thiểu theo vhost.

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingQuorumConsumer {
    private final BillingProcessor processor;

    public BillingQuorumConsumer(BillingProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = "lab.spring.billing.qq",
        ackMode = "MANUAL",
        concurrency = "1"
    )
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties()
            .getDeliveryTag();
        String eventId = message.getMessageProperties()
            .getMessageId();
        Object failedCount = message.getMessageProperties()
            .getHeaders().get("x-delivery-count");

        System.out.println(
            "eventId=" + eventId
            + " failedCount=" + failedCount);

        try {
            // Processor phải có DB transaction/inbox.
            processor.applyOnce(eventId, message.getBody());
        } catch (TemporaryBusinessException temporary) {
            // RabbitMQ 4.3+ đánh dấu failed delivery.
            // Kết hợp delayed retry để không hot loop.
            channel.basicReject(tag, true);
            return;
        } catch (PermanentBusinessException permanent) {
            // Không cần đợi tới broker delivery-limit:
            // reject không requeue -> DLX hoặc drop nếu thiếu DLX.
            channel.basicReject(tag, false);
            return;
        }

        // ACK sau khi business transaction commit.
        channel.basicAck(tag, false);
    }

    public interface BillingProcessor {
        void applyOnce(String eventId, byte[] body);
    }

    public static class TemporaryBusinessException
            extends RuntimeException {
        public TemporaryBusinessException(String reason) {
            super(reason);
        }
    }

    public static class PermanentBusinessException
            extends RuntimeException {
        public PermanentBusinessException(String reason) {
            super(reason);
        }
    }
}
~~~

Đây là **mẫu tích hợp**, cần bean `BillingProcessor` do ứng dụng định nghĩa. Với manual ACK, exception không thuộc hai nhánh đã bắt cần một error handler/container recovery đúng; không để message unacked vô hạn hoặc tự động ACK trước commit.

### 20.1. Vì sao chọn `basicReject(tag,true)` trong ví dụ?

Với RabbitMQ 4.3+, broker quy định `basic.reject` tăng failed count, `basic.nack` không tăng. Khi dựa vào broker delivery-limit, dùng AMQP method rõ nghĩa để tránh phụ thuộc vào phiên bản và cấu hình của Spring listener error handler.

### 20.2. Permanent error nên đi đâu?

Lỗi invalid schema/signature/business rule thường không nên thử đủ 5 hoặc 20 lần. `basicReject(tag,false)` dead-letter ngay nếu source có DLX; header `x-death.reason` thường là `rejected`, không phải `delivery_limit`. Đích parking cần phân loại hai lý do để phục vụ điều tra.

## 21. Spring retries và broker attempts không phải một bộ đếm

Spring có thể thử lại trong **client process** trước khi broker nhận một failed acknowledgement. Vì vậy:

- Một lần broker delivery có thể kích hoạt **nhiều lần gọi business method** qua Spring Retry interceptor.
- `defaultRequeueRejected=true` có thể khiến exception không được xử lý dẫn đến requeue.
- Một số `ConditionalRejectingErrorHandler` coi conversion exception là fatal và reject không requeue.
- Manual ACK giao quyền settle delivery cho application; container có thể có behavior riêng khi exception thoát ra.
- Các phiên bản Spring AMQP có khác biệt về cách dùng individual reject/nack hoặc cumulative nack.

### 21.1. Kiểm chứng behavior thay vì suy luận từ tên exception

1. Ghi lại RabbitMQ version và Spring AMQP version.
2. Xem listener ACK mode (`AUTO`/`MANUAL`/`NONE`).
3. Kiểm tra retry interceptor/error handler/container settings thực tế.
4. Tạo một event lỗi trong vhost lab, log headers và AMQP settlement method.
5. Theo dõi broker `x-delivery-count`, `x-acquired-count` và DLQ.
6. Xác minh message tới DLQ vì `delivery_limit` hay `rejected`.

Tài liệu Spring AMQP về *Broker Delivery Limits* cần được đọc cùng tài liệu RabbitMQ 4.3: **quy tắc đếm cuối cùng thuộc broker**. Đừng coi ba lần retry tại Java handler tương đương `x-delivery-count=3`.

### 21.2. `defaultRequeueRejected=false` có thể thay đổi semantics

Nếu đặt false, listener exception thường dẫn tới reject không requeue (hoặc cơ chế tương ứng) thay vì cố giao lại cho đến khi vượt broker limit. Nó có thể đưa message sang DLQ **ngay** hoặc **drop** nếu DLX không có. Dùng khi policy lỗi/retention yêu cầu; không xem đây chỉ là mẹo tăng hiệu năng.

### 21.3. AutoACK không chữa được poison-message problem

Với AMQP `autoAck=true`, broker có thể loại message ngay khi gửi delivery, trước khi business handler hoàn tất. Consumer crash sau đó có thể gây **mất event**. Spring `AcknowledgeMode.AUTO` thông thường ACK sau listener thành công, khác với broker autoAck. Không trộn hai semantics khi thiết kế.

## 22. Idempotency: broker delivery limit không ngăn logical duplicates

Giả sử event `evt-payment-78` được publish hai lần do publisher timeout:

~~~text
Publication M1: eventId=evt-payment-78
  Failed deliveries vượt limit, DLQ.

Publication M2: eventId=evt-payment-78
  Broker coi là một message mới, delivery count riêng.

Nếu M2 được consumer xử lý:
  business side effect có thể bị lặp nếu thiếu inbox/idempotency.
~~~

Broker limit hoạt động trên **message ở một quorum queue**, không phải trên mọi publication mang cùng logical event ID.

### 22.1. Durable inbox và attempt state

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE event_processing_state (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    business_attempts INTEGER NOT NULL,
    status VARCHAR(32) NOT NULL,
    next_attempt_at TIMESTAMP NULL,
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Các bảng là **schema gợi ý**. Handler phải dùng transaction isolation/unique constraints và locking khi hai consumers cùng event ID, không chỉ `SELECT` rồi `INSERT` không đồng bộ. Với external payment API cần idempotency key do bên thứ ba hỗ trợ, operation status và reconciliation.

### 22.2. Vì sao broker counter có thể cao mà business attempt bằng 0?

Nếu connection chết trước khi callback nhận message, broker vẫn có thể tính failed delivery. Trường hợp khác, Spring Retry có thể xử lý ba lần trong một broker delivery. Do đó **business attempt counter** cần được xác định và lưu bền riêng theo transaction nghiệp vụ.

## 23. Publisher confirms, consumer ACK và DLQ transfer là các mốc khác nhau

~~~mermaid
sequenceDiagram
    participant P as Outbox publisher
    participant Q as Source quorum queue
    participant C as Billing consumer
    participant DB as Inbox + business DB
    participant D as Dead-letter queue
    P->>Q: Publish evt-42
    Q-->>P: Publisher confirm ACK
    Q-->>C: Deliver evt-42
    C->>Q: basic.reject(requeue=true)
    Note over Q: Failed count increases
    Q-->>C: Redeliver if under limit
    C->>Q: basic.reject(requeue=true)
    Note over Q: Limit reached
    Q->>D: Dead-letter via DLX
    Note over D: Parking/reconciliation
~~~

| Mốc | Điều được xác nhận | Không được suy ra |
| --- | --- | --- |
| Publisher confirm ACK | Broker nhận trách nhiệm publication | Business đã xử lý thành công |
| Consumer basicAck | Delivery được settle | Không có logical duplicate khác |
| Consumer basicReject(true) | Failed + return (4.3+) | Broker đã chuyển ngay vào DLQ |
| Vượt delivery-limit | Source sẽ loại hoặc DLX theo cấu hình | DLX target đã an toàn nếu transfer at-most-once |
| Quorum at-least-once DLX target confirm | Đích đã xác nhận theo internal protocol | Target không thể nhận duplicate |
| Inbox/DB commit | Business effect đã được ghi bền theo transaction | External API side effect atomically nằm trong DB |

Không sửa business status thành `SUCCEEDED` chỉ vì queue Ready giảm. Một message bị **drop** do không có DLX cũng làm Ready giảm, nhưng event có thể đã mất.

## 24. DLQ/parking: lưu gì và replay như thế nào?

Parking queue giữ message bị broker tách khỏi work queue khi vượt limit. Bản thân parking **không nên có DLX route tự động quay lại work**.

Quy trình triage:

1. Xác định `x-death.reason` và queue nguồn.
2. Đọc event ID, schema version, timestamp và error class từ logs/state.
3. Kiểm tra consumer crash, downstream outage hoặc poison payload.
4. Đối soát business database/inbox/outbox trước khi replay.
5. Nếu cần sửa payload, tạo bản corrected event có audit và business identity rõ ràng.
6. Replay **có approval, rate limit, idempotency**; không phát toàn DLQ đồng loạt.
7. Xác minh trạng thái cuối đã được cập nhật.
8. Có DLQ retention/oldest age SLA và access controls.

### 24.1. Có nên replay ngay trên cùng queue?

Nếu retry bằng publish mới vào source queue, broker delivery count của publication mới bắt đầu theo message mới. Nếu root cause vẫn còn, nó có thể đi tiếp vào DLQ lần nữa. Cần **application retry budget và business deadline** vượt qua ranh giới mỗi publication/queue.

### 24.2. Bảo mật thông điệp lỗi

DLQ có thể chứa payload lỗi với PII, payment details, credentials hoặc access tokens. Cần phân quyền read/write/configure vhost, TLS, retention và logging policy. Không đưa toàn bộ message body vào Prometheus labels hoặc ticket công khai.

## 25. Monitoring: phát hiện message sắp vượt limit trước khi quá muộn

Delivery limit là **hàng rào cuối**, không phải metric duy nhất để đo sức khỏe consumer. Một hệ thống tốt cảnh báo khi failed deliveries tăng bất thường **trước** khi broker phải đưa nhiều messages vào DLQ.

| Tín hiệu/metric gợi ý | Ý nghĩa | Phản ứng |
| --- | --- | --- |
| `consumer_failed_delivery_total` | Broker-aware failed attempts ứng dụng ghi | Xem exception categories |
| `consumer_reject_requeue_total` | Lần `basicReject(true)` | Cảnh báo hot retry loop |
| `consumer_nack_requeue_total` | Lần `basicNack(...,true)` | 4.3+ có thể không chạm delivery limit |
| `x_delivery_count_seen` | Counter nhận từ quorum headers | Phát hiện messages gần limit |
| `x_acquired_count_seen` | Counter acquired 4.3+ | Đánh giá mức requeue/return |
| `dead_lettered_delivery_limit_total` | Số messages DLX vì `delivery_limit` | Poison rate |
| `dead_lettered_rejected_total` | Reject không requeue | Permanent errors |
| `parking_queue_ready` | Backlog DLQ | Alert theo SLO |
| `parking_oldest_age_seconds` | Age của lỗi chưa giải quyết | Ưu tiên xử lý |
| `consumer_unacked` / `queue_ready` | Handler pressure và backlog | Điều chỉnh concurrency/prefetch |
| `publisher_confirm_unknown_total` | Publisher không rõ outcome | Có thể republish duplicate |
| `quorum_dead_letter_pending` | At-least-once DLX chưa xác nhận | DLX target/quorum health |
| `broker_memory_used` / `disk_free` | Cluster resource pressure | Tăng capacity hoặc giảm tải |
| `business_attempts_total` | Attempts trong durable app state | Đo chính sách nghiệp vụ |

Tên metric **là gợi ý**; không phải RabbitMQ phát sẵn tất cả dưới đúng tên. Sử dụng Management API, RabbitMQ Prometheus Plugin, app metrics và tracing. Không gắn `eventId` vào Prometheus labels, vì cardinality cao.

### 25.1. Structured logging

~~~text
service=billing
eventId=evt-1001
queue=lab.spring.billing.qq
consumerTag=amq.ctag-123
deliveryTag=12
redelivered=true
xAcquiredCount=7
xDeliveryCount=3
businessAttempt=2
errorCategory=TRANSIENT_DB
action=REJECT_REQUEUE
rabbitmqVersion=4.3.x
~~~

Log phải giữ timestamp có timezone, trace ID và outcome của ACK/reject. `deliveryTag` chỉ mang ý nghĩa trong channel, không phải khóa event toàn cục.

### 25.2. Đừng coi “Ready giảm” là đã chữa lỗi

Ready giảm có thể do:

- Consumer ACK thành công.
- Message vượt limit và vào DLQ.
- Message bị drop do không có DLX.
- TTL expiration hoặc queue limit.
- Consumer đã prefetch, chuyển từ Ready sang Unacked.

Vì vậy cần phân biệt throughput **business success** và throughput **dead-letter/drop**.

## 26. Management UI và CLI: kiểm tra cấu hình hiệu lực

Với RabbitMQ Management Plugin ở môi trường lab, thường tại `http://localhost:15672`:

1. Chọn đúng **virtual host** và queue.
2. Xác định queue type là **quorum**, không suy từ tên queue có suffix `.qq`.
3. Xem arguments/policies: `delivery-limit` hoặc `x-delivery-limit`, DLX, routing key và dead-letter strategy.
4. Xem Ready, Unacked, consumer count và delivery/redelivery rates.
5. Kiểm tra target DLX exchange và binding tới parking.
6. Kiểm tra `x-death.reason=delivery_limit` trên DLQ message.
7. Nếu dùng at-least-once, kiểm tra source pending dead letters và target quorum availability.
8. Kiểm tra version: RabbitMQ 4.2 hay 4.3 thay đổi kết quả của `basic.nack`.

CLI Unix/Linux/Docker Compose khi service tên `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics status
docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
docker compose exec rabbitmq rabbitmqctl list_queues name type policy arguments consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_policies
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
~~~

Các cột CLI/format có thể khác theo RabbitMQ version. Nếu CLI báo field không hợp lệ, xem `rabbitmqctl list_queues --help` hoặc tài liệu bản đang chạy. Chọn đúng vhost bằng `-p <vhost>` khi cần. Không nhầm environment shell trong container với credentials của app.

### 26.1. Xem DLX strategy

Với quorum at-least-once DLX, kiểm tra **đồng thời** `dead-letter-strategy=at-least-once` và `overflow=reject-publish`. Nếu overflow thành `drop-head`, RabbitMQ không thể giữ bảo đảm at-least-once như dự kiến. Kiểm tra chính sách effective, không chỉ source YAML của Helm/chart.

### 26.2. Kiểm tra routing trước khi chỉnh limit

Hãy xác minh DLQ tồn tại, binding đúng và broker có quyền sử dụng DLX. Hạ `delivery-limit` trên production khi DLX sai có thể làm một đợt messages bị loại khỏi source **không có đường phục hồi an toàn**.

## 27. Runbook: khi DLQ đột nhiên tăng nhanh vì `delivery_limit`

### Bước 1 — Phân loại sự cố

Có phải consumer code vừa deploy bị crash? Schema payload thay đổi? DB outage? Cluster network partition? Xem stack traces và error categories, không kết luận tất cả messages trong DLQ đều “độc”.

### Bước 2 — Xác nhận effective version và policy

Ghi RabbitMQ version/queue type, effective `delivery-limit`, `dead-letter-strategy`, `overflow`, prefetch và Spring/client version. Xem liệu hệ thống vừa nâng từ 4.2 lên 4.3 hoặc thay loại negative acknowledgement không.

### Bước 3 — Bảo vệ dữ liệu

Kiểm tra DLQ durable và target health. Nếu source đang at-least-once DLX, đừng đổi strategy sang at-most-once để “giảm disk nhanh” khi pending dead letters chưa confirm.

### Bước 4 — Giảm tải có kiểm soát

Rate-limit publisher/outbox dispatch, tạm giảm concurrency hoặc áp dụng circuit breaker. Không cứ bật `basicNack(true)` vô hạn để che việc message bị DLQ.

### Bước 5 — Phân biệt poison message và crash hàng loạt

Prefetch lớn cộng application crash có thể khiến nhiều unacked deliveries cùng tăng failed count. Xác định `last event before crash`, CPU/memory, uncaught exception và downstream dependency trước khi đánh dấu hàng loạt messages là malformed.

### Bước 6 — Khắc phục nguyên nhân gốc

Sửa validation handler, schema mapping, database connectivity, resource bottleneck hoặc client error handling. Deploy canary với DLQ test và đo success rate.

### Bước 7 — Khôi phục message có kiểm soát

Reconcile business state/inbox; replay từng batch có stable event ID, idempotency và rate limit. Với payment/ledger, cần approval theo quy trình nghiệp vụ.

### Bước 8 — Giám sát sau khôi phục

Quan sát DLQ oldest age giảm, success tăng, failed delivery count ổn định, quorum health tốt, publisher confirm p99 trở lại bình thường và không có retry storm.

### Bước 9 — Postmortem

Ghi vì sao delivery limit chạm ngưỡng, số messages bị DLQ/drop, dữ liệu có thể mất trong DLX hop hay không, root cause và các thử nghiệm/alerts bổ sung.

## 28. Lab A: giới hạn thấp và poison message vào DLQ

**Điều kiện:** RabbitMQ 4.3+ trên broker/vhost lab disposable. Chỉ publish **một message**, không chạy load generator.

1. Chạy `QuorumPoisonDeliveryLimitLab` tại mục 17.
2. Kiểm tra queue nguồn thật sự có `x-queue-type=quorum`.
3. Xác minh `x-delivery-limit=3` và effective DLX/binding tới parking.
4. Consumer dùng manual ACK và `basicReject(tag,true)`.
5. Quan sát headers `x-delivery-count`, `x-acquired-count` ở các redeliveries.
6. Khi broker vượt giới hạn, message không còn được gửi tới source consumer.
7. Kiểm tra parking message có `x-death.reason=delivery_limit`.
8. Xác minh message ID giữ nguyên và source queue vẫn tồn tại.
9. Chỉ xóa resources UUID **của lab** sau khi kết quả PASS.

### 28.1. Phiếu kết quả

| Quan sát | Giá trị |
| --- | --- |
| Broker version | … |
| Queue type | … |
| Effective delivery-limit | … |
| Số Java callbacks đã thấy | … |
| Header x-delivery-count cuối trước DLQ | … |
| Header x-acquired-count cuối trước DLQ | … |
| DLQ received eventId | … |
| x-death.reason | … |
| DLX strategy | … |
| Không còn consumer loop sau terminal? | … |

**Quan trọng:** Không mặc định số callback phải chính xác bằng limit+1. Header và broker termination behavior là nguồn quan sát chính.

## 29. Lab B: NACK và REJECT khác nhau trên RabbitMQ 4.3+

Tạo hai quorum queues **riêng** có delivery limit thấp và DLQ route tương ứng.

### Test 1 — `basicReject(tag,true)`

Consumer xử lý poison message, reject true theo từng delivery. Kỳ vọng failed count tăng rồi broker dùng delivery limit để dead-letter.

### Test 2 — `basicNack(tag,false,true)`

Consumer NACK true **tối đa ba lần** rồi kết thúc lab bằng ACK có chủ đích, không chờ broker tự dừng. Kỳ vọng acquired count tăng, failed count **không tăng do chính NACK**.

| Khía cạnh | REJECT true | NACK true |
| --- | --- | --- |
| Message có thể redeliver | Có | Có |
| `delivery-count` 4.3+ | Tăng | Không tăng vì NACK |
| Có thể tự chạm limit | Có | Không chỉ bởi NACK |
| Nguy cơ hot loop | Có nếu không delay | Có nếu không delay |
| Kết thúc demo | DLQ theo limit | App ACK để dừng thử |

Nếu chạy RabbitMQ 4.2, **không áp dụng** kỳ vọng NACK không tăng failed count.

## 30. Lab C: crash khi prefetch lớn

Trên **cluster/quorum lab** với vài messages nhỏ:

1. Tạo quorum queue có limit thấp và DLX đúng.
2. Đăng ký consumer với prefetch=5, manual ACK.
3. Để broker cấp 5 deliveries nhưng không ACK.
4. Chủ động đóng **chỉ connection của lab**; không kill node production.
5. Restart consumer, xem redelivery/acquired/failed headers theo version.
6. Lặp có **giới hạn cứng** và theo dõi có messages khỏe mạnh cũng chạm limit không.
7. Đổi prefetch=1, so sánh số deliveries bị ảnh hưởng bởi connection loss.
8. Xem DLQ nếu có, không tự xóa backlog để “clear test”.

Bài học cần rút ra: delivery limit bảo vệ broker nhưng **có thể bao gồm những unacked messages nằm chung batch lúc consumer crash**, không thể chỉ nhìn count rồi quy mọi payload là lỗi.

## 31. Lab D: DLX destination unavailable và recovery

Chỉ chạy trên môi trường disposable có thể kiểm soát target:

1. Tạo source quorum và target parking queue, cấu hình at-least-once DLX đúng điều kiện.
2. Gửi một poison message, tạo failed deliveries tới limit.
3. Tạm làm target **không nhận được** trong lab (ví dụ remove binding lab có kiểm soát hoặc test target unavailable).
4. Theo dõi source còn giữ unconfirmed dead letters, destination chưa confirm, disk usage và broker logs.
5. Khôi phục binding/target, đợi internal republish xác nhận.
6. Kiểm tra target có thể có duplicate; dùng event ID/idempotency.
7. Không đổi strategy sang at-most-once khi chưa xử lý pending transfer.
8. Dọn chỉ resources của lab sau khi đối soát.

Không cần cố làm đầy disk thật hoặc cắt quorum majority của cluster dùng chung. Việc tạm gỡ binding có thể tác động tới các events khác nếu không đặt prefix/vhost hoàn toàn riêng.

## 32. Ma trận kiểm thử khi nâng cấp RabbitMQ

| Kịch bản | 3.13 | 4.0–4.2 | 4.3+ |
| --- | --- | --- | --- |
| Quorum default delivery-limit | Vô hạn theo mặc định cũ | **20** | **20** |
| `basicNack(requeue=true)` và limit | Phụ thuộc cấu hình cũ | Tính return/requeue vào giới hạn | **Không tăng delivery-count** |
| `basicReject(requeue=true)` | Có thể bị giới hạn nếu cấu hình | Có thể tính vào limit | **Tăng failed count** |
| `x-acquired-count` | Không dùng semantics 4.3 | Không dùng semantics 4.3 | Header tách biệt với `x-delivery-count` |
| Quorum native delayed retry | Chưa hỗ trợ như 4.3 | Chưa hỗ trợ như 4.3 | Có policy `delayed-retry-type` |
| DLX không cấu hình khi vượt limit | Rủi ro drop nếu limit có hiệu lực | Drop | Drop |
| DLX cấu hình hợp lệ | Route đến DLQ, tùy strategy | Route đến DLQ, tùy strategy | Route đến DLQ, tùy strategy |

### 32.1. Checklist migration 4.2 → 4.3

- Xác định consumer code dùng `basic.nack` hay `basic.reject` khi business handler fail.
- Kiểm tra Spring AMQP version, ACK mode, error handlers và retry interceptors.
- Đo `x-acquired-count` và `x-delivery-count` trên broker 4.3 test.
- Tạo poison event fixture, đo terminal DLQ dưới effective limit.
- Bổ sung delayed retry nếu return có thể gây hot loop.
- Cân nhắc tách “không sẵn sàng nhận việc” khỏi “đã thử và thất bại”.
- Đảm bảo DLQ/parking không tự route ngược về source.
- Kiểm tra dashboard/alerts không nhầm hai counters.
- Canary rollout và có rollback plan nếu DLQ rate hoặc latency thay đổi.

## 33. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
| --- | --- | --- |
| 4.3 consumer NACK mãi không vào DLQ | `basic.nack` không tăng failed count | AMQP method, `x-delivery-count` |
| Message vào DLQ quá sớm sau deploy | Limit mới thấp hoặc repeated client crashes | Policy history, crash logs |
| DLQ reason `rejected` thay vì `delivery_limit` | Consumer `basicReject(false)` | Source listener/error handler |
| DLQ reason `expired` | Message TTL, không phải limit | Queue message TTL, age |
| Source Ready giảm nhưng parking rỗng | Không DLX, unroutable hoặc drop | Effective DLX/binding |
| At-least-once DLX source pending tăng | Target unavailable/no quorum/binding | DLX worker, target health |
| Quorum queue bị chặn publish khi DLX pending | Source vẫn tính unconfirmed dead letters vào limits | Disk/overflow/max-length |
| Cả batch messages khỏe vào DLQ | Prefetch lớn, consumer crash nhiều lần | Unacked, crash/root cause |
| `x-delivery-count` thiếu ở initial delivery | Header không nhất thiết có ngay | Handle null safely |
| `x-acquired-count` cao nhưng failed thấp | NACK returns hoặc other nonfailure acquisitions | Compare counters |
| Spring lỗi lặp nhưng broker counter không tăng | Spring Retry nội bộ hoặc NACK return | Interceptor, AMQP frames |
| Event bị xử lý trùng dù đã vượt limit trước đó | Publication mới cùng business ID | Inbox/eventId |
| DLQ bị lấp đầy và không ai xử lý | Không có retention/owner/runbook | DLQ age/alerts |
| Hạ limit không tạo ra hiệu ứng | Queue arg precedence/policy scope | Effective arguments/policy |
| App redeclare queue báo `PRECONDITION_FAILED` | Đổi queue type hoặc x-arguments | Migrate đúng cách |
| Consumer ACK lỗi unknown delivery tag | Wrong channel/double ACK | Delivery-tag scope |
| Broker memory/disk alarm khi poison tăng | Retry storm, DLQ retention | Capacity, backpressure |

### 33.1. Quy trình chẩn đoán một event cụ thể

1. Tìm `eventId` và producer publish attempts/confirm outcome.
2. Xác định source quorum queue và version.
3. Xem consumer callbacks, ACK/REJECT/NACK và exception category.
4. Xem counter headers đã tăng theo sự kiện nào.
5. Kiểm tra effective `delivery-limit` và policy history.
6. Kiểm tra DLX target, delivery strategy và `x-death.reason`.
7. Đối soát inbox/business DB, đừng replay chỉ theo số lần redelivery.
8. Ghi hành động cuối: ACK business, parking, replay hoặc điều tra missing message.

## 34. Những anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm |
| --- | --- |
| Đặt `delivery-limit=-1` để tránh DLQ tăng | Poison loops có thể kéo dài vô hạn |
| Dùng `basicNack(true)` trên 4.3+ và mong tự chạm limit | NACK không tăng failed counter |
| Tăng limit lên 1000 để chữa schema bug | Tạo thêm tải, không sửa lỗi gốc |
| Không cấu hình DLX | Message vượt limit bị drop |
| Tưởng “có DLX” là at-least-once | Mặc định có transfer failure window |
| Đổi at-least-once sang at-most-once khi target hỏng | Có thể xóa dead letters đang chờ |
| Đánh dấu business success khi queue Ready giảm | Có thể message đã bị DLQ/drop |
| ACK trước business commit | Có thể mất công việc khi crash |
| Bỏ qua inbox/event ID | Publisher retry và redelivery có thể double-process |
| Prefetch cao rồi crash hàng loạt không quan sát | Messages khỏe cũng có thể tiến gần limit |
| Tự replay toàn DLQ sau outage | Retry storm và duplicate business effects |
| Chỉ dùng `redelivered` làm retry counter | Boolean không chứa số attempts |
| Trộn Spring Retry và broker limit như một bộ đếm | Sai semantics |
| Đổi queue type classic sang quorum bằng policy | Queue type phải quyết định khi declare |
| Hardcode limit/DLX ở app và policy trái nhau | Effective configuration khó kiểm soát |
| Không có owner/retention cho parking | Lỗi bị chất đống và mất theo retention |
| Dùng exact callback count làm contract của limit | Acquisition/crash/version tạo sai lệch |
| Chạy crash/disk-full test trên production | Có thể ảnh hưởng toàn cluster |

## 35. Câu hỏi ôn tập

1. Poison message là gì? Vì sao nó tạo vấn đề cho quorum queue?
2. Quorum delivery limit bảo vệ lớp nào của hệ thống?
3. RabbitMQ 3.13 khác RabbitMQ 4.0 về default limit thế nào?
4. Default limit từ RabbitMQ 4.0 là bao nhiêu?
5. RabbitMQ 4.3 tách hai counters nào?
6. `x-acquired-count` tăng ở thời điểm nào? Có chứng minh callback thấy message không?
7. `x-delivery-count` thể hiện gì?
8. `basicNack(requeue=true)` tác động delivery count ra sao ở RabbitMQ 4.3?
9. `basicReject(requeue=true)` khác NACK ra sao?
10. `basicReject(requeue=false)` có cần đợi delivery limit mới DLX không?
11. Client crash với unacked message có tác động failed counter thế nào ở 4.3?
12. Consumer ack timeout có luôn được tính failed delivery không?
13. Vì sao prefetch cao có thể khiến nhiều messages khỏe cùng bị DLQ?
14. Khi vượt limit và không có DLX, broker làm gì với message?
15. `x-death.reason=delivery_limit` khác `rejected` thế nào?
16. Vì sao `x-death.count` không phải total failed delivery count?
17. `delivery-limit` policy key khác `x-delivery-limit` queue argument thế nào?
18. Vì sao không đổi `x-queue-type` của queue tồn tại bằng policy?
19. Delivery limit vô hạn `-1` có rủi ro nào?
20. Tại sao delivery limit không tự có exponential backoff?
21. Native quorum delayed retry được bổ sung từ phiên bản RabbitMQ nào?
22. `delayed-retry-type=all`, `failed` và `returned` khác nhau ra sao?
23. Quorum at-least-once DLX đòi hỏi overflow strategy nào?
24. Vì sao at-least-once DLX vẫn có thể tạo duplicate ở target?
25. Khi target không confirm dead-letter, source còn giữ message không?
26. Vì sao không nên đổi dead-letter strategy mù quáng khi target unavailable?
27. Spring `QueueBuilder.deliveryLimit()` dùng cho queue type nào?
28. Spring retry interceptor và broker failed count có cùng số không?
29. Business event ID/inbox giải quyết vấn đề gì mà delivery limit không giải quyết?
30. Vì sao không ACK trước DB commit?
31. Quá delivery limit có đồng nghĩa business operation thất bại vĩnh viễn không?
32. Cần kiểm tra gì trước khi replay parking message?
33. Những tín hiệu nào cảnh báo poison-message storm?
34. Khi nâng từ 4.2 lên 4.3, cần thử kịch bản NACK nào?
35. Làm sao chứng minh hệ thống không drop message âm thầm khi vượt limit?

## 36. Checklist production

- [ ] Xác định RabbitMQ version; phân biệt 3.13, 4.0–4.2 và 4.3+.
- [ ] Xác định queue thực sự có type `quorum`, durable và có owner.
- [ ] `delivery-limit` phù hợp với retry budget, business deadline và downstream MTTR.
- [ ] Không tắt limit `-1` nếu không có nhu cầu tương thích đặc biệt đã đánh giá.
- [ ] Có DLX, DLQ hoặc stream destination để tránh drop khi vượt limit.
- [ ] Đã kiểm tra DLX exchange, routing key, bindings và vhost permissions.
- [ ] Hiểu default DLX transfer strategy là at-most-once.
- [ ] Nếu cần at-least-once, cấu hình `dead-letter-strategy=at-least-once` và `overflow=reject-publish`.
- [ ] Có monitoring source dead-letter pending, target quorum health và DLQ oldest age.
- [ ] Không đổi strategy khi còn pending unconfirmed messages mà chưa đánh giá loss.
- [ ] Phân loại transient/permanent/UNKNOWN và dùng reject phù hợp.
- [ ] Với RabbitMQ 4.3+, không phụ thuộc `basic.nack` làm tăng failed delivery count.
- [ ] Có delayed retry/backoff và rate limit để tránh hot loop.
- [ ] Spring AMQP manual ACK/error handler/retry interceptors được kiểm thử theo phiên bản.
- [ ] Có inbox/event ID/idempotency, ACK sau business commit.
- [ ] Có transactional outbox cho event đã được producer cam kết.
- [ ] Có durable attempt state khi cần business retry budget qua nhiều publications.
- [ ] Prefetch/concurrency giới hạn theo cost và rủi ro crash batch.
- [ ] Có metrics acquired/failed count, redeliveries, rejected và dead-letter reasons.
- [ ] Có alert DLQ growth, oldest age, disk/memory alarms, source pending.
- [ ] Parking có owner, retention, access controls và quy trình replay.
- [ ] Replay có approval, throttle, idempotency, reconciliation và audit.
- [ ] Không log secrets/PII trong headers hoặc metrics.
- [ ] Có canary/migration/rollback cho policy delivery-limit và dead-lettering.
- [ ] Đã chạy lab `basic.reject(true)` với limit thấp và DLQ.
- [ ] Đã chạy lab NACK vs REJECT trên 4.3 có giới hạn số lượt.
- [ ] Đã thử consumer crash với unacked batch trên môi trường disposable.
- [ ] Đã thử DLX destination unavailable và recovery trên lab riêng.
- [ ] Không chạy fault injection hoặc full-disk tests trên production.
- [ ] Đã đối soát publisher confirms, consumer ACK và business transaction độc lập.

## 37. Tổng kết và tài liệu tham khảo

**Delivery limit của quorum queue** là một lớp bảo vệ chống những messages đã thất bại quá nhiều lần. Từ RabbitMQ 4.0, default limit là 20; từ RabbitMQ 4.3, limit dựa trên **failed delivery-count**, khác `acquired-count`.

Những kết luận thiết yếu:

1. **`basic.reject(requeue=true)` tăng failed count ở 4.3+**, còn `basic.nack(requeue=true)` không tăng; không dùng NACK vô hạn với kỳ vọng broker sẽ tự dead-letter.
2. Khi vượt limit, message **bị drop** nếu không có DLX, hoặc **dead-letter** theo topology hiệu lực. Hãy tạo DLQ/parking trước khi bật giới hạn.
3. `x-death.reason=delivery_limit` giúp triage, nhưng `x-death.count` không thay broker failed count hay business attempt state.
4. Prefetch lớn và consumer crashes có thể khiến nhiều unacked messages cùng tiến tới limit dù payload không lỗi.
5. **Delayed retry/backoff** giảm retry storm; delivery limit chỉ là ngưỡng kết thúc, không phải cơ chế trì hoãn.
6. **Quorum at-least-once DLX** tăng độ an toàn chuyển message giữa queues nhưng có thể giữ pending trong source và tạo duplicates ở target.
7. Spring error handling/retry attempts phải được xác minh qua AMQP settlement và broker version, không suy từ số lần method được gọi.
8. **Outbox, inbox, event ID, idempotency và reconciliation** vẫn cần thiết để đạt business reliability.

Một hệ thống vận hành tốt không chỉ biết **khi nào ngừng giao lại poison message**, mà còn biết **message được giữ ở đâu, ai chịu trách nhiệm xử lý tiếp và làm sao khôi phục mà không mất hoặc nhân đôi tác động nghiệp vụ**.

### Nguồn tham khảo chính thức

- [RabbitMQ — Quorum Queues: Poison Message Handling and Delivery Limit](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Quorum Queues 4.2 (đối chiếu hành vi cũ)](https://www.rabbitmq.com/docs/4.2/quorum-queues)
- [RabbitMQ — 4.3 Release Highlights: Unlimited Returns](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring and Health Checks](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [Spring AMQP — Broker Delivery Limits and Error Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — QueueBuilder API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/core/QueueBuilder.html)
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Message Listener Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html)



