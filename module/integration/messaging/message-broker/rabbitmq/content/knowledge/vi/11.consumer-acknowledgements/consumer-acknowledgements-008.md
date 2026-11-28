# Mất kết nối trước hoặc sau acknowledgement và khả năng giao lại trong RabbitMQ

## 1. Một sự kiện đã xử lý nhưng vì sao lại được giao lần nữa?

Giả sử dịch vụ `billing-worker` nhận message `PaymentCaptured` từ RabbitMQ. Worker cập nhật trạng thái đơn hàng trong cơ sở dữ liệu, sau đó gửi **consumer acknowledgement** (`basic.ack`) để RabbitMQ biết có thể hoàn tất delivery. Đúng lúc đó, mạng ngắt. Khi kết nối được tạo lại, worker thấy **cùng sự kiện** xuất hiện lần nữa.

Liệu RabbitMQ có “gửi sai” không? Không hẳn. Có hai kết quả khác nhau mà ứng dụng cần phân biệt:

- **Nghiệp vụ đã commit** ở cơ sở dữ liệu của ứng dụng.
- **Broker đã nhận và xử lý acknowledgement** cho delivery tương ứng.

Hai kết quả này không nằm trong một transaction nguyên tử. Worker có thể commit thành công nhưng mất kết nối **trước khi broker xử lý ack**. RabbitMQ vẫn xem message là chưa được xác nhận và có thể **giao lại** cho consumer khác hoặc cho chính worker sau khi reconnect. Nếu ứng dụng không xử lý idempotent, cùng một sự kiện có thể gây tác dụng phụ hai lần.

Bài này thuộc chương **Xác nhận xử lý** của mô-đun RabbitMQ: tập trung vào consumer acknowledgement, redelivery và các cửa sổ sự cố, liên hệ với exchange, queue, binding, Java Client/Spring AMQP, publisher confirms, retry, dead-letter, quorum queue và vận hành cụm.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Mô tả chính xác `basic.deliver`, `basic.ack`, `basic.nack`, `basic.reject` và trạng thái `Ready`/`Unacked`.
2. Dự đoán chuyện gì xảy ra khi **connection/channel/consumer** bị đóng trước hoặc sau acknowledgement.
3. Giải thích vì sao “đã gọi `basicAck`” không đồng nghĩa “broker chắc chắn đã nhận ack”.
4. Thiết kế **commit nghiệp vụ trước, ack sau**, kèm idempotency để chấp nhận redelivery.
5. Viết consumer Java/Spring AMQP, xử lý retry/DLQ, shutdown và reconnect đúng phạm vi.
6. Thực hành mô phỏng failure window và dùng metric để phân biệt redelivery hợp lệ với gửi trùng do publisher.

## 2. Đời sống của một delivery với manual acknowledgement

Một publisher gửi message vào exchange, broker định tuyến tới queue rồi consumer đăng ký bằng `basic.consume`. Với **manual acknowledgement** (`autoAck=false`), RabbitMQ theo dõi message đã giao nhưng chưa được xác nhận.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant X as Exchange
    participant Q as RabbitMQ queue
    participant C as Consumer
    participant DB as Business database
    P->>X: basic.publish(eventId=evt-501)
    X->>Q: Route message theo binding
    Q->>C: basic.deliver(deliveryTag=17)
    Note over Q,C: Delivery đang Unacked
    C->>DB: Giao dịch nghiệp vụ
    DB-->>C: Commit thành công
    C-->>Q: basic.ack(deliveryTag=17)
    Note over Q: Broker xử lý ack, loại message khỏi queue
```

| Trạng thái | RabbitMQ biết gì? | Consumer phải làm gì? |
|---|---|---|
| **Ready** | Message đang chờ được giao tới consumer | Chưa có delivery đang xử lý cho message này |
| **Unacked** | Message đã được giao trong chế độ manual ack, broker chưa nhận ack hoàn tất | Xử lý nghiệp vụ; ack hoặc nack/reject phù hợp |
| **Acknowledged** | Broker đã xử lý ack của delivery | Broker có thể loại message khỏi queue; không còn để giao như message chưa ack |
| **Requeued** | Delivery chưa được ack và được trả lại queue do lỗi/consumer hủy/connection đóng, hoặc ứng dụng yêu cầu requeue | Consumer có thể nhận lại, có thể là một consumer khác |
| **Dead-lettered** | Message bị loại khỏi queue nguồn do nguyên nhân được hỗ trợ và có DLX phù hợp | Điều tra hoặc retry theo topology, không mặc định luôn còn trong DLQ |

Các mục trên là **trạng thái logic**, không phải một vòng đời API với mỗi bước đều có transaction. `Unacked` thể hiện broker đang chờ **consumer acknowledgement**, không chứng minh consumer đã hoặc chưa commit nghiệp vụ.

### 2.1. Ack thuộc delivery, không thuộc event ID

`basic.ack` mang một **delivery tag** dạng số. Delivery tag chỉ có ý nghĩa **trong channel đã nhận delivery**, không phải ID toàn cục của message:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false);
```

- Dùng đúng **channel nhận delivery** để ack.
- `multiple=false` xác nhận đúng một delivery tag.
- `multiple=true` xác nhận mọi delivery chưa ack có tag **nhỏ hơn hoặc bằng** tag chỉ định trên channel; không dùng bừa khi nhiều task xử lý song song và chưa cùng hoàn tất.
- Ack lần thứ hai cho một tag đã được broker xác nhận hoặc ack sai channel có thể dẫn tới lỗi `PRECONDITION_FAILED - unknown delivery tag` và channel bị đóng.

Khi message được giao lại trên một channel mới, nó nhận **delivery tag mới**. Không lưu tag vào database để deduplicate; sử dụng `eventId` hay khóa nghiệp vụ ổn định.

### 2.2. Auto ack không cho cùng mức bảo đảm

Trong RabbitMQ Java Client:

```java
channel.basicConsume(queueName, true, callback, cancelCallback);
// true = autoAck: broker không chờ xử lý nghiệp vụ thành công
```

Với `autoAck=true`, broker xem delivery đã được xác nhận theo cơ chế tự động khi gửi. Nếu ứng dụng crash hoặc mất connection trong lúc đang xử lý, **broker không có nghĩa vụ giao lại** message đó chỉ vì business logic chưa xong. Đây là nguy cơ **mất công việc** đối với tác vụ quan trọng.

Với `autoAck=false`, broker có thể giao lại những delivery chưa ack khi channel/connection bị đóng. Cách này tạo cơ sở cho **at-least-once delivery**, nhưng cần durable/persistent hoặc quorum phù hợp, publisher confirms, xử lý idempotent và chính sách lỗi rõ ràng; manual ack **không tự bảo đảm exactly-once business execution**.

**Lưu ý Spring AMQP:** `AcknowledgeMode.AUTO` trong listener container thường nghĩa là **container ack sau khi listener thành công**, hoàn toàn khác với `autoAck=true` của AMQP 0-9-1.

## 3. Các mốc thời gian tạo nên sự khác biệt

Một delivery có bốn mốc cần phân biệt:

```text
T0  Broker giao delivery, trạng thái Unacked
T1  Consumer bắt đầu xử lý side effect
T2  Business DB commit thành công
T3  Consumer gửi basic.ack
T4  Broker thực sự nhận và xử lý basic.ack
```

Giữa **T2 và T4** có một cửa sổ không chắc chắn quan trọng. Ngoài ra, ứng dụng có thể thiết kế sai thứ tự và thực hiện **T3 trước T2**, tạo nguy cơ mất công việc.

### 3.1. Ma trận sự cố theo thời điểm

Giả sử manual ack, message chưa hết TTL hoặc bị xóa, queue còn phục vụ và không có cấu hình lỗi làm message bị loại:

| Thời điểm mất kết nối | Trạng thái nghiệp vụ | Broker có thể làm gì? | Rủi ro ứng dụng |
|---|---|---|---|
| **Sau T0, trước T1** | Chưa bắt đầu xử lý | Requeue rồi giao lại | Chủ yếu là delay; có thể duplicate attempt |
| **Đang giữa T1, trước T2** | Chưa commit hoặc transaction có thể bị rollback | Requeue rồi giao lại | Task chạy lặp; side effect bên ngoài có thể đã xảy ra |
| **Sau T2, trước khi gửi ack T3** | Đã commit | Không nhận ack, requeue/redeliver | **Xử lý nghiệp vụ trùng** nếu không idempotent |
| **Đã gọi ack T3, nhưng trước T4** | Đã commit | Không chắc broker đã xử lý ack hay chưa | Có thể không giao lại **hoặc** giao lại |
| **Sau T4** | Đã commit, broker xử lý ack | Không giao lại chính delivery đã được ack | Không có duplicate do mất ack này; duplicate từ nguồn khác vẫn có thể |
| **Ack trước khi commit (sai thứ tự)** | Broker có thể đã xóa message, nghiệp vụ chưa commit | Có thể **không giao lại** nếu ack đã xử lý | **Mất công việc nghiệp vụ** |

Không nên viết luật “cứ mất mạng sau khi gọi `basicAck` thì chắc chắn không redelivery”. `basicAck` của consumer là khung giao thức một chiều, **không có một ack-of-ack** để client nhận biết chắc broker đã xử lý trước khi mạng chết.

### 3.2. “Mất connection” có thể xảy ra ở nhiều lớp

- **TCP connection đóng hoặc mất heartbeat:** broker cuối cùng phát hiện connection không còn và xử lý delivery chưa ack của các channel trên connection.
- **AMQP channel bị đóng:** delivery chưa ack trên channel đó có thể được trả lại queue dù TCP connection của client vẫn còn.
- **Consumer bị cancel hoặc hủy đăng ký:** cần phân biệt việc cancel subscription với việc channel/connection đóng; các delivery đã giao cần được ack/nack hoặc được xử lý khi channel đóng.
- **Ứng dụng process crash:** những state chỉ giữ trong RAM biến mất; broker có thể chỉ phát hiện lỗi sau một khoảng timeout/heartbeat.
- **Node/leader queue gặp sự cố:** queue quorum/classic có semantics lưu trữ và recovery khác nhau; việc consumer đang giữ delivery chưa ack vẫn đòi hỏi xử lý redelivery.

Không coi khoảng thời gian broker **phát hiện** connection chết là tức thời. Trong thời gian đó, `messages_unacknowledged` có thể còn hiển thị trước khi broker requeue, tùy trạng thái kết nối và queue.

## 4. Trường hợp A: mất kết nối trước acknowledgement

### 4.1. Mất kết nối khi consumer chưa xử lý

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ
    participant A as Consumer A
    participant B as Consumer B
    Q->>A: Deliver evt-501, tag=7
    Note over Q,A: evt-501 đang Unacked
    A-xQ: TCP mất / channel đóng trước ack
    Note over Q: Broker phát hiện channel/connection không còn
    Q->>Q: Trả delivery chưa ack về queue
    Q->>B: Redeliver evt-501, tag=12
    B->>B: Xử lý và commit
    B-->>Q: Ack tag=12
```

Broker có thể giao lại message cho **Consumer B** hoặc cho **Consumer A sau khi reconnect**. Delivery tag lúc giao lại thuộc channel mới. `redelivered` có thể được đặt thành true nếu message đã được giao trước đó, nhưng cờ này **không chứng minh** nghiệp vụ trước đã commit.

### 4.2. Mất kết nối khi đang xử lý

Giả sử consumer A đang xử lý chuyển tiền:

1. A nhận message và gọi payment provider.
2. Payment provider thực hiện side effect nhưng A mất mạng trước khi nhận response.
3. Connection RabbitMQ của A cũng mất, message bị requeue.
4. B nhận lại và thử gọi payment provider.

Ngay cả khi transaction database ở A chưa commit, **side effect ở hệ thống ngoài** có thể đã hoàn tất. Vì vậy, rollback database cục bộ không luôn đủ để tránh chuyển tiền hoặc gửi email hai lần. Sử dụng **idempotency key do business định nghĩa**, ví dụ `eventId` hoặc `paymentOperationId`, được chấp nhận bởi downstream API nếu hệ thống đó hỗ trợ.

Trong bài toán thanh toán, phải kiểm tra trạng thái giao dịch thực tế trước khi lặp lại thao tác có rủi ro. RabbitMQ chỉ biết delivery có ack hay chưa, **không biết side effect bên ngoài có xảy ra không**.

### 4.3. Consumer chưa ack không có nghĩa broker mất message

Ở consumer manual ack, broker giữ trách nhiệm đối với message chưa ack và có thể requeue khi consumer/channel/connection không còn. Nhưng khả năng **phục hồi khi broker crash** còn phụ thuộc queue type, durable/persistent message, quorum và xác nhận publish; đừng xem manual ack là giải pháp thay thế durability của queue.

Nếu message bị quá thời hạn, bị loại bởi policy hoặc queue bị xóa, nó có thể **không** được giao lại, dù consumer chưa ack. Luôn đọc các điều kiện của topology và chính sách vận hành trước khi đưa ra tuyên bố bảo đảm.

## 5. Trường hợp B: đã commit nhưng mất kết nối trước khi broker xử lý ack

Đây là tình huống trung tâm của thiết kế at-least-once: **xử lý thành công không loại bỏ khả năng xử lý lại**.

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ queue
    participant A as Consumer A
    participant DB as Business DB
    participant B as Consumer B
    Q->>A: Deliver evt-502, tag=9
    A->>DB: Begin transaction
    A->>DB: Cập nhật trạng thái đơn
    A->>DB: Commit
    DB-->>A: Commit OK
    Note over A: Business đã thành công
    A-xQ: Network mất trước khi broker nhận ack
    Note over Q: evt-502 vẫn chưa được ack
    Q->>B: Redeliver evt-502, tag=13
    B->>DB: Kiểm tra eventId đã xử lý?
    DB-->>B: Đã xử lý, không ghi thêm
    B-->>Q: Ack tag=13
```

Điều nguy hiểm là consumer B có thể thực hiện cùng side effect **lần thứ hai** nếu ứng dụng chỉ dựa vào `deliveryTag`, `redelivered` hoặc tin rằng “message đến từ queue chỉ có một consumer”. Việc chỉ để một consumer hoạt động tại một thời điểm (Single Active Consumer) cũng **không loại bỏ** trường hợp crash sau commit và trước ack.

### 5.1. Ack đã được gửi nhưng connection đứt: không thể biết chắc

Giả sử consumer thực hiện:

```java
database.commit();
channel.basicAck(deliveryTag, false); // hàm trả về
```

Ngay sau đó connection đứt. Có hai khả năng:

- **Broker đã nhận/áp dụng `basic.ack`:** message không được giao lại do ack đó.
- **Broker chưa nhận/áp dụng `basic.ack`:** message vẫn được xem là chưa xác nhận và có thể được giao lại sau khi channel/connection bị đóng.

Client không nhận “ack-of-ack” cho consumer ack. Việc `basicAck` không ném exception thường chỉ nói rằng lời gọi đã được thực hiện ở phía client; nó **không tạo ra chứng cứ bền vững rằng broker đã xóa message**.

Vì vậy consumer phải có khả năng:

1. Nhận lại cùng một `eventId` sau khi đã commit.
2. Nhận biết kết quả đã xử lý bằng **inbox/deduplication** hoặc trạng thái nghiệp vụ.
3. Không thực hiện lại side effect nguy hiểm.
4. **Ack delivery mới** sau khi xác minh xử lý đã hoàn tất.

### 5.2. Lựa chọn “ack sau commit” đánh đổi gì?

| Thứ tự | Nếu crash ở khoảng giữa | Hành vi nguy hiểm |
|---|---|---|
| **Commit rồi ack** | Broker có thể redeliver dù nghiệp vụ đã commit | Có bản giao trùng → **cần idempotency** |
| **Ack rồi commit** | Broker có thể đã xóa message dù nghiệp vụ chưa commit | **Mất công việc**, không còn đường redelivery tự nhiên |
| **Ack tự động khi deliver** | Broker không chờ kết quả xử lý | Crash sau delivery có thể làm mất công việc |

Đối với công việc cần tin cậy, **commit trước, ack sau** thường là lựa chọn đúng. Nhưng kết hợp với idempotency để chuyển từ “giao ít nhất một lần” thành “side effect nghiệp vụ không lặp khi gặp cùng event”.

