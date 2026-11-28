# Thử lại qua queue với TTL và DLX trong RabbitMQ

## 1. Bài toán: xử lý lỗi tạm thời mà không tạo vòng lặp nóng

Trong hệ thống nhắn tin bất đồng bộ, publisher gửi message qua **exchange**, RabbitMQ định tuyến tới **queue** qua binding/routing key, còn Java/Spring AMQP consumer đọc và thực hiện tác vụ. Không phải lần xử lý nào cũng thành công: database có thể timeout, dịch vụ thanh toán trả `503`, API tồn kho tạm quá tải hoặc một bản dữ liệu chưa đủ điều kiện xử lý.

Một cách xử lý lỗi thiếu kiểm soát:

```java
// ANTI-PATTERN: lỗi lặp liên tục và không có khoảng nghỉ.
channel.basicNack(deliveryTag, false, true);
```

Với `requeue=true`, RabbitMQ có thể lập tức giao lại message. Nếu downstream vẫn lỗi, cùng message quay vòng nhiều lần mỗi giây, làm tăng CPU, network, database requests, logs và `redelivered`. Nhiều consumers cùng thử lại khiến sự cố downstream trầm trọng hơn.

Một mô hình kinh điển là **thử lại qua queue chờ có TTL và dead-letter exchange (DLX)**:

```text
Business queue
   │ consumer gặp lỗi tạm thời, basic.nack(requeue=false)
   ▼
Dead-letter exchange → Retry wait queue (TTL=5s)
                           │ message hết thời hạn chờ
                           ▼
                        DLX trở lại business exchange
                           │
                           ▼
                      Business queue → consumer thử lại
```

Thông điệp không liên tục nằm trong trạng thái `Unacked` ở consumer đang sleep. Trong thời gian chờ, nó nằm ở **retry queue** do broker quản lý. Nếu lỗi vĩnh viễn hoặc đã vượt retry budget, cần chuyển sang **terminal DLQ/parking queue** để điều tra, không quay vòng vô hạn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **requeue ngay**, **dead-letter**, **delayed retry**, **terminal DLQ** và **business reconciliation**.
2. Khai báo đầy đủ exchange, queue, binding, `x-message-ttl`, `x-dead-letter-exchange` và `x-dead-letter-routing-key`.
3. Hiểu sự khác nhau giữa `basic.nack(requeue=false)`, `basic.nack(requeue=true)` và `basic.ack`, cũng như trách nhiệm về message khi chuyển từ source queue sang retry queue.
4. Thiết kế **retry budget hữu hạn**, chọn lỗi tạm thời/vĩnh viễn, backoff, idempotency và xử lý tình huống `UNKNOWN`.
5. Thực hành bằng Java RabbitMQ Client và Spring AMQP, quan sát `x-death`, TTL, returns/confirms và queue states.
6. Nhận biết các giới hạn: **head-of-line blocking**, mất message khi DLX không an toàn, thứ tự xử lý thay đổi, áp lực RAM/đĩa, queue migration và quyền bảo mật.

Bài thuộc chương **Thử lại và thông điệp lỗi** của mô-đun RabbitMQ, đặt trong bối cảnh xây dựng ứng dụng Java/Spring AMQP có publisher confirms, consumer acknowledgements, quorum queues, giới hạn tải và vận hành cluster. Phần ví dụ được thiết kế cho **lab riêng**, không tự thay đổi queue production.

## 2. Retry không chỉ là “đọc message lần nữa”

### 2.1. Năm hành động khác nhau

| Hành động | Thao tác minh họa | Hậu quả |
|---|---|---|
| **ACK thành công** | `basicAck(tag, false)` | Broker coi delivery đã xong; không tự retry bản đó |
| **Requeue ngay** | `basicNack(tag, false, true)` | Message được đưa trở lại để broker có thể giao tiếp |
| **Dead-letter khi reject** | `basicNack(tag, false, false)` | Message rời source queue qua DLX nếu cấu hình; nếu không có DLX phù hợp có thể mất |
| **Publish lại có kiểm soát** | Gửi một message tới retry/parking exchange rồi ACK source sau confirm | Có thể đặt attempt metadata/routing riêng; phải xử lý publish ACK/return và crash window |
| **Terminal park** | Gửi/đưa message sang DLQ và dừng retry tự động | Giữ bằng chứng và mở quy trình điều tra/replay, không có nghĩa nghiệp vụ đã thành công |

Trong mô hình **broker-managed DLX** của bài này, `basicNack(tag, false, false)` được dùng để chuyển message từ **main queue** vào **retry wait queue** qua DLX. Sau TTL, retry wait queue dead-letter message trở lại exchange chính. Điều này chỉ hoạt động khi topology được khai báo chính xác; không phải lệnh `nack` tự biết “đợi 5 giây”.

### 2.2. Phân loại lỗi trước khi retry

| Ví dụ lỗi | Phân loại thường gặp | Hành động đề xuất |
|---|---|---|
| DB timeout, connection pool nghẽn ngắn hạn | Có thể khôi phục | Retry sau delay, backoff, giới hạn lần thử |
| API ngoài trả `429` và có `Retry-After` | Rate limit tạm thời | Tôn trọng deadline/rate limit, không tăng concurrency mù |
| API trả `503`, circuit breaker mở | Tạm thời | Chờ trước retry, theo dõi provider status |
| JSON thiếu trường bắt buộc, schema không hỗ trợ | Vĩnh viễn nếu chưa sửa dữ liệu | Terminal DLQ ngay; không retry vô hạn |
| Chữ ký/token không hợp lệ, không được phép dùng tenant | Vĩnh viễn/vi phạm bảo mật | Reject/park có kiểm soát; không log thông tin bí mật |
| Order chưa được tạo nhưng event thanh toán đã đến | Có thể là dependency gap | Chờ/reconcile theo orderId/version; không requeue nóng |
| Payment provider timeout sau khi có thể đã thu tiền | **Kết quả không rõ** | Tra cứu theo business idempotency key, không gọi charge mù |
| Tác vụ quá business deadline | Hết giá trị | Đánh dấu expired/cancelled theo contract, không retry bằng TTL mới |

Không thể chỉ dựa vào HTTP code để kết luận tất cả trường hợp; phải có **error taxonomy** và business invariant. Ví dụ `404` của một bản dữ liệu vừa được tạo có thể tạm thời do eventual consistency, nhưng `404` của entity đã bị xóa vĩnh viễn có thể không nên retry.

### 2.3. Retry có điều kiện dừng

Mỗi loại message nên có:

- `maxAttempts`: tổng **số lần consumer xử lý**, bao gồm lần đầu.
- `maxElapsedTime` hoặc `deadline`: giới hạn thời gian từ khi tạo nghiệp vụ, không tính lại mỗi vòng DLX.
- `backoff` và có thể **jitter** để tránh một lượng lớn message cùng quay lại đồng thời.
- `terminal action`: parking, manual review, compensating action hoặc hủy theo hợp đồng nghiệp vụ.
- `idempotency key`: giữ nguyên qua retries và redeliveries.

Ví dụ một lệnh nhập kho có tổng cộng **3 lần thử**: lần 1 lỗi → chờ 5 giây; lần 2 lỗi → chờ 5 giây; lần 3 lỗi → terminal DLQ. Không được dùng `maxAttempts=3` rồi cho loop vô hạn chỉ vì `basic.nack(requeue=false)` vẫn được gọi sau lần thứ ba.

## 3. Sơ đồ TTL + DLX có đầy đủ chiều đi và chiều về

### 3.1. Topology lab: một retry queue TTL cố định

```mermaid
flowchart TD
    P["Publisher / Outbox"] -->|"work.run"| MAINX{"lab.retry.main.x<br/>direct"}
    MAINX --> MAIN[("lab.retry.work.q<br/>main queue")]
    MAIN -->|"basic.deliver"| C["Business consumer<br/>manual ACK"]
    C -->|"Commit thành công"| ACK["basic.ack"]
    C -->|"Lỗi tạm: nack(false,false)"| RETRYX{"lab.retry.wait.x<br/>DLX của main"}
    RETRYX -->|"wait.5s"| WAIT[("lab.retry.wait.5s.q<br/>message-ttl=5000")]
    WAIT -->|"expired → DLX"| MAINX
    C -->|"Hết retry budget / lỗi vĩnh viễn<br/>confirm park rồi ACK"| PARKX{"lab.retry.failed.x"}
    PARKX -->|"failed"| DLQ[("lab.retry.failed.q<br/>terminal DLQ")]
```

Các thông số liên kết:

| Thành phần | Tên lab | Cấu hình quan trọng |
|---|---|---|
| Exchange nguồn | `lab.retry.main.x` | `direct`, routing key `work.run` |
| Queue công việc | `lab.retry.work.q` | Durable; DLX = `lab.retry.wait.x`, dead-letter key = `wait.5s` |
| Exchange retry | `lab.retry.wait.x` | `direct`; bind `wait.5s` tới retry wait queue |
| Queue chờ | `lab.retry.wait.5s.q` | `x-message-ttl=5000`; DLX = `lab.retry.main.x`, key = `work.run` |
| Exchange lỗi cuối | `lab.retry.failed.x` | `direct`, routing key `failed` |
| Queue lỗi cuối | `lab.retry.failed.q` | Durable, **không tự đặt TTL ngắn** nếu cần điều tra |

Main queue **không** tự trỏ DLX tới terminal DLQ: với topology này, mọi `nack(requeue=false)` từ main sẽ đi vào retry wait queue. Vì vậy **lần xử lý cuối cần một chiến lược khác** (ví dụ publisher có xác nhận chuyển message sang terminal exchange rồi ACK source). Nếu chỉ NACK tiếp ở lần cuối, message vẫn quay lại retry.

### 3.2. Hành trình một message qua hai lần retry

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant M as Main queue
    participant C as Consumer
    participant W as Retry wait queue (5s)
    participant F as Terminal DLQ
    P->>M: Publish eventId=evt-501
    M->>C: Deliver lần 1
    C-->>M: basic.nack(requeue=false)
    M->>W: Dead-letter: reason=rejected
    Note over W: Chờ TTL 5 giây
    W->>M: Expired → DLX route về main
    M->>C: Deliver lần 2, x-death có rejection history
    C-->>M: basic.nack(requeue=false)
    M->>W: Dead-letter lần 2
    Note over W: Chờ TTL 5 giây nữa
    W->>M: Expired → quay lại main
    M->>C: Deliver lần 3
    C->>F: Publish terminal + publisher confirm
    C-->>M: ACK source sau khi park được xác nhận
```

**Quan trọng:** sơ đồ mô tả semantics lý tưởng của topology và một workflow terminal-park có publisher confirms. Nó **không** chứng minh DLX mặc định là transaction nguyên tử hoặc at-least-once dead-lettering. RabbitMQ có thể không chuyển được message khi DLX target thiếu, không có quorum hoặc route sai. Phần độ tin cậy sẽ phân tích riêng.

### 3.3. ACK và publish confirm không thể thay thế nhau

Ở **publisher gốc**, confirm ACK nói broker đã nhận publish theo semantics queue/exchange, không phải consumer xử lý thành công. Ở **consumer**, `basic.ack` nói delivery được hoàn tất; nó không phải API “đặt lịch retry”.

Khi **consumer tự publish** một bản vào terminal queue, có hai sự kiện độc lập:

1. Broker xác nhận **bản publish terminal** đã có route/được chấp nhận.
2. Consumer ACK **delivery nguồn** sau khi hoàn tất việc chuyển giao bền vững.

Mất kết nối ở giữa có thể tạo **hai bản** (một ở terminal, một được redeliver ở source). Vì vậy cần business `eventId` ổn định và dedup/idempotency; không hứa exactly-once end-to-end chỉ bằng confirms + ACK.

## 4. Các cơ chế RabbitMQ làm nên vòng retry

### 4.1. `basic.nack(requeue=false)`: kích hoạt dead-letter

Trong AMQP 0-9-1, khi consumer gọi:

```java
channel.basicNack(deliveryTag, false, false);
```

RabbitMQ sẽ loại delivery khỏi queue nguồn theo cơ chế negative acknowledgement. **Nếu queue nguồn có DLX**, broker republish message sang DLX. Nếu DLX/binding không hợp lệ hoặc dead-letter target không sẵn sàng, message **có thể bị mất** tùy queue type/dead-letter strategy.

Ngược lại:

```java
channel.basicNack(deliveryTag, false, true);
```

có nghĩa **requeue**, không kích hoạt DLX vì `requeue=true` theo cơ chế reject-for-dead-letter. Broker có thể giao lại rất nhanh, gây hot loop; muốn chờ 5 giây trong topology này phải đi nhánh `requeue=false` để message tới wait queue.

### 4.2. `x-message-ttl` ở wait queue là bộ đếm thời gian tương đối

```java
channel.queueDeclare(
    "lab.retry.wait.5s.q",
    true, false, false,
    java.util.Map.of(
        "x-message-ttl", 5_000,
        "x-dead-letter-exchange", "lab.retry.main.x",
        "x-dead-letter-routing-key", "work.run"
    )
);
```

Queue này không có consumer. Khi message nằm trong queue lâu hơn 5.000 ms, nó không còn hợp lệ để giao; broker xử lý **expired** và dead-letter nó về main exchange qua routing key `work.run`.

**Không coi TTL=5.000 ms là SLA chính xác 5.000 ms.** RabbitMQ không hứa message sẽ xuất hiện ở main queue đúng mili giây 5.000: cleanup/dead-letter có thể trễ. Với message deadline tuyệt đối như OTP, vẫn cần `expiresAt` do ứng dụng kiểm chứng.

### 4.3. Hai DLX trong một vòng không nhất thiết cùng exchange

- **Main queue DLX** dùng khi consumer reject: `main queue → lab.retry.wait.x → wait queue`.
- **Wait queue DLX** dùng khi message expire: `wait queue → lab.retry.main.x → main queue`.

Cả hai là **exchange bình thường**, cần khai báo và binding đúng. Không có “DLQ mặc định” được RabbitMQ tạo khi chỉ bật TTL, và `dead-letter-exchange` không tự biết queue nào là retry/parking.

### 4.4. `x-death`: theo dõi lịch sử broker dead-letter

Sau một vòng, RabbitMQ có thể đưa trong header AMQP 0-9-1:

```text
x-death:
  {queue: "lab.retry.work.q", reason: rejected, count: 1, ...}
  {queue: "lab.retry.wait.5s.q", reason: expired, count: 1, ...}
