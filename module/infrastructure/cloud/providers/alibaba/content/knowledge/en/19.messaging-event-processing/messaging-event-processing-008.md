# Delayed message và tác vụ chạy theo thời điểm

Một khách hàng tạo đơn hàng lúc **10:00** nhưng chưa thanh toán. Chính sách nghiệp vụ yêu cầu: sau **30 phút**, nếu đơn vẫn `PENDING_PAYMENT`, hệ thống tự đóng đơn và trả lại tồn kho. Một kịch bản khác: gửi email nhắc lịch hẹn lúc **09:00 theo múi giờ Việt Nam**; một job thứ ba chạy **mỗi đêm** để tổng hợp doanh thu. Cả ba đều liên quan đến thời gian, nhưng cách thiết kế **không giống nhau**: thông điệp trì hoãn cho từng đối tượng, tác vụ một lần tại mốc thời gian tuyệt đối và lịch lặp lại (cron).

Trong ứng dụng phân tán trên Alibaba Cloud, **delayed message** là message được broker **giữ lại cho đến một mốc thời gian** hoặc hết một khoảng delay rồi mới trở nên sẵn sàng để consumer nhận. Nó **không cam kết business operation hoàn tất chính xác tại mốc đó**: còn hàng đợi, tốc độ consumer, failover, retry, quota và trạng thái nghiệp vụ. **Scheduled/cron task** thường tạo một lần chạy theo lịch định kỳ; bản thân trigger có thể không lưu một nhiệm vụ riêng cho từng `order_id`. Với trường hợp dài hạn, lịch thay đổi nhiều lần hoặc yêu cầu nghiệp vụ nghiêm ngặt, cần **database lưu deadline + job state + message/trigger làm tín hiệu đánh thức**, không chỉ một timer không thể thu hồi.

Bài thuộc chương **Nhắn tin và xử lý sự kiện**, module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn xây dựng/vận hành ứng dụng trên Alibaba Cloud, từ RAM, VPC, ECS, OSS, RDS, container, serverless đến messaging và event integration, nhấn mạnh hạ tầng an toàn, mở rộng, giám sát và kiểm soát chi phí. Các ví dụ sử dụng dịch vụ **ApsaraMQ for RocketMQ 5.x**, **Simple Message Queue (SMQ, trước đây MNS)**, **ApsaraMQ for RabbitMQ**, **EventBridge**, **Function Compute (FC)**, **CloudFlow** và **RDS MySQL**.

> **Mốc tài liệu 29/11/2026.** Các giới hạn và API bên dưới đã được đối chiếu với tài liệu Alibaba Cloud 2026, nhưng **edition, SDK, region, product release và quota của instance** quyết định tính năng thực tế. Nội dung là **bài học**, không cấp phép tạo topic, gửi message, thực thi cron hoặc thay đổi dữ liệu production. Những mã và cấu hình ghi rõ “LAB/minh họa” phải được điều chỉnh về account/endpoint/credentials thật nếu được phép chạy trên môi trường cô lập.

## 1. Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Phân biệt delayed delivery, scheduled delivery, recurring cron, retry backoff và visibility timeout.
2. Giải thích **thời gian đến hạn không đồng nghĩa thời gian bắt đầu/hoàn tất** và định nghĩa deadline jitter.
3. So sánh đúng điều kiện của **RocketMQ 5.x Delay topic**, **SMQ DelaySeconds**, **RabbitMQ native delay/TTL/DLX**, **EventBridge time trigger**, **FC timer/async delayed invocation** và **CloudFlow Wait**.
4. Chọn giải pháp phù hợp cho order timeout, one-off reminder, recurring report, retry, orchestration nhiều bước và lịch dài hạn.
5. Dùng **outbox, idempotency key, optimistic locking/CAS, version/generation token** để tránh mất lịch và tránh thực hiện hành động sai khi message đến muộn hoặc bị lặp.
6. Thiết kế **hủy/đổi lịch logic** dù broker không hỗ trợ thu hồi message đã gửi.
7. Xây retry policies, dead-letter processing, compensation, rate limits và backpressure.
8. Quan sát message lifecycle, queue lag, trigger lag, scheduled backlog, duplicate rate và business deadline SLO.
9. Lập dự toán message volume, burst throughput, instance quota, retention và chi phí nguồn–đích.
10. Hoàn thành lab tính deadline, thiết kế workflow, test race condition và báo cáo Go/No-Go mà không sửa production.

## 2. Bốn khái niệm về thời điểm không được lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Delay duration** | Chờ thêm một khoảng tương đối từ lúc gửi | “Nhắc sau 30 phút” |
| **Delivery timestamp** | Thời điểm tuyệt đối broker mở message để consumer có thể nhận | “2026-11-29T03:30:00Z” |
| **Recurring schedule** | Tạo lần chạy mới theo một mẫu định kỳ | “Mỗi ngày 09:00 Asia/Ho_Chi_Minh” |
| **Retry delay/backoff** | Đợi sau một lần xử lý lỗi rồi thử lại | “1s, 2s, 4s, 8s” |

**Không đồng nhất delayed message với một cron job.** Với 100.000 orders được tạo ở những phút khác nhau, mỗi order có deadline riêng; cron 1 phút có thể đi quét dữ liệu nhưng cần database index và xử lý contention. Ngược lại, một báo cáo doanh thu 09:00 mỗi sáng chỉ cần **một recurring trigger**, không cần gửi vô số delayed messages từ trước.

### 2.1. Một nhiệm vụ có ít nhất bốn thời điểm

~~~mermaid
sequenceDiagram
  participant P as Producer
  participant B as Broker / Scheduler
  participant C as Consumer
  participant DB as Database
  P->>DB: Commit order + deadline
  P->>B: Publish delayed message
  Note over B: Scheduled, invisible
  Note over B: Time = dueAt, becomes Ready
  B->>C: Deliver when consumer capacity permits
  C->>DB: Check state/version, apply if still due
  DB-->>C: Commit or no-op
  C-->>B: ACK success
~~~

| Timestamp | Ký hiệu | Vai trò |
|---|---|---|
| Đơn được tạo/được commit | `t_created` | Bắt đầu bộ đếm nghiệp vụ |
| Message được broker ACK | `t_published` | Bắt đầu lưu trữ/đếm delay tùy sản phẩm |
| Đến hạn | `t_due` | Lúc hành động **được phép** xảy ra |
| Consumer bắt đầu | `t_started` | Thực tế bị trễ vì broker/queue/consumer |
| Transaction hoàn tất | `t_completed` | Đích của business SLO |

**Độ trễ kích hoạt**:

\[
L_{\mathrm{activation}}=t_{\mathrm{started}}-t_{\mathrm{due}}
\]

**Độ trễ hoàn tất so với deadline**:

\[
L_{\mathrm{completion}}=t_{\mathrm{completed}}-t_{\mathrm{due}}
\]

Một broker công bố timestamp với độ chính xác milliseconds **không có nghĩa** consumer luôn chạy trong vòng 1 ms. Nếu queue bị backlog 20.000 events, message có thể nhận muộn dù được mở đúng hạn.

### 2.2. UTC, timezone và daylight saving time

- Lưu deadline ở dạng **UTC instant** (Unix epoch milliseconds hoặc `TIMESTAMP` được chuẩn hóa).
- Lưu timezone nghiệp vụ **IANA** như `Asia/Ho_Chi_Minh` đối với lịch dựa giờ địa phương.
- Khi display cho người dùng mới chuyển từ UTC sang local timezone.
- Nếu lịch theo quốc gia có DST, quy định hành vi khi giờ bị **nhảy mất hoặc lặp lại**.
- Không dùng đồng hồ client để quyết định chính xác nghiệp vụ; server phải validate deadline và synchronize NTP/clock skew.
- Tách timestamp tạo order, broker send timestamp và commit timestamp; producer retries có thể làm các mốc lệch nhau.

**Ví dụ:** 09:00 ngày 29/11/2026 theo Việt Nam (UTC+07:00) là **02:00 UTC**. Nếu cron runner mặc định UTC, phải đặt UTC 02:00 hoặc cấu hình timezone rõ ràng. Không dùng offset +07 cố định cho những nước có DST.

## 3. Các trạng thái chung của message trì hoãn

~~~mermaid
stateDiagram-v2
  [*] --> Created: Business transaction commits
  Created --> Scheduled: Broker ACK
  Scheduled --> Ready: dueAt elapsed
  Ready --> Inflight: Consumer receives
  Inflight --> Completed: Business commit + ACK
  Inflight --> RetryWait: Fail / timeout
  RetryWait --> Ready: Retry timer
  RetryWait --> DeadLetter: Retry exhausted
  DeadLetter --> Reconcile: Operator decision
  Completed --> [*]
~~~

Đây là **mô hình khái niệm**, không phải state machine nội bộ giống hệt mọi dịch vụ. Một sản phẩm dùng `Scheduled` trước `Ready`; SMQ có `Delayed / Visible / Invisible / Deleted`; RocketMQ có `Scheduled / Ready / Inflight / WaitingRetry / Commit`. Quan trọng nhất là hiểu **Ready ≠ Executed**, **ACK ≠ business state đã đúng** nếu consumer ACK quá sớm, và **timeout ≠ operation chưa commit**.

### 3.1. Hai “delay” hoàn toàn khác

- **Initial delivery delay:** producer đã hẹn, message **chưa được consumer thấy** cho tới `dueAt`.
- **Consumption retry delay:** message từng được nhận và xử lý lỗi, broker **chờ retry** theo policy.

Không xây điều kiện nghiệp vụ “chưa thanh toán” bằng cách **cố tình trả FAILURE cho consumer** để broker retry sau 30 phút. Retry dành cho lỗi bất thường, còn business timeout là lịch có chủ đích.

### 3.2. At-least-once, duplicate và out-of-order

Nhìn chung, khi có producer retry, failover và ACK bị mất, **một business event có thể xuất hiện nhiều lần**. Nếu consumers chạy song song, message đến hạn trước chưa chắc được xử lý trước. Muốn bảo đảm hành động chỉ làm một lần, phải dùng **idempotency ở database/business side effect**, không trông chờ message ID duy nhất hoặc thứ tự tự nhiên.

## 4. So sánh giải pháp Alibaba Cloud

| Dịch vụ | Dạng thời gian | Đơn vị/giới hạn nổi bật (2026) | Phù hợp |
|---|---|---|---|
| **ApsaraMQ RocketMQ 5.x** | Absolute delivery timestamp trên topic `Delay` | **7 ngày** Standard/Serverless Pro; **40 ngày** Pro/Enterprise Platinum non-serverless | Nhiều one-off business deadlines, consumer groups |
| **Simple Message Queue (SMQ/MNS)** | Queue- hoặc message-level `DelaySeconds` | **0–604.800 giây (7 ngày)**; queue retention tối đa 7 ngày | Hàng đợi đơn giản, timeout workflow, lightweight consumers |
| **ApsaraMQ RabbitMQ** | Native delay `delay`, plugin-style `x-delay` hoặc TTL+DLX | Delay tính milliseconds; **maximum phụ thuộc instance type** | Apps AMQP, routing/queue based processing |
| **EventBridge** | Time-triggered custom event source với fixed interval / six-field cron | Schedule theo timezone, route event tới targets | Event routing và recurring schedules |
| **Function Compute time trigger** | Interval, custom time, Cron expression | Cron UTC mặc định, hỗ trợ cấu hình timezone | Cron xử lý định kỳ trực tiếp trong function |
| **Function Compute async delayed invocation** | Header `x-fc-async-delay` | **(0, 3600) giây** cho async invocation | Delay ngắn cho function một lần |
| **CloudFlow time schedule** | Cron/fixed recurring trigger | Workflow triggered qua EventBridge | Business workflow nhiều bước chạy định kỳ |
| **CloudFlow Wait** | Tạm dừng giữa hai workflow states | Standard **1–300 giây**, Express **1–20 giây** | Bước đợi ngắn trong orchestration |
| **RDS deadline table + dispatcher** | Bất kỳ future timestamp theo nghiệp vụ | Phụ thuộc data retention/DB và dispatcher | Lịch dài hạn, cancel/reschedule, audit/recovery |

**Chú ý:** các giới hạn là từ tài liệu 2026 và có thể thay đổi; trước deploy xác nhận **instance edition/region/quota thực**, đừng lấy bảng làm cấu hình tự động. Nếu thời điểm xa hơn 40 ngày hoặc business muốn thay lịch nhiều lần, cần **nguồn lưu lịch bền vững** ngoài broker và chiến lược dispatch gần deadline.

### 4.1. Chọn theo bài toán thay vì theo tên sản phẩm

~~~mermaid
flowchart TD
  S{"Loại thời gian?"}
  S -->|"Mỗi order/user có dueAt riêng"| ONE["One-off delayed message"]
  S -->|"Cron lặp theo lịch"| REC["EventBridge / FC timer / CloudFlow schedule"]
  S -->|"Một bước chờ trong workflow"| WAIT["CloudFlow Wait nếu đủ ngắn"]
  ONE --> H{"dueAt nằm trong window broker?"}
  H -->|"Có"| BROKER["RocketMQ / SMQ / RabbitMQ"]
  H -->|"Không"| DB["DB schedule + periodic dispatcher"]
  BROKER --> CAN{"Có cancel/reschedule?"}
  CAN -->|"Có"| CHECK["Versioned job state; consumer check current version"]
  CAN -->|"Không"| SIMPLE["Idempotent consumer + current-state validation"]
  DB --> CHECK
  REC --> SAFE["Timezone + no-overlap + idempotent run IDs"]
  WAIT --> SAFE