## 6. Trường hợp C: ack quá sớm dẫn tới mất công việc

### 6.1. Anti-pattern: ack trước xử lý

```java
channel.basicAck(tag, false);        // SAI: ack trước
paymentService.capture(paymentId);   // ứng dụng có thể crash tại đây
```

Nếu broker đã nhận ack, message được xem là hoàn tất. Khi consumer crash sau ack nhưng trước khi lưu transaction thành công, RabbitMQ **không còn delivery chưa ack để giao lại**. Không có publisher confirm hoặc quorum queue nào tự khôi phục được một message mà broker đã nhận ack và loại khỏi queue một cách hợp lệ.

### 6.2. Anti-pattern: ack sau khi đưa vào buffer nội bộ chưa bền vững

```java
inMemoryExecutor.submit(() -> processBusiness(message));
channel.basicAck(tag, false); // SAI nếu tác vụ chỉ còn trong RAM
```

Việc thêm tác vụ vào executor queue chỉ lưu RAM **không tương đương đã hoàn tất nghiệp vụ**. Nếu process crash sau ack, phần việc đang chờ trong RAM biến mất.

Có thể ack sớm hơn bước xử lý cuối **chỉ khi** bạn đã chuyển trách nhiệm sang một nơi khác **bền vững và có cơ chế phục hồi đáng tin cậy** (ví dụ ghi thành công vào transactional job store hoặc outbox/inbox theo thiết kế). Khi đó phải định nghĩa rõ mốc “đã hoàn tất việc của consumer” và trách nhiệm của worker downstream, không mặc định ack lúc submit executor là an toàn.

### 6.3. Quy tắc đơn giản

**Chỉ ack khi mọi điều kiện nghiệp vụ do consumer chịu trách nhiệm đã được hoàn tất an toàn hoặc bàn giao bền vững theo một hợp đồng đã được thiết kế.** Nếu mới parse JSON, ghi log hoặc enqueue vào RAM thì chưa đủ.

## 7. Redelivery flag, message trùng và thứ tự xử lý

### 7.1. `redelivered=true` nói được gì?

Java Client có:

```java
boolean redelivered = delivery.getEnvelope().isRedeliver();
```

Đó là dấu hiệu RabbitMQ cho biết message **có thể đã được giao trước đây** và hiện được giao lại. Nó **không** chứng minh lần xử lý trước đã commit, đã gọi API bên ngoài, hay đã được worker cũ tiếp nhận thành công.

Các nguyên tắc:

- `redelivered=true` → xử lý **như message có khả năng trùng**, kiểm tra idempotency.
- `redelivered=false` → **không** được kết luận là sự kiện nghiệp vụ chưa từng xuất hiện; publisher có thể đã gửi hai message độc lập cùng `eventId`, hoặc một hệ thống bridge/replay phát lại.
- Sau khi queue requeue hoặc leader/failover, thứ tự giao và thời điểm redelivery có thể thay đổi.
- Không dùng `redelivered` thay cho bảng `processed_events`/inbox hoặc unique constraint.

### 7.2. Một event có thể bị lặp từ hai phía

| Nguồn lặp | Cơ chế | Dấu hiệu có thể thấy | Chống trùng thế nào? |
|---|---|---|---|
| **Consumer redelivery** | Consumer chưa ack, connection đóng hoặc nack requeue | Broker có thể đặt `redelivered=true` | Idempotent consumer / inbox |
| **Publisher retry** | Broker đã nhận publish nhưng publisher mất confirm, gửi lại | Hai bản publish có thể đều có `redelivered=false` lúc được giao lần đầu | Giữ cùng `eventId` khi retry; consumer inbox |
| **Outbox dispatcher retry** | Event chưa được đánh dấu sent sau timeout | Nhiều lần publish cùng một business event | Unique event ID; idempotent consumer |
| **DLQ replay hoặc bridge** | Operator/application phát lại message | Có thể là publish mới với delivery tag mới | Gắn event ID gốc và replay metadata |

Kết luận: **delivery tag chỉ định một lần giao trên một channel**, còn `eventId` định danh một hành động/sự kiện nghiệp vụ qua nhiều lần gửi và giao.

### 7.3. Requeue và prefetch không bảo đảm hoàn tất theo thứ tự

Giả sử queue có hai consumer A/B, `prefetch=10`. Broker đã giao message 1–10 cho A, 11–20 cho B. A mất connection và những delivery chưa ack được requeue; lúc này B có thể đang xử lý 11–20. Thứ tự **commit nghiệp vụ** có thể khác thứ tự message đi vào queue.

RabbitMQ có cơ chế chọn vị trí requeue phù hợp với trạng thái queue, nhưng trong môi trường nhiều consumer, redelivery và concurrency, không nên coi **FIFO của queue** là bảo đảm **xử lý/commit theo thứ tự tuyệt đối**.

Nếu yêu cầu thứ tự theo `orderId`, cân nhắc queue/partition theo khóa, một consumer xử lý tại một thời điểm cho mỗi khóa, version check hoặc optimistic concurrency trong DB. Manual ack giúp broker biết delivery đã hoàn tất, nhưng không tự thực thi thứ tự transaction ứng dụng.

## 8. Thiết kế consumer idempotent bằng transactional inbox

### 8.1. Hai yêu cầu của idempotency

Với một event `OrderPaid`, consumer cần đạt:

1. Cùng `eventId` được giao một, hai hay nhiều lần cũng chỉ **thực hiện side effect nghiệp vụ đúng một lần** theo phạm vi định danh đã chọn.
2. Nếu consumer crash giữa transaction, cơ sở dữ liệu **không ghi nhận “đã xử lý” khi side effect chưa commit**.

Một pattern phổ biến là **transactional inbox**: ghi dấu event đã xử lý và cập nhật dữ liệu nghiệp vụ trong **cùng transaction DB**. Ví dụ với PostgreSQL:

```sql
CREATE TABLE IF NOT EXISTS processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    payment_status TEXT NOT NULL DEFAULT 'UNPAID'
);
```

Lưu ý `consumer_name` trong khóa: cùng một event có thể được **nhiều service khác nhau xử lý hợp lệ**. Nếu `eventId` chỉ duy nhất trong phạm vi tenant, cần đưa `tenant_id` vào khóa và đảm bảo consumer luôn kiểm tra tenant context. Khóa dedup phải phù hợp với **phạm vi nghiệp vụ thực tế**.

### 8.2. Ghi dấu và thay đổi nghiệp vụ trong cùng transaction

Ví dụ PostgreSQL ở mức logic, sử dụng `RETURNING` và CTE để chỉ chạy UPDATE khi INSERT inbox **thật sự tạo hàng mới**:

```sql
BEGIN;

WITH accepted AS (
    INSERT INTO processed_events (consumer_name, event_id)
    VALUES ('billing-order-projector', 'evt-502')
    ON CONFLICT DO NOTHING
    RETURNING event_id
)
UPDATE orders
SET payment_status = 'PAID'
WHERE order_id = 'ORD-502'
  AND EXISTS (SELECT 1 FROM accepted);

COMMIT;
```

Trong code thực tế còn phải kiểm tra **số hàng UPDATE** khi event mới được nhận: nếu `orderId` không tồn tại hoặc schema sai, cần rollback **cả dấu inbox**, không commit một bản ghi “đã xử lý” giả. Ví dụ Java dưới đây làm điều này và kiểm tra số hàng INSERT/UPDATE. Khi event đã được xử lý từ trước, consumer không chạy side effect rồi ack delivery mới.

Đối với side effect không thuộc cùng DB transaction (gửi email, gọi payment gateway), inbox đơn lẻ không thể làm remote API và local DB commit một cách nguyên tử. Cần idempotency key do remote API hỗ trợ, outbox cho side effect hoặc một state machine/reconciliation phù hợp.

### 8.3. Ba lần crash và kết quả