```

Sau vòng thứ hai, broker có thể nén lịch sử theo **cặp (queue, reason)**, tăng `count`, không tạo một entry mới cho mọi lượt đi. Ở lần đầu message đến main queue, có thể chưa có `x-death`.

Một consumer có thể đọc **số lần `rejected` từ đúng main queue** để giải thích lần thử kế tiếp, nhưng phải hiểu đây **không phải** business attempt ledger hoàn chỉnh:

- Publisher có thể republish message mới hoặc operator replay rồi lịch sử `x-death` thay đổi/biến mất.
- Delivery có thể thất bại do crash/connection loss rồi requeue mà không qua DLX rejection.
- Queue đổi tên/migrate hoặc consumer đổi retry strategy khiến cùng operation có history khác.
- `x-death` không cho biết payment provider đã thu tiền mấy lần.

**Trong production, business operation ID + retry budget lưu bền** là nguồn có thể kiểm toán khi ảnh hưởng tài chính; `x-death` phục vụ chẩn đoán và một số điều khiển cục bộ của chính workflow DLX đang kiểm soát.

### 4.5. Per-message `expiration` có thể bị gỡ khi dead-letter

RabbitMQ có thể ghi `x-death.original-expiration` và gỡ `expiration` gốc khi dead-letter để message không tự hết hạn lần nữa trong mọi queue đích. Vì vậy khi dùng vòng retry dựa trên **queue-level `x-message-ttl`**, mỗi lần message **đi vào wait queue** sẽ chịu TTL của wait queue tương ứng.

Đừng suy từ property `expiration=null` trong terminal DLQ rằng message chưa từng có TTL trước đó. Đồng thời, việc chuyển message qua DLX **không khôi phục business deadline** — phải mang `expiresAt` trong payload/header riêng khi domain yêu cầu.

## 5. Chọn thời gian chờ: cố định, tăng dần và deadline

### 5.1. Một retry queue có TTL cố định

Topology tối thiểu dùng `x-message-ttl=5000` cho tất cả message trong `wait.5s.q`. Mọi lần reject đều phải chờ **khoảng ít nhất thời hạn của queue**, và thực tế có thể dài hơn do broker scheduling/backlog.

Ưu điểm:

- Dễ khai báo, dễ quan sát `Ready`, `x-death`, `expired` và routing.
- Tách consumer khỏi thao tác `Thread.sleep(5000)` khi đang giữ delivery `Unacked`.
- Có thể dùng với nhiều phiên bản RabbitMQ AMQP 0-9-1, không đòi plugin trì hoãn.

Giới hạn:

- Không tự tăng backoff theo số lần thử.
- Không có tự động `maxAttempts`: nếu cứ reject, message có thể lặp vô hạn.
- Không bảo đảm thứ tự xử lý sau khi message đi ra/vào queue khác.
- Đường DLX có thể mất message nếu target không nhận và strategy không bảo đảm.
- Queue vẫn chiếm memory/disk khi lưu lượng lỗi tăng; TTL không biến chi phí lưu trữ thành 0.

### 5.2. Backoff bằng các TTL buckets

Khi cần tăng khoảng chờ, có thể tạo **một số lượng queue chờ hữu hạn**:

```text
Attempt 1 fail  → retry.5s.q  (TTL=5.000 ms)
Attempt 2 fail  → retry.30s.q (TTL=30.000 ms)
Attempt 3 fail  → retry.2m.q  (TTL=120.000 ms)
Attempt 4 fail  → terminal.failed.q
```

Mỗi queue chờ có `x-message-ttl` riêng và **DLX quay lại business exchange**. Consumer hoặc một retry dispatcher quyết định **bucket nào** cho lần lỗi tiếp theo. Khi main queue chỉ có một `x-dead-letter-routing-key` cố định, nó **không thể tự động** chọn bucket theo attempt; muốn dynamic route phải có bước republish có kiểm soát, routing theo policy/plugin phù hợp hoặc kiến trúc khác.

Không tạo hàng triệu queues theo mỗi event/delay. Queue metadata, monitoring, queue leaders và replication có chi phí vận hành, đặc biệt với quorum queues. Hữu hạn 3–5 buckets thường dễ quản lý hơn một queue cho mỗi message, nhưng số lượng phải dựa trên SLA thực tế.

### 5.3. Vì sao per-message TTL trên cùng một retry queue dễ bị lệch?

Giả sử một queue chờ nhận:

```text
Head  → A: expiration="120000" (2 phút)
        B: expiration="5000"   (5 giây)
Tail  → C: expiration="30000"  (30 giây)
```

B có thể đã **hết TTL** sau 5 giây nhưng chưa được RabbitMQ dead-letter ngay vì A còn ở **đầu queue**. RabbitMQ không cam kết quét mọi message đã hết hạn ở mọi vị trí queue vào đúng deadline; per-message TTL có thể gặp **head-of-line blocking**.

Queue-level TTL cố định cho từng bucket giảm bất ngờ này vì các message cùng queue có cùng khoảng chờ tương đối; tuy vậy, broker vẫn không phải bộ lập lịch chính xác từng mili giây.

**Không dùng một per-message TTL queue hỗn hợp cho scheduler có deadline nghiêm ngặt** nếu nghiệp vụ đòi delay chính xác. Một scheduler bền vững với `next_attempt_at`, hoặc tính năng trì hoãn được RabbitMQ version hỗ trợ, có thể phù hợp hơn.

### 5.4. Backoff và jitter phải được thiết kế rõ

Một kế hoạch giả định cho API tạm quá tải:

| Attempt số | Khi attempt thất bại | Chờ đề xuất | Lần kế tiếp |
|---:|---|---:|---|
| 1 | DB/API tạm lỗi | 5 giây | 2 |
| 2 | Vẫn lỗi | 30 giây | 3 |
| 3 | Vẫn lỗi | 2 phút | 4 |
| 4 | Vẫn lỗi | Không retry tự động | Terminal parking |

Khi tính backoff ở tầng ứng dụng, có thể dùng:

\[
d_n = \min(d_{max}, d_{base} \times 2^{n-1}).
\]

Với lượng message cùng lỗi (thí dụ provider outage), thêm jitter có giới hạn và **bounded dispatcher** để tránh một cơn bão retry cùng thời điểm. Một queue TTL cố định không tự có jitter; muốn jitter per-message cần chấp nhận các hạn chế per-message TTL hoặc dùng scheduler khác.

### 5.5. Tổng deadline khác với delay giữa attempts

Message có thể mất thời gian ở các nơi:

```text
Outbox trước publish
  + Ready trong main queue
  + thời gian consumer xử lý
  + Retry wait queue
  + Ready lần tiếp theo
  + thời gian retry
```

Nếu `maxElapsedTime=2 phút` tính từ lúc tạo business operation, consumer cần kiểm tra **deadline tuyệt đối** (ví dụ `businessExpiresAt`) trước khi chạy side effect. Cứ dead-letter 5 giây mỗi vòng rồi dùng TTL queue như đồng hồ tổng sẽ không phát hiện được thời gian chờ ở outbox, main queue hoặc downtime của consumer.

## 6. Tín hiệu ACK, queue TTL và DLX trong một lần xử lý

### 6.1. Từ main queue sang retry queue

Khi xử lý lỗi tạm thời, main consumer gọi:

```java
channel.basicNack(deliveryTag, false, false);
```

Chú ý hai tham số boolean:

- `multiple=false`: chỉ xử lý **delivery này**; không NACK các delivery trước đó trên channel.
- `requeue=false`: yêu cầu **reject/dead-letter** thay vì trả thẳng về main queue.

Nếu queue main khai báo `x-dead-letter-exchange=lab.retry.wait.x`, broker republish message sang exchange wait. Exchange sử dụng `wait.5s` để route vào queue có TTL.

**RabbitMQ không gửi một publisher confirm về consumer cho việc dead-letter thành công trong mô hình thông thường.** Một lời gọi `basicNack` không phải bằng chứng terminal/ retry target đã lưu message. Nếu DLX thiếu, route sai hoặc target không khả dụng, có nguy cơ mất message trên đường đi.

### 6.2. Từ retry wait queue trở lại main

Queue chờ không có consumer:

```text
RabbitMQ nhận message vào retry wait queue
   → clock TTL tại queue này
   → expired (khi tới điều kiện xử lý)
   → dead-letter sang lab.retry.main.x với work.run
   → main queue nhận bản message mới để giao lại
```

**Không bật consumer trên retry wait queue** nếu mục tiêu của nó là delay-by-expiration. Nếu ai đó subscribe rồi ACK message trước khi hết hạn, message biến mất ở bước đợi và **không quay về main**.

### 6.3. Khi main và wait đều là durable queues

`durable=true` bảo vệ **khai báo queue** qua broker restart; `deliveryMode=2` áp dụng cho message persistent trên AMQP 0-9-1 và phù hợp với durable queues. Nhưng durability **không tự bảo đảm** mọi dead-letter republish thành công. Quorum queue replication cũng không thay thế việc kiểm tra dead-letter safety, đúng DLX routing và target health.

Nếu dữ liệu có giá trị cao, đánh giá **quorum queue + at-least-once dead-lettering** nơi tính năng được hỗ trợ/configured đúng, hoặc **application-managed republish có publisher confirms rồi ACK source** (vẫn cần idempotency). Cả hai có đánh đổi về chi phí và recovery semantics.

### 6.4. Vì sao retry không đảm bảo thứ tự business event?

Giả sử queue chính có:

```text
M1 = OrderCreated(orderId=ORD-501, version=1)
M2 = OrderPaid(orderId=ORD-501, version=2)
```

M1 lỗi rồi chuyển sang wait queue 30 giây. M2 được consumer khác xử lý trong lúc M1 chờ. Khi M1 trở về main queue, nó có thể ở **sau** M2 đã ACK.

Vì thế:

- Nếu yêu cầu per-`orderId` ordering, dùng **aggregateVersion + DB guard** và chiến lược chờ/reconcile key đang thiếu.
- Nếu consumer có nhiều threads/instances, `prefetch=1` mỗi consumer **không** tạo global order.
- Với việc áp dụng side effect, cần inbox/idempotency để không nhân đôi khi publisher retry hoặc consumer redelivery.

### 6.5. Khi nào không nên dùng TTL+DLX?

- Cần **retry ở chính xác timestamp** thay vì delay xấp xỉ.
- Cần **quyền ưu tiên/ordering chặt** và không chấp nhận event mới vượt event cũ.
- Có hàng triệu messages với delay tùy biến đa dạng, per-message TTL queue gây head-of-line.
- Có yêu cầu safety cao nhưng deployment không hỗ trợ dead-letter at-least-once và không thể chấp nhận message loss.
- Business operation có side effect ngoài khó idempotent; retry “cứ thử lại” có nguy cơ thu tiền hai lần.

Trong các tình huống đó, cần cân nhắc scheduler bền vững, outbox/attempt table, query trạng thái provider hoặc tính năng delayed retry của quorum queue khi broker version đáp ứng.

## 7. RabbitMQ 4.3+ có native delayed retry cho quorum queue

Từ **RabbitMQ 4.3**, quorum queues có tính năng **delayed retry** theo linear backoff khi message bị trả về queue; khác với cấu trúc dùng một **vòng DLX + TTL** của bài này. RabbitMQ 4.4 còn có các cách trì hoãn delivery theo thời điểm bằng `x-opt-delivery-time` cho quorum queues. Tham khảo [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) theo version đang chạy.

Ví dụ policy riêng cho quorum queues (với RabbitMQ version hỗ trợ):

```bash
rabbitmqctl set_policy lab-qq-delayed-retry '^lab[.]critical[.]' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --priority 10 --apply-to quorum_queues
```

Tính năng native:

- Giữ message trong mô hình delivery của quorum queue thay vì phải dead-letter qua một retry wait queue chỉ để chờ.
- Cho phép backoff tăng tuyến tính theo các cơ chế `delivery-count` và cấu hình retry type.
- Giúp tránh một số rủi ro/overhead của vòng dead-letter truyền thống.
- **Không biến retry thành exactly-once**, không thay thế idempotency, business deadline và terminal failure policy.

Để chọn giữa native retry và TTL+DLX, trước hết kiểm tra **RabbitMQ version, loại queue, policy, client protocol và hạn chế tương ứng**. Không áp dụng key `delayed-retry-type` cho classic queues hoặc bản RabbitMQ cũ rồi kỳ vọng broker tự hiểu. Cấu hình trên chỉ là **ví dụ để đối chiếu**, không phải lệnh cần thực thi trên cluster đang dùng.

Tài liệu chính thức: [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) và [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).

## 8. Khai báo topology Java Client: vòng DLX có terminal queue riêng

Ví dụ sử dụng **RabbitMQ Java Client 5.x, Java 17+**. Cần đặt `RABBITMQ_URI` qua environment/secret, ví dụ trên vhost lab. Không nhúng username/password thật vào mã hoặc log.

### 8.1. Tạo exchange trước queue

```java
import com.rabbitmq.client.BuiltinExchangeType;
import java.util.Map;