~~~

Không chọn FC timer trigger để tạo hàng triệu **per-order cron triggers** nếu sản phẩm, quota, vận hành và TTL không phù hợp; cũng không tạo 1 triệu message delayed cho một báo cáo chỉ chạy một lần/ngày.

## 5. RocketMQ 5.x: scheduled/delayed messages thực chất là cùng cơ chế

Theo tài liệu **ApsaraMQ for RocketMQ 5.x — Scheduled and delayed messages**, cập nhật **10/10/2026**:

- Tạo **topic** với `MessageType=Delay`; message chỉ được gửi lịch vào loại topic này.
- Dùng **Unix timestamp milliseconds** qua Java SDK builder `setDeliveryTimestamp(...)`.
- Broker giữ message trong scheduled storage đến thời điểm đã chỉ định, sau đó chuyển sang Ready để consumer nhận.
- **Default granularity 1.000 ms** dù timestamp có biểu diễn milliseconds; không gọi đây là real-time scheduler chính xác 1 ms.
- **Không thể hủy hoặc thay đổi delivery timestamp sau khi gửi.**
- Timestamp trong **quá khứ hoặc ngoài scheduling window** có thể khiến message được **deliver ngay**, cực kỳ nguy hiểm nếu chỉ dựa vào broker để xóa order tương lai.

### 5.1. Scheduling window phân biệt theo edition

| RocketMQ 5.x instance type | Max scheduled interval |
|---|---:|
| Standard Subscription | **7 ngày** |
| Standard Pay-as-you-go | **7 ngày** |
| Standard Serverless | **7 ngày** |
| Professional **Serverless** | **7 ngày** |
| Professional Subscription/Pay-as-you-go | **40 ngày** |
| Enterprise Platinum Subscription/Pay-as-you-go | **40 ngày** |

**Không viết “RocketMQ mọi edition cho delay 40 ngày”**. Nếu calendar reminder cách 45 ngày, không gửi thẳng vào topic và hy vọng broker giữ đúng; message có thể thành normal/instant khi timestamp không hợp lệ.

### 5.2. Absolute vs relative trong RocketMQ

- **Absolute:** `dueAt=Instant.parse("2026-11-29T03:30:00Z")` và truyền `dueAt.toEpochMilli()`.
- **Relative:** `System.currentTimeMillis() + Duration.ofMinutes(30).toMillis()`.

Trong nghiệp vụ order, **dueAt nên được tạo một lần khi commit order**, không mỗi lần retry publish lại cộng 30 phút. Nếu producer retry sau 5 phút mà tính lại relative delay, order timeout bị kéo dài thành 35 phút.

### 5.3. Java SDK 5.x: tạo scheduled message (mẫu minh họa)

~~~java
// RocketMQ 5.x Java SDK: snippet biên soạn để giải thích API.
// Chỉ dùng khi đã có Producer được cấu hình endpoint, RAM/credentials,
// Delay-type topic và instance LEGITIMATE LAB. Không gọi send trên production.
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import java.nio.charset.StandardCharsets;
import java.time.Instant;

public final class OrderTimeoutPublisher {
    public static Message buildMessage(
            ClientServiceProvider provider,
            String delayTopic,
            String orderId,
            long timeoutVersion,
            Instant dueAt) {
        String body = "{\"eventType\":\"OrderTimeoutCheck\","
                + "\"orderId\":\"" + orderId + "\","
                + "\"timeoutVersion\":" + timeoutVersion + "}";

        return provider.newMessageBuilder()
                .setTopic(delayTopic)
                .setKeys("order-timeout:" + orderId + ":" + timeoutVersion)
                .setTag("ORDER_TIMEOUT")
                .setDeliveryTimestamp(dueAt.toEpochMilli())
                .setBody(body.getBytes(StandardCharsets.UTF_8))
                .build();
    }
}
~~~

Đây chỉ là **message builder**, không phải complete application có secure producer, outbox và error handling. **Không ghép JSON bằng chuỗi** trong production: dùng serializer chuẩn, validate `orderId`, max payload/schema, ensure UTC dueAt, format và compatibility. Producer phải sử dụng topic thực sự có `MessageType=Delay`; message keys giúp truy vết nhưng **không tạo exactly-once**.

### 5.4. Check range *trước khi gửi*

~~~java
// Pseudocode Java: chọn business policy theo edition thực.
Duration remaining = Duration.between(Instant.now(clock), dueAt);
Duration window = Duration.ofDays(7); // chỉ ví dụ cho Standard

if (remaining.isNegative() || remaining.isZero()) {
    // Đưa vào executor kiểm tra trạng thái ngay; không publish malformed timer.
    dispatchDueJobThroughOutbox(jobId);
} else if (remaining.compareTo(window.minusMinutes(1)) > 0) {
    // Chưa tới scheduling window an toàn; giữ trong job store dài hạn.
    keepScheduledInDatabase(jobId, dueAt);
} else {
    // Publish via outbox dispatcher, truyền dueAt tuyệt đối.
    enqueueDelayTopic(jobId, dueAt);
}
~~~

Phần `window.minusMinutes(1)` là **margin ví dụ**, không phải buffer chính thức. Khi deadline đúng mép 7/40 ngày, tính cả clock skew, retry network và việc broker có thể nhận message muộn; dùng **job store** thay vì gửi timestamp vượt phạm vi.

### 5.5. Hủy và đổi lịch: không hủy message đã gửi

Giả sử khách thanh toán lúc 10:25, timeout message vẫn được broker giữ tới 10:30. **Không cần, và cũng không thể theo cơ chế RocketMQ 5.x này, thu hồi message đã gửi**. Consumer khi nhận phải:

1. Load order theo `orderId` từ source of truth.
2. Kiểm tra `status=PENDING_PAYMENT`, `dueAt<=now`, `timeoutVersion` còn trùng.
3. Thực hiện **conditional update** trong database transaction.
4. Nếu order đã `PAID` hoặc version đã thay, **ACK no-op**.
5. Sau khi commit state, phát business event `OrderClosed` qua outbox.
6. Nếu DB lỗi transient, **không ACK success** để broker retry theo policy.

**Đừng để message tự quyết định trạng thái order chỉ bằng payload “cancel”.** Payload là lời yêu cầu **kiểm tra ở thời điểm due**, không phải sự thật hiện tại của database.

### 5.6. Các mode consumer và retry

RocketMQ 5.x cung cấp `PushConsumer` và `SimpleConsumer` với retry khác nhau:

- `PushConsumer`: nếu xử lý lỗi, trả `ConsumeResult.FAILURE` để broker retry theo **group configuration**; sau retry exhaustion có thể vào DLQ khi đã bật retention.
- `SimpleConsumer`: nhận message với **invisible duration**, gọi `ack` khi đã xử lý thành công; nếu không ACK, message có thể redeliver sau invisibility.
- Retry interval thực tế = **processing duration + retry wait + thời gian nằm Ready**, không chỉ cấu hình backoff.
- Retry policy nhằm xử lý **sự cố tiêu thụ bất thường**, không dùng làm workflow pacing.
- Dead-letter topic trong RocketMQ 5.x phải là **Normal hoặc FIFO** theo tài liệu; **không chọn Delay topic làm DLQ**. Không loop về origin topic.

## 6. SMQ (trước MNS): DelaySeconds và message visibility

**Simple Message Queue (SMQ)** đặt message ở trạng thái **Delayed** trong thời gian `DelaySeconds`, chưa thể nhận. Hết delay, message thành **Visible**; consumer nhận xong thì thành **Invisible** trong khoảng visibility timeout. Consumer phải **DeleteMessage theo ReceiptHandle** sau khi xử lý, nếu không message sẽ lại visible.

### 6.1. Queue-level vs message-level delay

Tài liệu **SMQ Delayed messages (11/03/2026)**:

| Trường | Scope | Range | Ý nghĩa |
|---|---|---:|---|
| `DelaySeconds` khi tạo queue | Mọi messages khi không có override | **0–604.800 s** | Default delay |
| `DelaySeconds` khi gửi message | Một message cụ thể | **0–604.800 s** | Nếu **>0**, override queue delay |
| Queue retention | Queue messages | **Tối đa 7 ngày** | Message có thể hết hạn trước khi xử lý nếu quá lâu |
| Visibility timeout | Message đã được consumer nhận | Xem queue/API limits bản đang dùng | Không phải delivery delay |
| NumberOfMessagesDelayed | CloudMonitor metric | Count | Số messages đang chờ delay |

**Quy tắc dễ nhầm:** khi message-level `DelaySeconds` **lớn hơn 0**, nó ghi đè queue delay. Khi message-level bằng **0 hoặc không truyền**, nếu queue delay >0 thì **queue delay được áp dụng**. Không gửi `0` rồi tưởng chắc chắn bypass default delay; nếu muốn immediate, thiết kế queue khác hoặc đọc rõ API/queue configuration.

### 6.2. Lifecycle

~~~mermaid
stateDiagram-v2
  [*] --> Delayed: SendMessage DelaySeconds>0
  Delayed --> Visible: Delay elapsed
  Visible --> Invisible: ReceiveMessage
  Invisible --> Deleted: DeleteMessage(ReceiptHandle)
  Invisible --> Visible: VisibilityTimeout expired
  Visible --> Expired: MessageRetentionPeriod expired
  Expired --> [*]
  Deleted --> [*]
~~~

**Visibility timeout không phải retry backoff thuần túy**. Nó là lease làm message tạm biến mất trong thời gian consumer xử lý. Nếu job mất 60 giây nhưng visibility timeout chỉ 30 giây, worker thứ hai có thể nhận message trong khi worker đầu **vẫn đang chạy** → nguy cơ double execution. Có thể dùng `ChangeMessageVisibility` để gia hạn trước expiry theo API nhưng cần limit/graceful shutdown và vẫn phải idempotent.

### 6.3. Pseudocode xử lý SMQ an toàn

~~~text
receive queue (long polling)
for each received message:
  parse and validate event schema, taskId, dueAt, version
  begin business transaction
    check idempotency and current job state
    if stale/canceled/not yet due: ACK no-op or reschedule as designed
    else apply conditional state transition and persist result
  commit
  DeleteMessage(receiptHandle)   # chỉ sau commit
on transient DB failure:
  do NOT delete; handle visibility/retry policy
on poison message:
  move to DLQ/quarantine using governed procedure, then ACK per policy
~~~

Nếu consumer commit business transaction thành công nhưng **DeleteMessage timeout**, message có thể xuất hiện lại. Chỉ có **idempotent business transaction** mới ngăn tác dụng phụ lặp; broker không thể bảo đảm một lần gọi business effect tuyệt đối.

### 6.4. Retention và time window

SMQ queue message retention tối đa **7 ngày**. Đừng chọn `DelaySeconds=604800` rồi cho rằng sẽ còn thêm bảy ngày đảm bảo xử lý sau dueAt. Trước production kiểm tra **cách retention được tính từ enqueue/delivery**, thiết kế margin, monitor message expiry và không để quan trọng nghiệp vụ phụ thuộc message gần chạm limit.

## 7. RabbitMQ: native delay, plugin-style và TTL/DLX

**ApsaraMQ for RabbitMQ** năm 2026 hỗ trợ **native delayed messages** qua header `delay` tính bằng milliseconds, đồng thời tương thích **`x-delayed-message` exchange** theo plugin-style và giải pháp TTL + Dead-Letter Exchange (DLX). Tài liệu **Delayed messages (11/03/2026)** khuyến nghị native delay cho thiết kế mới vì **tránh head-of-line blocking**.

### 7.1. Bốn phương án

| Cách | Thiết lập | Hạn chế |
|---|---|---|
| **Native delay (Alibaba)** | Header `delay` trên message, broker giữ tới lúc ready | Giới hạn delay theo instance type, header/API semantics |
| **`x-delayed-message` exchange** | Declare exchange kiểu `x-delayed-message`, set `x-delay` | Hợp với code RabbitMQ plugin-style cũ |
| **Queue-level TTL + DLX** | Queue `x-message-ttl`, dead-letter exchange | Các message cùng TTL; head-of-line |
| **Message-level TTL + DLX** | Message `expiration`, queue DLX | TTL từng message, vẫn có head-of-line |

**Không dạy rằng RabbitMQ trên Alibaba luôn phải cài plugin trên broker**: ApsaraMQ managed hỗ trợ chế độ tương thích mà không yêu cầu người dùng tự cài plugin theo tài liệu 2026.

### 7.2. Native delay: thận trọng với giá trị vượt max

- Header `delay` là **non-negative integer milliseconds**.
- Nếu delay **vượt maximum theo instance type**, tài liệu nêu message có thể được **giao ngay như message thường**.
- **Không suy ra max RabbitMQ delay bằng RocketMQ 7/40 ngày**. Kiểm tra **Cluster limits** của đúng RabbitMQ edition.
- Client nên dùng **`basic.consume` push mode** thay vì `basic.get` pull mode khi muốn nhận gần thời điểm ready: tài liệu mô tả pull có thể truy cập node khác và nhận trễ hơn.

### 7.3. Java AMQP message (hướng dẫn minh họa)

~~~java
// Dành cho RabbitMQ Java Client và ApsaraMQ for RabbitMQ LAB.
// exchange, routingKey, channel, properties được tạo từ setup bảo mật riêng.
Map<String, Object> headers = new HashMap<>();
headers.put("delay", 30 * 60 * 1000); // native 30-minute delay, millis

AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .headers(headers)
        .deliveryMode(2)
        .messageId("order-timeout:" + orderId + ":" + version)
        .build();

