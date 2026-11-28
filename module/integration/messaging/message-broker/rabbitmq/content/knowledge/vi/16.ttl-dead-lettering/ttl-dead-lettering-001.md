# Message TTL ở cấp queue và từng thông điệp trong RabbitMQ

## 1. Vấn đề thực tế: message đến quá muộn còn có giá trị không?

Giả sử hệ thống thương mại điện tử phát sự kiện `ReserveInventory` qua RabbitMQ. Trong lúc database bảo trì, queue tích hàng nghìn message. Ba mươi phút sau consumer hoạt động trở lại. Những lệnh giữ hàng chỉ có giá trị trong **hai phút** giờ có thể gây tác dụng phụ sai: giữ tồn kho cho đơn đã hủy, gửi OTP hết hạn, hoặc kích hoạt một thông báo không còn phù hợp.

RabbitMQ có cơ chế **message time-to-live (TTL)** để giới hạn khoảng thời gian một message được giữ trong queue trước khi hết hạn. Có hai cách chính:

- **Message TTL cấp queue:** áp dụng một thời hạn cho mọi message nằm trong queue, qua policy `message-ttl` hoặc tham số khai báo `x-message-ttl`.
- **Per-message TTL:** publisher đặt property AMQP `expiration` cho từng message, biểu diễn số mili giây dưới dạng **chuỗi số thập phân**.

Nếu cả hai cùng có hiệu lực, RabbitMQ áp dụng **giá trị TTL nhỏ hơn**. Khi message hết hạn trước khi được giao, nó không được giao như message hợp lệ nữa; broker sẽ loại bỏ hoặc **dead-letter** nếu queue có dead-letter exchange (DLX) và routing phù hợp.

Tuy nhiên, TTL **không phải bộ hẹn giờ chính xác cho toàn bộ business workflow**, không thay thế việc kiểm tra deadline nghiệp vụ, không bắt consumer đang xử lý phải dừng, và không bảo đảm message dead-letter xuất hiện ngay đúng mili giây hết hạn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `x-message-ttl`, policy `message-ttl`, message property `expiration`, và queue expiration `x-expires`.
2. Giải thích cách TTL được tính **theo từng queue** và điều gì xảy ra khi một publish được route tới nhiều queues.
3. Áp dụng quy tắc lấy TTL ngắn hơn khi queue TTL và per-message TTL cùng tồn tại.
4. Hiểu vì sao message đã hết hạn vẫn có thể tạm chiếm tài nguyên trước khi bị loại hoặc dead-letter, đặc biệt với per-message TTL.
5. Khai báo topology, publish và quan sát message TTL bằng **Java RabbitMQ Client** và **Spring AMQP**.
6. Thiết kế retry/DLQ, publisher confirms, acknowledgement, giám sát và xử lý business deadline an toàn.

Đây là bài thuộc chương **TTL và dead lettering** của mô-đun RabbitMQ: các khái niệm exchange, queue, binding, routing, Java/Spring AMQP, quorum queue, consumer ack và vận hành broker được vận dụng trong một chủ đề cụ thể.

## 2. TTL nằm ở đâu trên đường đi của message?

```mermaid
flowchart LR
    P["Publisher<br/>có thể đặt expiration"] --> X{"Exchange<br/>routing key/binding"}
    X --> Q1[("orders.notifications.q<br/>message-ttl = 5 s")]
    X --> Q2[("orders.audit.q<br/>message-ttl = 60 s")]
    Q1 -->|"chưa hết hạn"| C1["Notification consumer"]
    Q2 -->|"chưa hết hạn"| C2["Audit consumer"]
    Q1 -.->|"hết hạn: expired"| DLX{"Dead-letter exchange"}
    DLX -.-> DQ[("Expired/parking queue")]
```

**Điểm quan trọng:** cùng một lần `basic.publish` có thể được exchange định tuyến tới **nhiều queues**, và mỗi queue đánh giá TTL của bản message trong **phạm vi queue đó**.

Ví dụ publish event `evt-101` vào `orders.events`:

- Queue thông báo có TTL 5 giây, không có consumer trong 7 giây → bản trong queue đó có thể hết hạn và được loại/dead-letter.
- Queue audit có TTL 60 giây → bản trong queue audit vẫn có thể còn hợp lệ.
- Việc bản ở notification queue hết hạn **không kéo bản ở audit queue đi theo**.
- Một queue có DLX, queue kia không có DLX → việc xử lý sau hết hạn cũng khác nhau.

### 2.1. “Hết hạn” là điều kiện không được giao tiếp, không phải xác nhận xử lý

RabbitMQ không giao message **đã được coi là hết hạn trong queue** cho consumer thông qua `basic.deliver` hoặc trả về qua `basic.get`. Nhưng có một ranh giới thời gian:

1. Message được broker giao **trước thời điểm TTL hết hạn**.
2. Consumer bắt đầu xử lý sau đó hoặc còn xử lý khi deadline nghiệp vụ thực tế đã qua.
3. TTL queue **không tự rút lại một delivery đã giao**, không rollback database và không tự gửi `basic.nack` hộ ứng dụng.

Vì vậy với lệnh thật sự có deadline, consumer nên kiểm tra **deadline nghiệp vụ do nguồn đáng tin cậy cấp** trước khi commit tác dụng phụ, kể cả khi broker đã áp dụng message TTL.

### 2.2. Các mốc thời gian cần phân biệt

```text
T0   Producer tạo sự kiện trong database/outbox
T1   Producer gọi basic.publish
T2   RabbitMQ nhận và route bản message vào queue
T3   Broker giao delivery cho consumer
T4   Consumer commit nghiệp vụ
T5   Consumer gửi acknowledgement
```

Message TTL giới hạn **thời gian được giữ trong queue** khi chờ giao; nó không phải mặc định là `T0 + TTL` hoặc `T1 + TTL` trên toàn hệ thống. Nếu outbox giữ message 10 phút trước khi publisher thực sự gửi, một TTL 30 giây **không tự khôi phục** deadline 30 giây tính từ lúc nghiệp vụ tạo sự kiện.

| Tầng | Cơ chế | Giải quyết điều gì? |
|---|---|---|
| Producer/outbox | `expiresAt`/deadline nghiệp vụ | Xác định event còn giá trị **từ khi nghiệp vụ tạo ra** |
| RabbitMQ queue | `message-ttl`/`x-message-ttl` | Giới hạn message được giữ **trong queue đó** |
| AMQP message | `expiration` | Publisher yêu cầu thời hạn riêng cho **message** |
| Consumer | Kiểm tra deadline và business state | Không thực hiện side effect đã quá hạn, kể cả khi delivery hợp lệ ở broker |
| Dead-letter workflow | DLX/DLQ/parking và giám sát | Điều tra hoặc xử lý message bị loại bởi TTL |

## 3. Queue-level message TTL: áp dụng cho toàn bộ message trong một queue

### 3.1. Đặt bằng `x-message-ttl` khi khai báo

Đoạn Java RabbitMQ Client:

```java
import java.util.Map;

channel.queueDeclare(
    "lab.ttl.orders.q",
    true,    // durable queue
    false,   // not exclusive
    false,   // not auto-delete
    Map.of("x-message-ttl", 30_000)
);
```

Ở đây `30_000` là **30.000 mili giây = 30 giây**. Giá trị `x-message-ttl` là số nguyên không âm, không phải string `"30s"`. Broker sẽ đánh giá những message nằm chờ trong queue này theo thời hạn đã cấu hình.

Nếu khai báo một queue **đã tồn tại** với bộ arguments khác, RabbitMQ có thể trả `PRECONDITION_FAILED` và đóng channel vì queue property inequivalence. Không sửa một giá trị `x-message-ttl` cứng bằng cách cứ khai báo lại tên queue cũ với số mới; nên quản lý TTL qua **policy** khi cần đổi trên queue đang hoạt động.

### 3.2. Đặt bằng policy: phù hợp vận hành và thay đổi runtime

RabbitMQ khuyến nghị dùng **policy** cho những thuộc tính cần chỉnh vận hành, vì policies có thể cập nhật mà không cần sửa code khai báo queue. Ví dụ trên RabbitMQ CLI trong môi trường shell hỗ trợ cách quoting sau:

```bash
rabbitmqctl set_policy LAB_TTL '^lab[.]ttl[.]policy[.]' \
  '{"message-ttl":30000}' --apply-to queues
```

Lệnh dùng regex hẹp `^lab[.]ttl[.]policy[.]` để tránh vô tình thay đổi TTL của mọi queue trong vhost. Với Management UI, có thể vào **Admin → Policies**, tạo policy áp dụng lên queues, pattern tương ứng và definition key **`message-ttl`** với giá trị `30000`. Lệnh cần chỉ định vhost đúng nếu không dùng vhost mặc định; thực hiện bởi tài khoản có quyền cấu hình chính sách.

| Cách đặt | Tên key | Kiểu giá trị | Ai thường quản lý? |
|---|---|---|---|
| Queue declaration | `x-message-ttl` | Số nguyên mili giây | Ứng dụng/provisioning khi khai báo |
| User policy | `message-ttl` | Số nguyên mili giây | Vận hành/admin |
| Operator policy | `message-ttl` | Số nguyên mili giây | Nền tảng/cluster operator |

Khi TTL được khai báo bởi nhiều nguồn, cần kiểm tra **giá trị có hiệu lực** theo quy tắc policy/queue arguments và operator-policy của RabbitMQ version đang dùng; không coi một key trong source code là sự thật duy nhất. Đối với message TTL cùng tồn tại với `expiration`, thời hạn hiệu lực là **ngắn hơn** của các giới hạn message liên quan.

### 3.3. Ví dụ tác động khi queue đã có message

Giả sử:

```text
08:00:00   10.000 messages đã nằm trong queue
08:01:00   Operator áp policy message-ttl = 10.000 ms
08:01:03   Chỉ số Ready có thể chưa giảm ngay
08:01:10+  Broker xử lý loại/đẩy sang DLX theo cơ chế kiểm tra expiry
```

Đây là một **minh họa định tính**, không phải lịch thời gian broker cam kết. Khi policy áp dụng **retroactively** lên queue có message, RabbitMQ có các ngoại lệ về lúc dọn message đã hết hạn. Đặc biệt nếu message chưa tới **đầu queue**, số message được thống kê vẫn có thể giữ cao trong một khoảng thời gian. Không dùng TTL policy như một cách “purge queue tức thì” mà không đánh giá tác động DLX, memory/disk và replay.

### 3.4. Queue-level TTL có áp dụng một lần cho mọi route không?

Không. Nếu `orders.events` route tới `notifications.q` (TTL 5 giây) và `audit.q` (TTL 1 ngày), message có thể hết hạn tại notification mà vẫn còn ở audit. Nếu publisher đặt thêm `expiration="10000"` (10 giây), queue notification bị giới hạn 5 giây, còn audit bị giới hạn 10 giây từ cơ chế per-message TTL.

**Lưu ý** queue durable, message `deliveryMode=2` và quorum replication không vô hiệu hóa TTL. Durable message vẫn có thể **hết hạn và bị dead-letter/loại bỏ đúng cấu hình**.

## 4. Per-message TTL: property `expiration` do publisher đặt

### 4.1. Đúng kiểu dữ liệu là chuỗi số mili giây

Trong Java Client (`com.rabbitmq.client.AMQP.BasicProperties`):

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
    .messageId("evt-otp-2001")
    .contentType("application/json")
    .deliveryMode(2)
    .expiration("15000") // 15.000 ms = 15 giây
    .build();