channel.exchangeDeclare(
    "lab.retry.main.x", BuiltinExchangeType.DIRECT, true
);
channel.exchangeDeclare(
    "lab.retry.wait.x", BuiltinExchangeType.DIRECT, true
);
channel.exchangeDeclare(
    "lab.retry.failed.x", BuiltinExchangeType.DIRECT, true
);
```

Sau đó khai báo queue main với DLX trỏ **đi ra retry exchange**:

```java
channel.queueDeclare(
    "lab.retry.work.q", true, false, false,
    Map.of(
        "x-queue-type", "classic",
        "x-dead-letter-exchange", "lab.retry.wait.x",
        "x-dead-letter-routing-key", "wait.5s"
    )
);
channel.queueBind(
    "lab.retry.work.q", "lab.retry.main.x", "work.run"
);
```

Retry wait queue có `x-message-ttl` và DLX trỏ **quay về main exchange**:

```java
channel.queueDeclare(
    "lab.retry.wait.5s.q", true, false, false,
    Map.of(
        "x-queue-type", "classic",
        "x-message-ttl", 5_000,
        "x-dead-letter-exchange", "lab.retry.main.x",
        "x-dead-letter-routing-key", "work.run"
    )
);
channel.queueBind(
    "lab.retry.wait.5s.q",
    "lab.retry.wait.x",
    "wait.5s"
);
```

Cuối cùng, tạo **terminal DLQ**, không có DLX quay lại main:

```java
channel.queueDeclare(
    "lab.retry.failed.q", true, false, false,
    Map.of("x-queue-type", "classic")
);
channel.queueBind(
    "lab.retry.failed.q", "lab.retry.failed.x", "failed"
);
```

Các đoạn này là **các phần topology dùng chung một channel đã mở**, không phải chương trình độc lập nếu chưa có `channel` và connection factory. Bài lab hoàn chỉnh ở phần 10 ghép các bước thành một chương trình có kiểm tra kết quả.

### 8.2. Vì sao không khai báo `x-message-ttl` trên main queue?

Nếu đặt TTL ngắn trên main queue, message có thể hết hạn **trước khi consumer kịp xử lý** trong đợt backlog, rồi bị dead-letter như lỗi `expired`. Điều đó khác với **retry sau lỗi tạm thời của một consumer** và có thể dẫn đến mất việc.

Trong ví dụ này:

- Main queue **không có TTL dùng để chờ retry**; nếu cần business retention, đó là quyết định riêng.
- Retry queue có TTL **5 giây**, chỉ giữ message sau khi main consumer reject.
- Terminal DLQ không đặt TTL ngắn để còn có thể điều tra/replay; retention của DLQ phải được quản lý rõ ràng.

### 8.3. Sửa topology bằng policy trong môi trường thật

Trong RabbitMQ, các optional arguments như `x-dead-letter-exchange`, `x-dead-letter-routing-key`, `x-message-ttl` có thể được quản lý qua **policies**:

```bash
# Ví dụ trên CLI của broker/vhost LAB, pattern thật hẹp.
rabbitmqctl set_policy lab-main-dlx '^lab[.]retry[.]work[.]q$' \
  '{"dead-letter-exchange":"lab.retry.wait.x","dead-letter-routing-key":"wait.5s"}' \
  --apply-to queues

rabbitmqctl set_policy lab-wait-ttl '^lab[.]retry[.]wait[.]5s[.]q$' \
  '{"message-ttl":5000,"dead-letter-exchange":"lab.retry.main.x","dead-letter-routing-key":"work.run"}' \
  --apply-to queues
```

**Chỉ là ví dụ thay thế cho hardcoded `x-` arguments, không phải chạy cùng lúc rồi trông đợi policy ghi đè arguments.** Queue arguments được khai báo trực tiếp có precedence so với user policy cho cùng thuộc tính; operator policy có quy tắc riêng. Nếu queue đã tồn tại với arguments khác, `queueDeclare` có thể ném `PRECONDITION_FAILED` làm đóng channel. Cần migration/provisioning rõ ràng, không xóa queue production để sửa nhanh.

Với production, ưu tiên policies khi cần SRE thay TTL/DLX mà không redeclare queue; giữ quyền thay policy ở vai trò vận hành được kiểm toán, dùng regex chính xác theo vhost và tách queue types/version.

## 9. Quản lý số lần thử và quyết định terminal

### 9.1. Định nghĩa attempt thống nhất

Giả sử `MAX_ATTEMPTS=3`:

```text
Lần consumer xử lý đầu tiên : attemptNo=1, x-death rejected(main)=0
Sau reject lần đầu + wait : attemptNo=2, x-death rejected(main)=1
Sau reject lần hai + wait : attemptNo=3, x-death rejected(main)=2
Lần 3 vẫn lỗi             : terminal park, không đi wait lần nữa
```

Chú ý phân biệt:

- `rejected` tại **main queue**: broker đã dead-letter message khỏi main vì consumer negative ack không requeue.
- `expired` tại **retry wait queue**: broker đã dead-letter message trở lại main khi hết TTL.
- `delivery_limit` của **quorum queue**: một cơ chế khác theo queue type và cấu hình.

Không cộng bừa `x-death.count` của mọi entries. Một chu kỳ gồm **hai lần dead-letter** nhưng chỉ **một lần consumer retry**; cộng `rejected+expired` sẽ tính gấp đôi.

### 9.2. Hàm đọc `x-death` an toàn theo queue và reason

Ví dụ Java 17 đọc thông tin RabbitMQ AMQP 0-9-1:

```java
import com.rabbitmq.client.AMQP;
import java.util.List;
import java.util.Map;

static int rejectedCount(
    AMQP.BasicProperties props, String mainQueue
) {
    Map<String, Object> headers = props.getHeaders();
    if (headers == null) return 0;

    Object value = headers.get("x-death");
    if (!(value instanceof List<?> entries)) return 0;

    for (Object obj : entries) {
        if (!(obj instanceof Map<?, ?> death)) continue;
        if (!mainQueue.equals(
                String.valueOf(death.get("queue"))
            )) continue;
        if (!"rejected".equals(
                String.valueOf(death.get("reason"))
            )) continue;

        Object rawCount = death.get("count");
        if (rawCount instanceof Number count) {
            return Math.toIntExact(count.longValue());
        }
    }
    return 0;
}
```

Đoạn này chỉ diễn giải **lịch sử dead-letter do broker cung cấp** của workflow lab. Production cần kiểm soát schema/property, giới hạn kích thước headers và có attempt ledger bền vững hoặc business operation state, nhất là khi operator có thể replay hoặc publisher tự republish event.

### 9.3. Khi hết số lần thử, không NACK lần cuối vào cùng DLX

Nếu main queue chỉ có DLX `lab.retry.wait.x`, đoạn này là **sai**:

```java
if (attemptNo >= MAX_ATTEMPTS) {
    channel.basicNack(tag, false, false);
    // Vẫn đi tới WAIT QUEUE vì DLX cố định của main!
}
```

Muốn chuyển sang terminal queue khi hết budget, cần một **đường ra riêng**:

- **Application-managed terminal republish:** publisher gửi `failed` tới terminal exchange, đợi publisher confirm + kiểm tra mandatory return, rồi mới ACK source.
- **Dead-letter strategy được thiết kế cho terminal:** dùng routing/policy/scheduler tách nhóm message nếu phù hợp queue semantics.
- **Dùng built-in delivery-limit trên quorum** cho một số workload poison-message, với DLX terminal phù hợp; không nhầm nó với số lần gọi business API khi các hành vi requeue/republish khác nhau.

Trong code thực hành, chúng ta dùng cách đầu tiên để nhìn rõ ranh giới publish/ACK và khả năng duplicate.

### 9.4. Cách ghi trạng thái lỗi cuối

Terminal message nên mang metadata có thể audit:

```json
{
  "eventId": "evt-501",
  "operationId": "op-501",
  "failureCategory": "TEMPORARY_EXHAUSTED",
  "attemptNo": 3,
  "firstSeenAt": "2026-11-28T03:00:00Z",
  "traceId": "trace-501"
}
```

Đây là **ví dụ metadata nghiệp vụ**, không phải fields RabbitMQ tự thêm. Không log full payload chứa tài khoản thanh toán, PII hoặc secret. Lưu event ID và business operation ID ổn định qua các vòng retry; nếu tạo attempt ID riêng cho lượt publish terminal thì dùng nó để correlation publisher confirm, **không thay business event ID**.

### 9.5. Mọi hướng chuyển giao đều có failure window

Giả sử consumer nhận M1 ở main, publish terminal thành công rồi crash trước ACK main. RabbitMQ có thể giao lại M1 trong khi terminal DLQ **đã có một bản**. Mục tiêu thực tế thường là **at-least-once handoff + idempotent processing/parking**.

Trường hợp ngược lại, consumer **ACK main trước khi terminal publish được xác nhận**, sau đó publisher bị lỗi: M1 có thể biến mất khỏi main mà terminal chưa có gì. Đây là lý do phải **publish và xác nhận trước ACK**, nhưng không hứa nó là một distributed transaction.

## 10. Java Client hoàn chỉnh: retry hai lần rồi terminal park

Chương trình này cố ý dùng **một main consumer với prefetch 1**, một publisher gốc và một **channel/connection riêng cho terminal publish** để dễ phân tích. Nó mô phỏng bốn business events:

| Event | Failure mode trong lab | Kết quả mong đợi |
|---|---|---|
| `evt-ok` | `OK` | Xử lý thành công ngay, ACK |
| `evt-flaky` | `FLAKY_TWO` | Lỗi ở attempt 1 và 2, hai lần TTL retry, thành công ở attempt 3 |
| `evt-bad` | `PERMANENT` | Lỗi vĩnh viễn, publish terminal rồi ACK ở attempt 1 |
| `evt-stuck` | `ALWAYS_FAIL` | Lỗi ở cả 3 attempts, hai lần TTL retry, rồi terminal |

**Lưu ý:** `simulateBusiness` không ghi database; đây là thực hành **đường giao message và retry routing**. Khi đưa vào sản xuất phải thay bằng transaction/idempotency có kiểm soát, kiểm tra business deadline và bắt lỗi theo taxonomy thực tế.

### 10.1. Chương trình Java 17+ (chỉ cần RabbitMQ Java Client)

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public final class TtlDlxRetryLab {
    static final String MAIN_X = "lab.retry.main.x";
    static final String MAIN_Q = "lab.retry.work.q";
    static final String WAIT_X = "lab.retry.wait.x";
    static final String WAIT_Q = "lab.retry.wait.5s.q";
    static final String FAIL_X = "lab.retry.failed.x";
    static final String FAIL_Q = "lab.retry.failed.q";

    static final String MAIN_KEY = "work.run";
    static final String WAIT_KEY = "wait.5s";
    static final String FAIL_KEY = "failed";
    static final int MAX_ATTEMPTS = 3;

    static final class PermanentFailure extends Exception {
        PermanentFailure(String message) { super(message); }
    }

    static final class TransientFailure extends Exception {
        TransientFailure(String message) { super(message); }
    }

    static void declareTopology(Channel admin) throws Exception {
        admin.exchangeDeclare(
            MAIN_X, BuiltinExchangeType.DIRECT, true
        );
        admin.exchangeDeclare(
            WAIT_X, BuiltinExchangeType.DIRECT, true
        );
        admin.exchangeDeclare(
            FAIL_X, BuiltinExchangeType.DIRECT, true
        );

        admin.queueDeclare(
            MAIN_Q, true, false, false,
            Map.of(
                "x-queue-type", "classic",
                "x-dead-letter-exchange", WAIT_X,
                "x-dead-letter-routing-key", WAIT_KEY
            )
        );
        admin.queueDeclare(
            WAIT_Q, true, false, false,
            Map.of(
                "x-queue-type", "classic",
                "x-message-ttl", 5_000,
                "x-dead-letter-exchange", MAIN_X,
                "x-dead-letter-routing-key", MAIN_KEY
            )
        );
        admin.queueDeclare(
            FAIL_Q, true, false, false,
            Map.of("x-queue-type", "classic")
        );

        admin.queueBind(MAIN_Q, MAIN_X, MAIN_KEY);
        admin.queueBind(WAIT_Q, WAIT_X, WAIT_KEY);
        admin.queueBind(FAIL_Q, FAIL_X, FAIL_KEY);
    }

    static int countRejectedFromMain(AMQP.BasicProperties p) {
        Map<String, Object> headers = p.getHeaders();
        if (headers == null) return 0;
        Object history = headers.get("x-death");
        if (!(history instanceof List<?> entries)) return 0;

        for (Object obj : entries) {
            if (!(obj instanceof Map<?, ?> m)) continue;
            if (!MAIN_Q.equals(String.valueOf(m.get("queue")))) {
                continue;
            }
            if (!"rejected".equals(
                String.valueOf(m.get("reason"))
            )) {
                continue;
            }
            Object count = m.get("count");
            if (count instanceof Number number) {
                return Math.toIntExact(number.longValue());
            }
        }
        return 0;
    }

    static void simulateBusiness(
        String mode, int attempt
    ) throws PermanentFailure, TransientFailure {
        if ("PERMANENT".equals(mode)) {
            throw new PermanentFailure(
                "Schema/permission không hợp lệ"
            );
        }
        if ("ALWAYS_FAIL".equals(mode)) {
            throw new TransientFailure("Database vẫn timeout");
        }
        if ("FLAKY_TWO".equals(mode) && attempt <= 2) {
            throw new TransientFailure(
                "Database timeout tạm thời"
            );
        }
        if (!"OK".equals(mode) && !"FLAKY_TWO".equals(mode)) {
            throw new PermanentFailure("Failure mode không hỗ trợ");
        }
        // Production: thực hiện DB transaction + inbox, commit
        // rồi mới trở lại caller để consumer ACK.
    }

    static void publishInitial(
        Channel publisher, AtomicBoolean returned,
        String eventId, String mode
    ) throws Exception {
        returned.set(false); // Chỉ một publish outstanding ở LAB.
        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("text/plain")
                .deliveryMode(2)
                .build();
        String body = eventId + "|" + mode;

        publisher.basicPublish(
            MAIN_X, MAIN_KEY, true, props,
            body.getBytes(StandardCharsets.UTF_8)
        );
        publisher.waitForConfirmsOrDie(5_000);
        if (returned.get()) {
            throw new IllegalStateException(
                "MAIN_X không route được event=" + eventId
            );
        }
        System.out.println("PUBLISHED " + eventId);
    }

    static void publishTerminal(
        Channel parking, AtomicBoolean returned,
        Delivery delivery, int attempt, String category
    ) throws Exception {
        returned.set(false); // LAB: serial consumer, một park/lần.

        String eventId = delivery.getProperties().getMessageId();
        // Không sửa business eventId qua các retry.
        // Không copy x-death từ nguồn thành header do app tự đặt.
        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .correlationId(UUID.randomUUID().toString())
                .contentType("text/plain")
                .deliveryMode(2)
                .headers(Map.of(
                    "final-attempt", attempt,
                    "failure-category", category
                ))
                .build();

        parking.basicPublish(
            FAIL_X, FAIL_KEY, true, props,
            delivery.getBody()
        );
        // Không ACK source khi chưa có publish confirm.
        parking.waitForConfirmsOrDie(5_000);
        if (returned.get()) {
            throw new IllegalStateException(
                "Terminal message không được route tới DLQ"
            );
        }
        System.out.println(
            "PARKED " + eventId + " attempt=" + attempt
        );
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        // LAB: không recovery channel ngầm khi đang quan sát
        // broker x-death và confirm state.
        factory.setAutomaticRecoveryEnabled(false);

        // Dùng VHOST LAB TRỐNG vì queue names cố định.
        try (Connection adminConn =
                 factory.newConnection("retry-lab-admin");
             Connection pubConn =
                 factory.newConnection("retry-lab-publisher");
             Connection consumerConn =
                 factory.newConnection("retry-lab-consumer");
             Connection parkConn =
                 factory.newConnection("retry-lab-parking");
             Channel admin = adminConn.createChannel();
             Channel publisher = pubConn.createChannel();
             Channel source = consumerConn.createChannel();
             Channel parking = parkConn.createChannel()) {

            declareTopology(admin);
            source.basicQos(1);
            publisher.confirmSelect();
            parking.confirmSelect();

            AtomicBoolean initialReturned = new AtomicBoolean();
            AtomicBoolean parkingReturned = new AtomicBoolean();
            publisher.addReturnListener(
                r -> initialReturned.set(true)
            );
            parking.addReturnListener(
                r -> parkingReturned.set(true)
            );

            CountDownLatch completed = new CountDownLatch(4);
            AtomicInteger successes = new AtomicInteger();
            AtomicInteger parked = new AtomicInteger();
            AtomicReference<Exception> fatal =
                new AtomicReference<>();

            source.basicConsume(
                MAIN_Q, false, // manual ACK
                (consumerTag, delivery) -> {
                    long tag =
                        delivery.getEnvelope().getDeliveryTag();
                    String eventId =
                        delivery.getProperties().getMessageId();
                    int attempt =
                        countRejectedFromMain(
                            delivery.getProperties()
                        ) + 1;

                    try {
                        String body = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8
                        );
                        if (eventId == null || eventId.isBlank() ||
                            !body.startsWith(eventId + "|")) {
                            throw new PermanentFailure(
                                "Thiếu ID/payload không tương ứng"
                            );
                        }
                        String mode = body.substring(
                            eventId.length() + 1
                        );
                        System.out.printf(
                            "RECEIVED %s attempt=%d mode=%s%n",
                            eventId, attempt, mode
                        );

                        try {
                            simulateBusiness(mode, attempt);
                            // Với production: ACK SAU COMMIT.
                            source.basicAck(tag, false);
                            successes.incrementAndGet();
                            completed.countDown();
                            System.out.println("SUCCESS " + eventId);
                        } catch (PermanentFailure bad) {
                            publishTerminal(
                                parking, parkingReturned,
                                delivery, attempt, "PERMANENT"
                            );
                            source.basicAck(tag, false);
                            parked.incrementAndGet();
                            completed.countDown();
                        } catch (TransientFailure retryable) {
                            if (attempt < MAX_ATTEMPTS) {
                                System.out.println(
                                    "WAIT 5s for " + eventId
                                );
                                // Main DLX gửi sang retry wait queue.
                                source.basicNack(tag, false, false);
                            } else {
                                publishTerminal(
                                    parking, parkingReturned,
                                    delivery, attempt, "EXHAUSTED"
                                );
                                source.basicAck(tag, false);
                                parked.incrementAndGet();
                                completed.countDown();
                            }
                        }
                    } catch (Exception transferOrAckFailure) {
                        // Không ACK khi terminal transfer UNKNOWN.
                        // Main thread sẽ đóng consumer connection;
                        // broker có thể requeue unacked message.
                        // Không hot-requeue vô hạn tại đây.
                        fatal.compareAndSet(
                            null, transferOrAckFailure
                        );
                    }
                },
                consumerTag -> { }
            );

            publishInitial(
                publisher, initialReturned, "evt-ok", "OK"
            );
            publishInitial(
                publisher, initialReturned, "evt-flaky",
                "FLAKY_TWO"
            );
            publishInitial(
                publisher, initialReturned, "evt-bad",
                "PERMANENT"
            );
            publishInitial(
                publisher, initialReturned, "evt-stuck",
                "ALWAYS_FAIL"
            );

            long deadline = System.nanoTime() +
                TimeUnit.SECONDS.toNanos(60);
            while (completed.getCount() > 0 &&
                   fatal.get() == null &&
                   System.nanoTime() < deadline) {
                Thread.sleep(200);
            }

            if (fatal.get() != null) {
                throw new IllegalStateException(
                    "Không chắc handoff/ACK đã hoàn tất",
                    fatal.get()
                );
            }
            if (completed.getCount() != 0) {
                throw new IllegalStateException(
                    "Timeout: cần kiểm tra DLX, queue, consumer"
                );
            }

            System.out.printf(
                "SUCCESS=%d, PARKED=%d, FAILED_QUEUE_READY=%d%n",
                successes.get(), parked.get(),
                admin.queueDeclarePassive(FAIL_Q)
                    .getMessageCount()
            );
            if (successes.get() != 2 || parked.get() != 2) {
                throw new IllegalStateException(
                    "Kết quả khác kỳ vọng"
                );
            }
        }
    }
}
```