channel.basicPublish("orders-exchange", "orders.timeout",
        props, jsonPayloadBytes);
// Phải xử lý publisher confirms, reconnect, outbox theo architecture.
~~~

Không có một exchange/queue nào tự xuất hiện từ snippet này. Trong lab cần khai báo topology, vhost, routing, RAM/AMQP credentials và xác nhận header `delay` được instance hỗ trợ. `deliveryMode=2`/publisher confirms không thay cho validation nghiệp vụ hoặc backup.

### 7.4. Plugin-style x-delay

~~~java
// Chỉ dành cho Exchange đã được khai báo kiểu x-delayed-message.
Map<String, Object> args = new HashMap<>();
args.put("x-delayed-type", "direct");
channel.exchangeDeclare("orders-delayed-exchange",
        "x-delayed-message", true, false, args);

Map<String, Object> headers = new HashMap<>();
headers.put("x-delay", 30 * 60 * 1000);
AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder().headers(headers).build();

channel.basicPublish("orders-delayed-exchange",
        "orders.timeout", props, jsonPayloadBytes);
~~~

Không **trộn header native `delay` và plugin `x-delay` trên cùng message** trừ khi tài liệu phiên bản đang dùng giải thích precedence. Chọn một cơ chế rõ ràng và test ngay trên instance.

### 7.5. TTL + DLX và head-of-line blocking

~~~mermaid
flowchart LR
  P["Producer"] --> DELAYQ["delay.queue: x-message-ttl"]
  DELAYQ -->|"TTL expired"| DLX["dead-letter exchange"]
  DLX --> WORK["orders.timeout.work.queue"]
  WORK --> C["Idempotent consumer"]
~~~

Một message A có TTL **1 giờ**, message B được enqueue sau đó TTL **5 phút**. Nếu queue/process expiration FIFO/head-of-line, B có thể **không được chuyển đúng sau 5 phút** vì nằm sau A. Do vậy TTL/DLX **không phải scheduler chính xác** cho các delay durations khác nhau.

### 7.6. TTL và delay khác nhau

Tài liệu **RabbitMQ Message TTL** cho delayed messages nêu:

\[
TTL_{\mathrm{actual}}=\min(TTL_{\mathrm{message}},TTL_{\mathrm{queue}})+\mathrm{delay}
\]

khi có cả hai TTL values; xem rules khi một giá trị không thiết lập. Đừng nhầm **TTL** (thời gian được phép tồn tại ở queue) với **delay** (khoảng thời gian chờ bắt đầu xử lý). RabbitMQ FAQ tháng 10/2026 ghi nhận **retention tối đa 3 ngày** trong phạm vi sản phẩm được mô tả; kiểm tra instance-specific semantics của TTL và DLQ trước khi chọn delay/retention dài.

**DLX** nhận messages khi NACK/reject không requeue, retry exhaustion hoặc TTL expiration theo cấu hình. Không tạo vòng `DLQ → original queue → DLQ` vô hạn; RabbitMQ có giới hạn dead-letter routing và loop protections.

## 8. EventBridge: tạo sự kiện định kỳ và route tới nhiều đích

Với **EventBridge**, một **custom event source kiểu Time Trigger** tạo sự kiện theo `Fixed Period` hoặc `Custom Cron`; event rule **lọc/chuyển đổi/routing** tới FC, RocketMQ, SMQ, HTTP và các target được hỗ trợ.

Tài liệu **Time-triggered custom event source (17/07/2026)**:

- Truy cập EventBridge Console → **Event Buses** → chọn **Custom Event Bus**.
- Vào **Event Sources → Add Event Source**, provider **Time Trigger**.
- Chọn `Fixed Period` hoặc `Custom Cron`.
- Cron có **6 trường**: `Second Minute Hour Day-of-month Month Day-of-week`.
- **Cron Execution Time Zone** có mặc định **UTC**.
- Sau đó tạo **event rule** và targets; một rule hỗ trợ **tối đa 5 targets**, tất cả cùng region theo docs event rules 2026.

### 8.1. Cron và timezone

| Cron EventBridge (6 fields) | Ý nghĩa |
|---|---|
| `0 0 * * * *` | Mỗi giờ đúng phút 00 giây 00 |
| `*/10 * * * * *` | Mỗi 10 giây |
| `0 0 6,19 * * *` | 06:00 và 19:00 mỗi ngày theo timezone đã chọn |
| `0 0 9 * * 1-5` | 09:00 thứ Hai–thứ Sáu theo timezone đã chọn |

**Lưu ý:** cron format ở EventBridge khác cú pháp cron 5 fields của nhiều hệ Linux. Đừng copy `0 9 * * *` vào một form yêu cầu 6 fields, và không dùng cron trong nước có DST khi chưa có test ngày chuyển giờ.

### 8.2. EventBridge không phải per-order cancelable timer database

Một recurring custom source tạo events định kỳ; nó không tự lưu **100.000 lịch hẹn khác nhau** của từng order. Nếu mục tiêu là “mỗi 5 phút kiểm tra các jobs đã đến hạn”, EventBridge có thể đánh thức **dispatcher** đọc RDS bằng index `(status, due_at)` và publish messages. Nhưng chính database mới giữ **source of truth về deadline/cancel/version**.

### 8.3. EventBridge failures và DLQ

EventBridge routing có retry/failure policies theo event targets; cần cấu hình **dead-letter** và retry phù hợp. Không trộn **event trigger retry** với **consumer retry** sau khi message đã vào RocketMQ: đó là hai nguồn duplicate khác nhau. Một event có thể route tới nhiều targets, không tạo transaction ACID bao trùm mọi target; phải thiết kế idempotency ở từng target.

## 9. Function Compute: recurring time trigger vs delayed async invoke

### 9.1. FC Time Trigger

Theo tài liệu **Function Compute — Time triggers (19/03/2026)**:

- **Interval**: chạy mỗi n phút.
- **Select Custom Time**: chọn timezone và ngày/giờ.
- **Custom Cron**: nhập cron expression; mặc định **UTC**.
- Có thể cấu hình `CRON_TZ` cho timezone được FC hỗ trợ.
- Trigger payload/custom message giới hạn **128 KiB** trong mô hình được tài liệu mô tả.
- Cần chọn **function version/alias** để kiểm soát deployment khi schedule chạy.

Ví dụ **09:00 mỗi ngày tại Việt Nam**, nếu dùng UTC cron thay vì IANA zone:

~~~text
# 09:00 Asia/Ho_Chi_Minh (UTC+7) = 02:00 UTC.
# FC cron expression in UTC, 6 fields:
0 0 2 * * *

# Với timezone khác có DST, cân nhắc CRON_TZ
# theo vùng/cron behavior mà Console hỗ trợ, kiểm tra trước production.
~~~

**Không viết cron 09:00 UTC rồi bảo đó là 09:00 Việt Nam.** Nếu dùng timezone khác `Asia/Ho_Chi_Minh` với DST, phải định nghĩa chính sách skip/duplicate.

### 9.2. FC asynchronous delayed invocation

Tài liệu **FC Asynchronous invocation (2026)** có header `x-fc-async-delay` để trì hoãn thực thi **(0, 3600) giây**. Có thể dùng cho một lần chạy function ngắn hạn không cần qua MQ, nhưng:

- Chỉ hoạt động trong **asynchronous invocation** tương ứng.
- Không thay thế hàng triệu lịch sử dài ngày hoặc cron recurrence.
- Invocation retry và maximum message lifetime có cấu hình riêng.
- Async accepted/HTTP response không đồng nghĩa business task hoàn tất.
- Function execution có thể bị retry; cần idempotency/consistency check.

### 9.3. Đừng nhầm interval trigger với FC async retry

FC time trigger **tạo invocation theo lịch**, còn FC async invocation **xử lý một event đã nhận** và có retry/failure destination. Nếu chức năng đồng bộ theo giờ chạy lỗi và hệ gửi lại, phải kiểm tra **runId/window** để không tính doanh thu hai lần.

## 10. CloudFlow: workflow theo lịch và Wait state có giới hạn

**CloudFlow** (Serverless Workflow) cho phép workflow nhiều bước, branching, retries và orchestration. Nó hỗ trợ **time-based scheduling** qua EventBridge cho workflow recurring. Ngoài ra có `Wait` state để tạm dừng **ngắn** giữa các states.

Theo tài liệu **CloudFlow Wait (11/03/2026)**:

| Mode | `Wait.Seconds` hợp lệ |
|---|---:|
| **Standard** | **1–300 giây** |
| **Express** | **1–20 giây** |

**Không dùng một Wait 30 phút** rồi kỳ vọng hợp lệ trong mode có max 300s. Muốn workflow chờ hàng giờ/ngày, thiết kế schedule/event callback phù hợp thay vì cố kéo dài Wait, và kiểm tra giới hạn execution theo workflow type.

### 10.1. State machine Wait minh họa

~~~yaml
# CloudFlow Standard-mode pseudoconfiguration theo tài liệu;
# chỉ minh họa 12 giây chờ trong workflow LAB.
Type: StateMachine
Name: demo-short-wait
SpecVersion: v1
StartAt: Wait1
States:
  - Type: Wait
    Name: Wait1
    Seconds: 12
    End: true
~~~

Workflow **không tự biết order đã thanh toán** chỉ vì Wait kết thúc; cần bước kiểm tra state và thực thi conditional transition.

### 10.2. Chọn CloudFlow đúng mục đích

Nếu nghiệp vụ gồm các bước **reserve inventory → call payment → wait 10s → reconcile → compensate**, workflow có thể làm orchestration tốt. Nếu chỉ cần đóng 1 triệu đơn sau 30 phút, RocketMQ/SMQ + consumer idempotent có thể đơn giản/tiết kiệm hơn việc tạo workflow instance cho từng order; phải so quota/TCO thực tế.

## 11. Kiến trúc chuẩn: order timeout 30 phút

### 11.1. Business rule

- Order trạng thái `PENDING_PAYMENT` khi tạo.
- `due_at_utc = created_at_utc + 30 phút`; lưu ở RDS cùng order.
- User trả tiền trước due → order chuyển `PAID`.
- Đến due, worker chỉ chuyển `PENDING_PAYMENT → EXPIRED` nếu bản ghi hiện tại vẫn đủ điều kiện.
- Trả tồn kho qua **outbox event** `OrderExpired` và handler idempotent.
- Nếu payment callback và timeout race, quyết định theo **transaction/lock/business rule**, không theo thứ tự delivery messages.

### 11.2. Đường dữ liệu và ownership

~~~mermaid
flowchart LR
  USER["Buyer / Checkout API"] --> API["Spring Boot on ECS / SAE / ACK"]
  API -->|"Order + outbox in same TX"| DB["RDS MySQL source of truth"]
  DB --> OUT["Outbox poller / CDC"]
  OUT -->|"Delay message for dueAt"| MQ["ApsaraMQ RocketMQ Delay topic"]
  MQ --> C["Timeout consumer"]
  C -->|"Read status/version, conditional TX"| DB
  DB --> EVENTS["Outbox: OrderExpired / OrderPaid"]
  EVENTS --> STOCK["Inventory release handler"]
  EVENTS --> NOTIFY["Notification handler"]
  C --> OBS["CloudMonitor / SLS / traces"]
  OUT --> OBS
~~~

**Không gửi message sau `INSERT order` như một side effect không được bảo vệ**:

- DB commit thành công nhưng broker send thất bại → order không có timeout trigger.
- Broker send thành công nhưng DB rollback → timeout message trỏ order không tồn tại.
- Producer retry sau timeout ACK không rõ → tạo duplicate messages.
- Clock skew/timestamp ngoài window → message chạy ngay.

Giải pháp: **transactional outbox** lưu `order` và `outbox` trong cùng RDS transaction; dispatcher publish retries; consumer idempotent validate lại source.

## 12. Transactional outbox: không mất lịch vì lỗi giữa DB và MQ

### 12.1. Trạng thái nên lưu

~~~text
orders
  id
  status               PENDING_PAYMENT / PAID / EXPIRED / CANCELED
  version
  created_at_utc
  expires_at_utc
  payment_ref

scheduled_jobs
  job_id                business-unique identifier
  order_id
  generation            increment when rescheduled or canceled
  due_at_utc
  state                 SCHEDULED / DISPATCHED / DONE / CANCELED
  last_dispatched_at
  last_error
  updated_at_utc

outbox
  event_id              unique
  aggregate_id
  event_type            SCHEDULE_ORDER_TIMEOUT
  payload_json          only references/version, not PII
  desired_delivery_at
  published_at
  publish_attempts
~~~

Thực tế có thể **gộp scheduled_jobs và outbox** hoặc dùng job table làm queue scheduler; không bắt buộc ba bảng cho mọi ứng dụng. Tách khái niệm giúp minh họa **deadline source**, **delivery attempt** và **business processing state**.

### 12.2. Hai write trong một transaction

~~~sql
-- MySQL lab schema minh họa, CHỈ DÙNG TRONG DATABASE TEST.
-- Các bảng/indices được giả định đã tồn tại.
START TRANSACTION;

INSERT INTO orders
  (id, status, version, created_at_utc, expires_at_utc)
VALUES
  ('order-demo-001', 'PENDING_PAYMENT', 1,
   UTC_TIMESTAMP(3), DATE_ADD(UTC_TIMESTAMP(3), INTERVAL 30 MINUTE));

INSERT INTO outbox
  (event_id, aggregate_id, event_type, payload_json, desired_delivery_at)
VALUES
  ('evt-order-demo-001-timeout-v1', 'order-demo-001',
   'SCHEDULE_ORDER_TIMEOUT', '{"orderId":"order-demo-001","generation":1}',
   (SELECT expires_at_utc FROM orders WHERE id='order-demo-001'));