| Điểm crash | Trạng thái inbox | Trạng thái nghiệp vụ | Khi redelivery |
|---|---|---|---|
| Trước INSERT/UPDATE | Chưa ghi | Chưa commit | Thử xử lý lại |
| Sau INSERT/UPDATE nhưng **trước COMMIT** | Transaction rollback | Transaction rollback | Thử xử lý lại |
| Sau COMMIT nhưng **trước broker ack** | Có event ID | Đã commit | Phát hiện trùng, **không làm lại**, ack |
| Sau broker xử lý ack | Có event ID | Đã commit | Không redeliver vì ack đó, dù publisher vẫn có thể phát bản trùng mới |

Đây là lý do một **unique constraint** và transaction có giá trị hơn việc chỉ check `if (cache.contains(eventId))`: cache có thể mất khi process crash hoặc không đồng nhất giữa nhiều worker.

## 9. Java Client: manual ack sau transactional inbox

Ví dụ sau dùng RabbitMQ Java Client (`com.rabbitmq:amqp-client` 5.x), Java 17+, Jackson Databind để đọc JSON và PostgreSQL JDBC driver. Đây là ví dụ **thực thi có transaction SQL**, không chỉ `System.out.println` rồi coi như đã xử lý. Chuẩn bị PostgreSQL với hai bảng ở phần 8 và một hàng `orders(order_id='ORD-502')` trước khi gửi message thử nghiệm.

Biến môi trường:

```text
RABBITMQ_URI      = amqp://<user>:<password>@localhost:5672/%2F
JDBC_URL          = jdbc:postgresql://localhost:5432/appdb
JDBC_USER         = <db-user>
JDBC_PASSWORD     = <db-password>
```

Đây là cú pháp minh họa; mật khẩu chứa ký tự đặc biệt phải được percent-encode khi đặt vào URI. Không đưa secrets thật vào mã nguồn, log hoặc tài liệu bài học. Trong production, dùng TLS và connection pool thích hợp cho database.

### 9.1. Topology có DLQ cho message lỗi

```text
Exchange nghiệp vụ:    lab.payment.events      (direct, durable)
Queue xử lý:           lab.payment.process.q   (durable)
Binding key:           payment.captured
Dead-letter exchange: lab.payment.dlx         (direct, durable)
Dead-letter queue:    lab.payment.failed.q    (durable)
DLX binding key:       payment.failed
```

Với topology này, consumer **nack không requeue** khi một event bị lỗi; broker có thể chuyển message sang DLQ để điều tra hoặc xử lý retry riêng, thay vì requeue nóng vô hạn. DLQ chỉ nhận message khi exchange, routing key và binding đã được cấu hình đúng; nếu không có đường dead-letter hợp lệ, message bị reject có thể bị loại.

### 9.2. Mã consumer Java có transaction

Vì `com.rabbitmq.client.Connection` và `java.sql.Connection` cùng tên, ví dụ dùng **`java.sql.Connection` với tên đầy đủ** để tránh import trùng:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.util.Map;
import java.util.concurrent.CountDownLatch;

public final class IdempotentPaymentConsumer {
    private static final String EXCHANGE = "lab.payment.events";
    private static final String QUEUE = "lab.payment.process.q";
    private static final String DLX = "lab.payment.dlx";
    private static final String DLQ = "lab.payment.failed.q";
    private static final ObjectMapper JSON = new ObjectMapper();

    static boolean applyOnce(
        String eventId, String orderId
    ) throws Exception {
        try (java.sql.Connection sql = DriverManager.getConnection(
            System.getenv("JDBC_URL"),
            System.getenv("JDBC_USER"),
            System.getenv("JDBC_PASSWORD")
        )) {
            sql.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement inbox = sql.prepareStatement(
                    "INSERT INTO processed_events " +
                    "(consumer_name, event_id) VALUES (?, ?) " +
                    "ON CONFLICT DO NOTHING"
                )) {
                    inbox.setString(1, "billing-order-projector");
                    inbox.setString(2, eventId);
                    inserted = inbox.executeUpdate();
                }

                if (inserted == 1) {
                    try (PreparedStatement update = sql.prepareStatement(
                        "UPDATE orders SET payment_status='PAID' " +
                        "WHERE order_id=?"
                    )) {
                        update.setString(1, orderId);
                        if (update.executeUpdate() != 1) {
                            throw new IllegalStateException(
                                "Không tìm được orderId=" + orderId
                            );
                        }
                    }
                }
                sql.commit();
                return inserted == 1;
            } catch (Exception error) {
                sql.rollback();
                throw error;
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

        try (com.rabbitmq.client.Connection rabbit =
                 factory.newConnection("idempotent-payment-consumer");
             Channel channel = rabbit.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                DLQ, true, false, false, null
            );
            channel.queueBind(DLQ, DLX, "payment.failed");
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of(
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", "payment.failed"
                )
            );
            channel.queueBind(QUEUE, EXCHANGE, "payment.captured");

            channel.basicQos(10);
            channel.basicConsume(
                QUEUE,
                false, // Manual ack
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();

                    try {
                        String eventId =
                            delivery.getProperties().getMessageId();
                        if (eventId == null || eventId.isBlank()) {
                            throw new IllegalArgumentException(
                                "Thiếu messageId/eventId"
                            );
                        }

                        JsonNode payload =
                            JSON.readTree(delivery.getBody());
                        String orderId = payload.path("orderId")
                            .asText("");
                        if (orderId.isBlank()) {
                            throw new IllegalArgumentException(
                                "Thiếu orderId"
                            );
                        }

                        boolean first = applyOnce(eventId, orderId);
                        System.out.println(
                            first ? "Commit mới: " + eventId
                                  : "Đã xử lý trước đó: " + eventId
                        );
                    } catch (Exception businessError) {
                        // Không ack khi transaction chưa thành công.
                        // Demo chọn parking DLQ, tránh requeue nóng.
                        if (channel.isOpen()) {
                            channel.basicNack(tag, false, false);
                        }
                        return;
                    }

                    // Chỉ ack SAU KHI applyOnce đã commit/đã
                    // xác minh event đã xử lý. Lỗi ack không bị
                    // bắt để rồi nack lại bừa trên cùng channel.
                    channel.basicAck(tag, false);
                },
                consumerTag -> { }
            );

            // Giữ process/connection sống khi consumer đang chạy.
            new CountDownLatch(1).await();
        }
    }
}
```

**Cách đọc mã:**

1. Consumer nhận `messageId` như **event ID ổn định qua retry/redelivery**; body chứa `orderId`. Hợp đồng message cần được kiểm tra schema và quyền nghiệp vụ kỹ hơn trong production.
2. `applyOnce` ghi inbox và thay đổi `orders` trong **một transaction PostgreSQL**. Nếu insert trùng `(consumer_name,event_id)`, không cập nhật đơn nữa.
3. `sql.commit()` thành công rồi consumer mới gọi `channel.basicAck(tag,false)`. Nếu broker không nhận được ack do connection chết, redelivery sẽ gặp inbox trùng và có thể ack an toàn.
4. Nếu lỗi business trước commit, transaction rollback; ví dụ đưa message vào **DLQ bằng `basicNack(requeue=false)`** để tránh vòng lặp vô hạn. Một hệ thống thật nên phân biệt lỗi tạm thời, retry có backoff, lỗi dữ liệu vĩnh viễn và yêu cầu lưu bằng chứng.
5. Khi `basicAck` gặp lỗi mạng, **không** cố `basicNack` cùng tag trên channel có thể đã đóng. Sau reconnect, broker có thể giao lại delivery với tag mới; inbox giải quyết sự không chắc chắn.

Đoạn mã dùng `DriverManager` tạo kết nối DB trên mỗi message để dễ hiểu; trong production sử dụng datasource/pool, cancellation, timeout, bounded concurrency và metrics. Consumer **không biến inbox thành exactly-once ở mọi hệ thống ngoài**: nếu gọi payment gateway/email ngoài DB transaction, phải dùng idempotency key hoặc outbox/reconciliation phù hợp.

### 9.3. Publisher thử nghiệm với event ID cố định

Sau khi topology trên được tạo, publisher có thể gửi message có `eventId=evt-502` và body phù hợp:

```java
String json = """
    {"orderId":"ORD-502","eventType":"PaymentCaptured"}
    """;
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
    .messageId("evt-502")  // giữ ổn định qua retry
    .contentType("application/json")
    .deliveryMode(2)
    .build();