channel.basicPublish(
    "lab.ttl.events.x",
    "otp.created",
    true, // mandatory: yêu cầu return nếu không có queue đích
    props,
    "{\"otpId\":\"otp-2001\"}".getBytes(StandardCharsets.UTF_8)
);
```

**Không dùng** `.expiration("15s")`, `.expiration("2026-12-01T00:00:00Z")`, `.expiration("-100")` hoặc timestamp epoch: RabbitMQ yêu cầu **chuỗi biểu diễn một số mili giây không âm**, không phải ngày hết hạn tuyệt đối.

Nếu ứng dụng nhận TTL từ request, hãy validate/giới hạn trước khi tạo property. Ví dụ:

```java
static String toExpiration(long ttlMillis) {
    long maxBusinessTtlMs = 15 * 60 * 1000L;
    if (ttlMillis < 0 || ttlMillis > maxBusinessTtlMs) {
        throw new IllegalArgumentException("TTL ngoài giới hạn");
    }
    return Long.toString(ttlMillis);
}
```

Không tin TTL do client tự đưa vào nếu server có SLA, giới hạn retry hoặc chính sách bảo mật bắt buộc. Producer cần quyết định hạn mức dựa trên **loại event** và business deadline.

### 4.2. Per-message TTL phù hợp khi nào?

Ví dụ một queue chung nhận nhiều loại message:

| Sự kiện | TTL mong muốn tại queue | Lý do |
|---|---:|---|
| `OtpIssued` | 30 giây | OTP cũ không nên đến người dùng |
| `TemporaryOfferCreated` | 2 phút | Giá ưu đãi có thể thay đổi |
| `InvalidateCache` | 10 giây | Bản vô hiệu hóa quá cũ có thể mất ý nghĩa |
| `OrderCreated` cần ghi sổ | Không tự đặt TTL quá ngắn | Sự kiện có tính kiểm toán, không nên bỏ qua |

Các số trên là **giả định ví dụ học tập**, không phải recommendation áp dụng trực tiếp cho production. Có nhiều trường hợp OTP còn phải được kiểm tra `expiresAt` tại service xác thực, kể cả khi message vẫn được broker giao.

### 4.3. Một per-message TTL đi qua nhiều queues

Publisher đặt `expiration="12000"`. Exchange fanout route tới hai queues:

```text
queue A: không có message-ttl riêng → TTL theo message: 12.000 ms
queue B: message-ttl = 4.000 ms     → TTL hiệu lực: 4.000 ms
```

Hai bản message có thể hết hạn ở hai thời điểm khác nhau do **thời gian được giữ ở mỗi queue**, chính sách queue và độ trễ routing/processing. Không có một timer độc lập ở publisher tự xóa mọi bản sao cùng event trên toàn broker.

### 4.4. Per-message expiration không phải RabbitMQ header tuỳ ý

Trong AMQP 0-9-1, `expiration` là **message property**, không phải `headers.put("expiration", "15000")`. Broker không tự hiểu một custom header `expiresAt` hoặc `ttlSeconds` như TTL giao thức, trừ khi ứng dụng/plugin xử lý riêng.

Phân biệt:

```java
// ĐÚNG: AMQP BasicProperties.expiration
new AMQP.BasicProperties.Builder()
    .expiration("15000")
    .build();

// KHÁC: business header, chỉ là metadata nếu không có xử lý riêng
new AMQP.BasicProperties.Builder()
    .headers(java.util.Map.of("businessDeadline", "2026-12-01T00:00Z"))
    .build();
```

**Queue-level TTL** và **per-message TTL** có thể được áp dụng riêng hoặc phối hợp. Không được thay thế cơ chế broker TTL bằng custom header rồi kỳ vọng RabbitMQ tự loại message.

## 5. Khi cả hai được đặt: thời hạn ngắn hơn thắng

Theo RabbitMQ, khi per-queue message TTL và per-message `expiration` cùng tồn tại, broker chọn **giới hạn nhỏ hơn** để xác định thời gian message có thể ở trong queue:

\[
TTL_{\text{effective}} = \min(TTL_{\text{queue}}, TTL_{\text{message}}).
\]

Nếu một phía **không đặt TTL**, thời hạn hiệu lực phụ thuộc phía còn lại; nếu cả hai không đặt, không có giới hạn TTL message từ hai cơ chế này (nhưng message vẫn có thể bị loại bởi queue policy khác).

| Queue-level `x-message-ttl` | Per-message `expiration` | TTL hiệu lực | Diễn giải |
|---:|---:|---:|---|
| 30.000 ms | Không đặt | 30.000 ms | Queue quyết định |
| Không đặt | `"10000"` | 10.000 ms | Message quyết định |
| 30.000 ms | `"10000"` | **10.000 ms** | Per-message ngắn hơn |
| 10.000 ms | `"30000"` | **10.000 ms** | Queue-level ngắn hơn |
| 0 ms | `"30000"` | **0 ms** | Hết hạn ngay khi tới queue nếu không giao ngay |
| 30.000 ms | `"0"` | **0 ms** | Giới hạn tức thời của message |
| Không đặt | Không đặt | Không đặt | Chịu các cơ chế khác: consumer, TTL khác, max length, v.v. |

**TTL = 0** không có nghĩa “không giới hạn”: nó có nghĩa message hết hạn khi vào queue trừ khi có thể được giao ngay cho consumer; không phải một `basic.return` cho publisher. Nếu queue có DLX phù hợp, message có thể được dead-letter.

### 5.1. Một bài toán đếm thời gian

```text
Queue Q có message-ttl = 20.000 ms
Message A có expiration = "6000"
Message B không có expiration
Message C có expiration = "50000"
```

Với các bản cùng đến queue tại `t=0` và không được consumer nhận trước đó:

- A có TTL hiệu lực **6 giây**.
- B có TTL hiệu lực **20 giây**.
- C có TTL hiệu lực **20 giây**, không phải 50 giây.

Các con số là **ngưỡng hết hiệu lực để được giao**, không phải lịch chính xác khi counters giảm hoặc DLQ nhận message. Nếu A ở phía sau một message đầu queue chưa hết hạn, broker có thể chưa loại A ngay tại 6.000 ms trong một số tình huống.

### 5.2. Thời gian lưu trong queue không phải thời gian xử lý

Giả sử TTL 8 giây, broker giao message cho consumer sau 7,9 giây. Consumer mất 10 giây để chạy DB transaction, rồi ACK. Việc TTL vượt 8 giây **sau khi broker đã giao** không tự biến delivery thành dead-letter hoặc tự hủy transaction của consumer.

Nếu nghiệp vụ yêu cầu “lệnh phải hoàn tất trong vòng 8 giây kể từ khi tạo”, cần **business deadline** được kiểm tra tại thời điểm commit hoặc trước side effect ngoài, cùng cơ chế hủy/đối soát có kiểm soát. Message TTL không đủ để bảo đảm SLA đầu-cuối.

## 6. Message hết hạn lúc nào, và khi nào nó thực sự rời queue?

Đây là điểm gây nhầm lẫn lớn nhất khi sử dụng message TTL: **thời điểm một message không còn đủ điều kiện được giao** và **thời điểm broker dọn nó khỏi queue/đưa qua DLX** không nhất thiết trùng nhau.

### 6.1. Quy tắc “expired thì không được giao”

RabbitMQ bảo đảm message đã hết TTL không được trả về như một message có thể nhận mới qua `basic.deliver` hoặc `basic.get`. Broker cố gắng dọn message gần lúc hết hạn; tuy nhiên độ trễ kiểm tra expiry, trạng thái queue và cấu trúc lưu trữ có thể khiến việc **dọn tài nguyên và dead-letter** diễn ra muộn hơn.

Ví dụ:

```text
12:00:00.000  Message P vào queue với TTL 2.000 ms
12:00:02.000  P hết thời hạn có thể chờ trong queue
12:00:02.xxx  Broker có thể dọn P / phát DLX, phụ thuộc queue state
```

Không xây một scheduler đòi `expired-event` xuất hiện tại `12:00:02.000` chính xác chỉ từ việc đặt TTL.

### 6.2. Head-of-line blocking với per-message TTL

Xét một queue **không có consumer**, lần lượt nhận:

```text
Đầu queue
    │
    ├── A: expiration = "60000"  (60 giây)
    ├── B: expiration = "1000"   (1 giây)
    └── C: expiration = "2000"   (2 giây)
Cuối queue
```

Sau 3 giây:

- **B và C đã hết TTL**, không còn hợp lệ để được giao.
- **A chưa hết TTL** và vẫn đứng đầu queue.
- Với cách đánh giá expiry/dead-letter của classic/quorum queue, B và C có thể **chưa được dọn hoặc dead-letter**, vì vẫn đang ở phía sau A.
- Các message hết hạn ở phía sau có thể vẫn góp vào **queue depth/chiếm tài nguyên** trước khi queue tiến tới chúng.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant Q as Queue
    participant D as Dead-letter queue
    P->>Q: A, TTL=60s
    P->>Q: B, TTL=1s
    P->>Q: C, TTL=2s
    Note over Q: Sau 3s: B,C hết hạn nhưng A vẫn ở đầu
    Note over Q: B,C có thể còn trong queue statistics
    Q->>D: B,C khi broker xử lý expiry/dead-letter
```

**Điều này rất quan trọng với retry delay bằng per-message TTL:** nếu đặt message có delay 60 giây **trước** message delay 1 giây trong cùng một retry queue, message thứ hai có thể **không được release đúng sau 1 giây**. Đó là một hạn chế của per-message TTL khi dùng như delay scheduler trên queue FIFO.

### 6.3. Khác biệt classic/quorum và policy retroactive

Theo tài liệu RabbitMQ:

- Với **quorum queue**, message hết hạn được dead-letter khi chúng **đến đầu queue**.
- Với **classic queue**, việc dead-letter message đã hết hạn xảy ra ở một số tình huống, bao gồm khi message **đến đầu queue** hoặc khi queue nhận thông báo thay đổi policy có liên quan.
- Khi áp TTL **retroactively** vào queue đã có messages, việc dọn các bản đã hết hạn có thể chậm và phụ thuộc các sự kiện kiểm tra trong queue.

Vì vậy không được suy từ `messages_ready` hoặc độ sâu DLQ tại một khoảnh khắc rằng “broker chưa biết message đã hết TTL”. Quan sát xu hướng, queue type, chính sách và nguyên nhân dead-letter. Nếu mục đích cấp bách là **thu hồi dung lượng**, cần runbook dọn queue/retention riêng thay vì kỳ vọng per-message TTL là một công cụ reclaim tức thì.

### 6.4. TTL khi message được requeue sau lỗi consumer

Giả sử broker giao message trước khi nó hết hạn; consumer chưa ACK rồi channel đóng. Message có thể được requeue/redeliver. RabbitMQ **bảo toàn thời điểm hết hạn gốc của message khi requeue**, chứ không tự cấp lại trọn thời lượng TTL như lúc message vừa được publish.

```text
t=0 s:  message vào queue, TTL=10 s
t=6 s:  broker giao cho consumer, Unacked
t=8 s:  connection mất, message có thể requeue
t=10 s: mốc TTL tính từ lần vào queue gốc
```

Không diễn giải `requeue` là “được thêm một TTL 10 giây mới”. Đồng thời, message **đã giao trước expiry** không bị RabbitMQ hủy xử lý trong khi consumer còn giữ nó; ứng dụng vẫn chịu trách nhiệm transaction/ACK. Để bảo vệ deadline nghiêm ngặt, consumer cần kiểm tra **business `expiresAt`** và trạng thái nghiệp vụ ở lần xử lý/retry.

### 6.5. Race giữa expiry và delivery

Một message có thể được broker đưa vào socket consumer **ngay trước** khi hết hạn; khi callback thực sự nhận và xử lý, thời gian thực đã vượt mốc. Điều này không có nghĩa RabbitMQ vi phạm TTL: quyết định giao message có thể xảy ra trước deadline.

**Quy tắc thực hành:** TTL giúp broker không lưu và giao các message đã quá cũ trong queue; để bảo đảm “không thực hiện hành động sau deadline”, hãy đặt thêm **application-level deadline guard**, thường trong cùng transaction/state machine bảo vệ side effect.

## 7. Phân biệt message TTL với queue expiration `x-expires`

Từ “TTL của queue” trong tài liệu/hội thoại dễ gây hiểu nhầm. Có **hai thứ hoàn toàn khác**:

| Thuộc tính | `x-message-ttl` / policy `message-ttl` | `x-expires` / policy `expires` |
|---|---|---|
| Đối tượng hết hạn | **Message nằm trong queue** | **Bản thân queue** |
| Ý nghĩa | Message được giữ tối đa bao lâu trước khi bị loại/dead-letter | Queue có thể tồn tại bao lâu khi **không được sử dụng** |
| Đơn vị | Mili giây | Mili giây |
| Giá trị 0 | Có thể dùng: message hết hạn khi tới queue nếu không thể giao ngay | **Không hợp lệ**: queue expiration yêu cầu số dương |
| Khi hết hạn | Message bị loại hoặc dead-letter nếu DLX hợp lệ | Queue bị **xóa**; messages của queue không được tự dead-letter vì queue bị xóa |
| Áp dụng thực tế | Queue công việc, notification, timeout/retry theo contract | Queue tạm cho reply/RPC hoặc lifecycle ngắn |
| Lưu ý | Có thể khác nhau trên từng queue nhận bản message | Queue được coi đang dùng khi có consumer online; còn các thao tác gia hạn thời gian không dùng |

### 7.1. Ví dụ `x-expires` chỉ để so sánh

```java
channel.queueDeclare(
    "lab.rpc.temporary.reply.q",
    false, false, false,
    java.util.Map.of("x-expires", 1_800_000) // 30 phút không dùng
);
```

Queue có thể bị xóa sau một khoảng thời gian không được dùng: ví dụ không có consumer, không được khai báo lại gần đây và không có `basic.get` gia hạn theo semantics của RabbitMQ. Việc xóa queue **không dead-letter tất cả message** đang nằm trong queue.

Không dùng `x-expires` như cách đặt “mỗi message chỉ sống 30 phút”; muốn thế dùng `x-message-ttl` hoặc policy `message-ttl`.

### 7.2. Auto-delete, exclusive và expiration cũng khác nhau

- `autoDelete=true`: queue có thể được xóa khi **consumer cuối cùng** đã unsubscribe sau khi queue từng có consumer, theo semantics broker.
- `exclusive=true`: queue gắn với connection sở hữu và có lifecycle riêng.
- `x-expires`: queue bị xóa vì không được dùng đủ lâu.
- `x-message-ttl`: **queue vẫn tồn tại**, chỉ những message hết hạn bị loại/dead-letter.

Những cơ chế này có thể cùng có mặt nhưng giải quyết **bài toán lifecycle khác nhau**. Tên `ttl-dead-lettering` của chương không nên làm người học nghĩ xóa queue và dead-letter message là một thao tác.

## 8. Message TTL và dead-letter exchange (DLX)

### 8.1. Message quá hạn đi đâu?

Nếu một message hết hạn trong queue, RabbitMQ **loại message khỏi queue đó**. Nếu queue đã cấu hình một DLX hợp lệ và message có đường routing tới dead-letter target, broker có thể **republish** message tới exchange này:

```mermaid
flowchart TD
    P["Publisher"] --> X{"Exchange nghiệp vụ"}
    X -->|"routing key hợp lệ"| Q[("Main queue<br/>TTL hiệu lực")]
    Q -->|"message còn thời hạn"| C["Consumer"]
    Q -->|"message expired"| D{"Có DLX hợp lệ?"}
    D -->|Có| DX{"Dead-letter exchange"}
    DX -->|"dead-letter-routing-key / binding"| DLQ[("Expired / parking queue")]
    D -->|Không| DROP["Message bị loại"]
    DX -->|"không có route đích"| DROP
```

**DLX không phải queue.** Nó là một exchange bình thường (direct, topic, fanout...) dùng để định tuyến message được dead-letter tới những queue đã bind. Một message có thể bị loại nếu DLX không tồn tại, binding không khớp hoặc đường nhận không sẵn sàng; độ tin cậy của đường dead-letter tùy queue type và cấu hình.

### 8.2. Cấu hình bằng policy được ưu tiên trong production

Hai policy keys thường dùng:

```json
{
  "dead-letter-exchange": "orders.dead.x",
  "dead-letter-routing-key": "expired"
}
```

Trong Java Client, có thể khai báo trực tiếp bằng optional arguments để làm **lab**:

```java
channel.queueDeclare(
    "lab.ttl.orders.q",
    true, false, false,
    java.util.Map.of(
        "x-message-ttl", 10_000,
        "x-dead-letter-exchange", "lab.ttl.dead.x",
        "x-dead-letter-routing-key", "expired"
    )
);
```

**Production nên ưu tiên policy** thay vì hardcode queue arguments cho những thuộc tính cần thay đổi vận hành. Khi cả queue arguments và policy định nghĩa DLX, tham số khai báo queue có thể ưu tiên hơn policy. Cần quản lý quyền `configure` đối với queue, `read` trên queue nguồn và `write` với DLX tương ứng; broker kiểm tra quyền theo quy tắc khi khai báo queue.

### 8.3. `x-death`: giải thích lý do expired

Khi RabbitMQ dead-letter một message AMQP 0-9-1, broker cập nhật header lịch sử `x-death` với thông tin như:

| Trường trong lịch sử | Ý nghĩa |
|---|---|
| `queue` | Queue mà message rời đi |
| `reason` | `expired`, `rejected`, `maxlen` hoặc `delivery_limit` theo nguyên nhân |
| `count` | Số lần dead-letter với cặp queue/reason tương ứng |
| `time` | Thời điểm ghi nhận lần đầu theo semantics AMQP 0-9-1 |
| `exchange`, `routing-keys` | Exchange và routing key có liên quan đến lần dead-letter |
| `original-expiration` | Giá trị `expiration` gốc của message nếu có |

Ví dụ minh họa phần metadata:

```text
messageId = evt-otp-2001
x-death[0].queue = lab.ttl.orders.q
x-death[0].reason = expired
x-death[0].count = 1
x-death[0].original-expiration = "15000"  (nếu có)
```

Các phần tử `x-death` có thể được nén theo cặp queue/reason để tránh header phình to; đừng mặc định mỗi lần dead-letter tạo thêm đúng một phần tử array riêng. Trong AMQP 1.0 có representation metadata khác, vì vậy ví dụ `x-death` này dành cho **AMQP 0-9-1**.

**Phân biệt TTL với reject từ consumer:** nếu consumer chủ động gọi

```java
channel.basicNack(deliveryTag, false, false);
```

thì message có thể được dead-letter với `reason=rejected`, **không phải** `expired`. Nếu broker tự loại message vì queue/message TTL, `reason=expired` mới là tín hiệu tương ứng. Hai trường hợp có thể vào **cùng DLQ**, nên phải phân tích `x-death.reason` thay vì cứ thấy một message trong DLQ là kết luận “TTL quá ngắn”.

### 8.4. Vì sao `expiration` có thể biến mất sau dead-letter?

RabbitMQ **gỡ property TTL gốc khỏi message khi dead-letter** để tránh message vừa vào queue đích lập tức hết hạn lại **chỉ vì TTL của lần trước**. Giá trị per-message TTL gốc có thể được ghi trong `x-death.original-expiration`.

Điều đó có hai hệ quả:

1. Message hết hạn ở queue nguồn vẫn có thể nằm trong DLQ **không có message TTL riêng**, để operator điều tra.
2. Nếu cần TTL ở **queue DLQ**, đặt TTL/retention riêng cho DLQ và phải hiểu hậu quả của việc hết hạn lần nữa.

Không dựa vào `expiration` hiện còn trên message trong DLQ để kết luận TTL đã từng áp dụng hay không; xem `x-death` và chính sách queue nguồn.

### 8.5. DLX có cần cơ chế bảo đảm an toàn riêng không?

**Có.** Dead-letter là một dạng **republish do broker thực hiện** và cũng có thể thất bại. Với cấu hình mặc định trong một số queue type/phiên bản, dead-lettering theo mô hình at-most-once có thể làm mất message khi target unavailable. Quorum queues hỗ trợ chế độ **at-least-once dead-lettering** với publisher confirms nội bộ khi được cấu hình phù hợp.

Không khẳng định “cứ có `x-dead-letter-exchange` là mọi message quá hạn chắc chắn lưu bền trong DLQ”. Cần kiểm tra DLX đích tồn tại, đúng vhost/binding, queue đích durable/replication, quyền truy cập, cấu hình dead-letter strategy, chính sách dung lượng và metrics.

### 8.6. Một cảnh báo về việc tạo vòng DLX

Nếu một queue hết hạn rồi DLX trả message **về chính queue ban đầu** mà không có điều kiện dừng, có thể tạo chu trình tốn tài nguyên. RabbitMQ có một số cơ chế phát hiện dead-letter cycles và có thể loại message trong một số trường hợp để tránh lặp vô tận.

Đối với retry, phải thiết kế **số lần thử tối đa, backoff và terminal DLQ**; không coi DLX + TTL là một workflow retry hoàn chỉnh, và không đồng nhất message `expired` với message đã được consumer xử lý thất bại.

## 9. Java Client lab: queue TTL, per-message TTL và thời hạn ngắn hơn

Chương trình sau dùng **Java 17+** và `com.rabbitmq:amqp-client` (API 5.x). Nó tạo topology **riêng, có suffix ngẫu nhiên**, gồm ba source queues và một DLQ. Sau đó publisher gửi bốn messages và chờ chúng hết hạn, nhận lại trong DLQ để quan sát `x-death`.

### 9.1. Topology có thể kiểm chứng

```text
lab.ttl.events.x.<id>      direct exchange
  ├── key=queue.only   → lab.ttl.queue.q.<id>
  │                      x-message-ttl = 2500 ms
  ├── key=message.only → lab.ttl.permsg.q.<id>
  │                      không đặt queue-level message TTL
  └── key=combined     → lab.ttl.both.q.<id>
                         x-message-ttl = 4500 ms

Mỗi source queue:
  x-dead-letter-exchange    = lab.ttl.dead.x.<id>
  x-dead-letter-routing-key = expired

lab.ttl.dead.x.<id> (direct)
  └── key=expired      → lab.ttl.expired.q.<id> (không đặt TTL)
```

Bốn message:

| ID | Nguồn | Message expiration | Queue TTL | TTL hiệu lực |
|---|---|---|---|---|
| `QUEUE_ONLY` | `queue.only` | Không | 2.500 ms | 2.500 ms |
| `PER_MESSAGE` | `message.only` | `"1200"` | Không | 1.200 ms |
| `BOTH_SHORT` | `combined` | `"1500"` | 4.500 ms | 1.500 ms |
| `BOTH_LONG` | `combined` | `"9000"` | 4.500 ms | 4.500 ms |

**Không có consumer trên source queues.** Nếu chúng được consumer nhận và ACK trước khi hết hạn thì không nhất thiết chuyển tới DLQ, làm phép thử mất ý nghĩa.