COMMIT;
~~~

Mẫu DML chỉ để hiểu tính atomic; **không chạy trên production**, không sử dụng client-generated ID trùng hoặc user PII trong payload. Trên hệ thật cần constraints/indexes, isolation, retries, outbox batching và rõ ràng về timezone/clock source. `UTC_TIMESTAMP(3)` được gọi hai lần có thể tạo chênh vài mili giây; trong production tốt hơn tạo một `createdAt` và `dueAt` xác định rồi dùng nhất quán.

### 12.3. Dispatcher xử lý outbox

1. Đọc outbox chưa published, có `desired_delivery_at`.
2. Kiểm tra `dueAt` và **broker window 7/40 ngày theo edition**.
3. Nếu ngoài window, giữ `SCHEDULED` và dùng dispatcher gần ngày due (lookahead).
4. Nếu trong window, gửi message có `eventId/orderId/generation/dueAt`.
5. Nhận **broker ACK** và ghi published status.
6. Nếu ghi published status thất bại sau ACK, dispatcher sẽ gửi lại → **duplicate**, nên consumer cần idempotent.
7. Có worker leader lease/`SKIP LOCKED` tương thích version để tránh nhiều dispatchers cùng claim job; không dựa vào worker singleton vĩnh viễn.
8. Có reconciliation scan tìm **missed/outstanding jobs**, không phụ thuộc broker là nguồn tồn tại duy nhất.

**Outbox đảm bảo event intent được commit cùng dữ liệu nghiệp vụ**, nhưng không tự cho exactly-once end-to-end. Cần dedup ở consumer và cả downstream payment/inventory side effects.

## 13. Consumer đúng nghiệp vụ: đóng đơn bằng conditional transition

### 13.1. Không xem broker message là quyền “bắt buộc đóng”

Nếu một message `OrderTimeoutCheck` đến sau 30 phút, consumer **phải đọc tình trạng order mới nhất** từ RDS. Những trạng thái có thể gặp:

| Trạng thái DB khi consume | Hành động |
|---|---|
| `PENDING_PAYMENT` và `now>=expiresAt`, đúng `generation` | Có thể chuyển sang trạng thái chờ đóng/đóng theo business rules |
| `PAID` | **ACK no-op**, không hoàn tiền hoặc giải phóng inventory |
| `EXPIRED` | **ACK no-op**, đã xử lý |
| `CANCELED` | **ACK no-op**, user đã hủy |
| `PENDING_PAYMENT` nhưng `now<expiresAt` | Message sớm, không đóng; lập lịch lại hoặc giữ record xử lý sau |
| Version/generation không còn đúng | **ACK no-op**, timer đã bị thay/cancel |
| Database tạm lỗi | Không giả ACK success; retry theo policy |
| Payment gateway trả trạng thái chưa rõ | **Reconcile** hoặc giữ trạng thái intermediate; không quyết định thiếu dữ kiện |

**Khi payment callback bị trễ**, trạng thái DB `PENDING_PAYMENT` không luôn phản ánh thanh toán đã hoàn tất ở cổng ngoài. Luồng chuẩn cần có `payment_attempt_id`, `paid_at`/provider settlement data và **chính sách chấp nhận thanh toán tại deadline**. Tránh quyết định huỷ đơn chỉ bằng thứ tự message đến consumer.

### 13.2. Conditional SQL

~~~sql
-- RDS MySQL: DML minh họa cho DATABASE LAB có sẵn schema/indices.
-- Chỉ 1 row có thể chuyển khi hết hạn và chưa được trả tiền.
UPDATE orders
SET status = 'EXPIRED',
    version = version + 1
WHERE id = 'order-demo-001'
  AND status = 'PENDING_PAYMENT'
  AND expires_at_utc <= UTC_TIMESTAMP(3)
  AND version = 1;
-- Kiểm tra affected_rows = 1 -> transition thành công.
-- affected_rows = 0 -> đọc lại trạng thái, quyết định ACK no-op hoặc retry.
~~~

Một câu `UPDATE ... WHERE` có điều kiện có thể ngăn hai timeout consumers cùng chuyển trạng thái, **nếu** transaction/row isolation và schema đúng. Nhưng không đủ để bảo đảm **inventory release** cũng diễn ra đúng một lần. Do vậy insert `OrderExpired` event vào outbox **trong cùng transaction** với transition; downstream inventory handler cũng phải idempotent.

### 13.3. Không ACK trước khi transaction hoàn tất

~~~mermaid
sequenceDiagram
  participant MQ as RocketMQ / SMQ
  participant C as Timeout consumer
  participant DB as RDS
  MQ->>C: Deliver timer event
  C->>DB: Begin transaction + check current state
  alt Still pending and due
    C->>DB: Conditional UPDATE and INSERT outbox
    DB-->>C: Commit succeeds
    C-->>MQ: ACK success
  else Already paid/canceled/stale generation
    DB-->>C: No-op, no mutation
    C-->>MQ: ACK success
  else DB connection fails
    DB-->>C: Error
    C-->>MQ: Failure / no ACK, allow retry
  end
~~~

**Kịch bản điển hình:** DB commit xong, process crash trước ACK → broker giao lại. Consumer thấy order `EXPIRED` và ACK no-op; **không release stock lần hai**. Đây là cách thực tế để đạt **effectively-once business outcome** trong môi trường có at-least-once delivery.

### 13.4. Xử lý payment cạnh tranh với timeout

Giả sử payment callback và timeout check cùng bắt đầu lúc 10:30. Cần định nghĩa **business cutoff**:

- Nếu thanh toán **được provider xác nhận và merchant chấp nhận trước `expiresAt`**, order phải được bảo lưu theo chính sách.
- Nếu provider xác nhận sau `expiresAt`, có thể **refund/reconcile**, không tự động đánh dấu `PAID` trên order đã `EXPIRED`.
- Nếu trạng thái chưa rõ, dùng **`PAYMENT_RECONCILING`** hoặc state tương ứng thay vì chốt một chiều quá sớm.
- Dùng **unique paymentAttemptId**, outbox events và transaction/locking rules có thể chứng minh.
- Test cả trường hợp “payment thành công nhưng callback bị chậm” — lỗi nhiều hệ timeout bỏ sót.

**Không coi thông điệp timeout là nguồn thời gian thanh toán chuẩn.** Nghiệp vụ phải chọn rõ system-of-record cho payment và thứ tự state transitions có thể kiểm chứng.

## 14. Idempotency key, generation token và thay đổi lịch

### 14.1. Thế nào là hủy timer logic?

User đổi thời gian hẹn từ 15:00 sang 17:00 sau khi message 15:00 đã gửi. RocketMQ không hỗ trợ revoke/reschedule. Giải pháp:

1. Trong DB, tăng `schedule_generation` từ 7 lên 8.
2. Lưu `due_at_utc` mới, giữ trạng thái `SCHEDULED`.
3. Ghi outbox message mới với `generation=8`.
4. Đến 15:00, consumer nhận message `generation=7` → thấy DB hiện là 8 → **ACK no-op**.
5. Đến 17:00, consumer nhận `generation=8` → validate và thực thi.

~~~mermaid
sequenceDiagram
  participant U as User
  participant DB as Schedule DB
  participant B as Broker
  participant C as Consumer
  U->>DB: Reschedule 15:00 -> 17:00
  DB->>DB: Increment generation 7 -> 8
  DB->>B: Publish new timer generation=8
  B->>C: Old timer generation=7 at 15:00
  C->>DB: Read active generation=8
  C-->>B: ACK old no-op
  B->>C: New timer generation=8 at 17:00
  C->>DB: Conditional execute if due and status active
  C-->>B: ACK success
~~~

**Generation check phải nằm trong transaction** quyết định state change, không chỉ SELECT trước rồi UPDATE không điều kiện: hai workers có thể đọc cùng version rồi cùng thực thi.

### 14.2. Idempotency cho side effects

| Side effect | Business key gợi ý | Điều kiện duy nhất |
|---|---|---|
| Đóng order | `orderId + timeoutGeneration` | Transition từ pending duy nhất |
| Gửi email reminder | `reminderId + generation + channel` | Bảng delivery ledger/unique constraint |
| Thu tiền | `paymentAttemptId` | Cổng payment hỗ trợ idempotency, ledger |
| Giải phóng tồn kho | `reservationId + releaseEventType` | Unique release operation / atomic state |
| Tạo báo cáo ngày | `reportName + businessDate + version` | Upsert/atomic replace output |
| Xử lý DLQ re-drive | `eventId + recoveryAttempt` | Record recovery không lặp business effect |

**Message ID của MQ không phải business idempotency key**: producer có thể gửi cùng một nghiệp vụ hai lần với hai IDs khác nhau. Nên tạo business key ngay lúc transaction, dùng unique index để bảo đảm effect.

### 14.3. Ví dụ SQL ledger idempotent

~~~sql
-- MySQL trên LAB. Pseudocode quy trình trong 1 transaction.
-- Các bảng và unique indexes được tạo từ trước.
START TRANSACTION;

-- claim effect nếu chưa từng xử lý (UNIQUE trên effect_key).
INSERT INTO processed_effects(effect_key, processed_at_utc)
VALUES ('order-demo-001:expire:v1', UTC_TIMESTAMP(3));

-- Chỉ nếu INSERT thành công mới apply business transition/outbox.
-- Nếu duplicate key thì rollback/no-op rồi ACK.
-- Nếu bước business khác fail, rollback cả ledger.
-- ... UPDATE orders ... INSERT INTO outbox ...

COMMIT;
~~~

Trong ứng dụng thật phải xử lý **duplicate-key exception** riêng với lỗi kết nối hay deadlock. Nếu transaction rollback, idempotency ledger cũng rollback để message còn retry được.

## 15. Lịch xa hơn scheduling window: DB scheduler + lookahead dispatcher

Một lời nhắc gia hạn **90 ngày sau** vượt giới hạn RocketMQ 7/40 ngày, SMQ 7 ngày và thường không phù hợp RabbitMQ native delay nếu edition/limit không đáp ứng. Không nên ép tạo hàng chuỗi 7-day delayed messages mà **không có job state** để quản trị.

### 15.1. Kiến trúc hai tầng

~~~mermaid
flowchart TD
  APP["App creates reminder due in 90 days"] --> DB["RDS scheduled_jobs: dueAt UTC + generation"]
  EB["EventBridge cron every 5 min"] --> DISP["Dispatcher on FC / SAE / ECS"]
  DB --> DISP
  DISP --> RANGE{"dueAt within broker scheduling window?"}
  RANGE -->|"No"| DB
  RANGE -->|"Yes"| MQ["RocketMQ Delay topic or SMQ"]
  MQ --> C["Consumer when eligible"]
  C --> VALID["DB latest state check + idempotency"]
  VALID --> EXEC["Email / workflow action"]
~~~

**Database là nguồn lịch bền vững**, EventBridge/FC timer là tín hiệu “wake up” định kỳ, còn MQ giúp phân phối workload gần deadline. Nếu broker outage, dispatcher retry; nếu Cron trigger thất bại 1 giờ, lần sau vẫn tìm được jobs chưa dispatch. Không để toàn bộ nghĩa vụ của 90 ngày nằm trong một process memory timer.

### 15.2. SQL dùng index để lấy jobs

~~~sql
-- RDS MySQL: SELECT minh họa trên bảng test.
-- Index nên hỗ trợ (state, due_at_utc), có thể thêm dispatch deadline.
SELECT job_id, generation, due_at_utc
FROM scheduled_jobs
WHERE state = 'SCHEDULED'
  AND due_at_utc <= DATE_ADD(UTC_TIMESTAMP(3), INTERVAL 6 DAY)
ORDER BY due_at_utc
LIMIT 500;
~~~

**Sáu ngày** là lookahead ví dụ dưới max 7 ngày, để có margin cho clock skew, retries, queue buildup và outage. Với broker 40 ngày, có thể chọn horizon khác. Tuy nhiên một job dueAt **đã quá hạn** cần được **xử lý ngay** qua checker, không gửi timestamp trong quá khứ khiến broker tự deliver không kiểm soát.

### 15.3. Multi-dispatcher concurrency

- Dùng **row lease/claim** hoặc `SELECT ... FOR UPDATE SKIP LOCKED` khi RDS engine/version hỗ trợ, không để workers claim cùng job tùy ý.
- Lưu **lease_until**, retry count, producer ACK và correlation ID.
- Lease hết hạn cho phép worker khác pick lại; có thể tạo duplicate publish.
- Dựa **outbox + unique generation key** để consumer chịu duplicate.
- Khi dispatcher crash sau publish trước DB update, lần sau gửi lại nhưng không làm business effect lặp.
- Quét **SCHEDULED đã đến hạn nhưng chưa published** để phát hiện missed timers.
- Throttle dispatcher theo **MQ capacity/consumer throughput**, có alert khi due backlog lớn.

### 15.4. Những trường hợp không nên dùng DB polling

Nếu có 50 triệu jobs với deadline rất phân tán, quét toàn bảng mỗi 5 giây là anti-pattern. Phải dùng **indexed range scans**, partition jobs theo due bucket/status hoặc database scheduler chuyên dụng nếu công cụ yêu cầu. SQL index + capped batch giúp tránh `SELECT * FROM scheduled_jobs WHERE due_at <= NOW()` full scan.

## 16. Time-based workflows có DST và lịch nghiệp vụ

### 16.1. One-off local-time reminder

Một bệnh viện đặt lịch 09:00 ở múi giờ địa phương:

1. Lưu `appointment_local_date/time` và `timezone=Asia/Ho_Chi_Minh`.
2. Convert sang **Instant UTC** khi tạo lịch.
3. Lưu `appointmentId, generation, dueAtUtc`.
4. Khi khách đổi lịch, tăng generation; không xóa DB history.
5. Khi due, kiểm tra lịch hiện còn active và giờ UTC tương ứng.
6. Nếu giờ không tồn tại/lặp do DST (tại quốc gia khác), hiển thị lựa chọn rõ và ghi quyết định offset.
7. Gửi bằng idempotency key, ghi delivery log.

### 16.2. Recurring schedule không mặc định có lịch sử

Cron `0 0 2 * * *` chạy mỗi ngày 02:00 UTC. Khi function downtime 3 ngày, scheduler **không nhất thiết tự “backfill” ba business dates** theo cách ứng dụng mong đợi. Với báo cáo tài chính:

- Bảng `report_runs` lưu từng **businessDate` cần xử lý.
- Khi cron chạy, dispatcher tìm những dates **chưa DONE** và xử lý.
- Unique key `(report_type, business_date, version)` tránh chạy trùng tác dụng.
- Watermark/source completeness trước khi publish report.
- Retry/backfill trong ngân sách, không đưa tất cả dates vào queue cùng lúc.
- User yêu cầu “chạy lại tháng 10” cần workflow riêng, không chỉnh cron production.

### 16.3. Quy tắc overlap

Một job scheduled mỗi 5 phút nhưng mất 8 phút xử lý có thể có **hai invocations đồng thời**. Phải quyết định:

- **Skip if running:** bỏ tick mới, phù hợp khi việc có thể quét lại.
- **Queue next:** xếp hàng một lần, nhưng tránh backlog không giới hạn.
- **Allow concurrency:** chỉ nếu tasks độc lập/idempotent theo `runId`.
- **Singleton lease + fencing:** chỉ một active leader; worker cũ sau lease expiry không được commit.

**Tạo cron không tự tạo distributed lock.** Với report và cleanup có side effects, cần lease/unique run state ở data store.

## 17. Retry, backoff, poison messages và dead-letter

### 17.1. Phân biệt lỗi có thể phục hồi

| Lỗi | Cách xử lý |
|---|---|
| RDS connection timeout tạm thời | Retry với backoff/jitter, giữ event |
| HTTP 429 từ Email/SMS gateway | Throttle/slow down consumer, retry có kiểm soát |
| Thông tin order không hợp lệ | **Poison message**, không retry vô hạn |
| Order đã PAID/CANCELED | **No-op success**; không là lỗi retry |
| Payment state chưa rõ | Reconcile, hoặc delay kiểm tra business riêng |
| Publish event trùng | Idempotency ledger |
| Clock quá lệch | Dừng/pause dispatcher và alert, sửa đồng hồ |
| MQ permission denied | Infrastructure incident, DLQ/failure path, không lặp gửi vô hạn |
| Schema version mới/không hỗ trợ | Quarantine, kiểm tra compatibility |
| Message dueAt trong quá khứ | Kiểm tra policy và source of truth, không blind execute |

### 17.2. Retry backoff không phải scheduler nghiệp vụ

**Exponential backoff**:

\[
d_n=\min(d_{\max},d_0\cdot2^n)+jitter
\]

Trong đó `n` là số lần retry, `d_0` delay cơ sở, `d_max` trần delay. Ví dụ `d_0=1s`, `d_max=60s`, jitter ngẫu nhiên hạn chế nhiều consumers retry đồng loạt. Đó là **ứng xử khi dependency lỗi**, không thay `dueAt=createdAt+30min`.

RocketMQ 5.x `PushConsumer` dùng retry intervals theo group/SDK; `SimpleConsumer` dựa invisible duration. RabbitMQ có retry/DLX policies và EventBridge có retry delivery riêng. **Đừng hardcode một policy “16 retries = đúng 16 phút”** cho mọi sản phẩm.

### 17.3. Dead-letter queue/topic

~~~mermaid
flowchart LR
  MQ["Scheduled/normal message"] --> C["Consumer"]
  C -->|"Transient failure"| RT["Retry policy"]
  RT --> C
  C -->|"Permanent/schema error"| DLQ["DLQ / quarantine"]
  RT -->|"Attempts exhausted"| DLQ
  DLQ --> A["Ops triage + runbook"]
  A -->|"Approved replay"| REPLAY["Controlled re-drive"]
  REPLAY --> C
~~~

**Quy tắc DLQ:** lưu `eventId, taskId, dueAt, generation, errorCode, attempts, firstFailure, lastFailure` và correlation/trace IDs, không nhất thiết lưu raw PII. Chỉ replay sau khi sửa nguyên nhân và xác nhận **business state vẫn hợp lệ**. Khi re-drive 100.000 messages cùng lúc, phải **rate limit** và kiểm soát duplicate effects.

### 17.4. RocketMQ 5.x DLQ type

Theo tài liệu 2026, **dead-letter topic** phải là **Normal hoặc FIFO**, không thể chọn **Delay/Transaction topic** làm đích DLQ. **Không dùng origin topic** để tự chuyển dead letters trở lại; có nguy cơ retry loop/avalanche, một số cấu hình sẽ discard.

### 17.5. RabbitMQ DLX

RabbitMQ DLX xử lý NACK/reject `requeue=false`, TTL expiration và retry exhaustion theo chính sách. DLX routing cần same `vhost`, exchange/queue binding hợp lệ; nếu thiếu DLX, messages exhausted/expired có thể **bị discard**. Audit dead-letter count và path, đừng mặc định luôn lưu mãi.

## 18. Message schema cho delayed jobs

Một event nên chứa **reference + expected deadline + version**, tránh sao chép toàn bộ hồ sơ khách hàng trong message storage:

~~~json
{
  "schemaVersion": 1,
  "eventType": "OrderTimeoutCheck",
  "eventId": "evt-order-demo-001-v1",
  "taskId": "order-timeout:order-demo-001",
  "aggregateId": "order-demo-001",
  "generation": 1,
  "dueAtUtc": "2026-11-29T03:30:00Z",
  "issuedAtUtc": "2026-11-29T03:00:00Z",
  "traceId": "trace-demo-001"
}
~~~

Đây là **hợp đồng ứng dụng giả lập**, không phải schema RocketMQ/SMQ có sẵn.

### 18.1. Fields và invariant

| Field | Mục đích |
|---|---|
| `schemaVersion` | Consumer parse khi message cũ tồn tại nhiều ngày |
| `eventType` | Dispatch đúng use case |
| `eventId` | Tracing/outbox unique |
| `taskId` | Idempotency và tracking dài hạn |
| `aggregateId` | Tra cứu source of truth |
| `generation` | Ngăn thực thi timer cũ sau reschedule |
| `dueAtUtc` | Kiểm tra không xử lý trước hạn |
| `issuedAtUtc` | Phân biệt producer delay và broker lag |
| `traceId` | Correlate HTTP request, outbox, MQ, consumer |

**Không ghi `customer_email`, `card_number`, OAuth token hoặc AccessKey vào payload** khi chỉ cần `orderId`. Message có thể tồn tại trong broker, traces, DLQ và backups qua nhiều ngày, vượt lifetime của HTTP request.

### 18.2. Schema evolution

Nếu sau 20 ngày app consumer đổi schema, message cũ được gửi từ version 1 vẫn cần được đọc khi tới hạn. Dùng **backward-compatible fields**, optional properties, versioned parsers và kiểm thử mixed-version messages. Không xóa support `schemaVersion=1` ngay khi deploy producer v2 nếu broker còn messages scheduled bản cũ.

## 19. SLO: “đúng giờ” phải lượng hóa

### 19.1. Ba cấp SLO

| SLO | Ví dụ | Cách đo |
|---|---|---|
| **Eligible-on-time** | 99,9% messages trở nên eligible trong 5 giây sau dueAt | Broker schedule/traces nếu có |
| **Start-on-time** | 99% consumers bắt đầu trong 10 giây | `startedAt - dueAt` |
| **Business-complete-on-time** | 99,9% expired orders được xử lý trong 30 giây sau deadline | `completedAt - dueAt` và RDS state |

Các con số là **SLO giả định của ứng dụng**, không phải Alibaba Cloud SLA. Một broker schedule message đúng nhưng consumer bị downtime không đạt business completion. **DueAt** phải lấy từ authoritative source, đồng hồ sync và UTC.

### 19.2. Các metrics cần ghi

- `scheduled_total`, `scheduled_backlog`, `due_but_not_dispatched`.
- `message_published_total`, `publish_failure_total`, `publish_retry_total`.
- `ready_queue_depth`, `consumer_lag`, `inflight`, `consumer_concurrency`.
- `activation_delay_ms` p50/p95/p99 và `completion_delay_ms` p50/p95/p99.
- `duplicate_event_total`, `stale_generation_noop_total`, `already_paid_noop_total`.
- `poison_message_total`, `retry_attempts`, `DLQ_depth`, `DLQ_oldest_age`.
- `RDS_update_conflict_total`, lock/deadlocks, DB connection pool saturation.
- `FC_invocations`, `throttles`, `errors`, `async_queue_age` nếu consumer là FC.
- `delivery_error` của email/SMS provider và completed business outcomes.

### 19.3. Alibaba Cloud quan sát ở đâu?

| Product | Nguồn dữ liệu |
|---|---|
| RocketMQ 5.x | Message Trace (preset delay time, delivery timestamp, retry/ACK), consumer-group lag, topic metrics, DLQ policy |
| SMQ/MNS | CloudMonitor `NumberOfMessagesDelayed`, visible/invisible metrics, message trace, log management |
| RabbitMQ | Console ready/delayed count, consumer connections, queue metrics, DLX counts, push consumer logs |
| EventBridge | Event source/rule delivery successes/errors, retry/DLQ settings |
| Function Compute | Logs/traces/CloudMonitor: invocation/errors/concurrency/throttling |
| CloudFlow | Workflow execution status/history, retries/time triggers |
| RDS | `scheduled_jobs`/outbox age, pending payments, affected rows, slow SQL, locks |
| SLS/ARMS | Structured logs, end-to-end traces và custom metrics |

**Không giả định tất cả metrics tên trên có sẵn trực tiếp trong mỗi product**. Một phần là **application custom metrics** cần tự instrument vào SLS/ARMS/Prometheus, phần khác thuộc Console. Dựa vào message ID để tra trace nhưng dùng **business task ID** để correlate retries và publish duplicates.

## 20. Backpressure và “thundering herd” khi nhiều jobs cùng đến hạn

Một chiến dịch tạo **1 triệu reminders** cùng lúc 09:00. Broker có thể giữ 1 triệu message đúng giờ nhưng Email API chỉ cho **5.000 requests/s**. Không có rate limiting, consumer có thể tự tạo 429/retry storm khiến deadline trễ nhiều giờ.

### 20.1. Capacity math

\[
T_{\min} \approx \frac{N}{R_{\mathrm{effective}}}
\]

Nếu N=1.000.000 và sustainable processing=5.000/s:

\[
T_{\min}=200\ \mathrm{seconds}
\]

Vì vậy **không thể cam kết tất cả 1 triệu notifications hoàn tất trong 10 giây** với downstream 5.000/s, dù broker hỗ trợ millisecond timestamps. Nếu mỗi job mất 100 ms compute:

\[
C \approx R\times W=5000\times0.1=500\ \mathrm{inflight\ jobs}
\]

Đây là ước lượng **Little’s Law** trong hệ ổn định, chưa cộng retries, queueing hoặc bất cân bằng shards. Worker concurrency cao hơn không giải quyết downstream rate cap.

### 20.2. Chia thời điểm theo jitter có kiểm soát

Nếu business cho phép “gửi trong 5 phút sau 09:00”, có thể trải đều 1 triệu reminders trong **300 giây**:

\[
R_{\mathrm{avg}}\approx 1{,}000{,}000/300=3333.3\ \mathrm{msg/s}
\]

Cần đủ capacity downstream, chừa headroom cho retries. **Chỉ thêm jitter khi business SLA cho phép**; không được lùi cảnh báo an toàn, payment expiration hoặc reservation release một cách tùy ý.

### 20.3. Các guardrails

1. Rate limit tại consumer và downstream theo quota.
2. Worker max concurrency, per-tenant fair queue, per-provider limits.
3. Batch/pooling khi API hỗ trợ.
4. **Schedule jitter** cho reminder noncritical, không cho critical deadlines.
5. Circuit breaker và retry budget, tách DLQ/quarantine.
6. Theo dõi **oldest dueAt** và `due_but_unprocessed`.
7. Autoscale consumers theo backlog và xử lý **RDS/Email API bottleneck** trước khi tăng ồ ạt.
8. Plan service degradation khi downstream outage dài.

## 21. Reliability và kiến trúc high availability

### 21.1. Các thành phần có thể lỗi độc lập

~~~mermaid
flowchart TB
  API["Order API"] --> DB["RDS primary + HA/backup"]
  DB --> O["Outbox dispatcher N replicas"]
  O --> MQ["RocketMQ / SMQ broker"]
  MQ --> C["Consumer group on ECS/ACK/SAE/FC"]
  C --> DB
  C --> EXT["Email / SMS / payment provider"]
  MQ --> DLQ["DLQ / alerts"]
  O --> MON["CloudMonitor / SLS / ARMS"]
  C --> MON
  DLQ --> MON
  DB --> MON
~~~

| Failure point | Biểu hiện | Cơ chế chống lỗi |
|---|---|---|
| RDS transaction fail | Không lưu order/outbox | Retry transaction hoặc trả API failure |
| RDS commit success, publish fail | Timer chưa vào MQ | Outbox dispatcher retry |
| Broker ACK không tới producer | Không rõ send thành công | Publish retry + dedup |
| Broker downtime tại dueAt | Delivery chậm | Alert + backlog reconciliation |
| Consumer crash trước DB commit | Không có state transition | Redelivery/retry |
| Consumer crash sau DB commit trước ACK | Message lặp | Conditional UPDATE + ledger |
| Message quá hạn nhưng consumer không chạy | Deadlines bị trễ | Backlog+dueAt alert, emergency catch-up |
| Payment callback tới trễ | Timer có thể đóng sai order | Reconciliation state machine |
| Redis/cache trả state cũ | Timeout check sai | Read authoritative RDS, không tin cache |
| DLQ bị đầy/retention hết | Không còn khả năng recovery | DLQ monitor/archival policy |
| Region outage | Trigger/queue/DB không sẵn sàng | RTO/RPO, backup, regional failover design |

### 21.2. RTO và RPO theo nghiệp vụ

- **RTO:** bao lâu hệ thống có thể khôi phục việc xử lý due jobs sau outage.
- **RPO:** số jobs/events/business transitions có thể mất. Với outbox commit cùng RDS, có thể rebuild những lịch còn trong DB theo backup/replication conditions.
- **SLO deadline:** job có được xử lý trong bao lâu sau dueAt, khác availability SLA của MQ.
- **Retention:** message lưu trong broker bao lâu trước khi bị xóa; không coi retention là backup.
- **Replay plan:** làm sao re-drive jobs còn `PENDING` mà không gửi hai lần một email hay thu tiền hai lần.

**Một region failover không tự bảo toàn mọi deadline**: MQ, DB, consumers, read replicas, TLS/secrets và EventBridge triggers có thể cần được chuyển theo thiết kế disaster recovery có phê duyệt; tránh hai region cùng chạy workers tạo double effects.

## 22. Security: time-based execution vẫn là quyền thực thi

### 22.1. Các lớp cần bảo vệ

| Lớp | Yêu cầu |
|---|---|
| **RAM/STS** | Tài khoản workload chỉ được publish/subscribe đúng topic/queue, không rộng wildcard |
| **VPC/SG/private endpoint** | Chỉ các network đường vào hợp lệ, hạn chế public MQ endpoint |
| **TLS/authentication** | Credentials được quản lý qua Secrets Manager/RAM role, rotate định kỳ |
| **EventBridge event rules** | Chỉ source/target đáng tin, tránh rule forwarding sang HTTP public không kiểm soát |
| **Function execution role** | Chỉ quyền cần cho RDS/OSS/MQ/CloudMonitor |
| **Payload schema** | Validate `eventType, taskId, generation, dueAt, origin`; chống input giả/spoof |
| **PII/secret handling** | Message body chứa references, không chứa payment credentials |
| **Audit** | ActionTrail control-plane, MQ traces, RDS writes, SLS logs đúng retention |
| **Replay privileges** | DLQ re-drive cần operator approval và rate cap |
| **Resource hygiene** | Topic/queue/trigger tags, region, environment, owner và cleanup policy |

**Message payload có thể là untrusted data**: consumer không được thực thi shell command hoặc query SQL động chỉ vì event chứa `action="delete"`. Định nghĩa enum of allowed tasks, SQL parameterization và authorization ở data layer.

### 22.2. Replay và cancellation của user

Một user bị khóa tài khoản nhưng còn “gửi email 30 ngày nữa” scheduled; consumer phải kiểm tra **consent/user status** tại thời điểm gửi. Nếu có data deletion request, cần xóa PII ở nguồn/data stores và xử lý scheduled messages gián tiếp bằng **tombstone/generation cancellation**; không hứa xóa message đã gửi khi product không hỗ trợ.

### 22.3. Webhook/scheduled event spoofing

EventBridge đẩy tới HTTP endpoint cần auth/signature/mTLS được hỗ trợ hoặc một gateway có kiểm soát. Đừng cấp quyền public POST bất kỳ JSON chứa `taskId` để kích hoạt payment/refund. Trong môi trường multi-tenant, tasks phải có `tenant_id` được xác thực từ source và giới hạn các transitions theo tenant.

## 23. TCO và chi phí delayed scheduling

### 23.1. Những phí có thể xuất hiện

| Component | Driver chi phí |
|---|---|
| **RocketMQ** | Edition/instance, publish+consume volume, storage/retention, traces/quotas theo billing |
| **SMQ** | API send/receive/delete, queue requests, long-polling behavior, retention/storage |
| **RabbitMQ** | Instance, message rate/capacity, storage/retention, connections/queue usage |
| **EventBridge** | Event scheduling/routing delivery theo billing mode, number of rules/targets |
| **FC** | Invocations, function resource duration, async retries, logs |
| **CloudFlow** | Workflow state transitions/execution mode theo pricing |
| **RDS** | Scheduled-job/outbox table storage, indexed scans, connections, backup/PITR |
| **ECS/SAE/ACK consumers** | Always-on/scale-to-zero capacity, network, monitoring |
| **SLS/ARMS/CloudMonitor** | Log ingestion, indexing, retention, APM/traces, alerts |
| **Network** | Cross-region/public egress, NAT gateway, VPC route/hops |
| **Operations** | Retry incidents, DLQ triage, on-call, disaster recovery |

Không đưa một giá USD/message cố định cho mọi edition/region/tier; **billing units và fees thay đổi theo SKU**, cần dùng bảng giá hiện hành và usage metrics của account.

### 23.2. Công thức TCO

\[
TCO_{\mathrm{scheduled\ jobs}} =
C_{\mathrm{publish}}
+C_{\mathrm{storage}}
+C_{\mathrm{delivery}}
+C_{\mathrm{compute}}
+C_{\mathrm{database}}
+C_{\mathrm{network}}
+C_{\mathrm{monitoring}}
+C_{\mathrm{operations}}
\]

**Tác vụ 30 phút** có thể tiêu tốn nhiều hơn “một message”: một lần publish, một lần consumer delivery, transaction RDS, outbox event kế tiếp, notification, retry, trace/logs. Với workload một triệu messages/ngày, retry 10% làm tăng number of consumer attempts lên ít nhất 100.000 nếu giả định mỗi retry một lần.

### 23.3. Ước lượng bill theo volume

Giả định **100.000 orders/day**, tất cả tạo timeout message:

- Initial publishes: **100.000/ngày**.
- Consumer attempts: **100.000/ngày** nếu không lỗi/lặp.
- 2% messages cần **một retry**: thêm **2.000 attempts/ngày**.
- Outbox dispatcher scans/updates: tùy batch/index; không tính bằng 100.000 SELECT fulltable.
- **30 ngày**: **3 triệu messages ban đầu**, **3,06 triệu consumer attempts**, chưa tính payment, inventory, logs và DLQ.

Đây là **traffic estimate**, không phải báo giá. Nếu chỉ 2% orders đến hạn chưa thanh toán, broker **vẫn có thể deliver cả 100.000 timeout checks/ngày**; 98% no-op là một quyết định vận hành có cost nhưng giúp kiến trúc đơn giản. Với tải cực lớn, cân nhắc **cancelable job store/dispatcher** nếu phù hợp TCO và correctness requirements.

### 23.4. Những nguồn tăng chi phí bất ngờ

- Lỗi parse payload khiến 5 triệu messages retry nhiều lần.
- Retry loop giữa RabbitMQ TTL/DLX và target queue.
- Cron mỗi phút query toàn RDS không có index.
- Hẹn 100.000 messages đúng 09:00 làm consumer autoscale vượt RDS connection quota.
- DLQ retention/logging hết phí hoặc hết dung lượng.
- Có **hai recurring triggers** cùng chạy sau migration region hoặc deploy alias.
- Multiple EventBridge targets làm event delivery cost tăng theo target.
- Function Compute retry async bị tính lại invocation khi application errors.

**FinOps guardrails:** tags, daily budget/volume dashboards, max retries, DLQ age, per-task emission count và unique business task IDs.

## 24. Ma trận quyết định cho các workload thực tế

| Workload | Lựa chọn ban đầu | Vì sao | Khi nào đổi thiết kế |
|---|---|---|---|
| Đóng đơn chưa thanh toán sau 30 phút | **RocketMQ Delay + RDS outbox** | Nhiều deadlines độc lập, consumer scale | Broker window vượt hạn hoặc cần complex cancel |
| Hàng trăm background jobs delay 5 phút | **SMQ DelaySeconds** | Queue đơn giản, polling/FC integration | Cần richer routing/consumer groups |
| AMQP app với nhiều queues | **RabbitMQ native delay** | Tận dụng AMQP routing, tránh TTL HOL | Instance không support native/header/time range |
| Migration từ RabbitMQ plugin | **`x-delayed-message` exchange** | Giữ compatibility | Muốn tối giản và native supported |
| Lịch nhắc sau 90 ngày | **RDS job store + EventBridge dispatcher + MQ** | Deadline dài, reschedule/cancel | Nếu có managed scheduler hỗ trợ full contract |
| Báo cáo 09:00 hằng ngày | **FC Time Trigger/EventBridge cron** | Một recurring trigger | Cần workflow nhiều bước → CloudFlow |
| Workflow với Wait 12 giây | **CloudFlow Wait** | Có state-machine control | Wait 30 phút không hợp limit |
| Chạy function sau 120 giây | **FC async delay** | Một invocation ngắn, không cần queue riêng | Vượt <3600s hoặc workflow phức tạp |
| Exponential retry khi API tạm lỗi | **Broker/consumer retry policy** | Fault recovery | Không dùng retry thay business timer |
| Thanh toán định kỳ theo kỳ billing | **RDS billing schedule + job dispatch + payment idempotency** | Strict audit, cancel/change, invoices | Có nghiệp vụ subscription chuyên biệt |
| Gửi SMS đúng giờ địa phương | **Schedule DB + zone + dispatch** | DST/timezone, consent, opt-out | Recurring rule chung → cron |
| Dọn object OSS theo lifecycle | **OSS lifecycle** nếu đáp ứng | Native data retention/expiry | Cleanup có business preconditions → job consumer |
| ETL chạy mỗi nửa đêm | **EventBridge/FC/CloudFlow recurring** | Periodic execution | Late data/backfill phải có report_runs |

**Điểm chốt:** chọn trước **business correctness, deadline SLO, khả năng cancel, lịch xa bao lâu, retention/recovery và độ phức tạp**, rồi mới tối ưu bill. “Chọn broker rẻ nhất” mà không có idempotency có thể rất đắt khi sự cố xảy ra.

### 24.1. Phân biệt event-driven với scheduled behavior

Một event `OrderCreated` được publish ngay, consumer nhận lập tức. Một event `OrderTimeoutCheck` được schedule đến `dueAt`, consumer chỉ kiểm tra điều kiện tại đó. Một recurring timer “mỗi giờ quét pending orders” tạo ra event `HourlySweep` nhưng các orders là những rows cần scan. Các mô hình có thể kết hợp:

- **Immediate event** để notification hoặc update cache.
- **Delayed one-off** để timeout từng order.
- **Periodic reconciliation** để bảo vệ khi message bị mất/expiry.
- **Daily report schedule** với businessDate và watermark.
- **External provider callback** có thể tới độc lập với tất cả timer trên.

## 25. Runbook triển khai sản phẩm RocketMQ Delay trong môi trường LAB

**Phần này mô tả cách chuẩn bị và xác minh, không thực thi thao tác cloud.** Chỉ operator được phân quyền mới được tạo resources.

### 25.1. Chuẩn bị nguồn lực

1. Chọn đúng **account, region, VPC, edition**.
2. Xác nhận scheduling window 7/40 ngày của **đúng instance**.
3. Tạo topic với `MessageType=Delay` trên ApsaraMQ RocketMQ 5.x.
4. Tạo consumer group và cấu hình retry, DLQ policy, maximum retries có owner.
5. Giới hạn RAM publisher/consumer permissions ở topic/group cần thiết.
6. Từ ECS/SAE/ACK/FC chọn private endpoint và auth được hỗ trợ.
7. Chuẩn bị **RDS lab**: orders, scheduled_jobs/outbox và unique effect keys.
8. Tạo **traceId/correlationId**, structured logs và alert consumer lag.
9. Giới hạn ngân sách/traffic và đặt chính sách cleanup riêng cho lab.

### 25.2. Ba messages kiểm tra

| Message | Due time | Expected result |
|---|---|---|
| `order-lab-A:v1` | Now + 30 seconds | Consumer no-op nếu order đã PAID |
| `order-lab-B:v1` | Now + 45 seconds | Consumer chuyển PENDING→EXPIRED duy nhất một lần |
| `order-lab-C:v1` | Now + 60 seconds | Sau khi generation tăng lên 2, message v1 no-op |

Kiểm tra **Message Trace**: publish timestamp, scheduled delivery preset, ready/delivery time, consumer result, retry. Đừng dựa vào một `println("received")` để kết luận dữ liệu nghiệp vụ đúng.

### 25.3. Những test bắt buộc

- **Clock skew:** publisher ±30 giây, validate không gửi timestamp ngoài cửa sổ.
- **Future max:** 7d/40d + 1 phút → API/producer validator phải **reject hoặc giữ DB**, không cho immediate destructive action.
- **Past time:** dueAt đã qua → đi qua handler xét trạng thái, không gửi message mới với timestamp quá khứ mà thiếu check.
- **Payment race:** order PAID trước due; timeout ACK no-op.
- **Consumer crash:** commit DB rồi crash trước ACK → duplicate delivery, không double release.
- **Publish ack lost:** dispatcher có thể publish lại; ledger vẫn đúng.
- **DLQ:** payload invalid được quarantine, không loop vô hạn.
- **Burst:** 10.000 cùng dueAt, đo p95/p99 và rate cap.
- **Cancel/reschedule:** generation cũ không có effect.
- **Recovery:** consumer unavailable 10 phút, sau restart backlog được xử lý có giới hạn.

### 25.4. Tiêu chí Go/No-Go

**Go** chỉ khi: all semantics tests pass, broker topic type/edition đúng, credentials least privilege, source-of-truth và version checks, outbox reconciliation, DLQ/runbook, logs/alerts và budget limits. **No-Go** khi có bất kỳ test nào dẫn tới **canceled paid order**, duplicate financial effect, silent message expiry, use of out-of-window immediate delivery hoặc không xác định được ai re-drive DLQ.

## 26. Lab 1 — Tính thời điểm và chọn broker

### 26.1. Bộ dữ liệu tình huống

Một ứng dụng tạo năm nhóm jobs, thời điểm lập lịch giả định **2026-11-29 10:00 ICT (03:00 UTC)**:

| Job | Due | Khoảng cách tới due | Mong muốn |
|---|---|---|---|
| A — timeout order | 10:30 ICT cùng ngày | 30 phút | Chỉ expire nếu chưa PAID |
| B — email reminder | 09:00 ICT ngày kế | 23 giờ | Không gửi nếu user opt-out |
| C — annual renewal | 10:00 ICT sau 90 ngày | 90 ngày | Có thể đổi lịch/hủy |
| D — cleanup | Mỗi ngày 02:00 ICT | Recurring | Bỏ qua nếu run đang thực hiện |
| E — short wait | Sau 12 giây | 12 giây | Workflow Step2 sau Step1 |

### 26.2. Câu hỏi chọn kiến trúc

1. Jobs A/B có thể dùng RocketMQ Standard 7 ngày và SMQ 7 ngày không?
2. Job C có nằm trong RocketMQ Professional/Enterprise Platinum 40-day window không?
3. Job D nên dùng 1 delayed message hay recurring time trigger?
4. Job E có thể dùng CloudFlow Wait Standard/Express không?
5. Nếu dùng RabbitMQ TTL/DLX cho nhiều duration khác nhau, vấn đề head-of-line xảy ra như thế nào?
6. Với FC async delay, job B (23 giờ) có hợp điều kiện `(0,3600)` không?
7. Jobs A/B/C dùng business cancellation bằng state/generation như thế nào?
8. Nếu RocketMQ instance Standard nhận `deliveryTimestamp=now+8days`, vì sao đây là nguy cơ khẩn cấp?
9. Giá bill cần những product metrics nào?
10. Nhắc lại UTC conversion cho A/B/D.

### 26.3. Gợi ý đáp án

- A/B: **có thể** dùng RocketMQ Standard/SMQ theo window; vẫn cần check state.
- C: **không** trong cả 7/40-day windows; dùng job store + dispatcher.
- D: **cron** EventBridge/FC/CloudFlow, có per-day runId/lease.
- E: Wait 12 giây thuộc giới hạn **Standard 1–300** và **Express 1–20**.
- B không phù hợp FC async delay trực tiếp vì 23 giờ >3600 giây.
- D 02:00 ICT tương đương **19:00 UTC ngày trước đó**, vì Việt Nam UTC+7.

**Không giải bài bằng cách tạo resources production.** Đây là exercise time semantics, product window và business correctness.

## 27. Lab 2 — Lập bảng sự kiện tranh chấp payment/timeout

### 27.1. Timeline giả lập

| Thời điểm ICT | Event | RDS status/generation |
|---|---|---|
| 10:00:00 | Create order `o-501`, due 10:30 | `PENDING, gen=1` |
| 10:10:00 | Publish delayed timeout `v1` | `PENDING, gen=1` |
| 10:25:00 | Payment success, DB commit | `PAID, gen=1` |
| 10:30:02 | Consumer receives timeout `v1` | `PAID, gen=1` |
| 10:30:03 | Consumer acknowledges no-op | `PAID, gen=1` |
| 10:31:00 | MQ retries same message due to ACK uncertainty | `PAID, gen=1` |

**Hỏi:** worker có được đổi trạng thái `PAID→EXPIRED` không? Không, vì status guard. Vì sao message đến hai lần? ACK uncertainty. Idempotency invariant là gì? **Không thay đổi business state của một order PAID** dù message bị duplicate.

### 27.2. Reschedule

Một lịch hẹn `a-77` được dời từ 15:00 sang 17:00:

~~~json
{
  "scheduleId": "a-77",
  "state": "SCHEDULED",
  "generation": 8,
  "dueAtUtc": "2026-11-29T10:00:00Z"
}
~~~

Cùng lúc broker vẫn giữ message cũ `generation=7`, due **08:00 UTC**. Khi nhận message cũ, consumer phải làm gì? So DB current generation 8 và ACK no-op; chỉ message generation 8 có thể xử lý sau **10:00 UTC**.

### 27.3. Recovery drills trên giấy

Mỗi nhóm lập lời giải khi:

1. DB order commit rồi publisher outage 20 phút.
2. MQ ACK gửi thành công nhưng dispatcher không cập nhật `published_at`.
3. Consumer crash sau DB commit và trước broker ACK.
4. Payment gateway trả thành công nhưng callback tới sau dueAt.
5. Operator vô tình publish timestamp ngoài 7-day window.
6. Re-drive DLQ thiếu rate cap làm downstream nhận 429.

Yêu cầu nộp **khả năng mất/lặp state, nơi đặt idempotency key, timeline recovery, alert và rollback/compensation plan**.

## 28. Lab 3 — Cron, timezone, burst capacity và chi phí

### 28.1. Cron timezone

Một job nhắc học phí chạy **09:00 mỗi ngày trong Việt Nam**. Hãy ghi:

~~~text
Desired business time: 09:00 Asia/Ho_Chi_Minh
Equivalent UTC time: 02:00 UTC
EventBridge custom Cron six fields (timezone=UTC):
0 0 2 * * *

Function Compute UTC cron example:
0 0 2 * * *

Before deployment:
- Confirm timezone setting of the specific trigger
- Confirm cron syntax has six fields
- Confirm version/alias and retry semantics
- Test DST if schedules are in other locales
~~~

**Đây là lịch ví dụ**, không phải chỉ thị bật cron trên account thật. Trong setup khác, có thể dùng **EventBridge timezone=Asia/Ho_Chi_Minh** với cron `0 0 9 * * *` nếu Console hỗ trợ timezone này; phải kiểm tra zone values, tránh định nghĩa cả UTC conversion và timezone local khiến lệch 7 giờ.

### 28.2. Burst math

Một công ty phải gửi **1,2 triệu thông báo** trong cửa sổ 10 phút, downstream có capacity **3.000/s**. Thời gian tối thiểu:

\[
T_{\min}=1{,}200{,}000/3{,}000=400\ \mathrm{s}=6\ \mathrm{min}\ 40\ \mathrm{s}
\]

Dưới giả định không có retries, đạt 400 giây thì nằm trong 10 phút. Nhưng nếu 25% jobs bị retry **một lần**, tổng attempts thành **1,5 triệu**, thời gian tối thiểu **500 giây ≈8 phút 20 giây**. Còn margin 100 giây cho latency/bursts/recovery; nếu downstream capacity giảm 30% thì vượt SLA.

### 28.3. Chi phí theo traffic

Giả sử **100.000 delayed messages/ngày**, **30 ngày**, mỗi message có 1 lần publish + 1 lần consume, 2% phải retry một lần. Tính:

- Publish: **3.000.000/tháng**.
- Initial consume attempts: **3.000.000/tháng**.
- Retry attempts: **60.000/tháng**.
- Tổng consume attempts: **3.060.000/tháng**.
- Nếu mỗi message có một outbox insert và một status update, tối thiểu **hai loại database writes/ops**, chưa tính index and replication.
- Nếu 20% messages xử lý thành công phải phát `OrderExpired` mới, có thêm **600.000 downstream events/tháng**, chưa tính payment notifications.

**Không gán đơn giá để kết luận TCO** khi chưa biết RocketMQ/SMQ SKU, instance capacity và phí compute/monitoring.

## 29. Lab 4 — Read-only audit một hệ scheduled message có sẵn

Nếu có quyền read-only được cấp cho **LAB**:

1. **RocketMQ Console:** xác nhận topic MessageType=Delay, instance edition, consumer group và scheduling window đúng.
2. Xem **Message Trace** cho test message; ghi send timestamp, preset dueAt, actual delivery, retry attempt và outcome.
3. **SMQ Console:** xem `DelaySeconds` queue, retention, NumberOfMessagesDelayed và visibility timeout.
4. **RabbitMQ Console:** xem exchange type, delay header/protocol, DLX bindings, retry policy, max delay/TTL của instance.
5. **EventBridge:** liệt kê custom time trigger sources, cron timezone, event rules/targets và retry configuration.
6. **FC:** xem time triggers, cron expressions, function aliases, async settings mà không thay.
7. **CloudFlow:** xem scheduled workflow executions, Wait states/seconds và error reports.
8. **RDS:** nếu chỉ có metadata quyền đọc, kiểm tra số jobs đang `SCHEDULED`, tuổi outbox và due backlogs trên dashboard được phép.
9. **CloudMonitor/SLS:** xem p95/p99 activation lag và application errors.
10. **Billing:** đối chiếu resource owner, region, time window và các meter thực tế.

**Không tạo/delete topic/queue, không gửi messages vào production, không pause consumer group, không redrive DLQ và không thử failover** trong lab chỉ đọc.

### Mẫu báo cáo kết quả

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: Delayed message và tác vụ chạy theo thời điểm
Service / Environment / Region / Instance Edition:
Business task type / owner / SLO:
Time semantics: relative delay / UTC dueAt / timezone cron:
Message service, topic/queue type, max scheduling window:
Deadline stored in RDS? generation/version?
Producer outbox/ACK semantics:
Consumer group, concurrency, idempotency key:
Retry backoff, visibility timeout, DLQ:
Cancel/reschedule strategy:
Scheduled backlog, due-but-not-dispatched:
Message trace / actual delivery lateness p95,p99:
Business completion lag p95,p99:
RTO/RPO and retention/recovery:
Security: RAM / VPC / TLS / payload PII:
Cost: MQ, RDS, consumer compute, events, logs:
Out-of-window and immediate-delivery safeguards:
Test evidence, incidents, Go/No-Go, reviewers:
~~~

## 30. Troubleshooting: message “không chạy đúng giờ”

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| RocketMQ timer chạy **ngay** | Timestamp quá khứ/ngoài window | Producer validation, topic type, timestamp ms vs s |
| RocketMQ message gửi bị reject | Topic không phải `Delay` hoặc permission/quota | Topic MessageType, producer logs |
| RocketMQ đến hạn nhưng consumer chưa nhận | Broker ready backlog, consumer downtime/lag | Message Trace/consumer group metrics |
| RocketMQ message không thấy trước dueAt | Đang ở Scheduled storage, đúng behavior | Preset delivery timestamp, traces |
| Không hủy được RocketMQ message | Broker không hỗ trợ revoke | Generation check + RDS job state |
| SMQ message không thấy | `DelaySeconds` chưa hết hoặc đang Invisible | Queue delay, NumberOfMessagesDelayed, visibility |
| SMQ `DelaySeconds=0` vẫn bị delay | Queue-level delay >0 ghi đè message 0 | Queue configuration/priority rules |
| SMQ xử lý hai lần | Visibility hết trước khi worker xong | ReceiptHandle, ChangeMessageVisibility, idempotency |
| RabbitMQ short TTL đến trễ | TTL/DLX head-of-line blocking | Queue order/TTL, chuyển native delay |
| RabbitMQ delayed message chạy ngay | Native `delay` vượt instance max | Cluster limits, header values |
| RabbitMQ `basic.get` nhận trễ | Pull có thể chưa tới node giữ delayed message | Chuyển `basic.consume` push mode |
| EventBridge cron chạy sai giờ | UTC vs Asia timezone hoặc 5/6-field confusion | Cron settings, event timestamps |
| FC timer chạy trùng/overlap | Handler dài hơn interval, retry/redeployment | RunId/lease, function alias |
| CloudFlow Wait bị invalid | Chọn duration vượt Standard/Express limit | Wait.Seconds, flow mode |
| “Đã thanh toán nhưng bị đóng order” | Blind timeout consumer hoặc callback race | DB status/paidAt, reconciliation state |
| Đơn không bao giờ hết hạn | Outbox chưa publish, MQ expiry, consumer outage | Outbox age + due job reconciler |
| Sau resend email gửi hai lần | Missing idempotency key/ledger | Unique effect key and provider response |
| DLQ tăng liên tục | Poison message/schema mismatch/DB outage | Failure codes, message body version |
| Retry storm tạo 429 | Consumer concurrency vượt downstream capacity | Rate cap, retry jitter, circuit breaker |
| Tất cả jobs 09:00 chậm | Massive synchronized burst | Distribute when SLA allows, capacity plan |
| Message biến mất khi vượt retention | Broker cleanup/queue retention | Retention and DLQ policy, job store recovery |
| Chi phí tăng không rõ | Retry loops, duplicate schedule/polling, log volume | Message attempts, triggers, FC invocations, billing |
| Token/callback spoof | Không validate producer/source/auth | RAM/VPC/signed requests/nonce |
| Mất task sau region outage | Không có authoritative schedule/RTO plan | DB snapshots/outbox, regional routing |
| App deploy đổi schema làm timer lỗi | Messages cũ vẫn có `schemaVersion=1` | Backward-compatible parser/consumer rollout |

### 30.1. Quy trình điều tra nhanh theo timestamp

1. Tìm **business task ID**, `dueAtUtc` và current generation trong DB.
2. Kiểm tra **producer request / broker ACK / publish result**.
3. Kiểm tra **topic/queue type, delay value, max window, timezone và unit seconds/ms**.
4. Phân biệt message ở **Scheduled, Ready, Inflight, RetryWait hay DLQ**.
5. Đo **t_ready, t_delivery, t_started, t_completed** nếu traces có.
6. Kiểm tra **consumer group lag, concurrency, errors và downstream rate limits**.
7. Nếu message stale/canceled, xác nhận no-op là đúng **business outcome**, không “lỗi broker”.
8. Kiểm tra **outbox due jobs** chưa publish; chạy reconciliation theo runbook được duyệt.
9. Xác minh security/PII exposure và audit nếu có replay.
10. Ghi timeline, root cause, data impact, compensation, cost và test tái diễn.

## 31. Những ngộ nhận phải loại bỏ

| Ngộ nhận | Điều đúng |
|---|---|
| “Delayed message luôn xử lý chính xác đúng mili giây.” | Timestamp precision khác actual consumption latency; queue backlog/consumer lag có thể lớn. |
| “Message đã Ready nghĩa nghiệp vụ đã xong.” | Consumer phải đọc, commit state và ACK. |
| “RocketMQ 5.x message nào cũng hẹn giờ được.” | Topic phải có `MessageType=Delay`. |
| “RocketMQ tất cả edition hỗ trợ 40 ngày.” | Standard/serverless Pro 7 ngày; Pro/Platinum non-serverless 40 ngày (2026). |
| “Gửi RocketMQ timestamp quá xa sẽ tự từ chối an toàn.” | Tài liệu cảnh báo có thể được giao **ngay**. |
| “Có thể hủy RocketMQ delayed message đã gửi.” | Không hỗ trợ revoke; dùng generation/current-state checks. |
| “SMQ delay 7 ngày rồi giữ thêm 7 ngày chắc chắn.” | Retention và scheduling có quy tắc riêng; phải kiểm tra expiry. |
| “SMQ DelaySeconds=0 luôn bỏ qua queue delay.” | Nếu queue-level delay >0, message-level 0/absent dùng queue delay. |
| “SMQ visibility timeout là initial delay.” | Visibility chỉ bắt đầu sau khi consumer ReceiveMessage. |
| “RabbitMQ luôn cần cài delayed plugin.” | ApsaraMQ RabbitMQ hỗ trợ native delay trong 2026. |
| “RabbitMQ TTL/DLX có thể lập lịch mọi duration chính xác.” | Head-of-line blocking có thể làm message trễ. |
| “RabbitMQ không cần kiểm tra max delay.” | Giá trị vượt max của instance có thể được giao ngay. |
| “EventBridge fixed-period trigger tạo schedule riêng cho từng order.” | Nó tạo recurring events; per-order deadlines cần job state. |
| “FC time trigger tự hiểu 09:00 Việt Nam.” | UTC mặc định; phải convert hoặc configure timezone. |
| “FC async delay có thể hẹn 2 ngày.” | `x-fc-async-delay` trong (0,3600) giây theo tài liệu. |
| “CloudFlow Wait Standard có thể chờ 90 ngày.” | Tài liệu Wait state giới hạn 1–300 giây; Express 1–20 giây. |
| “Broker retry là cách tốt nhất để đợi thanh toán 30 phút.” | Business timeout nên dùng delayed scheduling; retry chỉ cho errors. |
| “Message ID unique nghĩa payment không thể bị thu hai lần.” | Cần business idempotency key + ledger/provider controls. |
| “DB insert rồi MQ send là atomic.” | Có dual-write gap; dùng transactional outbox. |
| “Consumer ACK trước khi commit DB sẽ tối ưu an toàn.” | Process crash sau ACK gây mất business effect. |
| “Producer ACK timeout chắc chắn message không tồn tại.” | Message có thể đã được broker nhận; cần retry/dedup. |
| “Đã thanh toán thì có thể bỏ qua payment/timeout race.” | Phải kiểm tra state chính thống và callback timing. |
| “Change schedule chỉ cần gửi message mới.” | Old timer còn tồn tại; dùng generation fencing. |
| “Nhiều workers bảo đảm giải quyết 1 triệu emails trong 1 giây.” | Phụ thuộc downstream throughput và concurrency. |
| “DLQ là kho lưu dữ liệu vĩnh viễn.” | Retention/configuration riêng, phải monitor và có recovery. |
| “Thêm cron bản thứ hai làm HA mà không sao.” | Có thể tạo duplicate executions; cần single-leader/leases. |
| “Tắt consumer thì future jobs tự biến mất.” | Message có thể ở Scheduled/Ready và xử lý khi consumer hồi phục. |
| “Một metric success của MQ đủ chứng minh kinh doanh hoàn tất.” | Cần business state và end-to-end completion SLO. |

## 32. Câu hỏi tự đánh giá

1. Delayed delivery khác retry backoff và cron recurrence thế nào?
2. Mối quan hệ giữa `t_due`, `t_started` và `t_completed`?
3. Vì sao broker timestamp precision milliseconds không bảo đảm business operation trong 1 ms?
4. RocketMQ 5.x yêu cầu loại topic nào để gửi scheduled message?
5. RocketMQ Standard/Pro/Platinum có max delay bao nhiêu theo tài liệu 10/2026?
6. Điều gì xảy ra nếu RocketMQ `deliveryTimestamp` ngoài window?
7. Vì sao RocketMQ không thể “cancel message”, và consumer xử lý cancellation bằng cách nào?
8. SMQ `DelaySeconds=0` có thể vẫn trì hoãn nếu queue-level config thế nào?
9. Phân biệt SMQ Delayed, Visible, Invisible và Deleted.
10. Vì sao visibility timeout quá ngắn khiến cùng job bị xử lý đồng thời?
11. RabbitMQ native header `delay` khác plugin `x-delay` như thế nào?
12. Vì sao TTL/DLX RabbitMQ có head-of-line blocking?
13. RabbitMQ nên dùng `basic.consume` hay `basic.get` cho native delayed delivery và vì sao?
14. EventBridge time trigger dùng cron mấy trường, timezone mặc định là gì?
15. FC time trigger cho 09:00 Việt Nam cần nhập cron UTC nào?
16. FC `x-fc-async-delay` giới hạn ở khoảng giây nào?
17. CloudFlow Wait Standard và Express được tạm dừng bao lâu?
18. Vì sao một reminder 90 ngày không gửi trực tiếp vào RocketMQ 7/40-day window?
19. Transactional outbox giải quyết lỗi DB commit và broker send không đồng bộ ra sao?
20. Vì sao outbox vẫn có thể publish duplicate messages?
21. Khi consumer crash sau DB commit nhưng trước ACK, hệ khôi phục an toàn thế nào?
22. Vì sao một `OrderTimeoutCheck` phải đọc trạng thái hiện tại trước khi expire?
23. Nếu khách thanh toán thành công nhưng callback tới trễ, state machine cần thêm quy tắc nào?
24. Generation token chống timer cũ sau reschedule như thế nào?
25. Vì sao `messageId` không đủ làm idempotency key?
26. DLQ nên chứa metadata gì và vì sao không replay hàng loạt vô điều kiện?
27. Nếu 1 triệu messages due trong một giây và downstream 5.000/s, thời gian xử lý tối thiểu?
28. Khi được phép jitter trong 5 phút, nó giúp giảm burst thế nào?
29. Cron chạy mỗi 5 phút nhưng task mất 8 phút — phải giải quyết overlap ra sao?
30. Lịch ở timezone DST có trường hợp skip/duplicate thế nào?
31. Những metrics nào chứng minh deadline SLO thật, không chỉ broker delivery?
32. Nếu RocketMQ topic trả `TOO_MANY_REQUESTS`, nên kiểm tra những quota/consumer metrics nào?
33. Liệt kê ít nhất sáu thành phần chi phí của delayed message architecture.
34. Outbox và DB reconciler bảo vệ RPO/khôi phục sự cố region như thế nào?
35. Khi nào cần RabbitMQ native delay hơn TTL/DLX?
36. Một system chỉ dựa broker retention để giữ obligation 180 ngày có phù hợp không?
37. Vì sao payload chỉ nên chứa `orderId/generation/dueAt` thay vì thông tin khách hàng?
38. User revoke consent nhưng reminder đang chờ broker; consumer phải làm gì?
39. Một proposal ghi “mọi scheduled task có exactly-once vì MQ có ACK” thiếu điều gì?
40. Những bằng chứng Go/No-Go nào cần có trước deploy production?

## 33. Tài liệu Alibaba Cloud chính thức

Các đường dẫn dưới đây được đối chiếu tới **29/11/2026**. Trước khi triển khai thật, phải kiểm tra **region, instance edition, topic/queue config, feature availability, SDK version và billing SKU** của tài khoản. Các tài liệu này **không phải cam kết chính xác giờ hoàn tất nhiệm vụ**.

1. [ApsaraMQ RocketMQ 5.x — Scheduled and delayed messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/scheduled-and-delayed-messages): Delay topic, timestamp ms, 7/40 ngày, out-of-range immediate delivery, cancellation limitation; 10/10/2026.
2. [RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries): Push vs Simple, retry policy và invisible duration, 06/2026.
3. [RocketMQ 5.x — Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages): Normal/FIFO dead-letter topics, không dùng Delay/Transaction hoặc origin.
4. [RocketMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces): scheduled dueAt và actual delivery/consume timeline.
5. [RocketMQ 5.x — Message sending retry and throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling): producer retry, broker flow control, error 530/215.
6. [RocketMQ 5.x — SLA and idempotency best practices](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/best-practices-for-cloud-message-queue-rocketmq-5-x-based-on-sla): re-send uncertainty và business keys.
7. [RocketMQ 5.x — Usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits): message types, quotas/retries.
8. [SMQ/MNS — Delayed messages](https://www.alibabacloud.com/help/en/mns/developer-reference/delayed-messages): DelaySeconds 0–604800, message override, lifecycle và monitoring.
9. [SMQ/MNS — Message visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/visible-messages): visibility timeout sau ReceiveMessage.
10. [SMQ/MNS — Change message visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility): extend invisibility by ReceiptHandle.
11. [SMQ/MNS — Queue model limits](https://www.alibabacloud.com/help/en/mns/product-overview/limits): retention, message size, batch, long polling.
12. [SMQ/MNS — Message trace](https://www.alibabacloud.com/help/en/mns/user-guide/message-track): dueAt/delivery state and consumption sessions.
13. [SMQ/MNS — Delayed message count](https://www.alibabacloud.com/help/en/mns/support/what-do-the-message-count-number-of-active-messages-and-number-of-delayed-messages-indicate): visible and delayed backlog metrics.
14. [RabbitMQ — Delayed messages](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/delayed-messages): native delay, plugin x-delay, TTL/DLX, head-of-line; 03/2026.
15. [RabbitMQ — Message TTL](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/message-ttl): queue/message TTL và interaction with delay.
16. [RabbitMQ — Dead-letter exchange](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange): DLX routing, retries and loop prevention; 09/2026.
17. [RabbitMQ — FAQ](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/rabbitmq-faq): retention, TTL, purging, prefetch; 10/2026.
18. [EventBridge — Time-triggered custom event source](https://www.alibabacloud.com/help/en/eventbridge/user-guide/create-a-custom-event-source-of-the-time-trigger-type): fixed period, six-field cron/timezone, 07/2026.
19. [EventBridge — Manage event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules): event pattern, target routing, max 5 same-region targets.
20. [EventBridge — Retry and DLQ policies](https://www.alibabacloud.com/help/en/eventbridge/retry-policies-and-dead-letter-queues): event delivery retries and dead-letter destinations.
21. [Function Compute — Time triggers](https://www.alibabacloud.com/help/en/functioncompute/time-triggers): interval/custom time/cron, UTC default, CRON_TZ; 03/2026.
22. [Function Compute — Async invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation): header `x-fc-async-delay`, retries and message lifetime.
23. [Function Compute — Retry error handling](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2): sync vs async and retry billing.
24. [CloudFlow — Time-based scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/timing-scheduling): recurring workflow via EventBridge; 09/2026.
25. [CloudFlow — Wait state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/wait-wait): Standard 1–300s, Express 1–20s.
26. [CloudFlow — Workflow scheduling architecture](https://www.alibabacloud.com/help/en/serverless-workflow/latest/introduction-to-workflow-scheduling): event triggers, sync/async workflow modes.

**Kết luận:** delayed message không phải chiếc đồng hồ đảm bảo business task chạy đúng một mili giây, và **đã gửi broker không đồng nghĩa có thể hủy**. Để xây dựng tác vụ chạy theo thời điểm đáng tin cậy trên Alibaba Cloud, cần chọn **đúng hình thức: per-object delayed message, recurring cron hay short workflow wait**, hiểu **scheduling window, units/UTC, retention và retry**, lưu **deadline và generation trong source of truth**, dùng **transactional outbox, conditional transition và idempotency**, có **reconciliation + DLQ**, đo **deadline-to-completion p99** và dự toán **burst capacity/TCO**. Mục tiêu cuối cùng là **trạng thái nghiệp vụ đúng và có thể khôi phục**, không chỉ là một message đến consumer.