channel.confirmSelect();
channel.basicPublish(
    "lab.payment.events", "payment.captured",
    true, props, json.getBytes(StandardCharsets.UTF_8)
);
channel.waitForConfirmsOrDie(5_000);
```

Đoạn publish trên giả định `Channel channel` đã kết nối, `AMQP` và `StandardCharsets` được import, và ứng dụng có return listener cho `mandatory=true` nếu cần phát hiện unroutable. **Publisher confirm không có nghĩa consumer đã xử lý xong**. Có thể publish lại cùng `evt-502` để kiểm tra inbox ngăn việc cập nhật nghiệp vụ lặp.

## 10. Spring AMQP: để container ack sau khi transaction hoàn tất

Trong Spring AMQP, chế độ `AcknowledgeMode.AUTO` thường **ack sau khi method listener hoàn thành thành công**. Một thiết kế đơn giản, dễ kiểm soát là:

1. Listener parse, validate event ID và payload.
2. Gọi một **service bean khác** có `@Transactional` để thực hiện inbox + cập nhật nghiệp vụ.
3. Service return **sau commit thành công**, listener return bình thường.
4. Listener container tự ack theo quy tắc AUTO.

### 10.1. Processing service có transaction

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingProjectionService {
    private final JdbcTemplate jdbc;

    public BillingProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
            "INSERT INTO processed_events " +
            "(consumer_name, event_id) VALUES (?, ?) " +
            "ON CONFLICT DO NOTHING",
            "billing-order-projector", eventId
        );

        if (inserted == 0) {
            return; // Event đã được service này commit trước đó
        }
        int updated = jdbc.update(
            "UPDATE orders SET payment_status='PAID' " +
            "WHERE order_id=?",
            orderId
        );
        if (updated != 1) {
            throw new IllegalStateException(
                "Không tìm được orderId=" + orderId
            );
        }
    }
}
```

`@Transactional` nằm trên **service bean độc lập** để tránh lỗi self-invocation của Spring proxy. Nếu UPDATE thất bại, transaction (bao gồm bản ghi inbox mới) rollback. Nếu event ID trùng, service không thực hiện lại UPDATE. Ví dụ giả định Spring DataSource và transaction manager được cấu hình đúng cho **cùng database**.

### 10.2. Listener AUTO acknowledgement

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentEventListener {
    private final BillingProjectionService service;
    private final ObjectMapper mapper;

    public PaymentEventListener(
        BillingProjectionService service,
        ObjectMapper mapper
    ) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(queues = "lab.payment.process.q")
    public void receive(Message message) throws Exception {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Thiếu eventId");
        }
        JsonNode body = mapper.readTree(message.getBody());
        String orderId = body.path("orderId").asText("");
        if (orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu orderId");
        }
        // @Transactional method return sau commit/rollback.
        service.applyOnce(eventId, orderId);
        // Container ack sau khi listener return thành công.
    }
}
```

Khi listener ném exception, xử lý nack/requeue phụ thuộc cấu hình container, error handler và retry interceptor. Nếu để requeue vô hạn, lỗi schema hoặc DB liên tục có thể tạo vòng lặp nóng. Ví dụ cấu hình Spring Boot (cho môi trường phù hợp):

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

`default-requeue-rejected: false` giúp xử lý exception bằng reject/nack **không requeue theo mặc định** trong trường hợp container áp dụng quy tắc này; message sẽ chỉ vào DLQ nếu đã có DLX/binding phù hợp. Không áp dụng nó bừa cho lỗi DB tạm thời mà chưa thiết kế retry có delay/giới hạn. Các phiên bản Spring AMQP có thể có cấu hình listener/retry khác, nên kiểm tra đúng container được sử dụng.

### 10.3. Manual ack trong Spring: ack sau lời gọi service

Khi muốn tự chọn chính xác thời điểm ack, một `@RabbitListener` có thể dùng `ackMode="MANUAL"` với `Channel`:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualPaymentListener {
    private final BillingProjectionService service;
    private final com.fasterxml.jackson.databind.ObjectMapper mapper;

    public ManualPaymentListener(
        BillingProjectionService service,
        com.fasterxml.jackson.databind.ObjectMapper mapper
    ) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(
        queues = "lab.payment.process.q",
        ackMode = "MANUAL"
    )
    public void receive(Message message, Channel channel)
        throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        try {
            String eventId = message.getMessageProperties().getMessageId();
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Thiếu eventId");
            }
            String orderId = mapper.readTree(message.getBody())
                .path("orderId").asText("");
            if (orderId.isBlank()) {
                throw new IllegalArgumentException("Thiếu orderId");
            }
            service.applyOnce(eventId, orderId);
        } catch (Exception businessError) {
            // Giả định DLX/DLQ đã cấu hình; lỗi tạm cần
            // retry có giới hạn ở tầng phù hợp.
            if (channel.isOpen()) {
                channel.basicNack(tag, false, false);
            }
            return;
        }
        channel.basicAck(tag, false); // chỉ sau commit
    }
}
```

Đây là **phương án thay thế** cho listener AUTO, không nên đăng ký đồng thời cả `PaymentEventListener` và `ManualPaymentListener` trên queue lab nếu muốn dễ dự đoán kết quả. Khi lỗi `basicAck` xảy ra vì channel mất kết nối, đừng tự chạy một `basicNack` khác với tag cũ; chấp nhận khả năng redelivery và dựa vào inbox.

## 11. Lỗi xử lý, retry và dead-letter không được đánh đồng với mất kết nối

### 11.1. Phân biệt ba hành động consumer

| Lệnh ở channel nhận | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| `basicAck(tag, false)` | Consumer xác nhận delivery đã xử lý xong | Broker loại khỏi queue sau khi xử lý ack; không có ack-of-ack |
| `basicNack(tag, false, true)` | Consumer từ chối và yêu cầu **requeue** | Có thể giao lại rất sớm, gây retry nóng và thay đổi thứ tự |
| `basicNack(tag, false, false)` | Từ chối, **không requeue** trên queue nguồn | Có thể dead-letter nếu có DLX phù hợp; nếu không, message có thể bị loại |
| `basicReject(tag, true/false)` | Từ chối một delivery, chọn requeue hay không | Không có chế độ `multiple` của basic.nack |
| Không ack vì connection/channel đóng | Broker có thể tự requeue delivery chưa ack | Không tương đương consumer cố ý nack/reject; xử lý theo tình trạng kết nối |

Nack **không thay thế rollback transaction**. Nếu đã commit DB rồi nack để thử lại, message có thể bị xử lý lần nữa; do đó cần idempotency ngay cả khi ứng dụng chủ động retry.

### 11.2. Hai nhóm lỗi cần chính sách khác nhau

**Lỗi nghiệp vụ hoặc dữ liệu vĩnh viễn:** ví dụ schema không hợp lệ, `tenantId` sai quyền, loại event không hỗ trợ. Nên ghi nhận nguyên nhân và chuyển đến DLQ/parking queue có kiểm soát thay vì requeue mãi.

**Lỗi hạ tầng tạm thời:** ví dụ database chưa sẵn sàng, API ngoài timeout hoặc rate limit. Có thể retry **có giới hạn và backoff**, qua retry queue, DLX hoặc job scheduler được thiết kế thích hợp. Không tự động `basicNack(requeue=true)` liên tục hàng nghìn lần/giây khi database đang chết.

Ví dụ luồng điều phối lỗi:

```mermaid
flowchart TD
    D["Nhận delivery"] --> P{"Validate message<br/>và tenant context"}
    P -->|Không hợp lệ| DL["Reject/nack không requeue<br/>DLX → DLQ nếu có đích"]
    P -->|Hợp lệ| T["Transaction inbox + nghiệp vụ"]
    T --> OK{"Commit thành công<br/>hoặc event đã xử lý?"}
    OK -->|Có| A["basic.ack"]
    OK -->|Không| R{"Lỗi tạm và còn retry budget?"}
    R -->|Có| B["Retry có backoff và idempotency"]
    R -->|Không| DL
```

Sơ đồ trên mô tả **hợp đồng xử lý**, không phải tính năng tự động có sẵn chỉ bằng `basic.ack`. Một DLQ phải có exchange/binding/queue phù hợp và chính sách dọn dữ liệu; một cơ chế retry phải giới hạn số lần và thời gian.

