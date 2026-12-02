# Lập lịch trì hoãn bằng ứng dụng hoặc tính năng phù hợp phiên bản

**Chương:** Thử lại và thông điệp lỗi  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, exchange, queue, binding, routing và Java/Spring AMQP; thực hành publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, điều tiết tải, bảo mật và vận hành cụm.

Một ứng dụng bán hàng muốn làm ba việc:

1. **Gửi email nhắc thanh toán sau 15 phút**, kể từ lúc đơn hàng được tạo.
2. **Thử lại lời gọi API kho sau 5 giây**, khi consumer đang xử lý bị lỗi tạm thời.
3. **Tạo lịch nhắc tái tục sau 30 ngày**, cho phép hủy hoặc đổi ngày nếu khách hàng đổi gói.

Cả ba đều có vẻ là “delay message”, nhưng **không nên chọn chung một cơ chế**:

- Trường hợp (1) là **initial delayed delivery**: người gửi xác định thời điểm trong tương lai ngay khi publish. RabbitMQ **4.4+ với quorum queue** hỗ trợ native qua header `x-opt-delivery-time`.
- Trường hợp (2) là **delayed retry**: message đã giao consumer, xử lý thất bại rồi cần trì hoãn lần giao lại. RabbitMQ **4.3+ với quorum queue** có cơ chế delayed retry riêng; các phiên bản/queue khác có thể dùng TTL+DLX hoặc bộ điều phối bên ngoài.
- Trường hợp (3) là **lịch nghiệp vụ dài hạn, có hủy/sửa đổi**. Một **durable scheduler do ứng dụng quản lý** (database + worker/outbox) thường phù hợp hơn vì trạng thái lịch, chủ sở hữu và quyền hủy phải truy vấn, thay đổi và audit được.

Một lựa chọn tưởng nhanh là **Delayed Message Exchange plugin** với header `x-delay`. Tuy nhiên, đến tháng 11/2026, repository chính thức của plugin ghi **“This Project Is No Longer Maintained”**. RabbitMQ 4.4 có tính năng mới ở quorum queue, nên **không nên mặc định chọn plugin cho hệ thống mới**. Đây là chủ đề phụ thuộc rất nhiều vào phiên bản và loại queue.

> **Nguyên tắc:** “Trì hoãn” là yêu cầu về **thời điểm sớm nhất có thể giao/xử lý**, không phải cam kết xử lý đúng từng mili-giây. Chọn nơi lưu lịch dựa trên **độ bền, horizon, khả năng hủy, retry semantics, số lượng message, vận hành và phiên bản RabbitMQ**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **delayed initial publish**, **delayed retry**, **deferred message** và **business scheduler**.
2. Giải thích vì sao một message đã được publisher confirm **chưa chắc đã sẵn sàng cho consumer**.
3. Sử dụng `x-opt-delivery-time` với **RabbitMQ 4.4+ quorum queue** để hẹn thời điểm giao message lần đầu, kể cả qua Java AMQP 0.9.1.
4. Cấu hình **native delayed retry** trên **quorum queue RabbitMQ 4.3+**, phân biệt `all`, `failed`, `returned` và linear backoff.
5. Dùng **TTL + DLX** để thiết kế delay/retry tương thích những môi trường chưa có native phù hợp, đồng thời hiểu head-of-line blocking và mất message khi DLX transfer.
6. Hiểu **Delayed Message Exchange plugin (`x-delayed-message` / `x-delay`)** là giải pháp cũ, hiện không còn bảo trì, có các giới hạn riêng.
7. Thiết kế **application scheduler có database** để lập lịch dài hạn, hủy/đổi lịch, crash recovery và multi-instance leasing.
8. Ánh xạ delay qua Spring AMQP/RabbitTemplate mà không nhầm `MessageProperties.setDelay` của plugin với native `x-opt-delivery-time`.
9. Xử lý **publisher confirms, mandatory returns, idempotency, outbox, ACK** và unknown outcomes khi lập lịch.
10. Viết bài lab Java so sánh native delayed delivery với TTL+DLX, kiểm message không giao quá sớm và eventual delivery.
11. Lập ma trận lỗi cho broker restart, worker crash, routing thay đổi, TTL expiry, nhiều scheduler instances và retry storms.
12. Chọn công nghệ theo broker version, queue type và yêu cầu độ tin cậy thay vì sao chép cấu hình cũ.

## 2. Bốn nhu cầu thường bị gọi chung là “delay”

| Nhu cầu | Ai quyết định lúc trì hoãn? | Message đang ở đâu? | Ví dụ |
|---|---|---|---|
| **Initial delayed delivery** | Producer khi gửi | Đã route/lưu, chờ trở thành available tại queue | Gửi reminder 15 phút sau |
| **Delayed retry** | Consumer/broker sau thất bại | Message được trả lại source queue nhưng bị giữ tới retry deadline | DB 503, retry sau 5s |
| **Deferred message** | Consumer khi chưa đủ prerequisite | Được giữ với token, có thể chủ động claim sớm | Event v3 chờ v2 |
| **Application business schedule** | Business service/scheduler | Lịch ở DB/bộ lưu bền; publish khi đến hạn | Renewal tháng tới, có quyền hủy |

### 2.1. Sơ đồ so sánh

```mermaid
flowchart TB
    P["Publisher / business service"] --> CHOICE{"Cần trì hoãn gì?"}
    CHOICE -->|"Giao lần đầu lúc T"| Q44["RabbitMQ 4.4+ quorum<br/>x-opt-delivery-time"]
    CHOICE -->|"Retry delivery đã thất bại"| QR["RabbitMQ 4.3+ quorum<br/>delayed retry"]
    CHOICE -->|"Cần hủy/sửa lịch, horizon dài"| DB[("DB scheduled_jobs / outbox")]
    CHOICE -->|"Broker/queue cũ, delay đơn giản"| TTL[("TTL wait queue → DLX")]
    DB --> RELAY["Scheduler worker<br/>confirm publish"]
    RELAY --> WORK[("Work queue")]
    Q44 --> WORK
    QR --> WORK
    TTL --> WORK
```

Sơ đồ là cây lựa chọn **theo đặc tính**, không có nghĩa một ứng dụng luôn cần cả bốn. Không chọn một feature chỉ vì tên “delay” giống nhau.

### 2.2. Delay tối thiểu không phải xử lý đúng giờ

Phân biệt các mốc:

- `requestedAt`: lúc nghiệp vụ tạo lịch.
- `dueAt/notBefore`: **không xử lý trước** mốc này.
- `acceptedAt`: broker hoặc DB đã ghi bền job.
- `availableAt`: broker cho phép consumer nhận.
- `deliveredAt`: client thực nhận message.
- `startedAt`: handler bắt đầu.
- `committedAt`: business side effect được commit.

Ta thường muốn:

\[
committedAt \ge dueAt
\]

và đo độ trễ:

\[
lateness = committedAt - dueAt
\]

Tuy nhiên không tự có bất biến này nếu đồng hồ lệch, queue type không hỗ trợ header, consumer bỏ qua `notBefore` hay message được publish nhầm vào queue classic. Với job nhạy thời gian, **consumer phải xác minh dueAt trong nguồn nghiệp vụ tin cậy**.

### 2.3. Event TTL khác scheduled delivery

- **Message TTL** (`x-message-ttl` hoặc `expiration`) xác định khi nào message **hết hạn và bị loại khỏi queue đang giữ nó**; với DLX có thể route sang nơi khác.
- **Scheduled delivery** xác định thời điểm message **được phép giao cho consumer**.
- **Business deadline** xác định lúc nào nghiệp vụ còn cho phép thực thi (ví dụ thanh toán trước 12:00).

Ba cơ chế có mục đích khác nhau, không xem “TTL=15 phút” như lời hứa “reminder chạy đúng 15 phút”.

## 3. Bảng quyết định theo phiên bản RabbitMQ — phải kiểm trước khi viết code

| Môi trường | Giao lần đầu ở thời điểm tương lai | Trì hoãn retry sau consumer failure | Gợi ý |
|---|---|---|---|
| **RabbitMQ 4.4+, quorum queue** | **Native `x-opt-delivery-time`** | **Native quorum delayed retry** (từ 4.3) | Ưu tiên khi SLA/semantics phù hợp |
| **RabbitMQ 4.3.x, quorum queue** | Chưa có native initial delayed publish như 4.4 | Native delayed retry | Lịch ban đầu dùng app DB scheduler hoặc TTL+DLX |
| **RabbitMQ ≤4.2, classic/quorum** | Không dựa vào `x-opt-delivery-time` native mới | Không có native quorum delayed retry 4.3 | App DB scheduler/TTL+DLX |
| **RabbitMQ 4.4+, classic queue** | Không giả định native quorum header được thực thi | Không có quorum delayed retry cho classic | App DB scheduler/TTL+DLX |
| **Legacy broker có Delayed Message Exchange plugin tương thích** | `x-delayed-message`, `x-delay` | Có thể dùng plugin để republish | **Legacy only**; plugin đã ngừng bảo trì |
| **Hệ thống cần hủy/sửa lịch, nhiều tuần/tháng** | DB scheduler/outbox | DB scheduler nếu cần workflow phức tạp | Bền, queryable, cancellable |

Nguồn: [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), [RabbitMQ 4.4 Highlights](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release), [Delayed Message Exchange plugin README](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange).

**Lưu ý phiên bản:**

- 4.3 native **delayed retry** khi consumer trả delivery về quorum queue.
- 4.4 native **delayed messages** khi producer chọn timestamp tương lai; thêm **deferred messages** qua AMQP 1.0.
- 4.4 **không biến Delayed Message Exchange plugin thành built-in exchange**.
- Đặt `x-delay` trên exchange bình thường **không tạo delay**.
- Đặt `x-opt-delivery-time` vào message gửi queue classic **không có nghĩa** classic queue sẽ đợi như quorum 4.4.
- Tên tính năng từ một blog cũ **không** thay thế kiểm release/version đang chạy trong cluster.

### 3.1. Cần kiểm chứng những thông tin môi trường nào?

Trước khi chọn cách:

1. Broker RabbitMQ **server version** và có mixed-version cluster không.
2. Loại queue đích: **quorum hay classic**, nguồn có replicated safety/leader quorum không.
3. Protocol/client: AMQP 0.9.1, AMQP 1.0; version Java/Spring AMQP.
4. Tính năng đã enable: native policy, feature flags (nếu có), plugin legacy.
5. Khoảng delay: giây/phút/giờ hay tháng/năm.
6. Có hủy, thay dueAt, tra cứu lịch, tenant quota hay không.
7. Độ an toàn khi crash/reconnect và môi trường fault-tolerance mong muốn.
8. Mục tiêu “không sớm” so với “đúng giờ ±1s”; clock skew/queue backlog.
9. Số scheduled messages và memory/disk/queue length budgets.
10. Chính sách retry, poison DLQ, idempotency, replay và audit.

Không tự thay queue đang tồn tại từ classic sang quorum bằng cách redeclare khác `x-queue-type`; thao tác này có thể thất bại với `PRECONDITION_FAILED` và cần kế hoạch migration riêng.

## 4. RabbitMQ 4.4+: native delayed message trên quorum queue

Từ RabbitMQ 4.4, producer có thể chỉ định **mốc Unix epoch milliseconds tuyệt đối** cho lần giao message đầu:

```text
Header (AMQP 0.9.1): x-opt-delivery-time = Long(epochMillis)
AMQP 1.0: message annotation x-opt-delivery-time
Queue type: quorum
Feature: supported in RabbitMQ 4.4+
```

Ví dụ: `2026-12-01T09:00:00Z` → đổi thành epoch milliseconds và đặt vào header. **Không** truyền `"900000"` theo kiểu delay tương đối giống plugin `x-delay`.

### 4.1. Broker làm gì khi nhận message?

```mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Exchange
    participant Q as Quorum queue 4.4+
    participant C as Consumer
    P->>E: Publish with x-opt-delivery-time=T
    E->>Q: Route now
    Q->>Q: Replicate and persist now
    Q-->>P: Publisher confirm after queue acceptance
    Note over Q: Message retained, not available until T
    Q->>C: Deliver at/after T (subject to capacity)
    C-->>Q: ACK after business commit
```

**Routing và replication diễn ra ngay khi publish**. Vì thế target queue phải tồn tại và routing phải đúng **ngay lúc publish**, không phải khi đến hạn. Quorum queue xác nhận publish sau khi đã chấp nhận bền theo cơ chế của mình, nhưng **không** chờ đến thời điểm delivery mới confirm.

Điểm lợi so với TTL+DLX: không cần republish nội bộ khi hết thời gian chờ; bớt một ranh giới chuyển queue có nguy cơ mất/duplicate. Đổi lại, message trễ vẫn **chiếm queue length limits** và tài nguyên queue.

### 4.2. Java AMQP 0.9.1: một publish native tối thiểu

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.time.Instant;
import java.time.Duration;
import java.util.Map;

long dueAt = Instant.now()
        .plus(Duration.ofMinutes(15))
        .toEpochMilli();

AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
                .messageId("reminder-order-1001")
                .deliveryMode(2)  // persistent
                .contentType("application/json")
                // Kiểu là Long; không phải String hoặc Integer.
                .headers(Map.of(
                        "x-opt-delivery-time", Long.valueOf(dueAt)))
                .build();

channel.confirmSelect();
channel.basicPublish(
        "orders.events", "orders.reminder",
        true, props, bodyBytes);
channel.waitForConfirmsOrDie(10_000);
```

Đoạn code minh họa **publish** và giả định `channel`, `bodyBytes`, exchange/binding/quorum queue đã được tạo đúng. Trong sản xuất còn cần **mandatory returns**, correlation, outage/retry và eventId/idempotency.

**Nhầm lẫn phổ biến:**

```java
// Không phải native RabbitMQ 4.4 scheduled delivery:
headers.put("x-delay", 900_000); // Plugin legacy, khác semantic

// Không phải epoch milliseconds:
headers.put("x-opt-delivery-time", "900000"); // String sai mục đích

// Không phải option khai báo queue:
queueArgs.put("x-opt-delivery-time", ...); // Sai chỗ
```

### 4.3. Delay được cấp bằng mốc thời gian, không là timer per Java process

Khi publish đã được broker xác nhận và queue bền, ứng dụng không cần giữ `Thread.sleep` hoặc một `ScheduledFuture` sống trong JVM đến lúc gửi. Nếu app restart trong thời gian chờ, message vẫn nằm ở quorum queue (tùy durability/availability).

Không vì thế mà suy **exactly-once execution**: consumer ACK vẫn có thể mất sau business commit, và publisher có thể retry khi confirm UNKNOWN.

### 4.4. Clock skew và notBefore

`x-opt-delivery-time` là timestamp tuyệt đối. Đồng hồ publisher và broker có thể lệch nhau. Nếu một consumer nhận message hơi sớm so với thời gian nghiệp vụ được ghi trong DB, hãy kiểm tra lại `businessNotBefore` tại handler. Nếu `now < notBefore`, chọn defer/re-schedule có kiểm soát thay vì áp side effect sai thời điểm.

Đừng hứa chính xác trong 1 ms chỉ vì header dùng đơn vị milliseconds. Độ trễ thực tế còn do queue backlog, consumer availability, prefetch, network, broker load và downstream.

### 4.5. Khi nào native 4.4 chưa đủ?

- Job cần **hủy hoặc đổi lịch** dễ dàng sau khi publish.
- Schedule nhiều tháng/năm, cần truy vấn/quản lý theo tenant, audit và sửa state.
- Cần cron/rule theo timezone/ngày lễ/giờ làm việc, recurrence hoặc workflow approval.
- Các targets có queue classic hoặc mixed-version cluster chưa hỗ trợ semantics thống nhất.
- Muốn độc lập nhà cung cấp message broker.
- Cần chạy một job đúng một lần theo business invariant, không chỉ đảm bảo message được gửi ít nhất một lần.

Trong các trường hợp ấy, dùng application scheduler có database bền và business state check ở consumer.

## 5. RabbitMQ 4.3+: native delayed retry trên quorum queue

Đây là **cơ chế khác** với `x-opt-delivery-time` của 4.4. Khi consumer đã nhận message và **trả lại queue** bằng reject/nack/modified tương ứng, source quorum queue có thể giữ nó ở trạng thái chờ trước lần redelivery.

### 5.1. Linear backoff — không phải exponential

Theo tài liệu quorum queue:

\[
delay = \min(minDelay \times deliveryCount,\ maxDelay)
\]

Ví dụ `minDelay=1000 ms`, `maxDelay=30000 ms` và lần return được tính thất bại tăng dần:

| Failed delivery count | Delay dự kiến |
|---:|---:|
| 1 | 1 s |
| 2 | 2 s |
| 3 | 3 s |
| 10 | 10 s |
| 30 | 30 s |
| 31 | 30 s |

Nếu return không tăng failure/delivery count, delay không tự tăng chỉ vì có thêm nhiều lần `basic.nack(requeue=true)`. Đó là lý do cần phân biệt **return type**.

### 5.2. Bốn loại delayed retry

| `delayed-retry-type` | Ý nghĩa trên quorum queue 4.3+ |
|---|---|
| `disabled` | Mặc định: không áp native delayed retry |
| `all` | Delay mọi message được trả lại, dù có tăng failure count hay không |
| `failed` | Chỉ delay returns được đánh dấu failed processing, ví dụ `basic.reject(requeue=true)` |
| `returned` | Chỉ delay returns **không** tăng failure count, ví dụ `basic.nack(requeue=true)` |

Trong RabbitMQ **4.3+**, `basic.reject(requeue=true)` và `basic.nack(requeue=true)` có ngữ nghĩa **đếm lỗi** khác nhau: reject biểu thị thất bại xử lý, còn nack return không tăng failed-delivery count như mô hình cũ. Cần thiết kế retry budget theo version, không trông chờ delivery-limit chặn mãi một vòng nack.

### 5.3. Cấu hình policy (ưu tiên production)

```bash
rabbitmqctl set_policy -p / qq-delayed-retry \
  '^orders\.qq\.work$' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --apply-to quorum_queues --priority 10
```

Lệnh chỉ là **minh họa trên vhost lab được cấp quyền**. Không dùng pattern rộng trên production mà không phê duyệt change. Cần kiểm tra RabbitMQ version, source queue type và policies hiện tại.

### 5.4. Queue arguments cho bài lab tạo queue mới

```java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-delayed-retry-type", "all");
args.put("x-delayed-retry-min", 1_000);
args.put("x-delayed-retry-max", 5_000);

channel.queueDeclare("lab.qq.delayed-retry", true, false, false, args);
```

Mã này cần quorum queue RabbitMQ 4.3+, queue **mới** và không có policy/arguments mâu thuẫn. Trong production ưu tiên policy để dễ cập nhật thay vì hardcode queue args cần recreate.

### 5.5. Consumer sử dụng ra sao?

```java
// Message đã giao, xử lý thất bại tạm thời.
channel.basicReject(deliveryTag, true); // return và ghi nhận failure
// Hoặc:
channel.basicNack(deliveryTag, false, true); // return không cùng failure count
```

**Native delayed retry không tự được kích hoạt bởi việc “throw exception” ở một Java callback thuần.** Consumer/container phải settle delivery thích hợp và cấu hình policy đúng. Với Spring AUTO, cách exception được chuyển thành reject/nack/requeue còn phụ thuộc container, retry interceptor và error handler.

### 5.6. Broker delayed retry không thay classifier và deadline

Một message lỗi schema vĩnh viễn không nên được requeue để chờ 30 giây rồi thử lại vô hạn. Consumer vẫn phải phân loại TRANSIENT/DATA/BUSINESS/UNKNOWN, kiểm deadline và có terminal DLQ/quarantine.

Nếu database mất khả năng phục vụ hoàn toàn, tài liệu RabbitMQ 4.4 khuyên **tạm dừng consumer** thay vì cho hàng triệu message chờ retry cùng lúc. Native delayed retry phù hợp transient riêng lẻ, không thay circuit breaker và admission control.

## 6. RabbitMQ 4.4+: deferred messages là một lựa chọn đặc biệt qua AMQP 1.0

RabbitMQ 4.4 còn có **deferred messages** trên quorum queue. Consumer có thể:

1. Nhận event v3 nhưng còn chờ event v2.
2. **Defer** v3 với `x-opt-deferral-token` và một fallback `x-opt-delivery-time`.
3. Khi v2 hoàn tất, consumer **claim** v3 theo token trước fallback deadline.
4. Nếu không ai claim, v3 trở lại available khi deadline đến.

Tính năng này **khác** delayed retry (đợi tự động theo backoff) và khác initial delayed publishing.

Ví dụ khái niệm với **RabbitMQ AMQP 1.0 Java client 1.7.0+**:

```java
// Trong handler của AMQP 1.0 client:
context.defer("order-42:v3", Duration.ofHours(1));

// Khi prerequisite đã sẵn sàng:
consumer.claimDeferred("order-42:v3");
```

Đoạn trên là ví dụ API theo tài liệu để minh họa, **không phải chương trình độc lập**. **AMQP 0.9.1 consumer không có cùng API defer/claim token.** Đừng copy cú pháp `context.defer` vào Java client 0.9.1 hoặc Spring `RabbitListener` dùng AMQP 0.9.1.

Deferred messages cũng chiếm tài nguyên/queue limits. Với workflow cần trạng thái người dùng/hủy/sửa lịch lâu dài, durable inbox/scheduler vẫn cần được cân nhắc.

## 7. TTL + DLX: delay truyền thống cho broker/queue không có tính năng phù hợp

Một pattern phổ biến, nhất là khi dùng RabbitMQ trước 4.3 hoặc classic queue:

```mermaid
flowchart LR
    P["Publisher"] --> WQ[("retry.wait.5s<br/>x-message-ttl=5000")]
    WQ -->|"expired"| DLX{"retry.back.exchange<br/>DLX"}
    DLX -->|"order.work"| WORK[("orders.work")]
    WORK --> C["Consumer"]
```

**Điểm quan trọng:** TTL làm message **hết hạn trong queue chờ**, DLX chuyển message **sang queue đích**; đây không phải tính năng scheduled delivery trực tiếp của RabbitMQ queue.

### 7.1. Khai báo queue chờ bằng x-message-ttl

```java
channel.exchangeDeclare(
        "retry.back.exchange", "direct", true);

channel.queueDeclare(
        "orders.work", true, false, false, null);