### 9.2. Java code hoàn chỉnh

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class QueueAndMessageTtlLab {

    static void publish(
        Channel channel,
        String exchange,
        String routingKey,
        String eventId,
        Long messageTtlMillis
    ) throws Exception {
        AMQP.BasicProperties.Builder builder =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("text/plain")
                .deliveryMode(2);

        // Chỉ thêm expiration khi publisher muốn đặt TTL riêng.
        if (messageTtlMillis != null) {
            if (messageTtlMillis < 0) {
                throw new IllegalArgumentException("TTL phải >= 0");
            }
            builder.expiration(Long.toString(messageTtlMillis));
        }

        channel.basicPublish(
            exchange, routingKey,
            true, // mandatory; đừng nhầm return với expired
            builder.build(),
            eventId.getBytes(StandardCharsets.UTF_8)
        );
        // Xác nhận broker xử lý publish; KHÔNG đợi TTL hay consumer.
        channel.waitForConfirmsOrDie(5_000);
        System.out.printf(
            "PUBLISHED %s, key=%s, messageTtl=%s%n",
            eventId, routingKey, messageTtlMillis
        );
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }

        String suffix = UUID.randomUUID()
            .toString().substring(0, 8);
        String exchange = "lab.ttl.events.x." + suffix;
        String deadExchange = "lab.ttl.dead.x." + suffix;
        String queueOnly = "lab.ttl.queue.q." + suffix;
        String perMessage = "lab.ttl.permsg.q." + suffix;
        String both = "lab.ttl.both.q." + suffix;
        String expiredQueue = "lab.ttl.expired.q." + suffix;

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        AtomicInteger unroutable = new AtomicInteger();

        try (Connection connection =
                 factory.newConnection("ttl-lab-" + suffix);
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                exchange, BuiltinExchangeType.DIRECT, true
            );
            channel.exchangeDeclare(
                deadExchange, BuiltinExchangeType.DIRECT, true
            );

            // Source queue 1: chỉ có queue-level TTL.
            channel.queueDeclare(
                queueOnly, true, false, false,
                Map.of(
                    "x-message-ttl", 2_500,
                    "x-dead-letter-exchange", deadExchange,
                    "x-dead-letter-routing-key", "expired"
                )
            );

            // Source queue 2: chỉ per-message TTL do publisher đặt.
            channel.queueDeclare(
                perMessage, true, false, false,
                Map.of(
                    "x-dead-letter-exchange", deadExchange,
                    "x-dead-letter-routing-key", "expired"
                )
            );

            // Source queue 3: queue TTL + per-message TTL.
            channel.queueDeclare(
                both, true, false, false,
                Map.of(
                    "x-message-ttl", 4_500,
                    "x-dead-letter-exchange", deadExchange,
                    "x-dead-letter-routing-key", "expired"
                )
            );

            // Dead-letter queue không có TTL để giữ chứng cứ lab.
            channel.queueDeclare(
                expiredQueue, true, false, false, null
            );
            channel.queueBind(
                queueOnly, exchange, "queue.only"
            );
            channel.queueBind(
                perMessage, exchange, "message.only"
            );
            channel.queueBind(
                both, exchange, "combined"
            );
            channel.queueBind(
                expiredQueue, deadExchange, "expired"
            );

            channel.confirmSelect();
            channel.addReturnListener(returned -> {
                unroutable.incrementAndGet();
                System.err.println(
                    "UNROUTABLE key=" + returned.getRoutingKey()
                );
            });

            publish(
                channel, exchange,
                "queue.only", "QUEUE_ONLY", null
            );
            publish(
                channel, exchange,
                "message.only", "PER_MESSAGE", 1_200L
            );
            publish(
                channel, exchange,
                "combined", "BOTH_SHORT", 1_500L
            );
            publish(
                channel, exchange,
                "combined", "BOTH_LONG", 9_000L
            );
            if (unroutable.get() != 0) {
                throw new IllegalStateException(
                    "Có lỗi routing; không đánh giá TTL"
                );
            }

            // Poll DLQ với deadline hữu hạn vì thời điểm dọn/đẩy
            // message expired không phải timer chính xác.
            long deadline = System.nanoTime() +
                TimeUnit.SECONDS.toNanos(20);
            int observed = 0;

            while (observed < 4 &&
                   System.nanoTime() < deadline) {
                GetResponse item =
                    channel.basicGet(expiredQueue, false);
                if (item == null) {
                    Thread.sleep(200);
                    continue;
                }

                String eventId = item.getProps().getMessageId();
                Map<String, Object> headers =
                    item.getProps().getHeaders();
                Object xDeath = headers == null
                    ? null : headers.get("x-death");

                System.out.println(
                    "DEAD-LETTERED " + eventId +
                    " x-death=" + xDeath +
                    " expirationNow=" + item.getProps().getExpiration()
                );
                // Ack chỉ sau khi đã đọc log trong LAB.
                channel.basicAck(
                    item.getEnvelope().getDeliveryTag(), false
                );
                observed++;
            }

            System.out.println("SOURCE QUEUES:");
            System.out.println("  " + queueOnly);
            System.out.println("  " + perMessage);
            System.out.println("  " + both);
            System.out.println("DLQ: " + expiredQueue);
            System.out.println("Dead-lettered count=" + observed);

            if (observed != 4) {
                throw new IllegalStateException(
                    "Chưa thấy đủ 4 messages trong deadline lab; " +
                    "kiểm tra DLX/queue state/metrics"
                );
            }
        }
    }
}
```

### 9.3. Đọc output như thế nào?

Kết quả đại diện (thứ tự xuất hiện có thể thay đổi):

```text
PUBLISHED QUEUE_ONLY, key=queue.only, messageTtl=null
PUBLISHED PER_MESSAGE, key=message.only, messageTtl=1200
PUBLISHED BOTH_SHORT, key=combined, messageTtl=1500
PUBLISHED BOTH_LONG, key=combined, messageTtl=9000
DEAD-LETTERED PER_MESSAGE x-death=[...] expirationNow=null
DEAD-LETTERED BOTH_SHORT x-death=[...] expirationNow=null
DEAD-LETTERED QUEUE_ONLY x-death=[...] expirationNow=null
DEAD-LETTERED BOTH_LONG x-death=[...] expirationNow=null
Dead-lettered count=4
```

Giá trị `x-death` và thứ tự message có thể khác theo phiên bản/time scheduling. Điều cần kiểm tra là `x-death.reason=expired`, `x-death.queue` là queue nguồn tương ứng, và TTL hiệu lực của từng message. `expirationNow=null` là dấu hiệu property expiration đã được broker gỡ khi dead-letter, không có nghĩa message trước đó chưa từng có TTL.

**Chương trình ACK những message đã đọc trong DLQ**, nên Management UI có thể thấy DLQ trống sau khi chương trình hoàn tất. Muốn quan sát bằng UI thay vì code, bỏ phần poll/ACK hoặc chạy lab khác và dùng thao tác **Get messages với requeue** phù hợp. Không nhầm queue trống sau khi ACK với việc DLX không hoạt động.

### 9.4. Giới hạn của bài lab

1. Mỗi lần chạy tạo **topology có tên ngẫu nhiên**, durable để có thể quan sát. Dọn các queue/exchanges lab theo danh sách output khi kết thúc; **không xóa queue production**.
2. Thời gian 20 giây chỉ là **timeout thử nghiệm**, không phải SLA RabbitMQ bảo đảm message được dead-letter trong 20 giây.
3. Mỗi queue chỉ được khai báo một lần với cùng arguments. Trong production dùng policy thay vì rải `x-message-ttl`/DLX cứng khắp code.
4. Không có consumer trên source queue. Nếu một app khác subscribe đúng queue lab và ACK, message **không cần hết TTL**.
5. `mandatory=true` giúp phát hiện exchange có routing sai lúc publish. Nó **không** phát `basic.return` khi message **sau đó** hết TTL trong queue.
6. `deliveryMode=2` và durable queues phục vụ tính bền vững, **không ngăn TTL loại message**. Publisher confirms chỉ xác nhận broker nhận publish, không đợi message expire hoặc DLQ nhận.

## 10. Spring AMQP: cấu hình TTL bằng queue builder và message properties

Spring AMQP giúp tập trung cấu hình RabbitMQ trong Spring Boot. Cũng như Java Client, có hai tầng riêng biệt:

- Queue builder `.ttl(5000)` hoặc policy ở broker cho **queue-level message TTL**.
- `MessageProperties.setExpiration("1200")` cho **per-message TTL**.

### 10.1. Cấu hình topology Spring cho một queue có TTL và DLX

Ví dụ Java 17+, Spring Boot với starter RabbitMQ và Spring AMQP tương ứng:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TtlLabTopology {
    public static final String EVENTS_X =
        "lab.spring.ttl.events.x";
    public static final String SOURCE_Q =
        "lab.spring.ttl.source.q";
    public static final String DEAD_X =
        "lab.spring.ttl.dead.x";
    public static final String DEAD_Q =
        "lab.spring.ttl.expired.q";

    @Bean
    public Declarables ttlTopology() {
        DirectExchange events = new DirectExchange(
            EVENTS_X, true, false
        );
        DirectExchange dead = new DirectExchange(
            DEAD_X, true, false
        );
        Queue source = QueueBuilder.durable(SOURCE_Q)
            .ttl(5_000) // x-message-ttl ở cấp queue
            .deadLetterExchange(DEAD_X)
            .deadLetterRoutingKey("expired")
            .build();
        Queue expired = QueueBuilder.durable(DEAD_Q).build();

        return new Declarables(
            events,
            dead,
            source,
            expired,
            BindingBuilder.bind(source)
                .to(events).with("job.created"),
            BindingBuilder.bind(expired)
                .to(dead).with("expired")
        );
    }
}
```

Hệ thống cần `RabbitAdmin` hoặc provisioning topology thích hợp để khai báo các beans; application user phải có quyền phù hợp. Nếu queue `SOURCE_Q` đã tồn tại với TTL/arguments khác, việc tự redeclare có thể gây `PRECONDITION_FAILED`: chọn **queue lab mới** hoặc migration/policy thay vì ghi đè.

### 10.2. Publisher đặt TTL riêng và theo dõi confirms/returns

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class TtlLabPublisher {
    private final RabbitTemplate template;

    public TtlLabPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CompletableFuture<String> publishJob(
        String eventId, String json, long ttlMillis
    ) {
        if (ttlMillis < 0 || ttlMillis > 60_000) {
            throw new IllegalArgumentException(
                "TTL không hợp lệ cho job lab"
            );
        }

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType("application/json");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setExpiration(Long.toString(ttlMillis));
        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props
        );

        CorrelationData correlation = new CorrelationData(
            UUID.randomUUID().toString()
        );
        CompletableFuture<String> result = new CompletableFuture<>();

        // Đăng ký trước publish để không lỡ confirm đến sớm.
        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                result.complete("UNKNOWN");
            } else if (!confirm.isAck()) {
                result.complete("NACKED");
            } else if (correlation.getReturned() != null) {
                result.complete("UNROUTABLE");
            } else {
                result.complete("BROKER_CONFIRMED");
            }
        });

        try {
            template.send(
                TtlLabTopology.EVENTS_X,
                "job.created",
                message,
                correlation
            );
        } catch (RuntimeException sendError) {
            // Frame có thể đã đi tới broker trước exception.
            result.complete("UNKNOWN");
        }
        return result;
    }
}
```

Spring Boot configuration cho publisher confirms và returns (trong phiên bản hỗ trợ):

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Ví dụ gọi:

```java
publisher.publishJob(
    "evt-lab-501",
    "{\"eventId\":\"evt-lab-501\"}",
    1_500
).thenAccept(System.out::println);
```

Queue `lab.spring.ttl.source.q` có TTL 5.000 ms; message riêng có TTL 1.500 ms, nên thời hạn hiệu lực là **1.500 ms**. Nếu không có consumer đọc trước deadline, message có thể hết hạn và dead-letter sang `lab.spring.ttl.expired.q`.

**Cảnh báo về tên `BROKER_CONFIRMED`:** nó không có nghĩa message đã được consumer xử lý hoặc đã được chuyển vào DLQ. Nếu producer nhận ACK ngay và message hết hạn 1,5 giây sau, đó là hai mốc hoàn toàn khác nhau. Nếu future không hoàn tất do mất kết nối, kết quả có thể không chắc chắn; production cần timeout, durable outbox và consumer idempotency.

### 10.3. Consumer Spring nhận message trước khi TTL hết hạn

Một listener đơn giản:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TtlLabConsumer {
    @RabbitListener(queues = "lab.spring.ttl.source.q")
    public void consume(Message message) throws Exception {
        // Bài lab: đây là thời điểm ứng dụng nhận delivery.
        // Production phải validate deadline và transaction nghiệp vụ.
        String eventId =
            message.getMessageProperties().getMessageId();
        System.out.println("RECEIVED " + eventId);
    }
}
```

Nếu listener đang chạy và broker giao message **trước khi hết TTL**, method có thể xử lý bình thường. Với Spring `AcknowledgeMode.AUTO` theo cấu hình container thường dùng, broker nhận consumer ACK **sau khi listener hoàn tất thành công**. Đây không phải AMQP `autoAck=true`.

**Không chạy listener nguồn** trong phép thử muốn thấy message hết hạn đi DLQ; nếu listener xử lý nhanh, message không còn ở queue để chờ TTL. Có thể tách lab chạy sender và receiver thành hai profiles/apps để chủ động bật/tắt listener.

### 10.4. Khi nên tránh hardcode TTL trong Spring beans

Queue builder tiện cho học tập/topology bất biến. Trong production nếu SRE cần đổi thời hạn từ 5 giây lên 15 giây mà queue đã tồn tại:

1. Không đổi `.ttl(5000)` thành `.ttl(15000)` trên một app rồi redeclare queue cũ ngay.
2. Ưu tiên policy `message-ttl` để quản trị runtime, và đừng khai báo đối nghịch bằng `x-message-ttl` cố định.
3. Dùng migration nếu phải đổi queue arguments/queue type, tránh việc channel bị đóng bởi declaration không tương đương.
4. Ghi rõ quyền ai được thay TTL và business impact khi messages đang backlog.

Khi `expiration` riêng của message ngắn hơn policy mới, tăng TTL queue **không kéo dài** message đó vượt hạn per-message. Ngược lại, policy TTL ngắn hơn có thể rút ngắn thời hạn của những messages hiện có, với các lưu ý về cleanup retroactive.

## 11. Thực hành Management UI: kiểm chứng hai cấp TTL

### 11.1. Chuẩn bị an toàn

Chỉ chạy trong **RabbitMQ lab/vhost riêng**, không xóa/purge queue production và không giảm TTL của những hàng đợi chứa sự kiện nghiệp vụ thật. Management UI thường ở `http://localhost:15672` khi plugin management được bật; đường dẫn và quyền có thể khác tùy môi trường.

Chuẩn bị:

1. Một user có quyền `configure`, `write`, `read` thích hợp trong vhost lab.
2. Một exchange trực tiếp `lab.ui.ttl.events.x` (type `direct`, durable).
3. Một DLX `lab.ui.ttl.dead.x` (type `direct`, durable).
4. Một DLQ `lab.ui.ttl.expired.q`, durable, **không đặt TTL** để quan sát.
5. Một binding từ DLX tới DLQ với routing key `expired`.
6. Các source queues dưới đây, mỗi queue bind tới exchange chính bằng một routing key riêng.

| Source queue | Routing key | Arguments cần có |
|---|---|---|
| `lab.ui.ttl.queue.q` | `queue` | `x-message-ttl=5000` + DLX + DLX routing key |
| `lab.ui.ttl.permsg.q` | `permsg` | DLX + DLX routing key, **không** đặt `x-message-ttl` |
| `lab.ui.ttl.combined.q` | `combined` | `x-message-ttl=3000` + DLX + DLX routing key |

Trong các queue nguồn, khai báo:

```text
x-dead-letter-exchange     = lab.ui.ttl.dead.x
x-dead-letter-routing-key  = expired
```

Để quan sát độc lập, **không chạy consumer** trên những source queues. Khi dùng UI Publish message, mỗi RabbitMQ version có thể thể hiện Message Properties dưới các ô khác nhau; điền `expiration` vào **property expiration** thay vì tạo custom header tên `expiration`.

### 11.2. Phép thử A — Chỉ có queue-level TTL

1. Chọn exchange `lab.ui.ttl.events.x`.
2. Publish message `id=QUEUE-A` với routing key `queue`, **không đặt expiration**.
3. Bật `mandatory` nếu UI có tùy chọn đó, hoặc dùng Java publisher có return callback để xác nhận routing.
4. Quan sát `lab.ui.ttl.queue.q`: ban đầu có một message Ready.
5. Khi quá khoảng 5 giây, quan sát message bị loại/dead-letter và `lab.ui.ttl.expired.q` nhận message.

**Dự kiến:** TTL được quyết định bởi queue; `x-death.reason=expired`. Đừng yêu cầu DLQ tăng đúng tại giây thứ 5,000.

### 11.3. Phép thử B — Chỉ có per-message TTL

1. Publish `id=PER-B` với key `permsg`.
2. Đặt **Basic property** `expiration = "2000"`.
3. Đảm bảo queue `lab.ui.ttl.permsg.q` không có queue-level `message-ttl` từ policy ngoài ý muốn.
4. Sau khi message hết thời hạn, quan sát DLQ và `x-death`.

**Dự kiến:** Message hết hạn trong queue theo property `expiration` 2 giây. Tên queue không cần chứa TTL, broker không cần consumer để đánh giá expiry.

### 11.4. Phép thử C — Hai TTL, lấy giá trị nhỏ hơn

1. Source `lab.ui.ttl.combined.q` có `x-message-ttl=3000`.
2. Publish `id=SHORT-C` với `expiration="1000"`.
3. Publish `id=LONG-C` với `expiration="10000"`.
4. Quan sát thứ tự thời gian thông qua logs/metrics và `x-death`.

**Dự kiến:** `SHORT-C` có TTL hiệu lực **1 giây**; `LONG-C` bị giới hạn **3 giây** bởi queue TTL. Đây là minh họa của quy tắc `min(queueTTL, messageTTL)`.

**Giới hạn phép đo:** queue là FIFO và broker dọn expired theo các sự kiện phù hợp; thời gian DLQ nhận và thứ tự quan sát có thể chậm hơn mốc TTL, đặc biệt với những message ở sau đầu queue.

### 11.5. Phép thử D — TTL 0

Tạo một queue **lab mới** với `x-message-ttl=0`, DLX trỏ về `lab.ui.ttl.dead.x`. Không bật consumer rồi publish một message.

**Dự kiến:** message bị coi hết hạn khi vào queue nếu không thể được giao ngay; nó có thể được dead-letter. Publisher có thể vẫn nhận confirm ACK và **không nhận mandatory return**, vì exchange đã route tới queue; việc message hết hạn sau routing không phải `NO_ROUTE`.

Đừng dùng TTL 0 làm chính sách production chỉ vì thấy queue Ready gần bằng 0: điều đó có thể có nghĩa những message **đang bị loại**.

### 11.6. Phép thử E — Hai queues nhận cùng publish nhưng TTL khác nhau

Tạo một fanout exchange `lab.ui.ttl.fanout.x`, bind hai queues mới:

```text
notification queue  : message-ttl = 1000
audit queue         : message-ttl = 10000
```

Publish **một message** qua fanout, không đặt per-message expiration và không có consumer. Theo dõi hai queue riêng:

- Bản trong notification queue hết hạn trước.
- Bản trong audit queue có thể tồn tại lâu hơn.
- Nếu chỉ một queue có DLX, chỉ queue đó có đường dead-letter được khai báo.

**Dự kiến:** TTL áp dụng theo **bản message trong mỗi queue**, không phải global timer xóa event khỏi mọi queue cùng lúc.

### 11.7. Phép thử F — Head-of-line blocking của per-message TTL

Trên một queue lab mới **không có queue-level TTL**, có DLX hợp lệ:

1. Publish `A` với `expiration="15000"`.
2. Ngay sau đó publish `B` với `expiration="1000"`.
3. Không đăng ký consumer.
4. Sau 2–3 giây, quan sát B đã quá hạn nhưng **có thể chưa xuất hiện ở DLQ** khi A còn đứng đầu.
5. Đợi A đạt expiry hoặc cho phép broker tiến tới đầu queue theo điều kiện lab, rồi quan sát xử lý B.

**Dự kiến:** Không được dựa vào thời điểm dead-letter B để chứng minh broker đã bỏ qua TTL 1 giây. Per-message TTL có thể bị **head-of-line retention/delayed cleanup**. Chỉ kết luận rằng message đã quá hạn sẽ không được broker bắt đầu giao như một delivery hợp lệ sau mốc expiry.

### 11.8. Phép thử G — Policy thay đổi khi queue đã có backlog

Tạo queue mới `lab.ttl.policy.test.q` không có `x-message-ttl` cố định, có vài messages Ready. Tạo policy với pattern **chỉ khớp queue thử nghiệm**:

```bash
rabbitmqctl set_policy LAB_TEST_TTL '^lab[.]ttl[.]policy[.]test[.]q$' \
  '{"message-ttl":1000}' --apply-to queues
```

Quan sát các message đã nằm trong queue bị tác động bởi policy mới theo cách broker đánh giá expiry. Kiểm tra `Ready`, DLQ, publish/deliver rates và logs; không giả định counters được cập nhật tức thì.

**Cẩn thận:** đừng thêm `x-message-ttl` cứng vào queue rồi kỳ vọng một policy khác dễ dàng thay đổi nó theo ý muốn. Cần kiểm tra effective arguments của queue; thay đổi policy của queue có dữ liệu thật là thay đổi **chính sách xóa/giữ dữ liệu**.

### 11.9. Phép thử H — `x-expires` khác message TTL

Trên queue **tạm riêng**, đặt `x-expires=5000` (5 giây không dùng), không có consumer và không liên tục redeclare/get. Quan sát queue có thể bị **xóa** sau thời gian không dùng, khác với queue có `x-message-ttl=5000` vốn vẫn tồn tại sau khi message quá hạn.

Không thực hiện khi queue có dữ liệu cần giữ; **xóa queue không tạo dead-letter cho toàn bộ contents**.

### 11.10. Bảng ghi kết quả thực hành

| Phép thử | Điều cần đo | Dự kiến | Không kết luận quá mức |
|---|---|---|---|
| A: Queue TTL | Queue/ DLQ depth, `x-death` | Message hết hạn theo queue | DLQ tăng đúng từng mili giây |
| B: Per-message | Expiration property, `x-death` | Message hết hạn theo property | Header custom được broker hiểu như TTL |
| C: Cả hai | TTL hiệu lực | **Giá trị nhỏ hơn** | Mỗi loại TTL được cộng lại |
| D: TTL 0 | Return/confirm, DLQ | Có thể expire ngay khi không giao được | Bắt buộc có `basic.return` |
| E: Fanout tới hai queues | Depth mỗi queue | Bản sao hết hạn độc lập | Một queue hết hạn kéo mọi bản theo |
| F: HOL blocking | Source/ DLQ theo thời gian | Expired phía sau có thể tồn tại trước khi được dọn | Broker chắc chắn phải dead-letter đúng expiry |
| G: Policy retroactive | Effective TTL/Backlog | Có thể ảnh hưởng messages đang nằm chờ | Chỉ số giảm ngay đồng bộ |
| H: `x-expires` | Queue có còn tồn tại không | Xóa queue khi không dùng đủ lâu | Xóa queue sẽ dead-letter contents |

**Chú ý UI:** nếu dùng tính năng Get messages và chọn ACK/xóa trong quá trình thí nghiệm, message sẽ không còn để broker xử lý TTL nữa. Với phép thử expire, không poll/ACK nguồn trước expiry; nếu chỉ cần kiểm tra nội dung DLQ, chọn phương thức đọc an toàn với dữ liệu lab.

## 12. Dùng TTL cho delayed retry: được, nhưng có điều kiện

### 12.1. Mô hình retry queue phổ biến

Một thiết kế truyền thống khi consumer gặp lỗi tạm thời:

```mermaid
flowchart LR
    X{"Business exchange"} --> Q[("Main work queue")]
    Q --> C["Consumer"]
    C -->|"retryable error"| RX{"Retry exchange"}
    RX --> RQ[("Retry wait queue<br/>message-ttl = 30 s")]
    RQ -->|"expired → DLX"| X
    C -->|"lỗi vĩnh viễn / hết budget"| PARK[("Terminal DLQ")]
```

Cấu hình concept:

```text
Main queue:
  nhận message từ business exchange

Retry queue:
  x-message-ttl = 30000
  x-dead-letter-exchange = <business exchange>
  x-dead-letter-routing-key = <main routing key>
```

Message được **publish vào retry queue** và chờ TTL, sau đó broker dead-letter trở lại exchange chính khi message đến thời điểm được dọn và có route. Đây là mô hình **delay tương đối** chứ không phải scheduler chạy chính xác tại deadline.

### 12.2. Tại sao không chọn per-message TTL ngẫu nhiên trong một retry queue?

Nếu retry queue lần lượt chứa:

```text
Job A: retry sau 5 phút
Job B: retry sau 10 giây
Job C: retry sau 30 giây
```

Job B/C có thể hết TTL trong khi A còn đứng đầu queue. Broker có thể chưa dead-letter B/C ngay vì head-of-line behavior. **Kết quả là các delay ngắn có thể bị kéo dài theo message ở trước**, dẫn đến retry latency không dự đoán được.

Các lựa chọn tốt hơn tùy yêu cầu:

- **Retry buckets:** những queues riêng với queue-level TTL cố định, ví dụ 5 giây, 30 giây, 2 phút. Hạn chế số buckets, không tạo một queue cho mỗi message.
- **Scheduler bền vững:** giữ `next_attempt_at` trong database/job store và publish khi đến hạn với kiểm soát tải.
- **Cơ chế delayed retry gốc của quorum queue**, nếu RabbitMQ version đang dùng hỗ trợ và workload đáp ứng điều kiện; tài liệu RabbitMQ hiện hành mô tả tính năng này cho quorum queue.
- **Plugin trì hoãn phù hợp**, nếu phiên bản/deployment thực sự hỗ trợ, có đánh giá reliability và lifecycle riêng.

Không giả định mọi bản RabbitMQ đều hỗ trợ cùng một API delayed retry/quorum; cần đối chiếu **version, queue type và chính sách** trước khi triển khai.

### 12.3. Retry budget và message ID phải bền vững

Ví dụ một sự kiện `PaymentCaptured`:

```json
{
  "eventId": "evt-pay-501",
  "paymentOperationId": "payop-501",
  "retryAttempt": 2,
  "nextAttemptAt": "2026-12-01T10:00:00Z"
}
```

Các trường là ví dụ hợp đồng nghiệp vụ, **không phải RabbitMQ auto-enforced headers**. Mỗi attempt phải có giới hạn `maxAttempts`/total retry duration; nếu vượt, chuyển vào terminal DLQ/reconciliation. Không thay `eventId` hoặc idempotency key thanh toán theo mỗi retry của **cùng operation**.

Khi sử dụng DLX để retry, `x-death` có thể ghi lại queue/reason/count, nhưng không nên xem một con số trong header là nguồn duy nhất để thực thi toàn bộ retry budget nếu người vận hành có thể republish hoặc ứng dụng tái tạo message. Với nghiệp vụ quan trọng, lưu attempt state/operation ID ở nguồn đáng tin cậy.

### 12.4. TTL không bảo vệ thứ tự của event có phụ thuộc

Nếu `OrderCreated(v1)` vào retry queue 30 giây còn `OrderPaid(v2)` ở main queue tiếp tục được xử lý, v2 có thể commit trước v1. Dù cả hai cùng route tới một queue chính cuối cùng, **chuyển v1 ra queue retry tạm thời đã tạo ra gap**.

Nếu nghiệp vụ đòi per-order version order:

1. Đưa `aggregateVersion` vào event và cấp từ nguồn tin cậy.
2. Kiểm tra `currentVersion = incomingVersion - 1` trong transaction.
3. Với gap, tạm dừng/park/reconcile **key đó**, không retry nóng toàn queue.
4. Giữ inbox/idempotency để chịu publisher duplicate và consumer redelivery.

**TTL retry là một công cụ điều phối thời gian, không phải giải pháp bảo đảm ordering hoặc exactly-once effect.**

### 12.5. Một dead-letter cycle có thể làm mất message

Nếu DLX trỏ vòng về chính queue hoặc các queues chéo nhau mà không có điều kiện dừng, RabbitMQ có thể phát hiện vòng lặp và loại một số message để chống loop; ngoài ra dead-letter republish cũng có khả năng thất bại khi queue đích không nhận.

Đối với sản xuất, phải kiểm tra:

- Exchange và binding từ retry queue quay về đúng main queue.
- Số lần retry, khoảng delay, deadline tổng, terminal DLQ và manual redrive.
- Cơ chế bảo đảm dead-letter phù hợp queue type/cluster.
- Thất bại lâu dài của downstream và circuit breaker/admission control.
- Theo dõi tốc độ `expired`/dead-letter/retry và tỉ lệ ACK nghiệp vụ thực sự.

Không thiết kế hệ thống mà message chuyển vòng vô hạn qua TTL/DLX chỉ để “không mất khỏi Ready”, trong khi consumer liên tục lỗi và broker bị quá tải.

## 13. Business deadline: khi TTL không đủ để ngăn side effect quá hạn

### 13.1. Vì sao phải mang cả `expiresAt`?

Một hệ thống gửi mã OTP lúc `T0=10:00:00`, yêu cầu mã có hiệu lực tới `T0+30 giây`. Outbox dispatcher bị chậm và **đến 10:02:00 mới publish**. Nếu lúc đó publisher đặt per-message `expiration="30000"`, broker có thể giữ message thêm 30 giây nữa — dù OTP đã hết giá trị từ lâu.

Vì vậy, cần hai khái niệm:

```json
{
  "eventId": "evt-otp-501",
  "otpRequestId": "otp-501",
  "createdAt": "2026-12-01T10:00:00Z",
  "expiresAt": "2026-12-01T10:00:30Z"
}
```

- `expiresAt` là **business deadline tuyệt đối**, do nguồn được tin cậy cấp và lưu bền.
- `expiration` của AMQP là **số mili giây được phép tồn tại trong queue**, thường được tính từ **thời gian còn lại** khi publish, không nhất thiết bằng TTL ban đầu của nghiệp vụ.

Không để client HTTP tùy ý ghi `expiresAt` dài hơn SLA hoặc đổi tenant context. Nếu dữ liệu có timestamp từ nhiều hệ thống, cần thống nhất cách đánh giá clock/skew và dùng thời gian từ nguồn có thẩm quyền khi quyết định tác dụng phụ cuối.

### 13.2. Producer tính remaining TTL an toàn

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