### 11.3. Quorum queue và delivery limit

Quorum queue duy trì trạng thái queue có replication dựa trên Raft khi có đủ majority. Nó vẫn sử dụng consumer acknowledgement như queue giao công việc, và message **đã commit nghiệp vụ nhưng chưa ack** vẫn có thể được giao lại khi connection/channel lỗi.

Quorum queue có cơ chế xử lý poison-message/delivery-limit ở những phiên bản RabbitMQ hỗ trợ; trong một số thế hệ, delivery limit có mặc định và broker có thể dead-letter hoặc loại message khi vượt giới hạn. **Không coi mọi redelivery sẽ được lặp vô hạn**. Hãy kiểm tra `delivery-limit`, DLX, quyền và cấu hình queue trên phiên bản đang chạy.

Chỉ chọn quorum queue hoặc tăng replica **không** làm transaction DB của consumer và ack broker trở thành nguyên tử. Tính bền vững của message, khả năng phục hồi node và idempotency của business là **ba lớp bảo đảm khác nhau**.

### 11.4. Prefetch, concurrency và consumer timeout

`basicQos(prefetch)` giới hạn lượng delivery chưa ack mà một consumer có thể giữ trong tình huống sử dụng thông thường. Nếu `prefetch=10`, consumer có thể giữ **tối đa khoảng 10 delivery chưa ack** theo semantics của RabbitMQ đối với consumer đó; khi bị blocked do hết credit, broker giao việc cho consumer khác còn khả năng.

Nếu xử lý lâu bất thường hoặc giữ message unacked quá lâu, RabbitMQ có thể áp dụng **consumer acknowledgement timeout** theo cấu hình queue/broker và đóng channel khi vượt ngưỡng. Các delivery chưa ack trên channel đó có thể được requeue. Vì vậy một consumer đang xử lý rất lâu không thể mặc định giữ message vô hạn chỉ bằng việc giữ TCP connection sống.

Thêm concurrency mà không tăng downstream capacity có thể tăng tình trạng unacked và các retry/redelivery; cần đo thời gian xử lý, prefetch, timeout và memory trước khi nâng số worker.

## 12. Thực hành: mô phỏng crash trước commit, trước ack và sau ack

### 12.1. Chuẩn bị lab và dữ liệu

Chỉ thực hiện trên **RabbitMQ/PostgreSQL lab riêng**. Không làm gián đoạn service production, không xóa hay purge queue chứa dữ liệu thật. Môi trường cần RabbitMQ Management UI (thường `http://localhost:15672` khi chạy local), Java Client và database theo bài thực hành.

Chuẩn bị schema PostgreSQL ở phần 8, tạo dữ liệu:

```sql
INSERT INTO orders (order_id, payment_status)
VALUES ('ORD-502', 'UNPAID')
ON CONFLICT (order_id)
DO UPDATE SET payment_status='UNPAID';

-- Chỉ thực hiện trên database LAB và khi chưa có consumer đang chạy:
DELETE FROM processed_events
WHERE consumer_name='billing-order-projector'
  AND event_id='evt-502';
```

Thiết lập exchange, queue, binding và DLX như phần 9. Đảm bảo queue `lab.payment.process.q` không còn message từ lượt thử trước, không có consumer khác và không có TTL hoặc queue overflow policy làm thay đổi kết quả.

**Đừng dùng một `eventId` chung cho nhiều nghiệp vụ khác nhau.** Ở đây cố ý lặp `evt-502` để minh họa xử lý trùng. Với mỗi lần chạy độc lập, reset dữ liệu lab hoặc dùng event ID mới và order tương ứng.

### 12.2. Thử nghiệm A — Crash trước commit

1. Chạy consumer Java có **breakpoint ngay trước `sql.commit()`** trong `applyOnce`.
2. Publish `evt-502` một lần với `deliveryMode=2`, đợi publisher confirm.
3. Khi debugger dừng trước commit, quan sát RabbitMQ queue có **Unacked**.
4. **Force-stop consumer process lab** trước khi cho transaction commit. Connection DB mất, transaction chưa commit phải rollback theo semantics của PostgreSQL.
5. Chờ RabbitMQ nhận biết connection/channel đã đóng và requeue message chưa ack.
6. Khởi động consumer mới, cho xử lý bình thường: transaction mới insert inbox, cập nhật đơn và ack.

**Kỳ vọng:** database chỉ có một bản ghi inbox sau khi xử lý cuối cùng thành công; trạng thái đơn là `PAID`. Khi message được giao lại, delivery tag có thể khác lần đầu. Không đòi hỏi thời gian requeue tức thì vì phát hiện disconnect/heartbeat có thể có độ trễ.

### 12.3. Thử nghiệm B — Commit thành công, crash trước ack

1. Reset dữ liệu lab hoặc dùng một `eventId` mới cùng order chuẩn bị sẵn.
2. Đặt **breakpoint ngay trước `channel.basicAck(tag,false)`**, sau khi `applyOnce` đã trả về thành công.
3. Publish event và đợi publisher confirm.
4. Khi debugger dừng, kiểm tra database đã có bản ghi `processed_events` và order đã cập nhật.
5. Force-stop consumer process **trước khi gửi ack**.
6. Đợi broker requeue; chạy consumer trở lại.
7. Consumer thấy `eventId` đã tồn tại, **không cập nhật lại đơn**, nhưng vẫn ack delivery mới.

**Kỳ vọng:** ít nhất một lần giao lại có thể xảy ra trong tình huống này, nhưng side effect database chỉ được thực hiện một lần vì inbox và transaction. Đây là thử nghiệm cốt lõi cho thiết kế idempotency.

```sql
SELECT consumer_name, event_id, processed_at
FROM processed_events
WHERE event_id = 'evt-502';

SELECT order_id, payment_status
FROM orders
WHERE order_id = 'ORD-502';
```

### 12.4. Thử nghiệm C — Sau khi broker xử lý ack

1. Đảm bảo consumer đã xử lý `evt-502` và return từ lời gọi ack.
2. Quan sát queue quay về **Ready=0, Unacked=0** trong điều kiện không còn message khác.
3. Đợi broker có đủ thời gian xử lý ack, sau đó đóng consumer **bình thường**.
4. Khởi động consumer mới: không có delivery chưa ack của event đó để giao lại.

**Giới hạn của phép thử:** kết quả là quan sát trạng thái broker sau ack đã được xử lý; bản thân Java Client không nhận một `ack-of-ack`. Nếu bạn cố tạo lỗi mạng **ngay trong lúc gửi ack**, kết quả có thể là đã ack hoặc chưa ack và phải thiết kế để chịu cả hai.

### 12.5. Thử nghiệm D — Ack quá sớm

**Không thực hiện trên dữ liệu thật.** Trong một worker lab riêng, thay thứ tự thành:

```java
channel.basicAck(tag, false);        // cố tình sai để học
// Crash ở đây, trước khi thực hiện transaction nghiệp vụ!
applyOnce(eventId, orderId);
```

Nếu broker đã xử lý ack và process chết trước `applyOnce`, database không có event đã xử lý nhưng queue **không còn message để redeliver do ack đó**. Phép thử này minh họa nguyên nhân gây **mất công việc**, không phải cách viết consumer được khuyến nghị.

### 12.6. Bảng tổng hợp lab

| Điểm crash | DB commit? | Ack tới broker? | Có thể redeliver? | Kết quả mong muốn với inbox |
|---|---|---|---|---|
| Trước commit | Không | Không | Có | Xử lý lại từ đầu |
| Sau commit, trước gọi ack | Có | Không | Có | Bỏ qua side effect đã có và ack |
| Đang gửi ack, connection đứt | Có | **Không chắc** | Có thể | An toàn dù có/không redelivery |
| Sau broker xử lý ack | Có | Có | Không do delivery đó | Không cần retry từ broker |
| Ack đã xử lý, trước commit | Không | Có | Không do delivery đó | **Mất công việc** — thiết kế sai |

**Ghi nhớ khi thử nghiệm:** một event có thể có nhiều bản publish khác nhau hoặc bị redrive từ DLQ. Các thử nghiệm trên chỉ kiểm tra **consumer acknowledgement và redelivery của một lần publish**; không kết luận rằng publisher không bao giờ gửi duplicate event.