channel.queueBind(
        "orders.work", "retry.back.exchange", "order.work");

Map<String, Object> args = new HashMap<>();
args.put("x-message-ttl", 5_000);
args.put("x-dead-letter-exchange", "retry.back.exchange");
args.put("x-dead-letter-routing-key", "order.work");
channel.queueDeclare(
        "retry.wait.5s", true, false, false, args);
```

Mỗi message vào `retry.wait.5s` sẽ chờ tới khi TTL hết, rồi broker thực hiện dead-letter republish tới `retry.back.exchange`, route vào `orders.work`.

**Không đăng ký consumer cho queue chờ TTL**, nếu không message có thể được giao trước khi hết TTL.

### 7.2. Per-message expiration dễ gặp head-of-line blocking

Một kỹ thuật cũ là publish nhiều messages với per-message `expiration="5000"`/`"20000"` vào cùng retry queue.

```text
Queue order:
  M1: expiration=20s
  M2: expiration=2s
```

Trong nhiều trường hợp, M2 hết hạn trước nhưng **chưa được dead-letter ngay** nếu còn đứng sau M1 chưa hết hạn. RabbitMQ có thể dọn expired messages khi chúng lên đầu queue hoặc khi queue/policy change kích hoạt. Vì vậy **một retry queue với TTL khác nhau không phải scheduler chính xác theo hạn sớm nhất**.

Thiết kế đơn giản hơn:

```text
retry.wait.1s  -> work
retry.wait.5s  -> work
retry.wait.30s -> work
retry.wait.5m  -> work
```

Mỗi bucket có **queue-level TTL cố định** và DLX quay về work. Vẫn không có promise exact time; nhưng tránh một số dạng “message 2s nằm sau message 20s” trong cùng queue với per-message TTL.

### 7.3. Không nhầm queue TTL với message TTL

- `x-message-ttl`: áp vào message, có thể dead-letter khi expire.
- `expiration`: per-message TTL.
- `x-expires`: **queue** hết hạn khi không được sử dụng theo semantics queue lifecycle. Khi queue bị xóa bởi `x-expires`, các messages bên trong **không được dead-letter**.

Một retry topology dùng `x-expires` để “chờ 5 giây rồi gửi sang DLX” là **sai**.

### 7.4. Rủi ro at-most-once khi hết TTL

Khi message hết hạn trong wait queue, broker dead-letter nó qua exchange nội bộ. Default dead-lettering **không dùng publisher confirms** cho transfer; nếu target queue unavailable, không có binding hoặc gặp điều kiện mất an toàn, message có thể bị mất.

Nếu yêu cầu bảo đảm mạnh, source quorum có chế độ **at-least-once dead-lettering** với `dead-letter-strategy=at-least-once`, `overflow=reject-publish` và các điều kiện liên quan. Nhưng nó có **resource overhead**, pending, duplicate risk và hạn chế policy migration. Không tự suy TTL+DLX trên classic có durability ngang với native delayed message 4.4 quorum.

### 7.5. Retry cycles và x-death

RabbitMQ cập nhật `x-death` khi một message **thực sự dead-letter** (expired/rejected/maxlen/delivery_limit). `x-death.count` nén theo `queue+reason`; nó **không** bằng số business attempts nếu ứng dụng republish message mới hay Spring retry tại chỗ.

TTL+DLX có thể làm thay đổi thứ tự xử lý, tạo vòng lặp nguồn→retry→nguồn. Dùng `eventId`, attempt tracking bền, max retries và DLQ kết thúc. Không xây chu trình tự chạy mãi khi lỗi dữ liệu không thể sửa.

## 8. Application scheduler: khi cần lịch nghiệp vụ đúng nghĩa

Với job cần **thời gian dài, hủy/đổi lịch, query/audit, condition-based activation hoặc SLA**, dùng một storage bền do ứng dụng sở hữu:

```mermaid
flowchart LR
    CMD["Business command"] --> TX[("DB transaction<br/>business state + schedule row")]
    TX --> SC["Scheduler workers<br/>claim due jobs"]
    SC --> PUB["RabbitMQ publisher<br/>confirms + returns"]
    PUB --> EX{"Exchange"}
    EX --> Q[("Consumer work queue")]
    Q --> CON["Idempotent consumer"]
    SC --> AUD[("Schedule state/attempt audit")]
```

Tại thời điểm business transaction commit, một **schedule row** đã tồn tại và có thể phục hồi khi pod chết. Scheduler worker thức theo nhịp, claim các rows tới hạn, publish và ghi lại kết quả. Không cần giữ `ScheduledFuture` sống trong process suốt nhiều ngày.

### 8.1. Vì sao không chỉ dùng Thread.sleep / ScheduledExecutorService?

```java
// Chỉ an toàn nếu đây là task có thể mất và không cần audit:
scheduler.schedule(() -> publishReminder(orderId),
        15, TimeUnit.MINUTES);
```

Khi JVM/pod restart trước 15 phút, lịch đang nằm trong RAM sẽ **biến mất**. Nếu có 20 pods, hai pods có thể tạo cùng lịch; nếu không có idempotency, duplicate actions có thể xảy ra. `ScheduledExecutorService` là một **executor**, không phải durable scheduler.

Nó phù hợp cho timer nội bộ **best-effort**, cache refresh hoặc nhắc việc không cần durability; không nên là nguồn tin cậy duy nhất cho thanh toán, bảo lưu hàng hoặc thông báo có deadline nghiệp vụ.

### 8.2. Phân biệt schedule và event

Một job row có:

- `scheduleId`: định danh **lịch**.
- `eventId`: định danh logical message khi publish.
- `aggregateId`: đơn hàng/tài khoản cần tác động.
- `dueAt`: thời điểm không được xử lý trước.
- `expiresAt` hoặc `businessDeadline`: thời hạn cuối nếu quá hạn phải bỏ.
- `state`: PENDING/CLAIMED/PUBLISHED/CANCELLED/FAILED.
- `leaseOwner`, `leaseUntil`: tránh nhiều workers claim cùng lúc.
- `attemptCount`, `nextAttemptAt`: xử lý publisher failure.
- `payload/schemaVersion`: dữ liệu hoặc reference có thể tái tạo.
- `updatedAt` và audit metadata.

**Cần trạng thái hủy có ý nghĩa thực:** nếu user cancel khi job đã publish nhưng chưa tới consumer, không thể giả định message “biến mất khỏi RabbitMQ”. Consumer phải kiểm lại `scheduleId`/business state trước side effect hoặc dùng một command/version mới hợp lệ.

## 9. Schema và state machine cho DB scheduler

Ví dụ PostgreSQL rút gọn:

```sql
CREATE TABLE scheduled_messages (
    schedule_id UUID PRIMARY KEY,
    event_id VARCHAR(150) NOT NULL UNIQUE,
    aggregate_id VARCHAR(150) NOT NULL,
    payload JSONB NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    business_deadline TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL,
    lease_owner VARCHAR(150),
    lease_until TIMESTAMPTZ,
    claim_generation BIGINT NOT NULL DEFAULT 0,
    last_error VARCHAR(500),
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (status IN (
        'PENDING', 'CLAIMED', 'PUBLISHED',
        'CANCELLED', 'FAILED'
    )),
    CHECK (attempt_count >= 0)
);

CREATE INDEX scheduled_messages_due_idx
ON scheduled_messages (next_attempt_at, due_at)
WHERE status IN ('PENDING', 'CLAIMED');
```

Một lịch **phải được ghi trong cùng DB transaction** với business state nếu business command yêu cầu “đơn hàng được tạo thì nhất định có lịch nhắc”:

```sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('O-1001', 'UNPAID');

INSERT INTO scheduled_messages(
    schedule_id, event_id, aggregate_id,
    payload, due_at, next_attempt_at
)
VALUES (
    '11111111-1111-1111-1111-111111111111',
    'reminder-O-1001-v1',
    'O-1001',
    '{"orderId":"O-1001","kind":"PAYMENT_REMINDER"}',
    NOW() + INTERVAL '15 minutes',
    NOW() + INTERVAL '15 minutes'
);