### 10.2. Kết quả mong đợi

Sau hai vòng wait queue TTL của các event retryable:

```text
PUBLISHED evt-ok
PUBLISHED evt-flaky
PUBLISHED evt-bad
PUBLISHED evt-stuck
RECEIVED evt-ok attempt=1 mode=OK
SUCCESS evt-ok
RECEIVED evt-flaky attempt=1 mode=FLAKY_TWO
WAIT 5s for evt-flaky
RECEIVED evt-bad attempt=1 mode=PERMANENT
PARKED evt-bad attempt=1
RECEIVED evt-stuck attempt=1 mode=ALWAYS_FAIL
WAIT 5s for evt-stuck
RECEIVED evt-flaky attempt=2 mode=FLAKY_TWO
WAIT 5s for evt-flaky
RECEIVED evt-stuck attempt=2 mode=ALWAYS_FAIL
WAIT 5s for evt-stuck
RECEIVED evt-flaky attempt=3 mode=FLAKY_TWO
SUCCESS evt-flaky
RECEIVED evt-stuck attempt=3 mode=ALWAYS_FAIL
PARKED evt-stuck attempt=3
SUCCESS=2, PARKED=2, FAILED_QUEUE_READY=2
```

**Thứ tự log là minh họa**, không phải thứ tự tuyệt đối RabbitMQ cam kết; scheduling và callback timing có thể khác. Điều cần chứng minh là:

1. `evt-flaky` xử lý **ba attempts** và cuối cùng thành công.
2. `evt-stuck` xử lý **ba attempts** rồi bị park, không tạo vòng vô hạn.
3. `evt-bad` park ngay vì lỗi vĩnh viễn.
4. Wait queue có `expired` trong `x-death`; main queue có `rejected` cho retryable messages.
5. Terminal DLQ giữ hai message, không có consumer đọc chúng trong lab.

### 10.3. Những giới hạn cố ý của code

- Chỉ dành cho **vhost lab trống**, bởi tên exchange/queue cố định. Nếu queue tồn tại với arguments khác, `PRECONDITION_FAILED` có thể đóng channel.
- `simulateBusiness` không làm transaction thật. Trong production, business operation phải idempotent, ACK sau commit, kiểm tra deadline.
- Code chỉ dùng một main consumer, một terminal publisher worker. Nếu nhiều consumers cùng dùng `parking` channel, phải quản lý thread safety/correlation đúng; không dùng chung một AMQP Channel cho nhiều publisher threads tùy tiện.
- `AtomicBoolean returned` chỉ đúng với **một publish đang chờ confirm tại một thời điểm trên từng publisher channel**. Production async nhiều in-flight cần unique attempt/correlation IDs, return callback và confirm sequence tracking.
- Nếu publish terminal đã tới broker nhưng confirm bị mất, source message có thể được redeliver sau khi connection đóng. Có thể xuất hiện **terminal duplicate**. Cần idempotency cho manual replay/parking ledger.
- Nếu consumer callback phát sinh lỗi không được phân loại, ví dụ schema/driver/library bug, code dừng lab thay vì liên tục `nack(requeue=true)`; production phải có supervisor, circuit breaker, metrics và retry taxonomy.
- **5 giây là TTL của wait queue**, không phải thời gian chính xác bảo đảm được giao lại hoặc deadline nghiệp vụ.
- Chỉ in message IDs; không log credentials hay full payload sensitive. Nếu chuyển sang JSON thật, validate schema, tenant và payload size.

### 10.4. Kiểm tra `x-death` trước khi kết luận

Trong Management UI, chọn message ở **main queue khi vừa quay lại** và kiểm tra header `x-death`. Nếu không muốn tác động đến việc giao/ACK của lab, hãy chạy một lượt riêng không có consumer trên main trong thời điểm cần quan sát hoặc dùng logging có kiểm soát trong consumer. Không poll bằng `basic.get` rồi ACK trong khi một consumer khác cần dùng message đó để hoàn tất thử nghiệm.

Với `evt-flaky` ở lần thứ ba, một lịch sử hợp lý:

```text
x-death:
  lab.retry.work.q      reason=rejected count=2
  lab.retry.wait.5s.q   reason=expired  count=2
```

Nếu bạn thấy `count=4` chỉ vì cộng hai entries thì đã **tính nhầm số lần consumer xử lý**. Trong ví dụ, số attempts = `rejected(main)+1` = `3`.

## 11. Spring AMQP: khai báo queue TTL và DLX

Spring Boot và Spring AMQP có thể khai báo topology bằng `Declarables`/`QueueBuilder`, đồng thời dùng `RabbitTemplate` để publish ban đầu và park terminal. Ví dụ yêu cầu phiên bản Spring AMQP hỗ trợ `CorrelationData.getFuture()` trả về `CompletableFuture` với `CorrelationData.Confirm`.

### 11.1. Topology cấu hình bằng Spring beans

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetryTtlTopology {
    public static final String MAIN_X = "lab.retry.main.x";
    public static final String MAIN_Q = "lab.retry.work.q";
    public static final String WAIT_X = "lab.retry.wait.x";
    public static final String WAIT_Q = "lab.retry.wait.5s.q";
    public static final String FAIL_X = "lab.retry.failed.x";
    public static final String FAIL_Q = "lab.retry.failed.q";

    @Bean
    public Declarables retryDeclarables() {
        DirectExchange mainX =
            new DirectExchange(MAIN_X, true, false);
        DirectExchange waitX =
            new DirectExchange(WAIT_X, true, false);
        DirectExchange failX =
            new DirectExchange(FAIL_X, true, false);

        Queue main = QueueBuilder.durable(MAIN_Q)
            .deadLetterExchange(WAIT_X)
            .deadLetterRoutingKey("wait.5s")
            .build();

        Queue wait = QueueBuilder.durable(WAIT_Q)
            .ttl(5_000)
            .deadLetterExchange(MAIN_X)
            .deadLetterRoutingKey("work.run")
            .build();

        Queue failed = QueueBuilder.durable(FAIL_Q).build();

        return new Declarables(
            mainX, waitX, failX,
            main, wait, failed,
            BindingBuilder.bind(main).to(mainX).with("work.run"),
            BindingBuilder.bind(wait).to(waitX).with("wait.5s"),
            BindingBuilder.bind(failed).to(failX).with("failed")
        );
    }
}
```

Các beans này cần được `RabbitAdmin` hoặc topology provisioning của deployment xử lý. Nếu đã chạy chương trình Java ở phần 10 trên **cùng vhost**, queue cùng tên có thể đã tồn tại với arguments khác (ví dụ `x-queue-type=classic` được khai báo tường minh), dẫn đến `PRECONDITION_FAILED` tùy default queue type/policy. Hãy dùng **lab vhost riêng hoặc migration có chủ đích**, không thử redeclare khác thuộc tính trên production.

### 11.2. Spring Boot config cho publisher confirms và manual ACK

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
```

`prefetch=1` làm lab dễ quan sát, **không phải** yêu cầu mọi consumer production phải đặt 1. Spring `AcknowledgeMode.MANUAL` nghĩa listener chịu trách nhiệm ACK/NACK; khác với `AcknowledgeMode.AUTO` do Spring container ACK sau khi listener hoàn thành.

**Cẩn thận:** một pod concurrency=1 không có nghĩa toàn queue chỉ một consumer nếu có nhiều pods. Khi retry ảnh hưởng thứ tự per-orderId, cần version guard hoặc chiến lược partition/SAC phù hợp.

### 11.3. Terminal publisher có correlated confirm

```java
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class TerminalParkingPublisher {
    private final RabbitTemplate template;

    public TerminalParkingPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void park(
        Message source, int attempt, String category
    ) throws Exception {
        MessageProperties properties = new MessageProperties();
        properties.setMessageId(
            source.getMessageProperties().getMessageId()
        );
        properties.setContentType(
            source.getMessageProperties().getContentType()
        );
        properties.setDeliveryMode(
            MessageDeliveryMode.PERSISTENT
        );
        properties.setHeader("final-attempt", attempt);
        properties.setHeader("failure-category", category);

        // Không copy x-death/expiration mù sang bản mới.
        Message outgoing = new Message(
            source.getBody(), properties
        );
        CorrelationData data = new CorrelationData(
            UUID.randomUUID().toString()
        );

        template.send(
            RetryTtlTopology.FAIL_X,
            "failed", outgoing, data
        );

        CorrelationData.Confirm confirm =
            data.getFuture().get(5, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Terminal publisher NACK: " +
                confirm.getReason()
            );
        }
        if (data.getReturned() != null) {
            throw new IllegalStateException(
                "Terminal message không route vào queue"
            );
        }
        // Chỉ lúc này caller mới được cân nhắc ACK source.
    }
}
```