## 13. Reconnect, automatic recovery và graceful shutdown

### 13.1. Khi connection/channel bị thay mới

RabbitMQ Java Client có thể hỗ trợ automatic recovery trong những điều kiện cấu hình phù hợp. Spring AMQP có cơ chế quản lý container và tái tạo consumer/connection riêng. Tuy nhiên:

- **Một delivery tag thuộc channel cũ không phải delivery tag hợp lệ trên channel mới**. Không giữ nó trong một future rồi ack trên channel sau reconnect.
- **Outstanding deliveries không được ứng dụng tự đánh dấu thành công** khi mất kết nối. Broker có thể requeue sau khi channel/connection đóng và tái phân phối.
- **In-flight transaction ứng dụng** có thể đã commit trước sự cố. Khi nhận lại event, sử dụng inbox/state nghiệp vụ để quyết định side effect.
- Java Client có thể hỗ trợ xử lý delivery tags trong recovery, nhưng không nên suy ra ứng dụng được phép coi ack cũ là xác nhận bền vững. Tránh đồng thời để framework và ứng dụng điều khiển recovery bằng hai cơ chế mâu thuẫn.
- Container/connection quay lại hoạt động không có nghĩa mọi failure window đã được “bù” chính xác một lần.

Một nguyên tắc tốt là gắn trạng thái message với **`eventId`**, còn delivery tag chỉ sử dụng tạm thời trong callback của **channel giao message hiện tại**.

### 13.2. Graceful shutdown giúp giảm redelivery không cần thiết

Khi triển khai phiên bản mới hoặc scale down worker:

1. Ngừng nhận công việc mới theo lifecycle của listener container hoặc `basic.cancel`.
2. Cho những delivery đang xử lý một khoảng thời gian để hoàn tất **transaction nghiệp vụ**.
3. Ack những delivery đã commit; những delivery chưa hoàn tất cần được xử lý phù hợp để broker có thể requeue khi channel đóng.
4. Đóng channel/connection sau khi đã hoàn tất bước trên hoặc đến shutdown deadline.
5. Giám sát queue `Ready`, `Unacked`, số redelivery và DB commit trong giai đoạn rollout.

`basic.cancel` không đồng nghĩa mọi delivery đang unacked đã được ack. Nếu đóng connection trước khi DB commit xong, hãy chấp nhận redelivery và đảm bảo transaction rollback/khôi phục đúng. Nếu DB commit xong nhưng ack chưa tới broker, inbox giải quyết bản trùng.

Không dùng `Thread.sleep` vô hạn để giả vờ đã “đợi đủ” mọi task. Dùng lifecycle hooks, timeout, số công việc đang xử lý và thủ tục drain rõ ràng.

### 13.3. Ack từ background thread: thận trọng với channel

Trong ứng dụng async, callback RabbitMQ có thể chuyển công việc sang một thread pool. Khi đó:

- Không ack ngay sau khi submit `Runnable` vào queue RAM.
- Phải bảo đảm ack đúng delivery tag trên **channel đã nhận**.
- Tránh dùng chung `Channel` để publish/ack tùy ý từ nhiều thread. Nếu ack từ thread khác, cần thiết kế điều phối thao tác channel có kiểm soát.
- Khi nhiều message được xử lý đồng thời, không dùng `multiple=true` nếu một delivery tag trước đó còn chưa commit; vô tình ack nhiều delivery có thể làm mất công việc.
- Khi channel đóng trong lúc background task vẫn chạy, side effect có thể đã commit nhưng ack không thể gửi; chấp nhận redelivery và idempotency thay vì tạo một “ack giả” trên channel mới.

Với Spring AMQP, cách đơn giản thường là để listener gọi service `@Transactional` đồng bộ và return sau commit. Khi cần async listener, dùng API/lifecycle được phiên bản Spring AMQP hỗ trợ và hiểu rõ semantics acknowledgement của nó.

## 14. Giám sát và chẩn đoán sự cố ack/redelivery

### 14.1. Metrics cần quan sát đồng thời

| Chỉ số | Nguồn quan sát | Ý nghĩa |
|---|---|---|
| `messages_ready` | Queue | Message chưa được giao cho consumer |
| `messages_unacknowledged` | Queue | Delivery đã giao, broker chưa xử lý ack |
| Deliver / ack / nack / redelivery rates | Queue và ứng dụng | Tốc độ giao, hoàn tất, thất bại và giao lại |
| `consumer.processing.latency` p95/p99 | Ứng dụng | Consumer giữ unacked bao lâu, có nghẽn downstream không? |
| Connection/channel closes, heartbeat failures | Client/broker | Có lỗi mạng hoặc consumer bị broker đóng channel không? |
| Database transaction commits/rollbacks | Ứng dụng/DB | Business đã commit hay chỉ bắt đầu xử lý? |
| `consumer.inbox.duplicate` | Ứng dụng | Bao nhiêu redelivery/publisher duplicate được khử an toàn? |
| `consumer.ack.error` | Ứng dụng | Ack không gửi được, channel đã đóng hay delivery tag sai? |
| DLQ depth và dead-letter reason | Queue/DLX | Message lỗi được giữ để điều tra hoặc retry? |
| Quorum queue member/leader health | Broker cluster | Node/leader/quorum có đang phục vụ queue ổn định không? |

Các tên metric như `consumer.inbox.duplicate` là **gợi ý telemetry do ứng dụng tự triển khai**, không phải cam kết RabbitMQ đã xuất sẵn đúng tên này. Tránh gắn mỗi `eventId` vào một time series vì cardinality rất cao; lưu event ID trong structured log có quyền truy cập phù hợp.

### 14.2. Những dấu hiệu cần phân biệt

| Hiện tượng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| `Unacked` tăng, `Ready` giảm | Consumer nhận nhanh hơn xử lý; prefetch/concurrency lớn | Đo DB/API latency, ack rate, prefetch và memory |
| `Unacked` giảm đột ngột, `Ready` tăng | Channel/connection đóng, broker requeue delivery chưa ack | Đối chiếu connection logs, heartbeat và redelivery |
| Nhiều `redelivered=true` | Consumer crash, nack requeue, channel đóng hoặc failure loop | Kiểm tra ack timing, exception, retries, reconnect |
| Inbox duplicate tăng sau deploy | Crash/reconnect khiến delivery lặp; publisher retry cũng có thể tạo duplicate | Đối chiếu eventId, publisher confirms và ack logs |
| Broker báo `unknown delivery tag` | Double-ack, ack sai channel, `multiple=true` sai | Xem channel ID, tag, concurrency và lần ack trước |
| Message biến mất nhưng DB không cập nhật | Ack quá sớm/auto ack, reject không DLX, TTL/purge | Kiểm tra mode ack, DLX, policy và transaction logs |
| Message bị dead-letter dù là lỗi DB tạm | Container/consumer nack không requeue; retry policy thiếu | Thiết kế delayed retry/parking với số lần thử hữu hạn |
| Queue quorum chuyển leader và thấy redelivery | Delivery chưa ack khi failover; broker phục hồi trạng thái | Kiểm tra quorum health, inbox và duplicate-safe commits |
| Sau khi gọi `basicAck` vẫn redeliver | Ack chưa tới broker hoặc có lần publish trùng khác | Kiểm tra timeline, eventId và callback/connection lifecycle |

### 14.3. Một checklist điều tra thực tế

Khi người dùng báo “cùng đơn bị xử lý hai lần”, hãy hỏi theo thứ tự:

1. **Hai lần xử lý có cùng `eventId` không?** Nếu không, có thể publisher phát hai event khác nhau hoặc schema business cấp ID sai.
2. **Có hai lần `basic.publish` không?** Publisher confirm timeout và retry có thể là nguồn trùng, không nhất thiết consumer redelivery.
3. **Delivery nào có `redelivered=true`?** Đây là dấu hiệu hỗ trợ phân tích, không đủ để kết luận database đã commit trước đó.
4. **Consumer đã commit lúc nào?** Đối chiếu DB transaction log/inbox với thời điểm kết nối bị đóng, không chỉ dựa trên log “Start processing”.
5. **Ack gửi trên channel nào?** Kiểm tra delivery tag, `multiple`, channel shutdown hoặc consumer timeout.
6. **Có unbounded requeue loop không?** Một lỗi dữ liệu có thể gây redelivery dồn dập.
7. **DLX/DLQ có đúng binding không?** Nếu message bị nack `requeue=false`, phải biết nó đã đi đâu.
8. **Tác dụng phụ có idempotency key không?** Đối với remote payment/email, xem response và reconcile với hệ thống ngoài.