COMMIT;
```

Nếu hai INSERT không cùng transaction, service có thể ghi order nhưng fail trước khi tạo schedule (dual-write gap).

### 9.1. Claim due jobs với FOR UPDATE SKIP LOCKED

Trong một transaction ngắn, worker chỉ claim **jobs PENDING tới hạn** hoặc **CLAIMED đã hết lease**:

```sql
WITH due AS (
    SELECT schedule_id
    FROM scheduled_messages
    WHERE due_at <= NOW()
      AND (
          (
              status = 'PENDING'
              AND next_attempt_at <= NOW()
          )
          OR (
              status = 'CLAIMED'
              AND lease_until <= NOW()
          )
      )
    ORDER BY next_attempt_at, schedule_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE scheduled_messages AS s
SET status = 'CLAIMED',
    lease_owner = :worker_id,
    lease_until = NOW() + INTERVAL '30 seconds',
    claim_generation = claim_generation + 1,
    attempt_count = attempt_count + 1,
    updated_at = NOW()
FROM due
WHERE s.schedule_id = due.schedule_id
RETURNING s.*;
```

**Không giữ transaction/row lock của DB mở trong suốt thời gian đợi RabbitMQ confirm.** Sau khi claim đã COMMIT, worker publish độc lập và cập nhật trạng thái qua một transaction mới.

Điều kiện `due_at <= NOW()` đảm bảo không claim trước lịch ngay cả khi `next_attempt_at` bị đặt sai. Khi một schedule đã vượt `businessDeadline`, worker phải đánh dấu terminal/alert theo hợp đồng thay vì publish muộn vô điều kiện. Mỗi hệ thống phải định nghĩa chính xác điều kiện đủ đến hạn, quy tắc deadline và cách cancel khi job đang CLAIMED.

### 9.2. Lease và fencing token

Kịch bản race:

```text
Worker A claim job, lease 30s.
A bị network stall 40s.
Worker B thấy lease hết, claim job và publish thành công.
A tỉnh lại và cũng publish.
```

Chỉ có lease **không tự ngăn** duplicate publish/side effect. Dùng:

- `claim_generation` hoặc fencing token tăng mỗi lần claim.
- Khi mark PUBLISHED, update với `WHERE schedule_id=? AND lease_owner=? AND claim_generation=?`.
- Stable `eventId` và consumer idempotency để chặn duplicate business effect.
- Heartbeat/lease extension nếu publish/chờ confirm hợp lệ kéo dài.
- Publisher confirms và reconciliation khi ACK outcome UNKNOWN.

Ngay cả fencing ở DB không làm hai calls `basicPublish` thành một nếu worker cũ đã gửi trước khi kiểm lại lease. **At-least-once publish + idempotent consumer** là thiết kế thực tế.

### 9.3. Khi publish đã confirm

```text
DB claim commit
  → publish message with stable eventId
  → publisher confirm ACK + no mandatory return
  → mark status=PUBLISHED (with valid lease generation)
```

Nếu publish confirm UNKNOWN, **không mark PUBLISHED giả tạo**. Giữ job có thể retry; một message có thể đã được broker chấp nhận nên retry phải dùng **cùng eventId**.

### 9.4. Cancel và reschedule

```sql
-- Chỉ hủy lịch chưa được publish:
UPDATE scheduled_messages
SET status = 'CANCELLED',
    updated_at = NOW()
WHERE schedule_id = :schedule_id
  AND status = 'PENDING';
```

Một job `CLAIMED` cần coordination, claim validation trước publish và chính sách cancellation race. Job đã `PUBLISHED` cần **consumer check** trạng thái nghiệp vụ trước hành động; RabbitMQ không có API chuẩn để tìm và xóa một message cụ thể theo eventId trong quorum queue.

Đổi `dueAt` nên có version/epoch. Nếu scheduler đã phát message cũ, consumer chỉ áp khi `scheduleVersion` trong message còn khớp version hiện tại của DB.

### 9.5. State transition phải có audit

```text
PENDING
   ├─(due)→ CLAIMED
   │           ├─(confirmed)→ PUBLISHED
   │           ├─(timeout/unknown)→ PENDING nextAttemptAt
   │           ├─(lease expires)→ CLAIMED by another worker
   │           └─(too many failures)→ FAILED + alert
   └─(cancel/reschedule)→ CANCELLED / PENDING new version
```

`FAILED` không có nghĩa message đã mất. Nó nghĩa auto scheduling đã dừng do retry budget/deadline và cần triage. Không xóa row chỉ vì dashboard muốn giảm số PENDING.

## 10. Chọn scheduler backend theo yêu cầu

| Tiêu chí | RabbitMQ 4.4 native quorum | RabbitMQ 4.3 native retry | TTL + DLX | Application DB scheduler |
|---|---|---|---|---|
| Lập lịch lần đầu | **Có** | Không phải mục đích | Có, qua wait queue | **Có** |
| Delay một delivery đã thất bại | Có thể hẹn publish lại nhưng khác settlement | **Có** | **Có** | Có, nếu consumer chuyển trách nhiệm bền |
| Hẹn giờ tùy từng message | **Có**, timestamp tuyệt đối | Backoff từ chính sách queue | Per-message TTL có trade-off; buckets tốt hơn | **Có**, dueAt tùy ý |
| Hủy / sửa lịch sau khi gửi | Không phải API scheduler CRUD | Không phải API scheduler CRUD | Khó, không có remove by eventId | **Tốt nhất** |
| Trì hoãn nhiều tuần/tháng | Cân nhắc capacity/retention/ops | Không hợp business horizon | Cân nhắc, nhiều pitfalls | **Phù hợp hơn** |
| Retry budget/max attempts riêng event | App phải theo dõi | App/broker delivery limit | App phải theo dõi | Lưu bền trong DB |
| Native trên classic queue | Không | Không | Có pattern truyền thống | Không phụ thuộc queue type |
| Cross-node safety | Quorum replication | Quorum replication | Tùy source queue/DLX strategy | Tùy DB HA + broker confirms |
| Monitoring/pending visibility | Delayed column trên quorum UI | Delayed retries trong quorum UI | Ready ở wait queues, x-death | Query DB, audit đầy đủ |
| Precision | Không hard real-time | Không hard real-time | Không hard real-time | Phụ thuộc poll/clock/worker |
| Failure boundary quan trọng | Confirm/ACK và queue capacity | Redelivery/limits | DLX internal republish | DB claim→publish→DB finalize |

**Không có công nghệ nào tự đảm bảo “business side effect đúng một lần và đúng giờ”.** Vẫn cần business idempotency, validation và vận hành hệ thống.


## 11. Bài lab Java: native 4.4 quorum và TTL+DLX cùng một chương trình

Bài lab sử dụng **một publisher AMQP 0.9.1**, hai phương án độc lập và một reader quan sát kết quả:

- **Nhánh NATIVE:** message `NATIVE-...` publish thẳng tới **quorum queue** với `x-opt-delivery-time = now + 6 giây`.
- **Nhánh TTL:** message `TTL-...` publish vào **classic wait queue** có `x-message-ttl=1500`, hết hạn rồi đi DLX tới classic ready queue.
- Publisher chờ confirms **ngay sau publish ban đầu**; confirm không có nghĩa message đã available.
- Reader kiểm tra nhánh NATIVE **chưa giao ngay**, rồi chờ cả hai message available.
- Kết quả đo chỉ là **minh họa thời gian thực tế**, không dùng làm khẳng định timer chính xác từng ms.

### 11.1. Điều kiện thực hành

- RabbitMQ **4.4+** để nhánh native hoạt động đúng; không chạy native assertions trên 4.3 hoặc classic target.
- JDK 17+, Java client AMQP 0.9.1 5.x.
- Broker lab tại `localhost:5672`, credentials mẫu `labuser/labpass`.
- Queue/exchange mới có suffix UUID, không dùng queue production.
- Một broker 4.4 một node đủ cho lab chức năng; **không** là bài kiểm chứng quorum failover/replication đa node.

Nếu cần container lab riêng, chỉ tạo khi các host ports còn trống:

```bash
docker run -d --name rabbitmq-delay-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Không dừng/xóa broker đang dùng chung và không tái sử dụng tên container có sẵn để “làm lại” thí nghiệm.

Dependency Maven:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Version client là ví dụ dành cho Java 17; production kiểm tra dependency management và compatibility của dự án.

### 11.2. Sơ đồ topology của lab

```mermaid
flowchart LR
    P["Publisher with confirms"] -->|"x-opt-delivery-time=T"| N[("NATIVE<br/>quorum queue 4.4")]
    P --> W[("TTL WAIT<br/>classic queue TTL=1500")]
    W -->|"expired"| D{"DLX<br/>direct"}
    D -->|"ready"| R[("TTL READY<br/>classic queue")]
    N --> C["Reader after T"]
    R --> C
```

### 11.3. Mã Java độc lập

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

public final class VersionAwareDelayLab {
    private static final long NATIVE_DELAY_MS = 6_000L;
    private static final int WAIT_TTL_MS = 1_500;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String suffix = UUID.randomUUID()
                .toString().substring(0, 8);

        String nativeQ = "lab.delay.native.qq." + suffix;
        String waitQ = "lab.delay.wait.classic." + suffix;
        String readyQ = "lab.delay.ready.classic." + suffix;
        String dlx = "lab.delay.back.dlx." + suffix;

        String nativeId = "NATIVE-" + suffix;
        String ttlId = "TTL-" + suffix;
        Set<String> returnedIds = ConcurrentHashMap.newKeySet();

        try (Connection connection =
                     factory.newConnection("delay-lab-" + suffix);
             Channel setup = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel reader = connection.createChannel()) {

            // 1. Một quorum queue: native initial delay
            //    chỉ có trên RabbitMQ 4.4+.
            setup.queueDeclare(
                    nativeQ, true, false, false,
                    Map.of("x-queue-type", "quorum"));

            // 2. Một classic ready queue nhận từ DLX.
            setup.exchangeDeclare(
                    dlx, BuiltinExchangeType.DIRECT, true);
            setup.queueDeclare(
                    readyQ, true, false, false,
                    Map.of("x-queue-type", "classic"));
            setup.queueBind(readyQ, dlx, "ready");

            // 3. Classic wait queue 1500ms, khi expired
            //    dead-letter vào readyQ qua DLX.
            Map<String, Object> waitArgs = new HashMap<>();
            waitArgs.put("x-queue-type", "classic");
            waitArgs.put("x-message-ttl", WAIT_TTL_MS);
            waitArgs.put("x-dead-letter-exchange", dlx);
            waitArgs.put("x-dead-letter-routing-key", "ready");

            setup.queueDeclare(
                    waitQ, true, false, false, waitArgs);

            publisher.confirmSelect();
            publisher.addReturnListener(returned ->
                    returnedIds.add(
                            returned.getProperties().getMessageId()));

            long dueAt = Instant.now()
                    .plusMillis(NATIVE_DELAY_MS)
                    .toEpochMilli();

            AMQP.BasicProperties nativeProps =
                    new AMQP.BasicProperties.Builder()
                            .messageId(nativeId)
                            .deliveryMode(2)
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .headers(Map.of(
                                    "x-opt-delivery-time",
                                    Long.valueOf(dueAt)))
                            .build();

            // 4. Publish vào quorum queue qua default exchange.
            publisher.basicPublish(
                    "", nativeQ, true, nativeProps,
                    nativeId.getBytes(StandardCharsets.UTF_8));

            AMQP.BasicProperties ttlProps =
                    new AMQP.BasicProperties.Builder()
                            .messageId(ttlId)
                            .deliveryMode(2)
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .build();

            // 5. Publish vào wait queue TTL.
            publisher.basicPublish(
                    "", waitQ, true, ttlProps,
                    ttlId.getBytes(StandardCharsets.UTF_8));

            // 6. Publisher confirms chỉ cho thấy publish
            //    ban đầu đã được broker xác nhận.
            publisher.waitForConfirmsOrDie(10_000);

            require(!returnedIds.contains(nativeId)
                            && !returnedIds.contains(ttlId),
                    "One initial publish was unroutable");

            System.out.println("Publisher confirmed both messages.");
            System.out.println("NATIVE dueAt UTC: "
                    + Instant.ofEpochMilli(dueAt));

            // 7. Ngay sau confirm: native message chưa
            //    được giao nếu còn xa dueAt.
            GetResponse tooEarly = reader.basicGet(
                    nativeQ, false);
            require(tooEarly == null,
                    "Native message was available too early; "
                    + "verify RabbitMQ 4.4 and quorum queue");

            boolean gotNative = false;
            boolean gotTtl = false;

            long timeout = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(20);

            while (System.nanoTime() < timeout
                    && !(gotNative && gotTtl)) {

                if (!gotTtl) {
                    GetResponse ready = reader.basicGet(
                            readyQ, false);

                    if (ready != null) {
                        require(ttlId.equals(
                                        ready.getProps().getMessageId()),
                                "Wrong TTL eventId");

                        // DLX từ wait queue tạo x-death.
                        Map<String, Object> headers =
                                ready.getProps().getHeaders();
                        require(headers != null
                                        && headers.containsKey("x-death"),
                                "Expected x-death on TTL transfer");

                        System.out.println("TTL delivered at "
                                + Instant.now());

                        reader.basicAck(
                                ready.getEnvelope().getDeliveryTag(),
                                false);
                        gotTtl = true;
                    }
                }

                if (!gotNative) {
                    GetResponse nativeDelivery =
                            reader.basicGet(nativeQ, false);

                    if (nativeDelivery != null) {
                        require(nativeId.equals(
                                        nativeDelivery.getProps()
                                                .getMessageId()),
                                "Wrong native eventId");

                        // Ghi nhận thời gian để kiểm sai lệch,
                        // KHÔNG assert exact milliseconds.
                        System.out.println("NATIVE delivered at "
                                + Instant.now());

                        reader.basicAck(
                                nativeDelivery.getEnvelope()
                                        .getDeliveryTag(),
                                false);
                        gotNative = true;
                    }
                }

                if (!(gotNative && gotTtl)) {
                    Thread.sleep(100);
                }
            }

            require(gotTtl, "TTL/DLX message not observed");
            require(gotNative, "4.4 native delayed message missing");

            System.out.println(
                    "PASS: native and TTL+DLX both delivered");
            System.out.println("Native quorum queue: " + nativeQ);
            System.out.println("TTL wait queue:      " + waitQ);
            System.out.println("TTL ready queue:     " + readyQ);
            System.out.println("TTL DLX:             " + dlx);

            // Không tự xóa các resource trước khi bạn
            // lưu log/ảnh Management UI. Chỉ dọn đúng
            // bốn resource chứa suffix của run này.
        }
    }

    private static void require(
            boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

### 11.4. Output dự kiến (không phải kết quả đã chạy)

```text
Publisher confirmed both messages.
NATIVE dueAt UTC: 2026-11-28T09:10:06Z
TTL delivered at 2026-11-28T09:10:01.6Z
NATIVE delivered at 2026-11-28T09:10:06.1Z
PASS: native and TTL+DLX both delivered
Native quorum queue: lab.delay.native.qq.<suffix>
TTL wait queue:      lab.delay.wait.classic.<suffix>
TTL ready queue:     lab.delay.ready.classic.<suffix>
TTL DLX:             lab.delay.back.dlx.<suffix>
```

Dấu mốc chỉ **minh họa**, có thể khác theo load/clock; bản lab ghi giá trị thực tại máy bạn.

### 11.5. Các assert đáng chú ý

1. **Confirm xảy ra trước delayed delivery:** publish đã thành công nhưng consumer chưa có message.
2. **Native path:** ban đầu reader không nhận, về sau nhận trong quorum queue khi đủ hạn.
3. **TTL path:** message ban đầu ở wait queue; khi expired, đi qua DLX mới tới ready queue.
4. **TTL x-death:** đây là dead-letter transfer, khác native 4.4 không phải đợi TTL rồi DLX.
5. **Chỉ hai logical messages:** mỗi eventId được reader ACK một lần trong lab sạch.
6. **Không assert thứ tự native so với TTL:** hai deadlines khác nhau, broker/consumer scheduling bất đồng bộ.

### 11.6. Giới hạn và cách diễn giải kết quả

- Phép `basicGet` chỉ phục vụ lab; production dùng push consumer và lifecycle đúng.
- Với clock lệch đáng kể giữa client và broker, việc kiểm thời gian tuyệt đối cần đồng bộ clock hoặc dùng broker-side instrumentation; lab không là chứng nhận hard realtime.
- Nếu broker quá tải làm `waitForConfirmsOrDie` chờ lâu hơn delay 6s, assert “chưa có message” có thể fail dù native feature đúng. Chạy trên broker lab khỏe hoặc tăng khoảng delay khi kiểm.
- Quorum queue một node **không** chứng minh replicated durability dưới node failure.
- Code không kiểm business DB transaction; delivery được ACK sau khi ghi log.
- Default TTL+DLX **có rủi ro at-most-once transfer** ở failure scenarios; lab success không loại trừ rủi ro.
- Dùng `mandatory=true` ở publish ban đầu và ReturnListener; điều đó **không** kiểm được binding/target vào lúc TTL dead-letter sau này.
- Không sử dụng code lab để xóa/quét queue production.

## 12. Bài lab thứ hai: native quorum delayed retry 4.3+

Bài lab ở Mục 11 so sánh **initial delay**. Còn trường hợp retry của consumer trên RabbitMQ 4.3+:

### 12.1. Tạo quorum queue mới với retry policy

```java
Map<String, Object> retryArgs = new HashMap<>();
retryArgs.put("x-queue-type", "quorum");
retryArgs.put("x-delayed-retry-type", "all");
retryArgs.put("x-delayed-retry-min", 1_000);
retryArgs.put("x-delayed-retry-max", 5_000);

channel.queueDeclare(
        "lab.qq.retry." + suffix,
        true, false, false, retryArgs);
```

Đây là snippet, yêu cầu `channel`/`suffix` từ chương trình lab và RabbitMQ 4.3+. Đừng cố redeclare queue đã có với arguments khác.

### 12.2. Đọc, reject và đo khoảng thời gian redelivery

```java
// Consumer đã nhận event với manual ACK.
try {
    callTemporaryDependency(event);
    channel.basicAck(deliveryTag, false);
} catch (TemporaryDependencyException transientError) {
    // 4.3+ quorum: báo failed và return.
    // Native delayed-retry-type=all sẽ trì hoãn lần giao lại.
    channel.basicReject(deliveryTag, true);
}
```

Không cần tạo một retry queue TTL chỉ để hẹn lại một delivery theo chính sách queue. Tuy nhiên:

- `basicReject(requeue=true)` tăng failed-delivery count trong semantics 4.3+; nếu lặp quá delivery limit, message có thể bị DLX/discard.
- `basicNack(...,requeue=true)` không tăng count theo semantics mới; với `all` vẫn có delay nhưng **đừng kỳ vọng delay cứ tăng** mà không có count.
- Không để mọi loại exception đều return; payload malformed cần reject no-requeue/parking.
- Đo thời điểm redelivery bằng monotonic timer tại client, không suy broker luôn giao đúng tuyệt đối 1000ms.
- Nếu tất cả consumers đang liên tục thất bại vì DB outage, cân nhắc **pause consumer** và chờ health restoration.

### 12.3. Không lấy x-death làm retry attempt count

Quorum native return giữ message trong source queue; đó **không phải** chết rồi đi DLX trên mỗi retry. `x-death` không mô tả tất cả attempts. Với retry budget chính xác và xuyên pod restart, dùng durable counter theo eventId hoặc các headers/mechanism được tài liệu version hỗ trợ.

## 13. Spring AMQP: initial delayed message native 4.4 và TTL+DLX

### 13.1. Quorum queue và native header trong Spring

Để RabbitMQ 4.4 xử lý native delay, đích phải là quorum queue:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ReminderQueueConfiguration {

    @Bean
    public Queue orderReminderQueue() {
        return QueueBuilder.durable("orders.reminders.qq")
                .quorum()
                .build();
    }
}
```

Nếu Spring AMQP version đang dùng không có fluent `quorum()`, có thể dùng `withArgument("x-queue-type", "quorum")`. Queue name/arguments phải được quản lý để không redeclare conflict với queue đã tồn tại.

Publish bằng `RabbitTemplate`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.Instant;

@Service
public class NativeReminderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public NativeReminderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishReminder(
            String eventId, String json, Duration delay) {

        long dueAt = Instant.now()
                .plus(delay)
                .toEpochMilli();

        rabbitTemplate.convertAndSend(
                "", "orders.reminders.qq", json,
                message -> {
                    // Native quorum 4.4: Unix epoch millis, Long.
                    message.getMessageProperties().setHeader(
                            "x-opt-delivery-time", Long.valueOf(dueAt));
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setDeliveryMode(
                            org.springframework.amqp.core
                                    .MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

**Quan trọng:** `convertAndSend` return không chứng minh publisher confirm ACK. Production cần publisher confirm type phù hợp, `CorrelationData` và callback/future chờ kết quả cùng mandatory returns để biết route thành công. Khi confirm UNKNOWN, dùng outbox và retry với **cùng eventId**; không gửi lại một logical reminder với ID ngẫu nhiên mới.

Spring `MessageProperties.setDelay(n)` **khác** với header `x-opt-delivery-time`:

- `setDelay(n)`: API của Delayed Message Exchange **plugin cũ**, giá trị delay tương đối milliseconds; exchange phải được khai báo delayed.
- `setHeader("x-opt-delivery-time", epochMillisLong)`: native **RabbitMQ 4.4 quorum queue**, timestamp tuyệt đối.
- Không được chọn tùy tiện hai cách vì cả hai đều xuất hiện trong Spring AMQP reference.

### 13.2. Spring AMQP TTL wait queue topology

Khi cần hỗ trợ broker cũ/classic:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LegacyRetryTopologyConfig {

    @Bean
    public Declarables retryWaitTopology() {
        DirectExchange back =
                new DirectExchange("orders.retry.back", true, false);

        Queue work = QueueBuilder
                .durable("orders.work")
                .build();

        Queue wait = QueueBuilder
                .durable("orders.retry.wait.5s")
                .ttl(5_000)
                .deadLetterExchange("orders.retry.back")
                .deadLetterRoutingKey("work")
                .build();

        Binding backBinding = BindingBuilder
                .bind(work).to(back).with("work");

        return new Declarables(
                back, work, wait, backBinding);
    }
}
```

Publish tới wait queue bằng default exchange/routing key:

```java
rabbitTemplate.convertAndSend(
        "", "orders.retry.wait.5s", eventJson,
        msg -> {
            msg.getMessageProperties().setMessageId(eventId);
            return msg;
        });
```

**Không đặt consumer lên `orders.retry.wait.5s`.** Message sẽ expire sau queue-level TTL rồi dead-letter qua `orders.retry.back` vào `orders.work` (nếu topology đúng). Trong production nên cấu hình TTL/DLX bằng **policy** nơi thích hợp để tránh queue argument immutability; queue mới ở lab có thể dùng hardcoded x-args.

### 13.3. Spring @Scheduled không tự bền

```java
@Scheduled(fixedDelayString = "PT1S")
public void pollDueSchedules() {
    schedulerService.claimAndPublishDueJobs();
}
```

Đây **chỉ là cơ chế kích hoạt vòng kiểm tra**. Độ bền nằm ở bảng `scheduled_messages`, claim/lease, idempotency và publisher confirms chứ không nằm ở `@Scheduled`.

Nhiều pods có thể chạy `@Scheduled` cùng lúc. Đảm bảo DB row locks/`SKIP LOCKED` hoặc lease semantics đủ ngăn cùng claim tại cùng thời điểm, và **vẫn** dự trù duplicate publish khi lease/callback outcome ambiguous.

### 13.4. Pseudocode service cho scheduler

```java
public void claimAndPublishDueJobs() {
    // 1. DB tx ngắn: claim <=100 due jobs, commit;
    //    trả scheduleId, eventId, dueAt, payload,
    //    leaseOwner, claimGeneration.
    List<ScheduledJob> jobs = repository.claimDueJobs();

    for (ScheduledJob job : jobs) {
        if (job.businessDeadlineExpired()) {
            repository.markFailedIfCurrentLease(
                    job, "EXPIRED_BUSINESS_DEADLINE");
            continue;
        }

        if (repository.isCancelledOrSuperseded(job)) {
            // Chỉ xử lý theo atomic fencing protocol;
            // status này có thể race với publisher.
            repository.skipIfCurrentLease(job);
            continue;
        }

        try {
            // Publish và chờ correlated confirm + return.
            // Không chỉ đợi convertAndSend() return.
            publisher.publishAndConfirm(
                    job.eventId(), job.payload());

            repository.markPublishedIfCurrentLease(job);

        } catch (PublishOutcomeUnknownException unknown) {
            // Giữ cùng eventId để retry; không đặt
            // status=PUBLISHED khi chưa có bằng chứng.
            repository.rescheduleWithBackoffIfCurrentLease(
                    job, unknown);
        }
    }
}
```

Đây là **pseudocode kiến trúc**, không phải class có thể biên dịch: `ScheduledJob`, repository, publisher và các methods do dự án hiện thực. Với trường hợp **publish ACK nhưng DB mark-PUBLISHED fail**, retry sau lease expiry có thể tạo duplicate; consumer phải idempotent.

### 13.5. Timezone và Java time

Lưu `dueAt` ở DB bằng `TIMESTAMPTZ` hoặc UTC instant. Nếu người dùng chọn “09:00 ngày 1/12 theo giờ Việt Nam”, chuyển theo `ZoneId.of("Asia/Ho_Chi_Minh")` tại **business boundary**, lưu UTC.

Không lưu lịch “09:00” trần rồi giả định mọi server/broker ở cùng timezone. Với các timezone có daylight saving time, cần xác định policy cho giờ bị bỏ/giờ bị lặp. Scheduled delivery không giải quyết quy tắc lịch địa phương thay cho domain.

## 14. Delayed Message Exchange plugin: chỉ để hiểu hệ thống cũ

Trong nhiều bài viết cũ, bạn sẽ gặp:

```java
// VÍ DỤ LEGACY; KHÔNG chọn cho hệ thống mới 4.4.
Map<String, Object> args = Map.of(
        "x-delayed-type", "direct");

channel.exchangeDeclare(
        "legacy.delayed.exchange",
        "x-delayed-message",
        true, false, args);

AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
                .headers(Map.of("x-delay", 15_000))
                .build();

channel.basicPublish(
        "legacy.delayed.exchange",
        "orders.work", props, body);
```

Tác dụng **chỉ khi plugin tương thích đã được cài và enable**: exchange type `x-delayed-message` giữ message, sau khoảng thời gian trong `x-delay` mới route tới queue.

### 14.1. Tình trạng chính thức cuối 2026

Repository [rabbitmq-delayed-message-exchange](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange) được **archive vào ngày 24/09/2026** và README nêu **Team RabbitMQ không còn bảo trì dự án**. Thiết kế cũ phụ thuộc Mnesia, bị loại bỏ trong quá trình phát triển RabbitMQ 4.3. Vì vậy:

- **Không hướng dẫn cài plugin này như giải pháp mặc định cho RabbitMQ 4.4.**
- Nếu đang vận hành legacy RabbitMQ/phiên bản plugin tương thích, coi đó là **technical debt có kế hoạch migration**, không phải long-term strategic capability.
- Không đoán một artifact plugin từ đời 3.x sẽ hoạt động trên 4.4; kiểm compatibility theo từng version và test staging.
- Đánh giá chuyển sang **native quorum delayed messages**, TTL+DLX hoặc application scheduler.

### 14.2. Những giới hạn của plugin cũ

README chính thức nêu:

- Message trì hoãn có một bản lưu trên một node, không có distributed replication như quorum queues.
- Mất node chứa delayed messages có thể mất các messages chưa tới hạn.
- **Mandatory flag không được hỗ trợ** theo cách có thể gửi basic.return tại thời điểm route trong tương lai.
- Plugin thực hiện một lần publish khi tới hạn; topology có thể đã thay đổi.
- Không phù hợp khối lượng rất lớn hàng trăm nghìn/hàng triệu scheduled messages.
- Không nên coi là scheduler dài hạn hàng tháng/năm.
- **Disable plugin có thể làm mất toàn bộ messages còn đang delayed**.

Những hạn chế này chính là lý do khi đã có native quorum 4.4, không nên dựa vào plugin legacy để đạt yêu cầu độ bền hiện đại.

### 14.3. Spring delayed exchange property chỉ dùng cho plugin

```java
DirectExchange legacy = new DirectExchange(
        "legacy.delayed.exchange", true, false);
legacy.setDelayed(true);
```

Spring sẽ declare exchange theo `x-delayed-message` khi flag `delayed=true`; `MessageProperties.setDelay(15000)` tạo header `x-delay`. **Không nhầm API tiện lợi này với native scheduling của RabbitMQ 4.4 quorum**.

Nếu plugin không tồn tại/không tương thích, việc declare exchange có thể fail. Bài học này chỉ giải thích legacy code để nhận diện và lên kế hoạch chuyển đổi, **không chạy cài đặt plugin trên máy lab hiện đại**.

## 15. Thời điểm cần chọn ứng dụng thay vì giao hết cho broker

### 15.1. Kịch bản nhắc thanh toán sau 15 phút

**Phương án phù hợp:** Nếu queue là quorum RabbitMQ 4.4+, chỉ cần gửi một reminder không đòi khả năng xóa/cancel trực tiếp, native `x-opt-delivery-time` đơn giản.

Tuy vậy, khi order được thanh toán ở phút thứ 5, message nhắc vẫn có thể nằm trong queue cho tới phút 15. Consumer phải kiểm tra **trạng thái ORDER_PAID trong DB** rồi ACK bỏ qua. Không gửi email sai chỉ vì message đến hạn.

### 15.2. Kịch bản retry API kho sau 5 giây

Nếu message đã được consumer nhận từ quorum queue 4.3+ và bị lỗi tạm thời: **native delayed retry** thường đơn giản, tránh vòng transfer sang queue TTL. Cần chọn retry type, count, deadline, idempotency và pause consumer khi outage diện rộng.

Nếu queue classic hoặc broker cũ: **retry wait queue TTL+DLX** là phương án tương thích, nhưng phải test dead-letter safety/routing và giới hạn số lần thử.

### 15.3. Kịch bản renewal sau 30 ngày

Cần hủy khi khách đổi gói, thay dueAt, audit “ai đặt lịch”, truy vấn hàng nghìn jobs tới hạn, quota theo tenant, và có luật timezone. **DB scheduler** phù hợp hơn; worker publish lúc đến hạn, consumer lại xác minh contract.

### 15.4. Hàng triệu schedules trong tương lai

Cân nhắc partition DB theo dueAt/tenant, batch claim, rate-limit publishing, không dùng một Java process với một `ScheduledFuture` cho mỗi job. Nếu tải lớn, benchmark scheduler dedicated service và storage/index strategy.

Quorum delayed messages vẫn chiếm **queue length capacity** kể cả chưa available. Không đẩy hàng triệu message 6 tháng trước hạn vào quorum queue mà không có load tests và kế hoạch resource/retention.

### 15.5. Kết hợp nhiều cơ chế là bình thường

Một hệ thống có thể:

```text
Business scheduling lâu dài
  → DB schedules/outbox (up to months)
  → publish at dueAt to RabbitMQ quorum 4.4
  → if transient failure, native quorum delayed retry
  → if terminal failure, DLX/parking DLQ
  → if UNKNOWN, reconciliation
```

Mỗi tầng có **trách nhiệm** rõ. Không “stack” cùng một delay ở DB và `x-opt-delivery-time` mà không chủ đích, vì có thể hẹn **hai lần** và làm job chậm bất ngờ.

## 16. Publisher confirms, ACK, idempotency và ranh giới độ bền

### 16.1. Producer→RabbitMQ

Với native quorum delayed message 4.4:

- Queue phải route đúng ngay khi publish.
- Dùng persistent mode/appropriate durability và correlated publisher confirms.
- Kiểm `mandatory/basic.return` nếu có khả năng message unroutable.
- Confirm ACK báo broker nhận publish, **không báo consumer xử lý**.
- Confirm timeout/connection loss ⇒ **UNKNOWN**; giữ outbox/schedule row và retry cùng `eventId`.

### 16.2. App scheduler→broker

Hai thao tác không có distributed transaction mặc định:

```text
DB mark claim → RabbitMQ publish → publisher confirm → DB mark PUBLISHED
```

Các cửa sổ:

| Crash lúc | Trạng thái có thể | Cách hồi phục |
|---|---|---|
| Trước claim COMMIT | Job vẫn PENDING | Worker khác claim sau |
| Sau claim trước publish | Job CLAIMED | Lease expires, reclaim |
| Broker nhận publish, confirm mất | Outcome UNKNOWN | Retry cùng eventId, idempotent consumer |
| Confirm ACK trước DB mark-PUBLISHED | Job có thể retry sau crash | Duplicate delivery có thể xảy ra |
| DB mark PUBLISHED sau confirm | Schedule hoàn tất ở phía publisher | Consumer vẫn phải xử lý và ACK |
| Consumer commit rồi ACK mất | Redelivery | Dedup trong DB transaction |
| Consumer ACK sớm trước business commit | Message có thể mất tác động | **Sai**; sửa ACK boundary |

### 16.3. Retry message trong consumer

Nếu cần **republish** sang retry queue (TTL pattern):

1. Đọc nguồn bằng manual ACK.
2. Phân loại lỗi và kiểm attempt/deadline.
3. Publish sang retry queue có **confirm/return**.
4. Chỉ ACK source **sau** khi có bằng chứng retry đã được nhận đúng nơi.
5. Nếu confirm unknown, giữ source Unacked/nhờ broker redeliver; duplicate là khả năng có thật.

Dùng Java client một channel cho publishing và another receiving channel để dễ quản lý (hoặc Spring template với correlation). **Không có tính nguyên tử** giữa ACK source và publisher confirm từ hai channels.

### 16.4. Exactly-once effects không đến từ delay feature

Một reminder event có thể được publish hoặc redeliver nhiều lần khi timeout. Nên dùng:

```sql
CREATE TABLE processed_reminders (
    subscription VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (subscription, event_id)
);
```

Ghi processed marker và business update **trong cùng DB transaction** nếu chúng cùng database. Với gửi email/payment API, dùng idempotency key của provider hoặc outbox/reconciliation; DB marker không thể rollback một external call đã xảy ra.

### 16.5. Đừng coi x-death.count là số lịch đã kích hoạt

`x-death` mô tả dead-letter transitions, không là:

- Số business attempts trong Spring Retry.
- Số lần message quay lại vì quorum delayed retry chưa qua DLX.
- Số lần application scheduler publish sau confirm unknown.
- Số lần đặt lịch/hủy lịch.

Dùng `scheduleId/eventId/attemptCount` trong nguồn bền nếu cần audit chính xác.

## 17. Khả năng mở rộng, độ chính xác thời gian và vận hành

### 17.1. SLO cần đo cả độ muộn và độ sớm

Ví dụ contract:

```text
Business notBefore:  2026-12-01T09:00:00Z
Max acceptable late: 30 seconds
No early side effects
```

Định nghĩa:

```text
early_violation = committedAt < businessNotBefore
lateness        = max(0, committedAt - businessNotBefore)
late_violation  = lateness > 30s
```

Thời gian delivery từ broker sớm hơn `dueAt` vì clock skew hoặc cấu hình sai không được dùng làm phép cấp quyền nghiệp vụ. Consumer kiểm notBefore và trạng thái mới nhất.

### 17.2. Không có hard real-time

Ngay cả native 4.4, message **available** khi tới hạn chứ không có nghĩa handler lập tức chạy: consumer có thể offline, prefetch cạn, CPU/DB nghẽn, topology scale/rebalance. Với app scheduler, poll interval, DB contention và publisher confirms cũng làm tăng lateness.

Nếu cần deadline chặt, phải đo end-to-end, provision capacity và có fallback/alert.

### 17.3. Queue length và “delayed” không phải Ready

Trong quorum 4.4, delayed messages được tính vào queue length limits nhưng **chưa available cho consumer**. Management UI có delayed count; nếu chỉ nhìn Ready=0, bạn có thể lầm tưởng queue rỗng trong khi đang giữ hàng nghìn reminders.

Trong DB scheduler, broker Ready=0 là bình thường ngay cả khi DB có hàng triệu PENDING jobs. Dashboard phải tổng hợp theo từng nơi lưu lịch.

### 17.4. Quota và admission control

Giới hạn:

- Số scheduled jobs mỗi tenant.
- Max lead time (ví dụ tối đa 90 ngày) theo business contract.
- Tổng payload bytes/queue length trên quorum.
- Số jobs claim/publish mỗi vòng scheduler.
- Số retries đang chờ và TTL wait queue depth.
- Max time-in-flight/lease duration.
- Max tuổi pending và dead-letter retry budget.

Một lịch có thể hợp lệ về cú pháp nhưng không được phép vì quá hạn/tài nguyên. Không biến broker thành storage vô hạn không ai quản lý.

### 17.5. Ordering và starvation

Delayed message có thể **đến sau** những message publish sau nó, theo đúng ý nghĩa delay. Nếu cùng `aggregateId` có event v1 scheduled nhưng v2 được publish ngay, consumer có thể thấy v2 trước v1.

Dùng `aggregateVersion`, ordered relay/sharding và version gate khi cần; không dùng delayed delivery như bằng chứng thứ tự nghiệp vụ.

TTL per-message ở một queue chung có thể gây head-of-line khi message delay dài đứng trước delay ngắn; bucket queue-level TTL hoặc native quorum delayed messages giảm nhu cầu tự tạo một hàng chờ với rất nhiều expiration khác nhau.

## 18. Ma trận kiểm thử phù hợp phiên bản và fault injection

| ID | Kịch bản | Phiên bản/queue | Kỳ vọng |
|---|---|---|---|
| **S-01** | Publish x-opt-delivery-time tương lai | 4.4+ quorum | Confirm sớm; chưa delivery trước hạn, eventual delivery |
| **S-02** | Cùng header nhưng target classic | 4.4 classic | Không giả định có native delay; kiểm mismatch |
| **S-03** | Cùng header trên quorum cũ | 4.3 quorum | Không được dựa vào 4.4 feature |
| **S-04** | Header kiểu String thay vì Long | 4.4 quorum | Validation/test type; không chấp nhận config âm thầm |
| **S-05** | Publisher confirm mất sau broker accept | 4.4 quorum | Outbox retry same eventId; consumer dedup |
| **S-06** | Broker restart khi có delayed messages | Multi-node quorum lab | Messages được replicated/available sau recovery |
| **S-07** | Quorum mất majority | Cluster | Delayed availability/confirm bị ảnh hưởng; alert |
| **S-08** | Quorum delayed-retry-type=all, reject requeue | 4.3+ quorum | Redelivery được trì hoãn theo linear backoff |
| **S-09** | delayed-retry-type=returned, nack requeue | 4.3+ quorum | Chờ minimum delay; count không nhất thiết tăng |
| **S-10** | Payload sai schema bị retry | Bất kỳ | **FAIL design**; phải quarantine |
| **S-11** | DB outage diện rộng | Bất kỳ | Circuit/pause/backpressure; không retry storm |
| **S-12** | TTL wait message expired, DLX target down | Classic retry topology | Xác minh nguy cơ mất ở default at-most-once |
| **S-13** | TTL 20s đứng trước 2s cùng queue | Per-message TTL | Head-of-line có thể trì hoãn 2s |
| **S-14** | Wait queue có consumer | TTL topology | Sai: message có thể được consume trước delay |
| **S-15** | Dùng x-expires thay x-message-ttl | Retry wait | Sai: queue expiry không dead-letter contents |
| **S-16** | Plugin legacy bị disable khi còn waiting | Legacy plugin | Pending messages có rủi ro bị mất |
| **S-17** | DB scheduler crash sau claim | Application | Lease expiry, reclaim |
| **S-18** | DB scheduler crash sau publish confirm trước mark-PUBLISHED | Application | Duplicate possible, idempotent consumer |
| **S-19** | Hai workers claim cùng schedule | Application multi-instance | DB lock/lease/fencing, no duplicate side effects |
| **S-20** | Customer cancel sau job đã publish | Application + broker | Consumer check latest business state trước effect |
| **S-21** | User đổi dueAt khi job CLAIMED | Application | Generation check/cancellation race policy |
| **S-22** | DST/timezone conversion bug | Application | UTC instant và timezone policy |
| **S-23** | Clock skew publisher vs broker | Native delay | Không được thực thi side effect trước business notBefore |
| **S-24** | Retry quá deadline nghiệp vụ | All | Terminal outcome/alert, không chạy lệnh hết hạn |
| **S-25** | Mất ACK consumer sau DB COMMIT | All | Redelivery, idempotency marker |
| **S-26** | Queue max-length reached bởi delayed backlog | Native quorum | Reject/drop theo overflow policy; backpressure |
| **S-27** | No binding khi publish ban đầu | All | mandatory return/confirm handling, nguồn job còn bền |
| **S-28** | Delayed message đã vào quorum nhưng consumer offline | Native quorum | Message chờ available, xử lý khi consumer trở lại |

### 18.1. Test “không sớm” khác test “chạy đúng giờ”

Với native 4.4:

1. Publish với `dueAt=now+6s` và confirm.
2. Poll/consume trong 1–2s đầu, assert chưa available.
3. Chờ đủ hạn, assert eventually delivered trong timeout hợp lý.
4. Ghi observed lag và clock offset.
5. Không assert “đến đúng 6000.000ms”; đó không phải promise.

Với app scheduler:

1. Đặt row dueAt tương lai và commit.
2. Đảm bảo worker không claim trước dueAt.
3. Cho đến hạn, chạy claim và assert publish confirm.
4. Crash **sau broker confirm trước DB update**, kiểm eventual publish và duplicate suppression.
5. Thử cancel/reschedule race đúng boundary.

### 18.2. Không đồng nhất test một node với cluster durability

Broker local container một node chứng minh API và routing. Test node loss/majority requires một cluster riêng, fault injection có kế hoạch; không làm trên broker production. Nếu không chạy các test đó, ghi rõ **chưa xác minh failure model đa node**.

## 19. Observability và runbook khi lịch bị trễ hoặc mất

### 19.1. Metric cần phân tách theo nơi giữ lịch

| Metric đề xuất | Ý nghĩa |
|---|---|
| `scheduler_jobs_pending` | DB có bao nhiêu schedules chưa tới hạn/đang chờ |
| `scheduler_jobs_due` | Job đã đến hạn nhưng chưa publish |
| `scheduler_jobs_claimed` | Job đã được worker lease |
| `scheduler_oldest_due_lag_seconds` | Job trễ lâu nhất |
| `scheduler_claim_lease_expired_total` | Số lease hết hạn |
| `scheduler_publish_confirm_unknown_total` | Publish outcome chưa rõ |
| `scheduler_publish_return_total` | Unroutable messages |
| `scheduler_cancel_race_total` | Hủy/đổi lịch khi đang claim |
| `quorum_messages_delayed` | Số native delayed đang giữ (theo exporter/version) |
| `quorum_delayed_retry_count` | Messages chờ redelivery (tùy metric thực) |
| `ttl_wait_queue_ready` | Backlog ở wait queues |
| `ttl_expired_dead_letter_total` | Số message expire rồi DLX |
| `retry_exhausted_total` | Hết retry budget |
| `consumer_duplicate_suppressed_total` | Side effect lặp được ngăn |
| `message_business_early_violation_total` | Business side effect xảy ra trước notBefore |
| `message_business_lateness_seconds` | Độ muộn end-to-end |
| `queue_overflow_reject_total` | Giới hạn queue khiến publisher bị từ chối |

Đây là **tên metric gợi ý**, không khẳng định RabbitMQ Prometheus exporter có tất cả tên y hệt. Không dùng `eventId`/`scheduleId` làm metric labels high-cardinality; log/traces có correlation và redaction.

### 19.2. Dashboard phải trả lời bốn câu hỏi khác nhau

1. **Đã ghi bền lịch chưa?** DB schedule row hoặc publisher confirm vào quorum.
2. **Lịch đang nằm ở đâu?** DB PENDING, native delayed, retry delayed, TTL wait, work Ready/Unacked, DLQ.
3. **Đã đến hạn nhưng chưa chạy vì sao?** Consumer offline, queue backlog, DB lock, broker alarms, missing routing, claim lease.
4. **Đã hoàn tất side effect chưa?** Business transaction/outbox effect state, không chỉ publisher confirm.

### 19.3. Một bản ghi audit cần có

```json
{
  "scheduleId": "sched-101",
  "eventId": "reminder-O-1001-v1",
  "aggregateId": "O-1001",
  "requestedAt": "2026-11-28T08:00:00Z",
  "dueAt": "2026-11-28T08:15:00Z",
  "businessDeadline": "2026-11-28T08:30:00Z",
  "strategy": "APP_DB_SCHEDULER",
  "status": "CLAIMED",
  "claimGeneration": 3,
  "publishAttempt": 2,
  "lastPublishOutcome": "UNKNOWN",
  "sourceRef": "order-created-transaction-22"
}
```

Không đưa payload nhạy cảm, auth token hoặc customer PII vào metrics/logs không được phân quyền.

### 19.4. Runbook khi job trễ

1. **Khoanh phạm vi:** queue, eventId, scheduleId, dueAt, strategy, broker version, queue type.
2. **Kiểm business precondition:** job còn hợp lệ không? đã cancel/thanh toán chưa?
3. **Kiểm nguồn bền:** DB PENDING/CLAIMED, native delayed UI, TTL wait Ready.
4. **Kiểm publish:** confirm ACK/NACK/UNKNOWN và mandatory returns; source route đúng?
5. **Kiểm target:** queue leader/quorum availability, Ready/Unacked, consumer count, prefetch, resource alarms.
6. **Kiểm claim leases:** scheduler workers còn sống, lease expired, generation mismatch?
7. **Kiểm retry/DLX:** max attempts, x-death, target binding, DLQ, plugin legacy state nếu có.
8. **Phục hồi có kiểm soát:** retry cùng eventId, không bypass idempotency.
9. **Kiểm kết quả nghiệp vụ:** side effect committed, deadline/ordering đúng.
10. **Đưa incident thành test hồi quy** tại đúng failure boundary.

Không purge queue hoặc xóa schedule rows chỉ vì dashboard muốn giảm pending count.

## 20. Bài tập thực hành có đáp án gợi ý

### Bài A — Chọn chiến lược theo version

Cho bốn ca:

1. RabbitMQ 4.4 quorum, gửi reminder sau 10 phút, không cần hủy trực tiếp.
2. RabbitMQ 4.3 quorum, consumer lỗi 503, thử lại sau khoảng 2s.
3. RabbitMQ 4.2 classic, chờ 30s giữa các retries.
4. RabbitMQ 4.4, nhắc tái tục trong 60 ngày, user có thể đổi lịch.

**Đáp án:** (1) native `x-opt-delivery-time`; (2) native quorum delayed retry; (3) TTL+DLX hoặc DB scheduler; (4) DB scheduler (thường tốt hơn vì query/cancel/reschedule).

### Bài B — Phân biệt header

Giải thích:

```text
x-delay = 15000
x-opt-delivery-time = 1790000000000L
expiration = "15000"
```

- Header nào của plugin legacy?
- Header nào của native quorum 4.4?
- Property nào là TTL và khi hết hạn sẽ loại message khỏi queue?
- Vì sao không thể đưa cả ba vào một queue tùy tiện rồi kỳ vọng cùng nghĩa?

### Bài C — Quorum retry count

Trên 4.3+ quorum, `delayed-retry-type=all`, min=1s, max=5s:

1. Nếu message liên tục `basicReject(requeue=true)`, delay dự kiến thế nào khi failed count tăng 1→6?
2. Nếu liên tục `basicNack(requeue=true)`, vì sao delay **không nhất thiết** tăng dù số lần return tăng?
3. Vì sao cần max attempts/deadline ở application thay vì trông chờ delivery-limit một cách mù quáng?

**Gợi ý:** linear 1,2,3,4,5,5 giây theo count; `nack` không tăng failed-delivery count ở 4.3+.

### Bài D — TTL head-of-line

Một retry queue chung chứa:

```text
M1 expiration=20_000ms
M2 expiration=2_000ms
```

M2 có thể phải chờ gì khi đứng sau M1? Thiết kế ba wait queues với queue-level TTL 2s, 5s, 20s. Tại sao vẫn không là scheduler chính xác?

### Bài E — Application lease failure

Worker A claim job `S1`, lease 30s nhưng bị GC pause 50s; Worker B lấy lease mới. A và B cùng gửi message đến RabbitMQ.

1. DB fencing token chặn được thao tác DB nào?
2. Vì sao không thể chắc chắn chặn cả hai `basicPublish`?
3. Làm sao stable eventId và consumer idempotency ngăn double effect?
4. Có nên chọn random new eventId khi retry vì confirm timeout không?

### Bài F — Cancel reminder

Khách thanh toán sau 5 phút; reminder được schedule cho phút 15. Native 4.4 message vẫn còn trong quorum delayed storage.

1. Consumer phút 15 phải đọc dữ liệu gì?
2. Có nên gửi email chỉ vì message được giao không?
3. Nếu chọn DB scheduler, có thể hủy row khi trạng thái nào?
4. Nếu đã publish, cần version check/consumer guard ra sao?

### Bài G — Sửa thời gian theo timezone

Người dùng muốn notification lúc 09:00 ngày 01/12/2026 tại Asia/Ho_Chi_Minh. Tính UTC instant và đặt vào `dueAt`; nêu tại sao dùng epoch milliseconds trong native header nhưng **không** dùng string `"09:00"`.

**Gợi ý:** 09:00 ICT (UTC+7) tương ứng **02:00 UTC** cùng ngày. Kiểm bằng `ZonedDateTime`/`Instant` ở business boundary.

### Bài H — Plugin legacy

Một team muốn nâng RabbitMQ từ 4.2 lên 4.4 nhưng đang dùng Delayed Message Exchange plugin:

1. Tình trạng bảo trì cuối 2026 là gì?
2. Những messages đang delayed có rủi ro gì khi disable plugin?
3. Nếu muốn tránh plugin, chuyển initial delay sang đâu khi target quorum 4.4?
4. Với business scheduler 90 ngày, có nên chuyển hết sang quorum storage không?
5. Cần kế hoạch migrate dữ liệu scheduled pending ra sao, tránh mất hoặc gửi trùng?

### Bài I — Vẽ fault matrix

Lập ma trận với các cột:

```text
Case | Strategy | Failure boundary | Durable owner
Publish outcome | Possible duplicate | Possible loss
Recovery | Observable evidence | Business invariant
```

Bắt buộc có case crash sau DB claim, confirm UNKNOWN, TTL DLX target down, consumer ACK loss và reschedule khi worker đã claim.

### Bài J — Viết acceptance test cho native 4.4

1. Tạo quorum queue mới.
2. Publish message có `x-opt-delivery-time = now+8s` và `messageId`.
3. Đợi publisher confirm, kiểm ban đầu chưa delivery.
4. Khi tới hạn, xác minh consumer nhận đúng eventId.
5. ACK sau commit giả lập.
6. Lặp khi consumer offline đến sau dueAt.
7. Ghi lateness, không assert chính xác bằng 8.000 ms.

### Bài K — Xử lý overload

Có 3 triệu reminders schedule trong 5 phút nhưng consumer chỉ xử lý được 2.000 messages/s. Hãy đề xuất admission control, batching, queue capacity, worker concurrency, retry budget, backpressure và SLO alert. Vì sao tăng prefetch từ 20 lên 2.000 **không giải quyết năng lực downstream**?

### Bài L — Bài toán chính sách thay đổi

Một service cho phép đặt lịch trong 90 ngày rồi thay thành 30 ngày. Các schedules đã tạo trước đó có còn hợp lệ? Cần versioned policy, audit và migration plan ra sao? Không mặc định xóa hàng loạt lịch chỉ vì quy định mới.

## 21. Checklist triển khai an toàn

- [ ] Xác định đây là **initial delay**, **delayed retry**, **deferred message** hay **business schedule**.
- [ ] Xác minh RabbitMQ server version trên mọi nodes, queue type và protocol/client version.
- [ ] Với native initial delay, có **RabbitMQ 4.4+ quorum queue** và `x-opt-delivery-time` là **Long epoch millis**.
- [ ] Không nhầm `x-delay` plugin legacy với native `x-opt-delivery-time`.
- [ ] Không mặc định native 4.4 hoạt động trên classic queue hay broker 4.3.
- [ ] Với native retry, có RabbitMQ 4.3+ quorum và `delayed-retry-type/min/max` phù hợp.
- [ ] Biết linear backoff/delivery count, `reject` khác `nack` ở 4.3+.
- [ ] Lỗi dữ liệu/business terminal không được requeue vô hạn vì retry policy.
- [ ] Với TTL+DLX, queue wait có message TTL, không có consumer; binding DLX→target đúng.
- [ ] Không dùng `x-expires` để cố thay message TTL.
- [ ] Không gom nhiều per-message TTL khác nhau vào một FIFO wait queue mà không hiểu head-of-line.
- [ ] Đã đánh giá default DLX at-most-once transfer và quorum at-least-once prerequisites khi cần.
- [ ] Không chọn Delayed Message Exchange plugin ngừng bảo trì cho deployment mới.
- [ ] Nếu vẫn chạy plugin legacy, có migration/offboarding plan trước khi disable/upgrade.
- [ ] Với lịch hủy/đổi và dài hạn, có DB schedule rows + state machine + audit.
- [ ] DB row schedule được commit atomically với business command nếu contract yêu cầu.
- [ ] Multi-instance scheduler có `FOR UPDATE SKIP LOCKED` hoặc lease/fencing phù hợp.
- [ ] Job bị lease expiry được reclaim, nhưng consumer vẫn có idempotency chống duplicate publish.
- [ ] Publisher dùng confirms/mandatory returns, giữ outbox khi outcome UNKNOWN.
- [ ] Không mark PUBLISHED trước confirm ACK và route validation.
- [ ] Không ACK source delivery trước durable retry handoff.
- [ ] `eventId` ổn định qua retries và scheduled message republishing.
- [ ] Consumer kiểm dueAt/notBefore và business state trước side effect.
- [ ] Đã kiểm timezone, UTC, clock skew và deadline nghiệp vụ.
- [ ] Không hứa hard realtime; có SLO cho lateness/early violations.
- [ ] Delayed backlog/DB pending có quota, max lead time và resource budget.
- [ ] Có metrics cho delayed count, due lag, retries, publisher unknown, DLQ và consumer idempotency.
- [ ] Đã test broker restart, worker crash, routing loss, duplicate, cancellation race và queue overflow.
- [ ] Không purge/delete production queues hoặc schedule rows để dọn trạng thái.
- [ ] Chỉ dùng credentials minh họa trong lab local, production dùng TLS/least privilege/secret rotation.
- [ ] Không đưa payload nhạy cảm hoặc high-cardinality eventId vào metrics labels.

## 22. Tổng kết và tài liệu tham khảo

**Bảy điều cần nhớ:**

1. **Chọn đúng loại delay trước khi chọn API.** Initial delayed delivery khác delayed retry và khác lịch nghiệp vụ có hủy/sửa.
2. **RabbitMQ 4.4 quorum queue hỗ trợ native initial delay** với `x-opt-delivery-time` (AMQP 0.9.1 Java `Long` epoch millis hoặc AMQP 1.0 annotation). Routing, replication và publisher confirm diễn ra **trước** deadline; delivery được giữ tới hạn.
3. **RabbitMQ 4.3+ quorum queue hỗ trợ native delayed retry** sau consumer return, với linear backoff và `delayed-retry-type`. `basic.reject` khác `basic.nack` về failed-delivery count từ 4.3.
4. **TTL+DLX là phương án truyền thống**, không là đồng hồ scheduled delivery chính xác. Cần hiểu head-of-line, DLX routing và default at-most-once transfer.
5. **Delayed Message Exchange plugin không còn được RabbitMQ bảo trì.** `x-delay` không phải native 4.4; nếu có legacy deployment, phải có migration và tránh disable khi còn pending chưa xử lý.
6. **Application scheduler với DB bền** phù hợp lịch dài hạn, có hủy/sửa, audit, nhiều tenants và trạng thái workflow. Claim/lease/confirm vẫn có duplicate windows.
7. **Không có scheduler nào tự tạo exactly-once business effect.** Stable `eventId`, outbox/idempotency, ACK sau commit và consumer kiểm dueAt/business preconditions là yêu cầu xuyên suốt.

Tài liệu chính thức và hướng dẫn liên quan:

1. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): native delayed messages từ 4.4, delayed retry 4.3+, AMQP 1.0 deferred messages, backoff và queue limits.
2. [RabbitMQ 4.4 Release Highlights — 20/10/2026](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release): phân biệt delayed messages, delayed retry và deferred messages; future delivery time và replication.
3. [RabbitMQ 4.3 Release Highlights — 23/04/2026](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): delayed retry, semantics của return và delivery count.
4. [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-queue/per-message TTL, expiry và head-of-line behavior.
5. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): TTL expired → DLX, routing, x-death, at-most-once transfer và reliability.
6. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK/returns, confirms và unknown outcomes.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java publisher properties, channels, confirms/returns và consumer ACK.
8. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): queue capacity, overflow, reject-publish và backpressure.
9. [RabbitMQ Delayed Message Exchange plugin — archived 24/09/2026](https://github.com/rabbitmq/rabbitmq-delayed-message-exchange): dự án không còn bảo trì, các hạn chế và hướng chuyển đổi.
10. [Spring AMQP — Delayed Message Exchange](https://docs.spring.io/spring-amqp/reference/amqp/delayed-message-exchange.html): Spring `setDelayed`/`setDelay` dành cho **plugin legacy**, không phải native 4.4.
11. [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder`, exchanges/queues/bindings và RabbitAdmin.
12. [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publish, message post-processor, confirms/returns, correlation data.
13. [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ACK, requeue, concurrency/prefetch.
14. [PostgreSQL — SELECT / Locking Clauses](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` để claim jobs theo batch.
15. [PostgreSQL — Date/Time Types](https://www.postgresql.org/docs/current/datatype-datetime.html): `TIMESTAMPTZ` và xử lý thời gian.

Khi lựa chọn **ứng dụng tự lập lịch** hay **tính năng trì hoãn theo phiên bản RabbitMQ**, hãy xác định đúng ai giữ trách nhiệm bền của job, khi nào message được route/confirm, lúc nào nó trở thành available và làm sao phục hồi sau lỗi. Native quorum 4.4 giúp initial delay đơn giản và an toàn hơn plugin cũ; native quorum 4.3 giảm nhu cầu vòng retry TTL; còn database scheduler là nền tảng thích hợp cho lịch có trạng thái dài hạn. Cả ba chỉ thật sự đáng tin khi đi cùng publisher confirms, idempotency, deadline nghiệp vụ và kiểm thử failure windows.