**Tại sao phải bật cả ba:** `publisher-confirm-type: correlated` cho broker confirm có correlation, `publisher-returns: true` cho returned message, và `template.mandatory: true` để không route thì broker return. Một publish **ACK nhưng có return** không được coi là handoff thành công tới terminal.

Khi dùng nhiều asynchronous publishes, không dùng một boolean returned chung để ghép mọi attempt; `CorrelationData` giúp gắn kết quả tới từng message. Trong ví dụ synchronous, `getFuture().get(5s)` có deadline để tránh giữ consumer `Unacked` vô hạn.

### 11.4. Listener Spring manual ACK và retry budget

Đây là ví dụ nguyên tắc kết hợp business transaction service với listener. `BusinessJobService.process` là **service do dự án tự triển khai** và phải commit/idempotent trước khi trả về, không phải class built-in Spring.

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RetryAwareListener {
    private final BusinessJobService business;
    private final TerminalParkingPublisher parker;

    public RetryAwareListener(
        BusinessJobService business,
        TerminalParkingPublisher parker
    ) {
        this.business = business;
        this.parker = parker;
    }

    private static int rejectedCount(Message message) {
        Object raw = message.getMessageProperties()
            .getHeaders().get("x-death");
        if (!(raw instanceof List<?> history)) return 0;
        for (Object item : history) {
            if (!(item instanceof Map<?, ?> m)) continue;
            if (!RetryTtlTopology.MAIN_Q.equals(
                String.valueOf(m.get("queue"))
            )) continue;
            if (!"rejected".equals(
                String.valueOf(m.get("reason"))
            )) continue;
            if (m.get("count") instanceof Number count) {
                return Math.toIntExact(count.longValue());
            }
        }
        return 0;
    }

    @RabbitListener(
        queues = RetryTtlTopology.MAIN_Q,
        ackMode = "MANUAL"
    )
    public void handle(Message msg, Channel channel)
        throws Exception {
        long tag = msg.getMessageProperties().getDeliveryTag();
        int attempt = rejectedCount(msg) + 1;

        try {
            // Ví dụ API của service ứng dụng:
            // đảm bảo DB transaction, inbox/idempotency.
            business.process(msg, attempt);
            channel.basicAck(tag, false);
        } catch (PermanentJobException terminal) {
            parkThenAck(msg, attempt, "PERMANENT", channel, tag);
        } catch (RetryableJobException temporary) {
            if (attempt < 3) {
                // NACK không requeue => main DLX => wait queue.
                channel.basicNack(tag, false, false);
            } else {
                parkThenAck(msg, attempt, "EXHAUSTED", channel, tag);
            }
        }
    }

    private void parkThenAck(
        Message msg, int attempt, String category,
        Channel sourceChannel, long sourceTag
    ) throws Exception {
        // Nếu park ném lỗi, KHÔNG ACK source delivery.
        // Supervisor/container phải xử lý failure và dừng/
        // khôi phục channel có kiểm soát, tránh hot retry.
        parker.park(msg, attempt, category);
        sourceChannel.basicAck(sourceTag, false);
    }
}
```

`BusinessJobService`, `PermanentJobException` và `RetryableJobException` là **các abstraction ứng dụng cần cung cấp**. Không copy đoạn listener rồi giả định compile được nếu chưa triển khai ba lớp đó. Nên đưa vào service riêng với transaction manager, validation, business operation key, correlation và deadlines thật.

**Khi terminal publish thất bại:** đoạn listener ném exception mà **không gọi ACK**. Với `MANUAL`, không nên giả định Spring container sẽ giữ delivery mãi hoặc đóng channel đúng ý bạn trên mọi cấu hình. Production phải có **listener supervision/error handler, pause/stop container, connection recovery và bounded retry** theo semantics của Spring AMQP version đang chạy; không mặc định retry nóng bằng `basicNack(requeue=true)` rồi quay vô hạn.

### 11.5. Đừng vô tình tạo hai retry layers

Spring AMQP có retry interceptor/backoff ở listener container, còn topology trên có retry **broker-managed TTL+DLX**. Nếu bật cả Spring Retry (nhiều lần gọi handler ngay) **và** DLX retries, `maxAttempts` ở mỗi tầng có thể nhân lên:

```text
Spring Retry 3 attempts mỗi delivery
× 3 lần delivery qua DLX cycle
= có thể tới 9 lần gọi business handler
```

Nếu mục tiêu tổng cộng là 3 lần business attempt, hãy thống nhất **một nguồn đếm tổng** và định nghĩa rõ mỗi tầng làm gì. Một số trường hợp nên thử nhanh 1–2 lần cho exception local rất ngắn rồi broker-delay cho lỗi dài hơn, nhưng cần tính toán budget/latency/circuit-breaker, không để defaults phối hợp tình cờ.

### 11.6. Dùng Spring `AmqpRejectAndDontRequeueException` khi nào?

Với listener container ở chế độ `AcknowledgeMode.AUTO`, việc ném `AmqpRejectAndDontRequeueException` báo container **không requeue**, từ đó có thể kích hoạt DLX nếu queue có cấu hình. Tuy nhiên:

- Trong **MANUAL** listener ở ví dụ trên, **gọi `basicNack` tường minh** để kiểm soát ACK/NACK; đừng nhầm việc ném exception với lệnh AMQP bạn cần.
- Khi dùng AUTO, terminal routing sau khi hết budget vẫn cần thiết kế; không thể ném cùng một exception mãi rồi mong message tự đổi DLX theo attempt.
- Nếu method đã ACK xong mà lại ném exception dẫn tới listener container NACK/ACK lần nữa, có nguy cơ **double acknowledgement/unknown delivery tag**.

Chỉ chọn một mô hình acknowledgement phù hợp, kiểm thử theo Spring Boot/Spring AMQP version cụ thể và đừng biến thông tin retry vào exception không giới hạn thành một chính sách nghiệp vụ ngầm.

## 12. Độ tin cậy của DLX và quorum queue khi cluster gặp sự cố

### 12.1. Vì sao DLX không tự bảo đảm at-least-once?

Dead-lettering là một dạng **broker republish**, không phải động tác “chuyển con trỏ” nguyên tử giữa hai queues bất kỳ. Với cơ chế DLX mặc định theo hướng **at-most-once**, RabbitMQ có thể bỏ message khỏi source queue trước khi biết chắc target queue đã nhận bền vững.

Ví dụ:

```mermaid
sequenceDiagram
    autonumber
    participant C as Main consumer
    participant M as Main queue
    participant X as DLX
    participant W as Retry queue
    C-->>M: basic.nack(requeue=false)
    M->>X: Broker republish tới DLX
    Note over W: Target queue không thể nhận / mất quorum / sai binding
    X--xW: Republish thất bại
    Note over M: DLX strategy mặc định có thể đã loại source message
```

**Đường hỏng gồm cả hai chiều:** main → retry queue khi `reason=rejected`, và retry queue → main khi `reason=expired`. Nếu chỉ đảm bảo đường đầu mà đường TTL quay lại dùng at-most-once, vẫn có điểm mất message.

Các nguyên nhân thực tế:

- DLX không tồn tại trong đúng vhost.
- Routing key/binding không khớp, message vào exchange nhưng **không có queue đích**.
- Target là quorum queue **không còn majority** hoặc từ chối publish vì queue limits.
- Node hoặc connection/storage gặp lỗi trong giai đoạn broker republish.
- Operator đổi queue type, policy, vhost permissions hoặc xóa queue target trước khi migration hoàn tất.

Đừng viết vào SLA rằng “`basicNack(false,false)` thành công thì chắc chắn message đã nằm trong retry queue” nếu không thiết kế độ tin cậy của DLX.

### 12.2. Quorum at-least-once dead lettering cần cấu hình riêng

RabbitMQ quorum queue có thể giữ **message đang được dead-letter** ở queue nguồn cho đến khi các queue đích xác nhận nhận, thông qua một internal dead-letter consumer dùng publisher confirms. Để kích hoạt ở phiên bản hỗ trợ, các điều kiện chính bao gồm:

1. Source queue là **quorum queue** (không phải classic).
2. `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish` (không dùng `drop-head` cho cơ chế này).
4. Có **`dead-letter-exchange`** và route đến target đã khai báo.
5. Các feature flags/điều kiện RabbitMQ version cần thiết đã đáp ứng.

Ví dụ **policy** cho queue nguồn quorum (chỉ dùng trên cluster/version đã xác minh):

```bash
rabbitmqctl set_policy lab-quorum-dlx '^lab[.]critical[.]work[.]q$' \
  '{"dead-letter-exchange":"lab.critical.wait.x","dead-letter-routing-key":"wait","dead-letter-strategy":"at-least-once","overflow":"reject-publish","max-length":50000}' \
  --apply-to quorum_queues
```

**Lưu ý:** đây không phải lệnh có thể áp dụng cho queue classic của Java lab phần 10. Quorum queue đòi migration, replication/quorum health và giới hạn tài nguyên riêng. Đọc [RabbitMQ — Quorum Queues, At-Least-Once Dead Lettering](https://www.rabbitmq.com/docs/quorum-queues) trước khi dùng.

Ở cơ chế at-least-once:

- Source queue **giữ** dead-letter pending cho tới khi target xác nhận, do đó nguy cơ mất trong DLX handoff giảm.
- Nếu target không route/không nhận, message có thể **tích tụ ở source**, tạo áp lực lên giới hạn queue/memory/disk.
- Broker có thể retry internal republish và **đích có thể thấy duplicate**, nên consumer vẫn phải idempotent.
- Chuyển policy từ at-least-once về at-most-once hoặc thay `overflow` sai có thể khiến những pending DLX messages chưa confirm bị loại, cần runbook thay đổi policy.
- Queue đích cũng cần được bảo vệ tương xứng. Một vòng retry gồm **nhiều lần dead-letter từ nhiều queues**, không chỉ từ một queue.

### 12.3. So sánh ba chiến lược chuyển giao

| Phương án | Cơ chế | Điều được và chưa được bảo đảm |
|---|---|---|
| Classic queue + DLX mặc định | Broker republish at-most-once | Đơn giản, nhưng DLX target unavailable có thể làm mất message |
| Quorum + at-least-once DLX | Internal confirm từ target và source giữ message chờ | An toàn hơn khi DLX lỗi, nhưng phát sinh pending backlog và duplicate, cần policy phù hợp |
| Consumer application republish + confirms rồi ACK nguồn | App tạo bản publish mới và xác nhận route/acceptance trước ACK | Có thể đạt at-least-once handoff trong điều kiện vận hành phù hợp; vẫn có crash window/duplicate, phải xử lý UNKNOWN |

Chọn theo **mức độ quan trọng của message**, queue type, phiên bản RabbitMQ, workload và SLA. Một event thanh toán/audit cần kiểm toán có thể phải dùng outbox + inbox + reconciliation thay vì dựa hoàn toàn vào queue TTL. Với telemetry không quan trọng, at-most-once DLX có thể chấp nhận được khi chi phí thấp là ưu tiên.

### 12.4. TTL không bảo vệ khỏi message bị drop vì queue limits

Retry wait queue có thể tích tụ rất lớn nếu downstream bị outage hàng giờ. Giới hạn `x-max-length`, `max-length-bytes`, overflow, message TTL và disk alarms tương tác:

- `drop-head` có thể loại message cũ để nhận message mới, tùy queue type/policy.
- `reject-publish` có thể khiến publisher/republish bị từ chối, ảnh hưởng DLX safety và publisher confirms.
- TTL 5 giây không có nghĩa queue chỉ chứa tối đa `arrivalRate × 5` một cách tuyệt đối khi broker/cluster bị chậm hoặc target unavailable.
- At-least-once dead-letter source giữ pending message nên chúng vẫn **tính vào queue resource limits**.

Với một outage kéo dài, cần bounded ingress/outbox dispatcher, rate limits, consumer capacity, broker headroom và kế hoạch terminal/reconciliation. Không “giải quyết” backlog bằng TTL/queue limit quá ngắn nếu việc bỏ event vi phạm business requirements.

### 12.5. Một DLX cycle có thể bị RabbitMQ phát hiện và loại

RabbitMQ có cơ chế phát hiện **dead-letter cycles**. Nếu message quay về cùng queue mà **không có rejection nào trong toàn chu kỳ**, broker có thể drop message để tránh loop vô hạn.

Trong vòng retry của bài này, main consumer thực sự `nack(requeue=false)` dẫn tới `reason=rejected`, nên chu kỳ có thành phần rejection. Nhưng việc có rejection **không phải giấy phép retry vô hạn**. Khi số attempts vượt hạn phải terminal-park; nếu topology bị đổi, có thể tạo chu kỳ khác với điều kiện RabbitMQ xử lý khác.

## 13. Idempotency, business deadline và dữ liệu nghiệp vụ

### 13.1. TTL+DLX không chứng minh exactly-once business effect

Message có thể được consumer xử lý một phần, database đã **COMMIT**, nhưng ACK bị mất do connection đóng. RabbitMQ có thể redeliver message. Một publisher cũng có thể phát **hai bản message** vì publisher confirm bị mất.

```mermaid
sequenceDiagram
    autonumber
    participant Q as Main queue
    participant C1 as Consumer A
    participant DB as DB
    participant C2 as Consumer B
    Q->>C1: Deliver evt-501
    C1->>DB: COMMIT business effect
    C1--xQ: ACK bị mất
    Q->>C2: Redeliver evt-501
    C2->>DB: Inbox: eventId đã xử lý?
    DB-->>C2: Có, không lặp business effect
    C2-->>Q: ACK delivery mới