Không ghi plaintext payload chứa thông tin thanh toán hoặc secret vào log chỉ để chẩn đoán; ghi `eventId`, `orderId` đã giới hạn hiển thị, tên queue, trạng thái, thời điểm và trace ID theo chính sách dữ liệu.

## 15. Những nhầm lẫn cần tránh

| Nhầm lẫn | Điều đúng |
|---|---|
| “Message delivered là đã xử lý thành công.” | Delivery chỉ báo message được giao cho consumer. |
| “Gọi `basicAck` là broker chắc chắn đã nhận.” | Không có ack-of-ack; nếu connection chết đúng lúc, kết quả có thể không chắc. |
| “Commit DB xong thì RabbitMQ tự xóa message.” | Consumer vẫn phải ack; broker không biết transaction DB. |
| “Manual ack loại bỏ hoàn toàn duplicate.” | Manual ack + at-least-once có thể giao lại; cần idempotency. |
| “`redelivered=false` nghĩa là event chưa từng xử lý.” | Publisher có thể gửi lại như một bản publish mới với cùng eventId. |
| “`redelivered=true` nghĩa là event đã commit.” | Chỉ cho biết có khả năng đã giao trước đó; không nói kết quả business. |
| “Quorum queue giải quyết exactly-once DB update.” | Quorum làm tăng độ bền/HA của queue, không tạo transaction với DB ngoài. |
| “Ack trước khi chạy async task cho throughput cao mà vẫn an toàn.” | Crash sau ack có thể làm mất task chưa được lưu bền. |
| “Nack requeue luôn an toàn để retry.” | Có thể tạo vòng lặp nóng, quá tải và đảo thứ tự; cần backoff/limit. |
| “Ack bằng tag cũ sau reconnect cũng được.” | Delivery tag có phạm vi channel; chỉ ack delivery trên channel được giao. |
| “`multiple=true` chỉ xác nhận một message.” | Nó xác nhận mọi delivery chưa ack tới tag đó trên channel. |
| “Message trong DLQ chắc chắn không bao giờ mất.” | DLQ cần topology, durability, giới hạn tải, bảo mật và retention riêng. |

## 16. Tự đánh giá, checklist và kết luận

### 16.1. Câu hỏi tình huống

**Câu 1.** Consumer nhận message, bắt đầu transaction, nhưng connection RabbitMQ mất **trước commit**. Broker có thể giao lại không?

**Đáp án:** Có, khi broker xác định delivery chưa ack và queue còn khả dụng. Consumer mới thực hiện lại transaction; transaction cũ chưa commit phải rollback/được đối soát. Không xem mọi side effect ngoài DB đều rollback tự động.

**Câu 2.** Consumer commit DB thành công, sau đó process crash **trước `basicAck`**. Phải thiết kế thế nào?

**Đáp án:** Broker có thể redeliver. Dùng inbox/idempotency với khóa event ID ổn định, phát hiện đã commit, bỏ qua side effect và ack delivery mới.

**Câu 3.** `channel.basicAck(tag,false)` trả về rồi TCP lập tức đứt. Có thể khẳng định broker đã xóa message?

**Đáp án:** Không. Ack là một chiều; message có thể đã được ack hoặc chưa. Consumer phải an toàn trong cả hai kết quả.

**Câu 4.** Consumer ack ngay khi nhận rồi chuyển task vào executor RAM, sau đó process chết. Hậu quả?

**Đáp án:** Broker có thể đã xóa message, trong khi task chưa được xử lý và RAM mất; đây là nguy cơ mất công việc.

**Câu 5.** Một message có `redelivered=false`, nhưng DB ghi `eventId` đã tồn tại. Có phải inbox lỗi?

**Đáp án:** Không nhất thiết. Publisher retry sau lost confirm có thể tạo một message publish mới; cờ redelivery của lần giao đầu không phát hiện nghiệp vụ trùng.

**Câu 6.** Worker chạy song song nhiều task cùng một channel. Khi task có tag=20 hoàn tất, dùng `basicAck(20,true)` có an toàn không?

**Đáp án:** Chỉ an toàn nếu **mọi delivery chưa ack có tag ≤ 20 trên channel đều đã hoàn tất**. Nếu một task trước đó chưa commit, `multiple=true` có thể ack quá sớm và gây mất công việc.

**Câu 7.** Quorum queue có ba replica và publisher confirm thành công. Khi consumer commit DB rồi mất ack, quorum có ngăn redelivery không?

**Đáp án:** Không. Replication/quorum không biến commit DB và consumer ack thành một transaction; vẫn cần idempotency.

**Câu 8.** Consumer xử lý event lỗi vĩnh viễn và `basicNack(requeue=false)`, nhưng không có DLX. Điều gì xảy ra?

**Đáp án:** Message có thể bị loại khỏi queue và không có nơi giữ để điều tra. Cần topology DLX/DLQ hoặc chính sách parking/retry thích hợp.

### 16.2. Checklist trước production

- [ ] Consumer dùng **manual acknowledgement** hoặc Spring AUTO ack đúng semantics; không auto-ack sớm với công việc quan trọng.
- [ ] Transaction nghiệp vụ **commit thành công trước ack**, hoặc đã bàn giao bền vững theo hợp đồng rõ ràng.
- [ ] Có `eventId` ổn định qua retry/redelivery; inbox unique constraint và transaction bao gồm cả dấu xử lý + thay đổi nghiệp vụ.
- [ ] Side effect bên ngoài DB có idempotency key, outbox hoặc quy trình reconciliation.
- [ ] Ack bằng **delivery tag trên channel nhận**, không double-ack và không dùng `multiple=true` thiếu kiểm soát khi xử lý song song.
- [ ] Biết ứng dụng phải làm gì khi `basicAck` lỗi hoặc connection mất đúng lúc: trạng thái chưa chắc chắn, chấp nhận redelivery.
- [ ] Có retry phân loại lỗi, backoff, giới hạn số lần, DLX/DLQ và quy trình replay an toàn.
- [ ] Prefetch, số consumer, timeout xử lý và consumer acknowledgement timeout phù hợp với SLA.
- [ ] Có cơ chế graceful shutdown/drain, quan sát reconnect và node/quorum failover.
- [ ] Giám sát `Ready/Unacked`, ack/redelivery, inbox duplicates, DB commits và DLQ.
- [ ] Dùng vhost permissions tối thiểu, TLS và không ghi thông tin nhạy cảm ra log.
- [ ] Đã thực hành failure window **trên lab riêng**: trước commit, sau commit trước ack, sau broker xử lý ack.

### 16.3. Tài liệu để đối chiếu theo phiên bản

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.nack`, delivery tags, redelivery và hai cơ chế xác nhận độc lập.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, prefetch, consumer acknowledgement timeout và hành vi khi consumer bị hủy.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): hậu quả của lỗi mạng/node, xác nhận và duplicate delivery.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, redelivery/delivery-limit và tính sẵn sàng của queue.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener container, ack modes, prefetch và xử lý lỗi.

**Kết luận:** RabbitMQ có thể **giao lại message chưa được broker xác nhận** khi connection/channel/consumer gặp sự cố. Mất mạng **trước ack** thường dẫn tới khả năng redelivery; mất mạng **sau commit nhưng trước khi broker xử lý ack** dẫn tới cửa sổ trùng nghiệp vụ; ack **trước commit** có thể dẫn tới mất công việc. Thiết kế tin cậy là **commit trước, ack sau, xử lý idempotent**, kết hợp publisher confirms, queue durability/quorum, retry/DLX và giám sát. Điều cần bảo đảm không phải “consumer chỉ nhìn thấy event một lần”, mà là **dù event được giao lại, kết quả nghiệp vụ vẫn đúng**.