static String remainingTtl(
    Instant businessExpiresAt,
    Clock clock
) {
    long remainingMs = Duration.between(
        clock.instant(), businessExpiresAt
    ).toMillis();

    if (remainingMs <= 0) {
        // Không nên publish một tác vụ đã hết hạn chỉ để
        // RabbitMQ lập tức dead-letter; ghi trạng thái expired
        // trong workflow nghiệp vụ nếu hợp đồng yêu cầu.
        throw new IllegalStateException(
            "Business deadline đã qua"
        );
    }
    // Ví dụ: chính sách của ứng dụng cắt giới hạn 30 giây.
    return Long.toString(Math.min(remainingMs, 30_000L));
}
```

Khi dùng hàm này trong production, còn phải kiểm tra input date không vô lý, tránh overflow với thời gian quá xa, xác thực deadline và xử lý **outbox event đã quá hạn** bằng một trạng thái terminal/reconciliation. Đặt `expiration` từ remaining TTL giúp tránh một phần delay ở dispatcher nhưng **vẫn không thay thế consumer deadline guard**.

### 13.3. Consumer kiểm tra ngay trước khi áp dụng side effect

Với một ứng dụng chỉ cập nhật **một database PostgreSQL**, có thể dùng điều kiện thời gian tại DB để tránh chuyển trạng thái của job đã quá hạn:

```sql
-- Schema tối thiểu cho ví dụ Spring JDBC bên dưới (DB LAB).
CREATE TABLE IF NOT EXISTS scheduled_jobs (
    job_id TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'PENDING',
    expires_at TIMESTAMPTZ NOT NULL,
    executed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

```sql
-- Fragment: chạy trong transaction do ứng dụng kiểm soát.
UPDATE scheduled_jobs
SET status = 'EXECUTED',
    executed_at = statement_timestamp()
WHERE job_id = :job_id
  AND status = 'PENDING'
  AND expires_at > statement_timestamp();
```

**Chỉ khi UPDATE tác động đúng một hàng**, consumer mới được xem transition này đã được áp dụng. Nếu tác động 0 hàng, phải phân biệt job đã hoàn tất trước đó, đã hết hạn, bị hủy, không tồn tại hay dữ liệu tenant sai; không coi mọi trường hợp là ACK thành công giống nhau. Trong PostgreSQL, `CURRENT_TIMESTAMP` là **thời điểm bắt đầu transaction**; dùng `statement_timestamp()` ở ví dụ để đánh giá theo thời điểm bắt đầu câu SQL. Nếu transaction hoặc remote operation kéo dài tới sau deadline, vẫn cần kiểm tra lần cuối/đối soát theo business contract — đoạn SQL không tạo bảo đảm hard real-time.

Ví dụ service Spring JDBC có transactional inbox:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DeadlineAwareJobService {
    private final JdbcTemplate jdbc;

    public enum Outcome { APPLIED, EXPIRED, DUPLICATE }

    public DeadlineAwareJobService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Outcome applyOnce(String eventId, String jobId) {
        int inserted = jdbc.update(
            "INSERT INTO processed_events " +
            "(consumer_name,event_id) VALUES (?,?) " +
            "ON CONFLICT DO NOTHING",
            "deadline-job-consumer", eventId
        );

        if (inserted == 0) {
            // Production: so khớp payload/tenant nếu trùng ID.
            return Outcome.DUPLICATE;
        }

        int executed = jdbc.update(
            "UPDATE scheduled_jobs " +
            "SET status='EXECUTED', executed_at=statement_timestamp() " +
            "WHERE job_id=? AND status='PENDING' " +
            "AND expires_at>statement_timestamp()",
            jobId
        );
        if (executed == 1) {
            return Outcome.APPLIED;
        }

        int expired = jdbc.update(
            "UPDATE scheduled_jobs SET status='EXPIRED' " +
            "WHERE job_id=? AND status='PENDING' " +
            "AND expires_at<=statement_timestamp()",
            jobId
        );
        if (expired == 1) {
            return Outcome.EXPIRED;
        }

        // Job không tồn tại, bị hủy hoặc đã xử lý bằng event ID
        // khác: rollback cả dấu inbox, cần reconcile.
        throw new IllegalStateException(
            "Không thể phân loại kết quả cho job=" + jobId
        );
    }
}
```

**Điều kiện chạy ví dụ:** đây là một **mẫu service**, giả định các bảng `processed_events` và `scheduled_jobs` với schema phù hợp, transaction manager cùng DB và listener khác gọi service qua Spring proxy. Nó không phải chương trình hoàn chỉnh nếu chưa khai báo bảng/bean và error policy. Với một side effect ngoài database (email/payment HTTP), SQL UPDATE **không thể rollback tác dụng phụ remote**; cần idempotency key, outbox và trạng thái đối soát.

Khi listener dùng Spring `AcknowledgeMode.AUTO` đúng cấu hình, nó nên return **sau khi transaction service đã commit**, rồi container mới ACK delivery. Nếu broker mất ACK và giao lại message, inbox giúp nhận diện duplicate. Nếu job quá hạn, ghi trạng thái `EXPIRED` trong DB để tránh lặp side effect; cách xử lý bản expired trong DLQ/parking phải theo contract nghiệp vụ.

### 13.4. Không dùng TTL để hủy tác vụ đã bắt đầu

Đối với tác vụ quan trọng:

1. Check deadline **trước khi bắt đầu**.
2. Nếu tác vụ kéo dài, kiểm tra lại/đảm bảo invariant **trước transaction commit** hoặc trước remote side effect theo hợp đồng.
3. Nếu gọi API ngoài và kết quả chưa rõ, dùng **idempotency key/reconciliation**, không dùng expired event làm lý do gửi thêm request tùy ý.
4. Nếu broker đã giao trước deadline, TTL sau đó **không tự cancel callback** hoặc rollback side effect.

TTL là một **lớp lọc message cũ trong broker**, không phải cơ chế thực thi SLA hard real-time.

## 14. Giám sát TTL, DLQ và tài nguyên broker

### 14.1. Những chỉ số phải xem cùng nhau

| Chỉ số/quan sát | Ý nghĩa | Bẫy diễn giải |
|---|---|---|
| `messages_ready` ở queue nguồn | Message còn xếp hàng chờ delivery | Có thể bao gồm messages đã hết per-message TTL nhưng chưa được dọn phía sau đầu queue |
| `messages_unacknowledged` | Message đã được giao nhưng chưa consumer ACK | Không tự biến thành expired vì một timer queue TTL trôi qua sau delivery |
| Tỷ lệ publish/route | Ingress có cao hơn capacity consumer không? | Publisher confirm ACK không chứng minh consumer đã hoàn tất |
| Deliver/consumer ACK rate | Bao nhiêu message đã tới consumer và được ACK | Không chỉ từ ACK mà suy ra đã commit DB đúng |
| Expired/dead-letter counts theo reason | Có bao nhiêu message bị broker loại vì TTL | Phụ thuộc exporter/queue/version; không mọi metric có cùng tên |
| DLQ depth và message age | Message quá hạn/failed có tích tụ không? | DLQ trống có thể do không có DLX, đã ACK, hoặc dead-letter thất bại |
| `x-death.reason=expired` | Bằng chứng broker dead-letter vì TTL | `x-death` không là business deadline từ nguồn |
| Queue policy/effective arguments | TTL nào đang thực sự có hiệu lực? | Source code `x-message-ttl` không phải toàn bộ cấu hình broker |
| Memory/disk alarms, queue bytes | Broker có chịu áp lực retention/backlog? | Policy TTL không bảo đảm reclaim tức thì |
| Quorum leader/member health | Queue còn majority, DLX target sẵn sàng không? | Queue durable không có nghĩa dead-letter target luôn thành công |
| Outbox age/business deadline misses | Event có bị giữ từ trước publish quá lâu? | RabbitMQ message TTL không tính thời gian ở outbox |

Một số metric đề xuất ở tầng ứng dụng:

```text
job_expired_before_publish_total{event_type}
job_expired_before_commit_total{event_type}
publisher_ttl_config_error_total{service}
dead_letter_expired_total{source_queue}
dead_letter_missing_route_total{source_queue}
dlq_oldest_message_age_seconds{queue}
consumer_business_deadline_rejection_total{service}
```

Đây là **tên tự instrument minh họa**, không phải cam kết tất cả có sẵn trong RabbitMQ. Tránh gắn từng `eventId`/`userId`/`tenantId` vào time-series labels nếu gây cardinality cao; dùng structured logging với quyền truy cập/masking.

### 14.2. Vì sao `Ready` vẫn cao dù TTL đã trôi?

Một số nguyên nhân:

- Message có per-message TTL ngắn nằm **sau một message đầu queue TTL dài** (head-of-line).
- TTL policy vừa đổi **retroactively**, queue chưa thực hiện xong việc dọn.
- Queue có một lượng lớn messages; cleanup/dead-letter bị chậm.
- Bạn đang xem **queue khác hoặc vhost khác** với nơi đã đặt TTL.
- Thời hạn thực tế dài hơn dự định do `expiration` chuỗi được tính sai hoặc queue policy không khớp.
- Consumer đã nhận nhiều messages (Unacked), nên `Ready`/DLQ không phản ánh business deadline của những task đang chạy.

Việc làm đầu tiên là xem **effective arguments/policies, routing, queue type, vị trí messages, x-death và tốc độ dead-letter**, không lập tức tăng TTL hoặc purge queue.

### 14.3. Ma trận xử lý sự cố

| Triệu chứng | Giả thuyết | Cách kiểm tra |
|---|---|---|
| Message không expire | TTL đặt nhầm `x-expires` hoặc custom header; policy pattern sai | Xem effective `message-ttl`, BasicProperties.expiration |
| Message expire sớm hơn mong muốn | Queue TTL ngắn hơn per-message TTL, operator policy, TTL=0 | Tính `min(queue,message)`, xem mọi nguồn policy |
| Message expire muộn trong DLQ | Head-of-line blocking hoặc cleanup asynchronous | Quan sát đầu queue, thứ tự publish và metrics |
| TTL đã hết nhưng consumer vẫn xử lý | Broker đã giao **trước expiry** | Kiểm tra delivery timeline và business deadline guard |
| DLQ không có message hết hạn | Chưa cấu hình DLX, sai binding/vhost/quyền, đã bị loại hoặc consume | Xem DLX target, `x-death`, broker logs |
| `PRECONDITION_FAILED` khi declare queue | Đổi `x-message-ttl`/DLX arguments trên queue cũ | Dùng policy/migration/new lab queue |
| Publisher confirm ACK, DLQ có message expired | Broker accepted publish rồi message hết hạn sau đó | Đúng semantics, không phải broker ACK sai |
| Publisher không nhận mandatory return khi TTL=0 | Message đã có route tới queue, sau đó expire | Return chỉ dành cho publish unroutable |
| Retry 5 giây bị trễ sau message retry 5 phút | Per-message TTL khác nhau trong cùng retry queue | Sử dụng retry buckets/scheduler có deadline |
| Source queue mất message sau policy update | Policy mới rút TTL, messages bị loại/dead-letter | Kiểm tra audit policy changes và DLQ |
| DLQ liên tục đầy | TTL quá ngắn, consumer capacity thấp, business deadlines không hợp lý | Điều chỉnh SLA/consumer capacity, admission control |

### 14.4. Runbook khi thay TTL trên production

1. **Xác định phạm vi:** vhost, queue, queue type, user/operator policies, arguments và số messages đang Ready/Unacked.
2. **Đánh giá business impact:** TTL ngắn hơn có làm mất event không thể phục hồi? DLQ có đủ retention/dung lượng không?
3. **Kiểm tra DLX routing:** target exchange/binding/quorum, quyền, dead-letter strategy; theo dõi thử trong staging.
4. **Thay đổi policy có giới hạn:** dùng regex cụ thể, rollout/rollback plan, ghi audit ai thay đổi.
5. **Quan sát sau thay đổi:** expired rate, Ready/Unacked, DLQ growth, memory/disk, consumer success/error.
6. **Không purge thay cho reconcile:** nếu backlog giảm vì expired, nghiệp vụ có thể vẫn chưa hoàn tất.
7. **Bảo vệ dữ liệu:** message body, x-death, dead-lettered payload có thể chứa PII/secret; dùng quyền tối thiểu, TLS và retention.

Một TTL rất ngắn có thể làm dashboard “backlog đẹp lên” nhưng biến overload thành **tỷ lệ bỏ việc cao**. Cần theo dõi **business outcome**, không chỉ queue depth.

## 15. Những nhầm lẫn thường gặp khi dùng message TTL

| Khẳng định/thiết kế sai | Sự thật cần nhớ |
|---|---|
| “`x-message-ttl` làm queue tự biến mất sau N giây.” | Nó giới hạn **thời gian của message trong queue**; `x-expires` mới nói về queue không được dùng rồi bị xóa. |
| “`expiration` là Unix timestamp hoặc chuỗi `'30s'`.” | AMQP 0-9-1 `expiration` là **chuỗi biểu diễn số mili giây không âm**, ví dụ `"30000"`. |
| “TTL=0 tức không giới hạn.” | TTL=0 có nghĩa message hết hạn khi tới queue nếu không thể giao ngay; không giống prefetch=0. |
| “Queue TTL 60 giây và message TTL 20 giây thì cộng thành 80 giây.” | Thời hạn hiệu lực là **20 giây**, giá trị ngắn hơn. |
| “`expiration` luôn quyết định dù queue policy nghiêm ngặt hơn.” | Nếu queue TTL ngắn hơn, broker dùng **queue TTL**. |
| “Một message bị expire ở queue A thì mọi queue khác cũng xóa bản tương ứng.” | TTL được đánh giá **riêng trên từng queue**, các bản được route tới queue khác độc lập. |
| “Dead-letter xuất hiện đúng mili giây hết TTL.” | Dọn expired/dead-letter có thể trễ, đặc biệt với per-message TTL đứng sau message đầu queue chưa hết hạn. |
| “Bất cứ message nào hết hạn cũng chắc chắn đi DLQ.” | Chỉ khi DLX/binding phù hợp và đường republish thành công; nếu không message có thể bị loại/mất. |
| “`basic.return` báo message đã expire.” | Mandatory return chủ yếu phản ánh **không có route khi publish**, không phải TTL về sau. |
| “Publisher confirm ACK nghĩa message còn tồn tại trong queue đến khi consumer xử lý.” | Confirm nói broker đã xử lý publish; message có thể **hết hạn hoặc bị xử lý sau đó**. |
| “TTL hết khi consumer đang xử lý thì broker tự hủy transaction.” | TTL không tự dừng delivery đã giao; consumer phải kiểm tra business deadline nếu cần. |
| “Requeue tạo một TTL mới từ đầu.” | RabbitMQ **giữ mốc expiry gốc** khi message được requeue, không mặc định cấp lại toàn bộ thời hạn. |
| “Queue có per-message TTL là công cụ delay scheduler hoàn hảo.” | Có **head-of-line blocking**; delay ngắn có thể bị giữ sau message delay dài. |
| “DLQ sẽ tiếp tục dùng lại per-message expiration gốc.” | Broker gỡ `expiration` khi dead-letter và có thể lưu `original-expiration` trong `x-death`; queue đích cần retention riêng. |
| “Khai báo lại queue với `x-message-ttl` khác sẽ cập nhật tại chỗ.” | Có thể bị `PRECONDITION_FAILED`; nên dùng policy/migration được kiểm soát. |
| “Message durable/persistent sẽ không bao giờ expire.” | Durability và TTL giải quyết **hai vấn đề khác nhau**; expired message vẫn bị loại/dead-letter. |
| “Quorum queue không cần kiểm tra DLX.” | Dead-letter republish vẫn cần route/target khỏe; safety tùy strategy/queue type. |
| “Stream có thể dùng y hệt `x-message-ttl` của classic queue.” | RabbitMQ **streams là append-only log với retention riêng**, không nên áp dụng máy móc queue TTL/ACK semantics. |
| “TTL ngắn giúp giải quyết overload mà không mất việc.” | Backlog có thể giảm **vì messages đã bị loại**, không phải đã hoàn tất nghiệp vụ. |
| “Chỉ cần một TTL trong RabbitMQ để tuân thủ chính sách dữ liệu.” | Retention/PII trong DLQ, backup, logs, outbox, stream và downstream storage phải được quản lý riêng. |

### 15.1. Phân biệt các loại thời hạn trong một hệ thống

```text
Business deadline      : event có còn được phép thực thi không?
Publisher per-message TTL: message sống bao lâu tại mỗi queue?
Queue-level message TTL : giới hạn mặc định/điều kiện cho queue?
Queue x-expires         : queue không dùng bao lâu thì bị xóa?
Stream retention        : records được giữ bao lâu theo stream?
DLQ retention           : message bị lỗi/expired được giữ để điều tra bao lâu?
Outbox retention        : event chưa gửi/đã gửi được lưu bao lâu?
```

Không có một setting RabbitMQ nào thay cho cả bảy. Những dữ liệu nhạy cảm hoặc chịu quy định pháp lý cần **thiết kế retention đầu-cuối**, không chỉ một queue TTL.

### 15.2. Quorum và stream: giới hạn tính năng cần đối chiếu version

Quorum queues hỗ trợ message TTL và các cơ chế dead-letter được tài liệu RabbitMQ mô tả. Nhưng thời điểm dead-letter expired còn chịu nguyên tắc **đến đầu queue**, và chiến lược at-most-once hay at-least-once dead-lettering có ảnh hưởng đến an toàn khi target unavailable.

RabbitMQ streams theo mô hình khác: bản ghi được giữ theo **retention** của stream (ví dụ giới hạn dung lượng/tuổi được hỗ trợ), reader có thể replay theo offset. Không xem per-message AMQP 0-9-1 `expiration` và queue `x-expires` là hợp đồng TTL phù hợp cho stream-native workload. Khi cần công việc hẹn giờ, so sánh scheduler, quorum delayed retry phiên bản hỗ trợ hoặc các queues TTL phù hợp với SLA.

## 16. Tự đánh giá: tình huống, đáp án và bài tập thiết kế

### 16.1. Câu hỏi kiểm tra kiến thức

**Câu 1.** Queue có `x-message-ttl=12000`, publisher đặt `expiration="3000"`. Message không được giao cho consumer. TTL hiệu lực là bao lâu?

**Đáp án:** **3.000 ms** (3 giây), vì RabbitMQ chọn giới hạn nhỏ hơn.

**Câu 2.** Queue không có TTL, publisher đặt `expiration="8000"`. Một consumer nhận delivery sau 7 giây và xử lý tiếp 10 giây. Broker có tự rollback transaction khi quá 8 giây không?

**Đáp án:** Không. Message đã được giao trước deadline; TTL không tự hủy delivery/transaction đang chạy. Cần business deadline guard nếu nghiệp vụ yêu cầu.

**Câu 3.** Một message có TTL=1 giây nằm phía sau message khác có TTL=60 giây trong queue không có consumer. Sau 2 giây, DLQ vẫn trống. Có chắc TTL không hoạt động?

**Đáp án:** Không. Message hết hạn phía sau có thể chưa được dead-letter vì **head-of-line cleanup**, dù nó không còn đủ điều kiện giao mới sau expiry.

**Câu 4.** Một fanout exchange gửi cùng message vào queue A TTL 2 giây và queue B TTL 60 giây. A hết hạn rồi được dead-letter. B có tự hết hạn theo A không?

**Đáp án:** Không. Mỗi queue xử lý bản sao message và TTL độc lập.

**Câu 5.** `x-expires=5000` có nghĩa mỗi message bị loại sau 5 giây chờ không?

**Đáp án:** Không. Nó điều khiển **lifecycle của queue khi không được dùng**. Dùng `x-message-ttl` hoặc `expiration` để đặt thời hạn message.

**Câu 6.** Tại sao per-message `expiration` phải là string `"15000"` thay vì Java integer `15000`?

**Đáp án:** Vì AMQP 0-9-1 BasicProperties.expiration được biểu diễn dưới dạng **chuỗi số mili giây**, trong khi `x-message-ttl` khi khai báo queue là argument dạng số nguyên.

**Câu 7.** Producer publish message có TTL 0, exchange đã route được vào queue nhưng không có consumer. Publisher chắc chắn nhận `basic.return`?

**Đáp án:** Không. Routing đã có đích, broker có thể expire/dead-letter message sau khi route; `mandatory`/return không báo sự kiện expiry.

**Câu 8.** Publisher nhận confirm ACK cho message với TTL 2 giây. Sau 3 giây queue trống. RabbitMQ có xác nhận sai không?

**Đáp án:** Không. Confirm ACK của publisher báo broker xử lý publish; TTL có thể loại message khi quá hạn sau đó. Xem returns/routing và `x-death` để biết có đi DLQ không.

**Câu 9.** Khi message được dead-letter vì TTL, property `expiration` có thể mất khỏi message ở DLQ. Cần xem đâu để biết nguyên nhân?

**Đáp án:** Xem `x-death.reason=expired`, queue nguồn, count, `original-expiration` nếu có, cùng effective policy/arguments của queue nguồn.

**Câu 10.** Một message bị requeue sau khi consumer mất connection. Nó có được cấp lại toàn bộ per-message TTL mới từ đầu không?

**Đáp án:** Không mặc định. RabbitMQ bảo toàn thời điểm expiry ban đầu khi message được requeue. Consumer vẫn cần idempotency và business deadline guard.

**Câu 11.** Một retry queue duy nhất nhận message A delay 2 phút rồi B delay 5 giây. Per-message TTL bảo đảm B quay lại main queue sau 5 giây?

**Đáp án:** Không. B có thể bị giữ phía sau A chưa hết hạn. Hãy cân nhắc fixed TTL buckets, scheduler bền vững hoặc quorum delayed retry khi được version hỗ trợ.

**Câu 12.** Một message hết TTL và không có DLX. Nó được chuyển tự động sang default DLQ?

**Đáp án:** Không có “default DLQ” được tạo tự động; message có thể bị loại. Phải tạo exchange/queue/binding/permissions và DLX policy rõ ràng.

**Câu 13.** Vì sao tăng queue TTL lên 1 giờ không giúp một message có `expiration="1000"` sống 1 giờ?

**Đáp án:** Per-message TTL 1 giây ngắn hơn queue TTL; quy tắc `min` vẫn giới hạn còn 1 giây.

**Câu 14.** Queue có DLX, nhưng DLX không tồn tại lúc message expire. Có thể đảm bảo message an toàn không mất?

**Đáp án:** Không. Dead-letter republish có thể thất bại hoặc message bị loại. Phải xác thực topology, tình trạng target và cơ chế bảo đảm dead-letter phù hợp.

**Câu 15.** Có thể dùng message TTL để tự xóa mọi bản copy chứa PII trong database, logs và DLQ?

**Đáp án:** Không. TTL điều khiển bản message ở queue; mỗi storage/log/DLQ có retention riêng và cần chính sách dữ liệu đầu-cuối.

### 16.2. Bài tập thiết kế: OTP và thông báo thanh toán

Một service tạo hai loại event:

```json
{
  "eventType": "OtpIssued",
  "eventId": "evt-otp-808",
  "userReference": "ref-808",
  "expiresAt": "2026-12-01T10:00:30Z"
}
```

```json
{
  "eventType": "PaymentRecorded",
  "eventId": "evt-payment-909",
  "paymentOperationId": "payop-909"
}
```

Yêu cầu:

1. OTP hết giá trị sau 30 giây kể từ lúc nghiệp vụ tạo ra, nhưng outbox có thể gửi trễ tới 2 phút.
2. Sự kiện thanh toán phải được lưu/đối soát, không được tự hủy chỉ vì consumer chậm.
3. Cả hai loại message đi qua RabbitMQ; có thể có publisher retries và consumer redeliveries.
4. SRE cần thay đổi TTL thông báo không cần xóa queue production.
5. Mọi message bị loại phải có quy trình điều tra phù hợp độ nhạy dữ liệu.

**Hãy thiết kế:**

- Nên dùng **chung một queue** có queue-level TTL hay tách queues theo retention/SLA?
- `expiration` của OTP nên được tính ở bước tạo event hay lúc publish từ outbox?
- Consumer phải kiểm tra điều gì trước khi gửi OTP cho nhà cung cấp SMS/email?
- Có nên đặt TTL ngắn trên queue ghi nhận thanh toán?
- DLX/parking queue cần những policies, quyền và retention nào?
- Bạn sẽ phân biệt `publisher confirm ACK`, `x-death.reason=expired` và consumer `basic.ack` trong metrics thế nào?

**Gợi ý:** tách topology theo mức quan trọng và SLA; OTP lưu `expiresAt` từ nguồn tin cậy, publisher tính `remaining TTL` lúc dispatch, consumer kiểm tra lại deadline và state ngay trước side effect; payment events dùng durability/quorum, inbox và reconciliation thay vì TTL quá ngắn. Dùng policy cho thuộc tính cần đổi runtime, DLQ có retention và quyền riêng; monitor số OTP quá hạn **trước publish, trong broker và trước commit**, không gộp thành một lỗi mơ hồ.

## 17. Checklist production, tài liệu tham khảo và kết luận

### 17.1. Checklist triển khai message TTL

- [ ] Phân biệt chính xác **message TTL** và **queue expiration** `x-expires`.
- [ ] Queue-level TTL được cấu hình bằng `message-ttl` policy hoặc `x-message-ttl`; hiểu đơn vị mili giây.
- [ ] Per-message TTL dùng **BasicProperties.expiration** là chuỗi số mili giây, không phải custom header/timestamp.
- [ ] Đã kiểm chứng công thức `min(queueTTL, messageTTL)` và các policies/operator policies liên quan.
- [ ] Có cơ chế kiểm tra **business `expiresAt`** khi outbox delay hoặc delivery được broker gửi trước expiry.
- [ ] Biết per-message TTL có thể gây **head-of-line blocking** và dead-letter không là timer chính xác.
- [ ] Nếu thay policy khi queue đang có backlog, đã phân tích tác động retroactive và kế hoạch rollback.
- [ ] Khi dùng TTL=0, đã xác nhận đây là lựa chọn **loại message không được giao ngay**, không phải unbounded TTL.
- [ ] TTL không được dùng như cách che giấu backlog của sự kiện **không thể mất**.
- [ ] Source queues có DLX/binding/permissions/target queue phù hợp nếu cần điều tra expired messages.
- [ ] DLQ có retention/quota, access control và dashboard riêng; không tự động giữ dữ liệu vô hạn.
- [ ] Đã xem xét rủi ro dead-letter at-most-once và tính năng at-least-once của quorum queue khi cần bảo đảm cao.
- [ ] Publisher có confirms và xử lý `mandatory` returns; không nhầm confirm/return với expiry.
- [ ] Consumer ACK sau commit, idempotent khi redelivery; không suy TTL đã hủy task đang chạy.
- [ ] Retry có backoff và giới hạn số lần, không đặt delay ngẫu nhiên của mọi message trên một per-message TTL queue duy nhất.
- [ ] Các tham số queue, queue type, policies được kiểm tra theo **RabbitMQ version đang chạy**.
- [ ] Đã thử trên lab riêng: queue TTL, per-message TTL, min TTL, TTL=0, nhiều queues, HOL, policy retroactive, `x-expires`.
- [ ] Metrics phân biệt `Ready`, `Unacked`, `expired`, `rejected`, DLQ, business timeout và outbox age.
- [ ] Tenant identity, routing, user permissions, PII/credentials, logs và TLS được kiểm soát đúng mức.

### 17.2. Tài liệu chính thức để đối chiếu theo phiên bản

- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-queue message TTL, per-message `expiration`, TTL=0, policy, expiry retroactive, queue `x-expires`.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): các lý do dead-letter, `x-death`, `original-expiration`, DLX routing, safety và dead-letter strategies.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): optional arguments, queue durability, routing, message ordering và quản lý queues.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): cấu hình policy/operator policy, phạm vi regex/vhost và quy tắc hiệu lực.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): TTL, replication, DLX reliability và delayed retry theo phiên bản hỗ trợ.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher acceptance, acknowledgement của consumer và các failure windows.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): giới hạn lượng messages/bytes và tác động của overflow policies.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): gửi message với properties, returns, correlated publisher confirms.
- [Spring AMQP — Declarables and QueueBuilder](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): khai báo topology qua Spring và quản lý arguments.

Các trang RabbitMQ có thể hiển thị phiên bản tài liệu mới hơn broker trong hệ thống của bạn. Khi quyết định dùng native delayed retry, at-least-once DLX của quorum hoặc thay policy trên queue đang có dữ liệu, cần so sánh với **version và cấu hình triển khai thực tế**, thử nghiệm staging và có rollback plan.

### 17.3. Tóm tắt kiến thức bằng một sơ đồ

```mermaid
flowchart TD
    P["Publisher / Outbox"] -->|"AMQP expiration (có thể không đặt)"| X{"Exchange"}
    X --> Q[("Queue nhận qua binding")]
    POL["Queue message-ttl<br/>policy hoặc x-message-ttl"] --> Q
    Q --> M{"Message chưa được giao<br/>TTL hiệu lực đã hết?"}
    M -->|"Chưa"| C["Consumer<br/>kiểm tra business expiresAt"]
    C -->|"Xử lý an toàn rồi commit"| ACK["Consumer ACK"]
    M -->|"Đã hết"| ROUTE{"Có DLX + route hợp lệ?"}
    ROUTE -->|Có| DLQ[("DLQ / parking<br/>retention riêng")]
    ROUTE -->|Không| DROP["Message bị loại"]
```

Những mũi tên trên mô tả **quyết định logic**, không cam kết broker thực hiện cleanup/dead-letter đúng thời điểm TTL đến hạn; ở phía sau message chưa hết hạn có thể xảy ra head-of-line delay.

### 17.4. Kết luận

**Message TTL trong RabbitMQ có hai phạm vi chính**: cấp queue qua `message-ttl`/`x-message-ttl`, và cấp từng message qua property `expiration`. Hai mức cùng tồn tại sẽ sử dụng **thời hạn ngắn hơn**, được đánh giá theo **bản message trong từng queue**. Khi hết hạn, message không còn được broker giao như một delivery mới hợp lệ, nhưng việc **loại khỏi queue và dead-letter có thể không tức thời**.

TTL không đồng nghĩa `x-expires`, không phải cách bảo đảm mọi tác vụ hoàn tất trước deadline, không tự rollback consumer đã nhận delivery và không thay thế retry/DLQ tin cậy. Đối với RabbitMQ triển khai bằng Java hoặc Spring AMQP, hãy kết hợp **TTL đúng tầng**, **business deadline/idempotency**, **publisher confirms**, **consumer ACK sau commit**, **DLX/retention phù hợp** và **giám sát queue/cluster** để message lỗi thời không tạo side effect sai mà những sự kiện quan trọng vẫn có đường phục hồi rõ ràng.