```

Do đó mỗi event cần một ID bất biến:

```json
{
  "eventId": "evt-501",
  "operationId": "payment-op-501",
  "tenantId": "tenant-demo",
  "businessCreatedAt": "2026-11-28T03:00:00Z",
  "businessExpiresAt": "2026-11-28T03:10:00Z"
}
```

`eventId` và `operationId` phải giữ nguyên qua TTL retries, consumer redeliveries, outbox republishes và manual DLQ replay của **cùng ý định nghiệp vụ**. Đừng dùng delivery tag, publish sequence number hoặc ID một attempt ngẫu nhiên làm dedup key duy nhất.

### 13.2. Inbox + business update trong cùng transaction

Ví dụ PostgreSQL lab:

```sql
CREATE TABLE IF NOT EXISTS processed_events (
    tenant_id TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    status TEXT NOT NULL,
    paid_transition_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, order_id)
);
```

Khi consumer xử lý một `OrderPaid` event:

```text
BEGIN DB TRANSACTION
  INSERT processed_events(tenant,consumer,eventId)
    ON CONFLICT DO NOTHING
  Nếu INSERT = 0:
    → event đã xử lý, kiểm tra payload conflict rồi COMMIT, ACK
  Nếu INSERT = 1:
    → UPDATE orders ... WHERE status='PENDING'
    → nếu business UPDATE không hợp lệ: ROLLBACK cả inbox
COMMIT DB
Sau đó consumer basic.ack trên đúng channel
```

**Quan trọng:** Các bước SQL và dấu inbox phải nằm trong **cùng DB transaction**. “Check Redis cache rồi charge payment API rồi mới ghi inbox” có race/crash windows, không tạo exactly-once. Đối với external payment provider, dùng **provider idempotency key, operation state machine và reconciliation**, vì local DB transaction không bao phủ HTTP side effect.

### 13.3. Retry có thể vi phạm business deadline

Nếu một lệnh `ReserveInventory` chỉ hợp lệ đến `expiresAt`, việc đưa vào wait queue TTL 5 giây nhiều lần có thể khiến nó quay lại **sau deadline**. RabbitMQ chỉ biết TTL của message trong queue chờ, không tự hiểu deadline của business operation.

Consumer nên kiểm tra thời hạn từ nguồn tin cậy:

```java
import java.time.Clock;
import java.time.Instant;

static void validateDeadline(
    Instant businessExpiresAt, Clock clock
) {
    if (!clock.instant().isBefore(businessExpiresAt)) {
        throw new IllegalStateException(
            "Operation đã quá deadline: không retry"
        );
    }
}
```

Nếu đã hết hạn, chuyển trạng thái nghiệp vụ sang `EXPIRED` hoặc terminal state qua transaction/reconciliation. Đừng dùng `basicNack` vô hạn chỉ vì downstream DB trả lỗi; nếu request đã hết giá trị, retry tiếp có thể gây side effect sai.

### 13.4. Retry làm thay đổi thứ tự hoàn tất

```text
orderId=ORD-1, v1 → lỗi → retry wait 30s
orderId=ORD-1, v2 → main queue → consumer commit ngay
```

Khi v1 quay lại, business state có thể đã ở v2. Nếu sự kiện có causal dependency, cần **aggregate version guard**, ordered key partitioning, reconcile gap hoặc state machine cho phép out-of-order, chứ không giả định queue TTL bảo toàn thứ tự.

### 13.5. Retry budget cần lưu ở đâu?

| Nguồn | Ưu điểm | Giới hạn |
|---|---|---|
| `x-death` của broker | Có sẵn với dead-letter cycle, thấy queue/reason/count | Mất/đổi semantics khi republish/replay/migrate, không gồm mọi lần gọi business |
| Header ứng dụng `attemptNo` | Dễ đọc và route tới retry bucket | Header có thể thiếu/bị gửi lại, không là atomic ledger |
| DB attempt table theo `operationId` | Có audit, TTL/replay/deadline policies bền vững | Thêm DB I/O và transaction/concurrency logic |
| Quorum native delivery-count/limit | Bảo vệ poison-message theo queue policy | Không phải “số lần gọi API thanh toán” và thay đổi theo cơ chế return/requeue |

Đối với payment/inventory có rủi ro cao, chọn **nguồn sự thật bền vững** cho business retry budget. Broker `x-death` vẫn rất hữu ích để vận hành nhưng không giải quyết mọi duplicate hoặc attempts từ nguồn khác.

### 13.6. Phân biệt retry business với reconnect/recovery transport

Khi publisher hoặc consumer mất TCP connection:

- Broker có thể đã nhận publish nhưng confirm bị mất; trạng thái là `UNKNOWN`.
- Broker có thể đã nhận consumer ACK hoặc chưa; delivery có thể được giao lại.
- Java Client/Spring AMQP có thể tự mở lại connection/channel theo cấu hình.

**Không tự tạo business event ID mới trong recovery.** Reconnect là phục hồi transport; business retry phải dựa trên idempotency/attempt ledger và kết quả thật của nghiệp vụ. Nếu dùng quorum queue, leader transition/majority outage là nguyên nhân hạ tầng, không phải lý do mở số consumer threads vô hạn.

## 14. Thực hành Management UI: nhìn được vòng retry thật sự

### 14.1. Chuẩn bị và quy tắc an toàn

Chỉ chạy trên **RabbitMQ lab/vhost riêng**, có Management UI (thường `http://localhost:15672` nếu management plugin được bật). User cần quyền `configure`, `write`, `read` tương ứng. Không tạo TTL/DLX loops, purge queue, thay policies hoặc phá network trên cluster production.

Chuẩn bị các thành phần theo phần 8/10:

```text
lab.retry.main.x    → lab.retry.work.q
lab.retry.wait.x    → lab.retry.wait.5s.q
lab.retry.failed.x  → lab.retry.failed.q
```

Kiểm tra **bindings trong đúng vhost**:

```text
main.x (work.run) → work.q
wait.x (wait.5s) → wait.5s.q
failed.x (failed) → failed.q
```

Đồng thời kiểm tra effective optional arguments của queues:

```text
work.q:
  x-dead-letter-exchange = wait.x
  x-dead-letter-routing-key = wait.5s

wait.5s.q:
  x-message-ttl = 5000
  x-dead-letter-exchange = main.x
  x-dead-letter-routing-key = work.run

failed.q:
  không có TTL/DLX tự quay về main
```

Nếu chạy code Java Client và Spring AMQP trên **cùng vhost**, không bật đồng thời hai consumers khi cần số liệu cố định, vì chúng là **competing consumers**; mỗi message chỉ vào một worker, làm kết quả log không còn giống lab một consumer.

### 14.2. Thử nghiệm A — Thành công ngay

1. Bật đúng một main consumer manual ACK.
2. Publish event `evt-ok|OK` với `messageId=evt-ok` qua `main.x` và key `work.run`.
3. Kiểm tra consumer thấy attempt 1, xử lý giả lập xong và ACK.
4. Theo dõi `work.q` từ Ready → Unacked → hoàn tất, `wait.5s.q` và `failed.q` không tăng vì event này.

**Kết luận:** một message thành công **không** cần đi qua DLX. DLX là đường xử lý lỗi/expiry, không phải bắt buộc mọi message đều đi qua.

### 14.3. Thử nghiệm B — Lỗi tạm thời hai lần

1. Publish `evt-flaky|FLAKY_TWO`.
2. Consumer xử lý attempt 1 và gọi `basicNack(tag,false,false)`.
3. Quan sát main queue giảm và retry wait queue tăng `Ready` trong khoảng chờ; retry wait queue không có consumer.
4. Sau thời hạn TTL, broker dead-letter về main; consumer nhận attempt 2.
5. Lặp lần thứ hai, rồi attempt 3 thành công và ACK.

Kỳ vọng `x-death` theo broker history:

```text
reason=rejected, queue=lab.retry.work.q, count=2
reason=expired, queue=lab.retry.wait.5s.q, count=2
```

**Kết luận:** một attempt fail tạo hai sự kiện dead-letter trong toàn chu kỳ. **Không cộng cả hai count để suy ra tổng attempts**.

### 14.4. Thử nghiệm C — Lỗi vĩnh viễn

1. Publish `evt-bad|PERMANENT`.
2. Consumer phân loại lỗi schema không sửa được bằng retry.
3. Publisher terminal gửi tới `failed.x`, chờ broker confirm và kiểm tra return.
4. Consumer mới ACK source.
5. Quan sát `failed.q` có `evt-bad` và headers do ứng dụng ghi như `final-attempt=1`.

**Kết luận:** không có lý do đưa lỗi vĩnh viễn đi vòng TTL nhiều lần, trừ khi policy nghiệp vụ quy định cơ chế sửa dữ liệu/replay tự động cụ thể.

### 14.5. Thử nghiệm D — Hết tổng 3 attempts

1. Publish `evt-stuck|ALWAYS_FAIL`.
2. Hai lần đầu đi wait queue và quay lại main.
3. Ở attempt 3, consumer **không NACK vào wait DLX lần nữa**, mà publish terminal rồi ACK.
4. Xác minh số attempts trong log là 3, terminal `final-attempt=3`, không xuất hiện attempt 4.

**Kết luận:** queue TTL tự động lặp **không có sẵn điều kiện dừng**; ứng dụng hoặc native broker feature phải thực thi retry budget.

### 14.6. Thử nghiệm E — Requeue ngay có thể gây hot loop

Trên **một queue thử nghiệm hoàn toàn riêng**, consumer nhận một message cố ý gây lỗi và gọi `basicNack(tag,false,true)`. Quan sát `redelivered`, tốc độ delivery/nack và log tăng nhanh nếu consumer tiếp tục xử lý cùng message ngay.

**Chỉ chạy thời gian rất ngắn trên lab cô lập** rồi dừng consumer; không thử trên cluster dùng chung. Sau đó chuyển sang mô hình retry TTL/DLX hoặc backoff supervisor và so sánh tốc độ redelivery.

**Kết luận:** `requeue=true` không phải “retry sau 5 giây” và không cần DLX. Cấu hình sai có thể làm outage của database nặng hơn.

### 14.7. Thử nghiệm F — DLX không có route đích

Không sửa/delete `wait.x` đang dùng trong lab phần 10. Thay vào đó, tạo **queue test khác** có DLX trỏ tới exchange/binding thử nghiệm không tìm được queue đích, rồi gửi **message vô giá trị** và NACK `requeue=false`.

Quan sát source queue, broker logs/metrics và DLQ:

- Main consumer đã **reject** message.
- Điều đó **không bảo đảm** wait queue sẽ nhận một bản.
- Với dead-letter strategy mặc định có thể **mất message**.

**Chỉ là failure-injection về routing**, không được xóa production DLX để “kiểm tra”. Khi cần reliability cao, thiết kế quorum at-least-once dead-lettering hoặc application-confirmed handoff đã được kiểm chứng.

### 14.8. Thử nghiệm G — Head-of-line khi dùng per-message TTL trộn delays

Tạo một retry queue phụ, **không đặt `x-message-ttl` cấp queue**, có DLX quay về main:

```text
Publish A (expiration="30000") trước
Publish B (expiration="1000") sau
```

Sau 2 giây, B đã hết thời hạn nhưng **có thể chưa dead-letter** do đứng sau A ở đầu queue chưa hết hạn. Theo dõi B quay về main muộn hơn 1 giây. Dùng message IDs riêng, không làm lẫn bộ đếm retry lab chính.

**Kết luận:** per-message TTL hỗn hợp trong một queue FIFO có thể không phải cách đặt lịch delay phù hợp.

### 14.9. Thử nghiệm H — ACK nguồn sớm trước khi terminal publish

Trên consumer **cố ý sai, queue lab riêng**:

```java
source.basicAck(tag, false);    // CỐ Ý SAI
// Giả lập process crash ở đây, chưa gửi terminal.
publishToTerminal(message);
```

Nếu broker đã xử lý ACK và consumer chết trước terminal publish, message **không còn ở main hoặc terminal**. Đây là nguy cơ **mất công việc** do ACK sớm.

Trong code đúng: **publish terminal → publisher confirm + không return → consumer ACK**. Cửa sổ ngược có thể tạo duplicate, phải dùng idempotency.

### 14.10. Thử nghiệm I — Retry message bị kẹt lâu dù TTL ngắn

Khi broker storage bị áp lực hoặc có backlog lớn, quan sát:

- TTL 5 giây là điều kiện message hết hạn trong queue chờ, **không phải timer có SLA tuyệt đối**.
- Messages có thể chưa dead-letter ngay vì hoạt động cleanup/queue head.
- Nếu DLX target lỗi, đường republish có thể không thành công.

Thử với **tải nhỏ được phép**; không cố tình làm đầy disk hoặc kích memory alarm trên broker dùng chung. Dùng `rabbitmq-diagnostics alarms`, queue metrics và logs để xác định nguyên nhân, không nâng số retry workers tùy tiện.

### 14.11. Bảng ghi kết quả lab

| Case | Expected main behavior | Wait queue | Terminal DLQ | Bài học |
|---|---|---|---|---|
| A | ACK attempt 1 | Không | Không | Không retry khi thành công |
| B | NACK rồi nhận lại hai lần; ACK attempt 3 | Hai lần chờ TTL | Không | Retry tạm thời có delay |
| C | Publish terminal rồi ACK | Không | Có, attempt 1 | Lỗi vĩnh viễn không retry |
| D | NACK hai lần, terminal attempt 3 | Hai lần chờ TTL | Có, attempt 3 | Retry budget hữu hạn |
| E | `nack(requeue=true)` | Không qua TTL | Không mặc định | Requeue nóng |
| F | NACK nhưng DLX sai | Không chắc nhận | Không chắc nhận | Dead-letter không tự an toàn |
| G | Per-message TTL hỗn hợp | Delay có thể lệch | Tùy DLX | Head-of-line blocking |
| H | ACK trước terminal publish | Không | Có thể không có | Mất dữ liệu do ACK sớm |
| I | Broker pressure/target lỗi | Có thể delayed hoặc stuck | Tùy workflow | TTL không phải SLA timer |

**Lưu ý:** Management UI lấy mẫu theo thời gian nên trạng thái queue có thể thay đổi trước khi trang refresh; không dùng một snapshot `Ready=0` làm bằng chứng message đã được xử lý hay retry đúng.

## 15. Quan sát, cảnh báo và xử lý một sự cố retry thực tế

### 15.1. Ba queue phải được theo dõi như một pipeline

| Queue | Chỉ số cần xem | Diễn giải thường gặp |
|---|---|---|
| `lab.retry.work.q` (main) | `messages_ready`, `messages_unacknowledged`, deliver/ACK/NACK/redelivery rates | Business workload còn chờ/chưa ACK, consumer capacity |
| `lab.retry.wait.5s.q` (delay) | `messages_ready`, queue depth/bytes, expired/dead-letter rate, queue age | Lượng lỗi tạm đang chờ, retry wave và DLX return health |
| `lab.retry.failed.q` (terminal) | Depth, oldest message age, reason/categories, manual replay rate | Lỗi không tự khôi phục, cần hành động hoặc cleanup có kiểm soát |

Những chỉ số ở broker **không đủ** nói job đã commit vào database hay provider đã nhận một khoản thanh toán. Cần đối chiếu business commits, API outcomes, outbox/inbox và retry attempt ledger.

### 15.2. Metrics ứng dụng khuyến nghị

```text
consumer_attempt_total{service,job_type,attempt}
consumer_success_total{service,job_type}
consumer_retry_scheduled_total{service,reason,bucket}
consumer_retries_exhausted_total{service,job_type}
consumer_permanent_failure_total{service,job_type}
consumer_business_duplicate_total{service}
consumer_processing_latency_seconds{service,job_type}

publisher_confirm_ack_total{exchange}
publisher_confirm_nack_total{exchange}
publisher_confirm_unknown_total{exchange}
publisher_return_no_route_total{exchange}

retry_wait_queue_depth{queue}
retry_oldest_age_seconds{queue}
terminal_dlq_depth{queue}
terminal_dlq_oldest_age_seconds{queue}
dlx_unroutable_or_failure_total{source_queue}
```

Đây là **tên instrument minh họa**, không khẳng định RabbitMQ/Prometheus exporter tự có đúng các tên này. Tránh thêm `eventId`, `operationId`, `tenantId` tùy ý làm labels time series nếu cardinality lớn; lưu ID vào structured logs/traces có kiểm soát quyền và retention.

### 15.3. Những tín hiệu cần cảnh báo

| Tín hiệu | Nguyên nhân có thể | Phản ứng đầu tiên |
|---|---|---|
| `retry.wait` tăng liên tục | Downstream lỗi tạm kéo dài hoặc retry flood | Kiểm tra DB/provider, giảm nguồn, circuit breaker |
| Retry queue rỗng nhưng main không có message quay lại | DLX return path sai, TTL chưa đến hoặc message đã bị consumer khác lấy | Xác minh DLX binding, TTL/effective policies, logs |
| Terminal DLQ tăng đột biến sau deploy | Schema/authorization mới gây lỗi vĩnh viễn, retry budget quá thấp | Khoanh vùng release, xem error category, không replay mù |
| `x-death.rejected(main)` tăng quá nhanh | Lỗi chưa được chặn hoặc delay quá ngắn | Điều chỉnh retry budget/backoff, giám sát business deadlines |
| `x-death.expired(wait)` không tăng | Wait queue TTL/policy không đúng, wait queue có consumer hoặc cleanup chậm | Kiểm tra effective `message-ttl`, consumer count, queue state |
| Publisher confirm latency tăng, pending đầy | Broker storage/replication hoặc resource alarms | Bounded publishing, disk/memory/quorum health |
| Quorum source có nhiều pending dead letters | Target exchange/queue không nhận confirms | Kiểm tra at-least-once DLX, target routing/quorum, reject-publish limits |
| Duplicate business operations xuất hiện | Publisher retry, consumer redelivery, terminal replay thiếu idempotency | Kiểm tra inbox/operation key, ACK after commit, provider reconciliation |
| Retry messages vượt business SLA | Queue backlog/outbox delay/long backoff | Business deadline guard, terminal state và cảnh báo tuổi |

### 15.4. Các câu lệnh quan sát trên broker lab

Trong môi trường có RabbitMQ CLI và quyền phù hợp, có thể quan sát:

```bash
rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
rabbitmqctl list_exchanges name type
rabbitmqctl list_bindings source_name destination_name routing_key
rabbitmq-diagnostics alarms
```

Nếu dùng vhost khác mặc định, dùng các tham số vhost tương ứng của CLI phiên bản đang chạy và đảm bảo chạy dưới quyền được cấp. Đây là **lệnh minh họa để người học thực hành**, không phải yêu cầu tự chạy trên máy khác hoặc cluster production.

Trong Management UI, kiểm tra exchange routes/bindings, queue arguments/policies, queue type, consumer count, Ready/Unacked, dead-letter rates, connections ở trạng thái `flow`/`blocked` và node alarms.

### 15.5. Runbook khi retry vòng mãi không hết

1. **Xác định message/operation:** event ID và business operation ID; không công bố payload chứa PII/secret trong logs công khai.
2. **Xem attempt history:** `x-death` theo đúng source queue/reason và business retry ledger. Có bị republish/replay ngoài workflow không?
3. **Phân loại lỗi hiện tại:** DB timeout, provider rate limit, schema invalid, authorization, business deadline.
4. **Kiểm tra topology:** `main → wait → main` qua đúng exchange/key/binding/vhost, terminal route riêng.
5. **Xác định thời gian chờ thực:** TTL policy, queue backlog, confirm latency, queue storage/leader/disk alarms.
6. **Ngắt vòng tự động có kiểm soát:** pause consumer/ingress hoặc circuit breaker, không `basicNack(requeue=true)` vô hạn.
7. **Bảo toàn dữ liệu cần xử lý:** dùng outbox/inbox, DLQ/parking có retention và quyền truy cập; không purge để dashboard đẹp.
8. **Khắc phục nguyên nhân gốc:** sửa schema, capacity DB, provider quota, binding, quorum health hoặc migration.
9. **Replay theo batch hữu hạn:** duy trì business IDs, idempotency, đo tỷ lệ thành công/duplicate; không chuyển toàn bộ DLQ trở lại main cùng lúc.
10. **Đối soát cuối:** tìm operations đã commit, đã terminal, còn UNKNOWN, còn thiếu; chỉ đóng incident khi business state được kiểm chứng.

### 15.6. Retry storm và thundering herd

Giả sử downstream ngừng hoạt động 10 phút, trong lúc đó **50.000 messages** được gửi vào retry queue TTL 5 giây rồi liên tục quay lại main. Dù mỗi vòng 5 giây, toàn hệ thống vẫn có thể tạo một lượng lớn tác vụ retry cùng lúc.

Cách giảm áp lực:

- Mở **circuit breaker** cho dependency đang lỗi, không cho workers đồng loạt gọi lại.
- Rate limit/quota theo tenant/job type, bounded consumer concurrency và prefetch.
- Dùng backoff dài hơn/jitter hoặc scheduler bền vững khi cần.
- Tạm ngừng outbox dispatcher hoặc giới hạn ingress mới khi sức chứa không đủ.
- Theo dõi queue bytes, disk free, memory alarm, `connection.blocked` và publisher confirms; không chỉ queue count.

Quorum queue có replication giúp tăng độ bền/khả dụng trong điều kiện majority, **không tạo thêm throughput downstream database**. Tăng số replicas hoặc max in-flight publish không giải quyết API provider `429`.

## 16. Bảo mật, isolation và quy trình replay terminal DLQ

### 16.1. Queue retry có thể chứa dữ liệu nhạy cảm lâu hơn dự kiến

Message ở main queue, wait queue, terminal DLQ, logs, traces và outbox đều có thể chứa:

- User IDs, emails, payment references.
- Session tokens/JWT hoặc credentials nếu thiết kế payload sai.
- Các trường PII hoặc dữ liệu tenant.
- Thông tin lỗi trả từ downstream, đôi khi có nội dung request.

Do đó:

- Không log nguyên body ở return/consumer failure callback nếu chưa scrub.
- Áp dụng TLS, secrets manager và quyền RabbitMQ `read`/`write`/`configure` theo nguyên tắc ít quyền nhất.
- Terminal DLQ có retention, quota, quyền xem/replay riêng, quy trình xóa dữ liệu theo chính sách pháp lý.
- Không dùng `x-death` hoặc `tenantId` tự khai trong payload như bằng chứng authorization.

### 16.2. Một vhost không ngăn lẫn tenant nếu code route sai

Nếu multi-tenant system dùng một vhost/queue chung, consumer phải lấy tenant context từ nguồn đáng tin cậy và kiểm tra tenant khi apply business operation. Khóa inbox có thể cần:

```text
(tenant_id, consumer_name, event_id)
```

Nếu operator replay DLQ của tenant A sang routing key dẫn tới consumer tenant B, RabbitMQ vẫn có thể route thành công theo binding. **Routing success không đồng nghĩa đúng tenant**; version/business validation vẫn cần chạy trên replay.

### 16.3. Một quy trình redrive có kiểm soát

Để replay những message terminal sau khi sửa lỗi:

1. **Review:** kiểm tra nguyên nhân lỗi đã được khắc phục, phân loại event nào được replay.
2. **Select:** lọc theo business operation ID/event ID, reason, version, tenant và deadline.
3. **Validate:** kiểm tra business state hiện tại, idempotency key, TTL có còn ý nghĩa không.
4. **Publish:** dùng một dispatcher có giới hạn tốc độ/in-flight bytes, publisher confirms, mandatory returns; không đẩy toàn DLQ vào RAM.
5. **Acknowledge source DLQ:** chỉ sau handoff an toàn hoặc lưu trạng thái audit tương ứng; chấp nhận duplicate nếu ACK thất lạc.
6. **Observe:** theo dõi processed/duplicate/failed, không coi queue trống là hoàn tất nghiệp vụ.
7. **Audit:** ai thực hiện, lúc nào, vì sao, bao nhiêu messages và kết quả đối soát.

Một redrive tool **không nên** lặp vô hạn messages terminal trở lại main khi dependency vẫn lỗi. Nếu nguyên nhân là schema không tương thích, phải sửa contract hoặc chuyển đổi dữ liệu có kiểm chứng trước.

### 16.4. Chu kỳ DLX không tạo transactional audit trail

`x-death` giải thích các lần dead-letter ở broker, còn transaction ledger/inbox/outbox giải thích **tác dụng phụ nghiệp vụ**. Chúng bổ sung nhau:

```text
Broker trace       : main rejected → wait expired → main
Consumer logs      : attempt 1 FAILED, attempt 2 FAILED
Business DB        : operation state PENDING/COMPLETED/FAILED
Terminal ledger    : failure category + reviewed/replayed
Provider reference : external side effect reconciled
```

Khi có tranh chấp về việc thanh toán, ghi nhận đầy đủ `x-death` không thay cho reference từ payment provider hoặc transaction records trong database.

## 17. Những nhầm lẫn thường gặp và câu hỏi tự đánh giá

### 17.1. Bảng phản ví dụ

| Nhận định sai | Điều đúng |
|---|---|
| “`basicNack(tag,false,true)` sẽ dùng TTL retry queue.” | `requeue=true` đưa message lại vào queue, không trigger DLX reject; có thể redeliver ngay. |
| “`basicNack(tag,false,false)` luôn đảm bảo message có mặt ở retry queue.” | Nó yêu cầu negative acknowledgement không requeue; broker DLX mặc định có thể mất message khi target không nhận. |
| “Chỉ khai báo `x-message-ttl` thì broker biết quay lại main queue.” | Cần **wait queue DLX + dead-letter routing key + exchange binding** để quay về main. |
| “DLX là một queue đặc biệt.” | DLX là **exchange bình thường**. Nó cần binding tới queue đích. |
| “Một main queue với DLX cố định tự chọn wait.5s/wait.30s theo attempt.” | Queue DLX routing key cố định không tự quyết định bucket; cần ứng dụng/scheduler/feature riêng. |
| “TTL 5 giây đồng nghĩa message quay lại chính xác sau 5.000 ms.” | Expiry cleanup/dead-letter có thể chậm; không phải scheduler hard real-time. |
| “Đã có retry queue thì không cần max attempts.” | Message có thể đi vòng vô hạn; cần **retry budget** và terminal path. |
| “Hết số lần thử cứ NACK false là vào terminal DLQ.” | Nếu main DLX trỏ wait queue, lần cuối vẫn vào wait. Cần **đường terminal riêng**. |
| “Cứ cộng tất cả `x-death.count` là số lần business xử lý.” | Một vòng có `rejected(main)` + `expired(wait)`; cộng hai counts dễ đếm gấp đôi. |
| “`redelivered` xác nhận thao tác DB đã chạy một lần.” | Cờ giao lại không chứng minh business commit; publisher retry cũng có thể tạo message trùng `redelivered=false`. |
| “Publisher confirm ACK nghĩa consumer đã xử lý xong.” | Confirm thuộc broker publish, không phải consumer ACK hay DB commit. |
| “Quorum queue replication tự động làm DLX at-least-once.” | Cần policy `dead-letter-strategy=at-least-once`, `overflow=reject-publish` và điều kiện phù hợp. |
| “At-least-once DLX sẽ không bao giờ có duplicate.” | Có thể duplicate khi broker retry internal republish nếu ACK/confirm chưa rõ. |
| “ACK source trước khi publish terminal là an toàn hơn.” | Nếu publish sau đó thất bại, message có thể mất vĩnh viễn. |
| “Publisher confirms rồi ACK source tạo transaction nguyên tử.” | Vẫn có crash window giữa hai bước; consumer/parking phải idempotent. |
| “Per-message TTL trộn delays 1s/1m trong cùng queue luôn chính xác.” | Message TTL ngắn đứng sau message TTL dài có thể bị chậm bởi head-of-line. |
| “Retry vô hạn là bảo đảm at-least-once.” | Retry có thể chiếm tài nguyên và kéo dài quá business deadline; có giới hạn an toàn rõ. |
| “Terminal DLQ trống nghĩa đã xử lý xong mọi failure.” | Có thể vì DLX sai, message bị loại, đã bị ACK hoặc workflow không park được. |
| “Càng nhiều consumers thì dependency lỗi sẽ hồi phục nhanh hơn.” | Tăng concurrency khi database/provider đang lỗi có thể gây retry storm và overload. |
| “Mọi RabbitMQ version dùng native quorum delayed retry giống nhau.” | Cần kiểm tra version: native quorum delayed retry từ 4.3; TTL+DLX vẫn là pattern khác. |

### 17.2. Câu hỏi kiến thức và đáp án

**Câu 1.** Consumer nhận M1 từ main queue, database timeout. Gọi `basicNack(tag,false,true)` có đưa M1 vào retry wait queue TTL 5 giây không?

**Đáp án:** Không. `requeue=true` có thể làm message được giao lại ngay. Để vào wait queue theo topology bài này, dùng `requeue=false` để main queue dead-letter M1 qua `wait.x`.

**Câu 2.** Sau khi một message bị đưa vào wait queue `x-message-ttl=5000`, exchange/queue nào đưa message trở lại main?

**Đáp án:** Khi message hết TTL, **wait queue** dead-letter qua DLX `lab.retry.main.x` với routing key `work.run`. Binding của main exchange đưa message trở lại `lab.retry.work.q`. Consumer không cần sleep 5 giây.

**Câu 3.** Vì sao có hai cặp `reason` trong `x-death` sau một lần retry?

**Đáp án:** `reason=rejected` tại main queue khi consumer negative ACK không requeue; `reason=expired` tại wait queue khi TTL hết. Chúng là hai lần broker dead-letter trong một chu kỳ.

**Câu 4.** `x-death` có `rejected(main)=2` và `expired(wait)=2`. Đây là attempt số mấy khi message về main?

**Đáp án:** Thường là **attempt 3** trong lab (`2` lần trước đã reject + lần hiện tại). Không cộng cả hai thành 4 attempts. Không suy rằng mọi business attempt ngoài DLX cũng được ghi ở đây.

**Câu 5.** Main queue DLX trỏ `wait.x`. Ở attempt 3 vẫn lỗi, consumer gọi `basicNack(tag,false,false)`. Message sẽ tới terminal DLQ không?

**Đáp án:** Không tự động. Nó vẫn dead-letter tới **wait.x** theo cấu hình cố định. Muốn terminal, phải chọn đường riêng, ví dụ publish terminal với confirms rồi ACK source.

**Câu 6.** Publisher terminal nhận confirm ACK nhưng `mandatory=true` phát `basic.return(NO_ROUTE)`. Có được ACK source không?

**Đáp án:** Không. Broker có thể xác nhận publish dù message không route tới terminal queue. Phải phân loại `ACK+RETURN=UNROUTABLE`, xử lý topology/khôi phục, không coi là handoff thành công.

**Câu 7.** Consumer publish terminal thành công rồi crash trước ACK main. Có thể bị trùng bản terminal không?

**Đáp án:** Có. Main message có thể redeliver trong khi terminal đã có bản trước. Cần event ID/operation ID ổn định và quy trình parking/replay idempotent.

**Câu 8.** Nếu wait queue không có DLX quay lại main, chuyện gì xảy ra khi message hết TTL?

**Đáp án:** Message có thể bị loại khi hết hạn mà không quay về main. Queue TTL riêng lẻ **không tự có retry path**.

**Câu 9.** Vì sao một retry queue có `expiration=60s` cho A và `expiration=5s` cho B đứng sau không chắc trả B sau 5 giây?

**Đáp án:** Có thể bị **head-of-line blocking**; broker dọn messages expired theo queue semantics, không hẹn giờ riêng chính xác cho mọi vị trí.

**Câu 10.** Quorum queue đã bật at-least-once dead-lettering và target queue mất quorum. Message có an toàn tuyệt đối và broker không bị pressure không?

**Đáp án:** Không. Source có thể giữ message đang chờ confirms và tăng resource usage; khi target phục hồi có thể republish trùng. Cần quota, node health, DLX routing và idempotency.

**Câu 11.** Service có retry trong Spring 3 lần cho mỗi delivery và TTL/DLX quay về 3 deliveries. Tổng số handler calls có thể lên tới bao nhiêu?

**Đáp án:** Có thể tới **9** nếu mỗi layer chạy tối đa 3 attempts. Phải thống nhất định nghĩa budget và giới hạn retry ở mỗi layer.

**Câu 12.** Message `OrderCreated(v1)` bị đưa vào retry 30 giây; `OrderPaid(v2)` được xử lý trước. RabbitMQ có tự sửa thứ tự commit?

**Đáp án:** Không. Cần aggregate version guard/ordered per-key processing, xử lý gap và reconciliation.

**Câu 13.** Payment provider timeout nhưng có thể đã thu tiền. Có thể tạo payment operation ID mới rồi retry qua TTL không?

**Đáp án:** Không an toàn. Giữ **business idempotency key**, tra cứu provider hoặc reconcile kết quả chưa rõ. TTL chỉ trì hoãn lần gọi, không chứng minh chưa có side effect.

**Câu 14.** Một source queue đã được ACK nhưng terminal queue không có message. Bạn nên kiểm tra gì?

**Đáp án:** Terminal publisher confirm/return, routing/binding/vhost, ack timing, application logs, DLX safety và khả năng terminal message đã được consumer/TTL/overflow xử lý. Không kết luận chỉ từ `Ready=0`.

**Câu 15.** Vì sao không nên dùng TTL 5 giây trong retry queue như một đảm bảo operation hoàn tất trước 5 giây?

**Đáp án:** Nó là khoảng chờ trong queue trước khi quay lại, không bao gồm thời gian ở outbox, main queue, xử lý consumer và business deadline. Cần deadline guard riêng.

### 17.3. Bài tập thiết kế theo tình huống

Bạn cần xử lý `ChargeInvoice` với:

```json
{
  "eventId": "evt-invoice-778",
  "invoiceId": "INV-778",
  "paymentOperationId": "payop-778",
  "tenantId": "tenant-a",
  "amountMinor": 225000,
  "businessExpiresAt": "2026-12-01T18:00:00Z"
}
```

Hệ thống có RabbitMQ, PostgreSQL, payment provider hỗ trợ idempotency keys nhưng đôi khi trả timeout. Yêu cầu:

1. Đảm bảo một payment operation **không thu tiền hai lần** dù publisher confirm mất hoặc consumer redeliver.
2. Chờ 5 giây, 30 giây, 2 phút cho lỗi tạm thời; không retry sau 4 attempts.
3. Đưa lỗi schema/permanent vào terminal DLQ ngay.
4. Nếu payment provider timeout **sau khi đã nhận request**, không tự gọi charge bằng operation ID khác.
5. Mỗi tenant có quota và quyền replay riêng; DLQ không được lộ payment details.

Hãy vẽ topology exchanges/queues/bindings, chỉ ra cách chọn delay buckets, thiết kế workflow ACK/handoff, bảng attempt state và quy trình terminal redrive/reconciliation.

**Gợi ý:**

- Ghi `paymentOperationId` từ nguồn business, lưu outbox cùng DB transaction; consumer có inbox/operation state và provider idempotency key.
- Phân biệt response timeout `UNKNOWN` với failure chắc chắn chưa xử lý, **reconcile trước retry**.
- Dùng fixed TTL buckets có DLX về main, hoặc quorum native delayed retry nếu broker phù hợp; hạn chế số queues.
- Giữ `eventId` ổn định, ghi attempt ledger trong DB nếu đòi audit xuyên replay.
- Với lỗi vĩnh viễn/hết budget, terminal publish có confirms + returns, ACK source sau handoff an toàn; terminal DLQ có retention, masking và replay rate limit.
- Kiểm tra `businessExpiresAt` trước side effect; không dùng queue TTL để vô hiệu hóa operation.

## 18. Checklist triển khai, nguồn tham khảo và tổng kết

### 18.1. Checklist topology và queue policy

- [ ] Main exchange, main queue, binding và routing key được khai báo trên **đúng vhost**.
- [ ] Main queue DLX trỏ sang retry exchange; dead-letter routing key khớp binding tới wait queue.
- [ ] Wait queue có `message-ttl`/`x-message-ttl` **mili giây**, không có consumer đọc và ACK sớm.
- [ ] Wait queue có DLX quay lại **main exchange** với routing key đúng; kiểm chứng route cả chiều đi lẫn về.
- [ ] Có terminal DLQ **tách biệt**, không tự chạy vòng retry mãi và có quy trình review/redrive.
- [ ] Production ưu tiên policies khi cần thay TTL/DLX; không redeclare queue cũ với arguments khác gây `PRECONDITION_FAILED`.
- [ ] Queue type classic/quorum, replication, durability/persistence, storage và version compatibility được xác nhận.
- [ ] Đánh giá **default at-most-once DLX vs at-least-once quorum dead-lettering**, gồm điều kiện `overflow=reject-publish` và khả năng target unavailable.
- [ ] Có queue limit/retention/quota hợp lý mà không âm thầm bỏ sự kiện quan trọng.

### 18.2. Checklist consumer và retry semantics

- [ ] Consumer manual ACK hoặc Spring AUTO đúng semantics, **ACK sau business commit**.
- [ ] Lỗi tạm được NACK **`requeue=false`** để đi wait DLX, không requeue nóng vô hạn.
- [ ] Lỗi permanent được terminal ngay; lỗi chưa rõ (payment timeout) có quy trình **reconciliation**.
- [ ] Đã định nghĩa `maxAttempts`, max elapsed time, backoff/jitter và terminal action.
- [ ] Không xem `x-death` là toàn bộ business attempt ledger; xác định rõ queue/reason/count.
- [ ] Khi hết budget, consumer **không** NACK vào retry DLX cố định thêm một lần.
- [ ] Nếu app publish terminal, dùng **publisher confirms + mandatory returns**, ACK source chỉ sau khi handoff được xác nhận.
- [ ] Với handoff thất bại/UNKNOWN, không ACK mù; pause/stop/recover có kiểm soát để tránh retry storm.
- [ ] Dùng `eventId`/`operationId` ổn định, transactional inbox/idempotency và business deadline guard.
- [ ] Có xử lý duplicates khi publisher retry, redelivery hoặc manual terminal replay.
- [ ] Không nhầm `prefetch` với business concurrency; monitor Unacked và không ACK `multiple=true` khi các tasks trước chưa commit.
- [ ] Với domain cần ordering, có aggregateVersion, per-key scheduling/reconciliation khi event trước đang ở retry queue.

### 18.3. Checklist vận hành và bảo mật

- [ ] Dashboard tách main Ready/Unacked, wait Ready/age/expired và terminal DLQ depth/age.
- [ ] Cảnh báo retry failures, exhausted, permanent, `x-death` count, publisher confirms/returns và DLX routing failures.
- [ ] Kiểm tra node memory/disk alarms, network, quorum leader/replica health khi backlog tăng.
- [ ] Có circuit breaker/admission control khi downstream outage kéo dài; không tăng workers mù.
- [ ] Terminal messages có quyền truy cập, retention, audit trail và quy trình replay rate-limited.
- [ ] Không log full message body/credentials/sensitive payload tại callbacks hoặc DLQ dashboards.
- [ ] Tenant routing/authorization được kiểm tra bởi ứng dụng; inbox keys bao gồm tenant khi cần.
- [ ] Thực hành trên **lab riêng**: success, transient, permanent, exhausted, hot requeue, DLX broken route, HOL, ACK sớm và overload.
- [ ] Runbook có rollback, reconciliation và criteria đóng incident dựa trên business outcome, không chỉ `Ready=0`.

### 18.4. Tài liệu chính thức nên đối chiếu

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): các lý do `rejected`/`expired`, DLX routing, `x-death`, dead-letter cycles, at-most-once safety và delayed retry pattern.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): queue message TTL, per-message `expiration`, head-of-line, TTL retroactive và `x-expires`.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): native delayed retry từ RabbitMQ 4.3, at-least-once DLX, delivery-limit, quorum replication/majority.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK/NACK, publisher confirms, outcomes và retries.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): network failure, publisher confirm timeout, duplicate/redelivery và độ bền message.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user/operator policies, precedence, vhost, pattern và thay đổi runtime.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): max length/bytes và overflow impact.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener ack modes, concurrency, error handling.
- [Spring AMQP — RabbitTemplate / Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): CorrelationData, publisher confirms, returns và send APIs.

Trong tài liệu hiện tại của RabbitMQ, native quorum delayed retry là một lựa chọn đáng xem xét đối với broker version hỗ trợ. Tuy nhiên **bài học này tập trung vào mẫu TTL+DLX**, hữu ích để hiểu rõ sự khác biệt giữa reject, dead-letter, message TTL, route quay lại queue và terminal failure handling. Hãy kiểm chứng chính xác các semantics qua **broker version và queue type đang triển khai**, nhất là khi nâng cấp hay migration.

### 18.5. Kết luận

**Thử lại qua queue với TTL và DLX** là cách tách **thời gian chờ** khỏi consumer: consumer NACK không requeue khi gặp lỗi tạm, broker dead-letter message sang **wait queue có TTL**, rồi queue đó dead-letter message trở lại exchange chính khi hết hạn. Mô hình giúp tránh hot requeue, nhưng nó **không tự chọn backoff, không tự đặt retry budget và không tự bảo đảm chuyển giao không mất message**.

Một thiết kế đủ tin cậy cần:

```text
Lỗi tạm thời
  → retry budget/deadline check
  → main basic.nack(requeue=false)
  → DLX → wait queue có TTL
  → expired → DLX về main
  → xử lý lại có idempotency

Lỗi vĩnh viễn / exhausted
  → publish terminal có confirms/returns
  → ACK nguồn sau handoff
  → DLQ review / reconcile / replay hữu hạn
```

Cuối cùng, **acknowledgement và retry không phải bảo đảm exactly-once của nghiệp vụ**. Khi database/provider đã commit nhưng ACK thất lạc, message vẫn có thể được giao lại. Hãy giữ **business event/operation ID**, bảo vệ side effect bằng **transactional inbox/outbox, idempotency, deadline và đối soát**, đồng thời giám sát các đường main/wait/DLQ và broker cluster để retry giúp hệ thống phục hồi — thay vì biến lỗi tạm thời thành mất dữ liệu hoặc vòng lặp vô hạn.
