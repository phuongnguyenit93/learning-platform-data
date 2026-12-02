# `requeue=true` và `requeue=false` dẫn thông điệp tới đâu trong RabbitMQ?

## 1. Mục tiêu và tình huống mở đầu

Trong RabbitMQ, khi một consumer nhận message từ queue bằng **manual acknowledgement**, consumer phải quyết định báo cho broker biết kết quả xử lý. Có ba nhóm phản hồi cơ bản:

- **`basic.ack`:** Đã xử lý thành công; broker có thể bỏ delivery khỏi queue.
- **`basic.reject` hoặc `basic.nack` với `requeue=true`:** Không chấp nhận lần delivery này; yêu cầu broker **đưa message trở lại queue nguồn** để có cơ hội được giao lại.
- **`basic.reject` hoặc `basic.nack` với `requeue=false`:** Không chấp nhận và **không đưa lại queue nguồn**; nếu có dead-letter exchange (DLX) và đường định tuyến hợp lệ, broker chuyển message theo cơ chế dead-letter, nếu không message có thể bị loại bỏ.

Bài thuộc chương **Xác nhận xử lý** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Đây là kiến thức trọng tâm khi xây dựng hệ thống nhắn tin bất đồng bộ qua exchange, queue, binding, routing và Java/Spring AMQP; quyết định requeue ảnh hưởng trực tiếp tới retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

**Tình huống:** Order Service phát sự kiện `orders.created` qua exchange `orders.events` tới queue `billing.orders.q`. Billing Service nhận message nhưng API tạo hóa đơn gặp lỗi. Billing nên trả `requeue=true` hay `requeue=false`? Message sẽ đi đâu sau đó?

Sau bài học, bạn có thể:

1. Giải thích trạng thái **Ready → Unacked → Acked / Requeued / Dead-lettered / Discarded**.
2. Dự đoán đích đến khi dùng `basic.reject` và `basic.nack` với từng giá trị `requeue`.
3. Phân biệt **đưa lại queue nguồn**, **dead-letter tới exchange**, **retry có độ trễ** và **tự động redelivery khi connection/channel bị đóng**.
4. Xác định ảnh hưởng của DLX, binding, routing key, TTL và giới hạn delivery của quorum queue.
5. Viết ví dụ RabbitMQ Java client và Spring AMQP xử lý ACK/NACK đúng cách.
6. Tránh vòng requeue vô hạn, xử lý trùng, ACK sai channel và mất message vì thiếu DLX.
7. Thiết kế chính sách phân loại lỗi, quan sát và kiểm thử hành vi thực tế.

> **Phạm vi giao thức:** Ví dụ sử dụng RabbitMQ **AMQP 0-9-1**. Các API của AMQP 1.0, MQTT, STOMP hoặc RabbitMQ Streams không nhất thiết có các tham số `basic.nack`/`basic.reject` tương ứng.

## 2. Đường đi tổng quát từ lúc message được giao

Đầu tiên, publisher gửi tới **exchange**. Exchange dùng binding và routing key để chọn queue; consumer không nhận trực tiếp từ exchange. Khi broker giao message cho consumer ở chế độ manual ack, message trở thành một **delivery chưa xác nhận** (`Unacked`). Quyết định của consumer dẫn đến các nhánh sau.

```mermaid
flowchart TD
    P["Publisher"] --> E["Exchange / Binding"]
    E --> Q["Queue nguồn<br/>billing.orders.q"]
    Q --> R["Ready"]
    R -->|"basic.deliver / basic.get<br/>manual ack"| U["Unacked"]
    U -->|"basic.ack"| DONE["Xử lý xong<br/>loại khỏi queue"]
    U -->|"basic.nack / basic.reject<br/>requeue=true"| R
    U -->|"basic.nack / basic.reject<br/>requeue=false"| DL{"Queue có DLX<br/>và đường đích hợp lệ?"}
    DL -->|"Có"| X["Dead-letter exchange"]
    X --> DQ["Queue đích<br/>ví dụ billing.orders.dlq"]
    DL -->|"Không"| DROP["Discard / không còn<br/>bản ở queue nguồn"]
    U -->|"Channel / connection chết<br/>trước ACK"| R
```

Sơ đồ biểu diễn **đường đi thường gặp**. Với quorum queue có **delivery limit**, một message bị giao lại quá số lần cho phép có thể bị dead-letter hoặc loại bỏ **ngay cả khi consumer yêu cầu requeue**. Còn một DLX tồn tại chưa đủ để bảo đảm message được lưu: DLX cũng cần binding tới queue đích, quyền phù hợp và điều kiện lưu trữ/khả dụng.

### Một bảng quyết định trước khi đi sâu

| Consumer gửi gì? | Đích thông thường | Có giữ ở queue nguồn? | Khi nào dùng? |
| --- | --- | --- | --- |
| `basicAck(tag, false)` | Không chuyển đi đâu; delivery được xác nhận | **Không** | Nghiệp vụ đã commit, hoặc event được xác định đã xử lý từ trước |
| `basicReject(tag, true)` | **Cùng queue nguồn** | **Có**, để giao lại | Lỗi tạm thời, chỉ khi chấp nhận có thể redeliver ngay |
| `basicNack(tag, false, true)` | **Cùng queue nguồn** | **Có**, để giao lại | Tương tự reject, nhưng API nack có khả năng xử lý nhiều delivery |
| `basicReject(tag, false)` | **DLX nếu cấu hình; nếu không thì discard** | **Không** | Lỗi vĩnh viễn hoặc đưa vào luồng retry/DLQ tách biệt |
| `basicNack(tag, false, false)` | **DLX nếu cấu hình; nếu không thì discard** | **Không** | Từ chối một delivery và không requeue |
| Channel/connection chết trước ACK | Broker **tự requeue** các delivery chưa ack | Thường **có** | Tình huống phục hồi, không phải lệnh do consumer chủ động chọn |
| `autoAck=true` | Broker xem delivery như đã ACK khi gửi | Không có delivery Unacked để nack | Chỉ dùng khi chấp nhận rủi ro mất message nếu client lỗi |

**Chú ý:** Chữ “retry” thường mô tả **mục tiêu nghiệp vụ**, không phải tên một nút bấm đảm bảo delay. `requeue=true` **không** tự tạo khoảng chờ hay bộ đếm retry an toàn.

## 3. `basic.reject` và `basic.nack` khác nhau ở đâu?

RabbitMQ Java client hỗ trợ:

```java
// ACK: xử lý thành công một delivery.
channel.basicAck(deliveryTag, false);

// REJECT: từ chối đúng một delivery.
channel.basicReject(deliveryTag, true);    // requeue
channel.basicReject(deliveryTag, false);   // không requeue

// NACK: có thêm cờ multiple.
channel.basicNack(deliveryTag, false, true);
channel.basicNack(deliveryTag, false, false);
```

`basic.reject` nằm trong AMQP 0-9-1. `basic.nack` là một **phần mở rộng** được RabbitMQ hỗ trợ, bổ sung khả năng từ chối nhiều delivery cùng lúc.

| API | Tham số | Phạm vi tác động |
| --- | --- | --- |
| `basicAck(deliveryTag, multiple)` | `multiple=false` chỉ một delivery; `true` ACK mọi delivery chưa ack có tag đến mốc | Xác nhận thành công |
| `basicReject(deliveryTag, requeue)` | Một delivery; `true` hoặc `false` | Từ chối một delivery |
| `basicNack(deliveryTag, multiple, requeue)` | `multiple=false`: một delivery; `true`: các delivery chưa ACK tới mốc tag | Từ chối một hoặc nhiều delivery |

### `multiple` và `requeue` không phải một cờ

Ví dụ `basicNack(12, true, false)` có nghĩa **từ chối các delivery chưa ack trên channel có tag không vượt 12**, và **không requeue các delivery đó**; chúng có thể bị dead-letter hàng loạt nếu queue có DLX.

Đừng hiểu `multiple=true` là “gửi lại nhiều lần”, hay `requeue=true` là “gửi vào nhiều queue”.

### Delivery tag là của channel, không phải message ID

Mỗi delivery nhận qua `basic.consume` hoặc `basic.get` có một **delivery tag chỉ có ý nghĩa trên channel nhận**. Tag không phải `messageId` hoặc `correlationId` từ publisher.

- ACK/NACK bằng **chính channel** đã nhận delivery.
- Không ACK/NACK cùng một delivery hai lần.
- Không dùng tag cũ sau khi reconnect/chuyển channel.
- Nếu nhiều business tasks hoàn tất **không theo thứ tự**, tránh `multiple=true` để không vô tình ACK/NACK các tác vụ còn chạy.

Vi phạm có thể làm broker trả `PRECONDITION_FAILED – unknown delivery tag` và đóng channel. Khi channel mất, những delivery chưa ack có thể được giao lại.

## 4. `requeue=true`: quay về **queue nguồn**

Xét message ban đầu ở `billing.orders.q`:

```mermaid
sequenceDiagram
    participant C as Billing Consumer A
    participant Q as billing.orders.q
    participant B as Billing Consumer B
    Q-->>C: delivery(tag=42, body=order-1001)
    Note over C,Q: Message đang Unacked
    C->>Q: basic.nack(42, multiple=false, requeue=true)
    Note over Q: Broker đưa message lại queue nguồn
    alt Có consumer B sẵn sàng
        Q-->>B: delivery mới, tag mới trên channel B
    else A là consumer khả dụng
        Q-->>C: Có thể delivery lại trên channel A
    end
```

Broker xử lý yêu cầu bằng cách **đưa message trở lại queue nơi nó được lấy**, để message trở thành ứng viên cho lần delivery tiếp theo. Message **không tự động đi qua một retry exchange** và **không tự vào DLQ** chỉ vì bạn đặt `requeue=true`.

### 4.1. Message được đặt ở vị trí nào?

RabbitMQ cố gắng đưa một message được requeue trở lại **vị trí ban đầu** nếu có thể; trong điều kiện nhiều consumer nhận/ack cùng lúc, vị trí có thể gần đầu queue hơn. Không dựa vào giả định “luôn cuối queue” hoặc “chắc chắn giao lại đúng ngay lần kế”.

Các yếu tố ảnh hưởng thứ tự quan sát được gồm:

- Nhiều consumer/connection đang cùng lấy message.
- Priority queue, chính sách queue và loại queue.
- Message đang Unacked, ACK/NACK xảy ra xen kẽ.
- Quorum queue, delivery limit và các lần redelivery.
- Worker khác có thể xử lý nhanh hơn dù nhận message sau.

**Kết luận:** `requeue=true` không đảm bảo **FIFO nghiệp vụ**, không đảm bảo **cùng consumer** nhận lại, không đảm bảo **đợi đủ thời gian** và không bảo đảm message chưa từng được xử lý.

### 4.2. Có phải cứ `requeue=true` là message được giao lại ngay?

Message có thể được giao lại **rất nhanh**, đặc biệt khi consumer còn credit theo prefetch và queue có consumer sẵn sàng. Nhưng không có hứa hẹn cụ thể “sau đúng X mili giây”; việc giao lại còn tùy load và trạng thái broker.

Ví dụ:

```text
billing.orders.q:
  Consumer A: nack(requeue=true)
  Consumer B: có thể nhận lại cùng message
  Consumer C: cũng đang xử lý message khác

Không có:
  Delay = 5 giây
  Retry count = 3 lần
  Consumer affinity = A
```

### 4.3. `redelivered` nói lên điều gì?

Delivery được giao lại có thể có `Envelope.isRedeliver() == true` (Java client) hoặc thuộc tính `redelivered` trong Spring message properties.

- Cờ **true** cho biết broker đánh dấu delivery có thể đã được giao trước đó.
- Cờ **false** không phải là bằng chứng tuyệt đối về trạng thái nghiệp vụ bên ngoài broker.
- Cờ này **không phải số lần thử** và không xác nhận transaction ở database đã commit.
- Không dùng `redelivered` làm khóa idempotency; hãy dùng một **eventId/messageId ổn định** trong payload/properties và lưu trạng thái xử lý.

### 4.4. Requeue không phải tính năng retry có backoff

Nếu code như sau:

```java
try {
    callUnavailablePaymentApi();
    channel.basicAck(tag, false);
} catch (Exception error) {
    channel.basicNack(tag, false, true);
}
```

mà Payment API vẫn lỗi, queue có thể lặp:

```text
deliver → API lỗi → nack(requeue=true)
        → redeliver → API lỗi → nack(requeue=true)
        → redeliver → ...
```

Đây là **requeue/redelivery loop**. Nó có thể làm CPU và network tăng, tăng tải lên downstream đang lỗi, chiếm prefetch và khiến các message khác bị xử lý chậm. Không dùng “nack rồi đợi may mắn” làm chiến lược retry chính.

### 4.5. Ngoại lệ quan trọng: quorum queue delivery limit

Với **quorum queue**, RabbitMQ hỗ trợ giới hạn số lần delivery/redelivery. Nếu message vượt **delivery limit** được cấu hình, nó có thể bị **dead-letter** (khi có DLX phù hợp) hoặc **discard**. Vì vậy câu “`requeue=true` luôn đảm bảo message ở queue nguồn vĩnh viễn” là **sai**.

Ý nghĩa thực tế:

- `requeue=true` là **yêu cầu đưa lại**, không phải bảo đảm vô hạn.
- Bộ đếm và giới hạn delivery phụ thuộc cấu hình/phiên bản RabbitMQ; trong RabbitMQ 4.x quorum queue có giới hạn delivery mặc định theo tài liệu phiên bản.
- Sau nhiều lần redelivery, message có thể rời queue nguồn **mà consumer lần cuối vẫn đặt requeue=true**.
- Luôn kiểm tra DLQ, policy `delivery-limit` và các headers quan sát được khi dùng quorum queue.

## 5. `requeue=false`: rời queue nguồn, nhưng **chưa chắc đã vào DLQ**

Khi consumer gọi:

```java
channel.basicReject(deliveryTag, false);
// hoặc:
channel.basicNack(deliveryTag, false, false);
```

broker **không đưa message trở lại queue nguồn**. Hướng xử lý phụ thuộc queue đó có được cấu hình **dead-letter exchange (DLX)** hay không.

### 5.1. Không cấu hình DLX: message có thể bị discard

Giả sử `billing.orders.q` không có `x-dead-letter-exchange`/policy DLX:

```mermaid
flowchart LR
    C["Billing Consumer"] -->|"basic.nack<br/>requeue=false"| Q["billing.orders.q"]
    Q -->|"không có DLX"| LOST["Message bị loại bỏ<br/>không còn ở queue"]
```

Không có cơ chế RabbitMQ mặc định tự sinh ra queue tên `billing.orders.dlq`. **`requeue=false` không có nghĩa “luôn chuyển tới DLQ”**. Nếu chưa thiết kế đường dead-letter, message có thể bị mất khỏi luồng xử lý.

Đây là lỗi nghiêm trọng khi dùng code:

```java
catch (Exception e) {
    channel.basicNack(tag, false, false);
}
```

và cho rằng “RabbitMQ sẽ tự giữ mọi lỗi để xử lý sau”.

### 5.2. Có DLX nhưng không route tới queue nào: vẫn có thể mất

Giả sử queue nguồn có DLX là `billing.dead.exchange`, nhưng:

- DLX không tồn tại khi broker cần dead-letter.
- DLX tồn tại nhưng **không có binding phù hợp**.
- Routing key của message khi dead-letter không match queue đích.
- Queue đích bị xóa, không sẵn sàng hoặc gặp vấn đề lưu trữ.
- Quyền và điều kiện hạ tầng không đáp ứng yêu cầu cấu hình/vận hành.

Khi đó **không được giả định** rằng message đã được lưu an toàn. RabbitMQ có thể không route hoặc drop message trong quá trình dead-letter theo ngữ nghĩa/cấu hình hiện tại.

**Tính bền vững của DLX không tự biến dead-letter thành một giao dịch chuyển queue nguyên tử có bảo đảm.** Với quorum queue, RabbitMQ có cơ chế at-least-once dead-lettering khi bật cấu hình và thỏa điều kiện tiên quyết; không áp dụng mặc nhiên cho tất cả queue.

### 5.3. Có DLX và binding đúng: message đi qua exchange rồi mới tới DLQ

```mermaid
flowchart LR
    C["Billing Consumer"] -->|"nack(tag,false,false)"| Q["Queue nguồn<br/>billing.orders.q"]
    Q -->|"dead-letter publish"| X["DLX: billing.dead.exchange<br/>direct"]
    X -->|"binding key=billing.failed"| DLQ["DLQ<br/>billing.orders.dlq"]
    DLQ --> OPS["Error handler / triage"]
```

Ở đây:

1. Consumer **không gửi trực tiếp** vào `billing.orders.dlq`.
2. Broker lấy message khỏi quá trình xử lý bình thường của queue nguồn và **publish nội bộ tới DLX**.
3. DLX thực hiện routing bằng binding key, giống các exchange khác.
4. Queue đích nhận message nếu routing và điều kiện lưu trữ hợp lệ.

**DLX là exchange, DLQ là queue.** Một DLX có thể route tới một hoặc nhiều queue, tùy loại exchange và bindings. Tên `*.dlq` chỉ là quy ước của hệ thống, không phải phép biến đổi tên tự động của RabbitMQ.

## 6. Dead-letter routing key và metadata sẽ thay đổi ra sao?

Nếu queue nguồn được cấu hình DLX, broker cần biết **routing key** dùng để publish nội bộ tới DLX.

### 6.1. Có và không có `dead-letter-routing-key`

Giả sử publisher gửi message ban đầu với:

```text
exchange = orders.events
routingKey = orders.created
queue = billing.orders.q
```

Khi message bị `nack(requeue=false)`:

| Cấu hình queue nguồn | Publish tới DLX dùng routing key nào? |
| --- | --- |
| Chỉ `x-dead-letter-exchange=billing.dead.exchange` | Thường giữ routing key ban đầu (`orders.created`) |
| Có thêm `x-dead-letter-routing-key=billing.failed` | Dùng routing key mới (`billing.failed`) |

Vì vậy nếu DLX là **direct exchange** mà DLQ chỉ bind bằng `billing.failed`, bạn cần đặt dead-letter routing key tương ứng (hoặc điều chỉnh binding để match key thực tế). Một typo trong routing key có thể làm message dead-letter không vào queue nào.

Với **fanout DLX**, routing key không quyết định binding bằng so khớp chuỗi, nhưng nên ghi nhất quán để người vận hành hiểu luồng. Với topic/direct DLX, phải kiểm tra pattern và key thực tế.

### 6.2. Headers `x-death` và dấu vết lỗi

Message dead-lettered có thể mang metadata do RabbitMQ thêm/cập nhật, chẳng hạn:

- `x-death`: lịch sử dead-letter với thông tin về queue, reason và số lần liên quan; RabbitMQ có thể tổng hợp các lần theo queue/reason.
- `x-first-death-exchange`, `x-first-death-queue`, `x-first-death-reason`.
- Trong một số phiên bản, có thêm các trường mô tả lần dead-letter gần nhất.

Một số giá trị `reason` thường thấy gồm:

| Reason | Sự kiện dẫn đến dead-letter |
| --- | --- |
| `rejected` | Consumer `basic.reject`/`basic.nack` với `requeue=false` |
| `expired` | Message TTL hết hạn trong queue |
| `maxlen` | Queue vượt giới hạn độ dài |
| `delivery_limit` | Quorum queue đạt delivery limit |

**`x-death` không phải “retryCount chuẩn cho mọi ứng dụng”.** Nó phản ánh các lần dead-letter; message bị `requeue=true` qua đường bình thường **không nhất thiết tạo thêm một entry `x-death`**. Bộ đếm/lần thử còn chịu ảnh hưởng của queue type, RabbitMQ version, chính sách retry và các bước republish do ứng dụng thực hiện.

Không chỉ dựa trên header để chứng minh một external side effect đã hoặc chưa thành công. Cần event ID ổn định và idempotency trong hệ thống nghiệp vụ.

### 6.3. Cần theo dõi vòng lặp dead-letter

Một topology cấu hình sai có thể tạo vòng:

```text
billing.orders.q --DLX--> retry.q --DLX--> billing.orders.q
                       \______________________________/
```

Vòng này có thể là một **retry pattern được thiết kế chủ ý** khi retry queue áp TTL trước khi quay lại queue chính, nhưng nếu không có giới hạn và xử lý poison message, nó có thể kéo dài vô tận. RabbitMQ có cơ chế phát hiện một số vòng dead-letter không có rejection phù hợp và có thể drop để tránh loop; không dùng hành vi đó như chiến lược retry có kiểm soát.

**Retry queue cần giới hạn số lần thử và một DLQ cuối**, không chỉ nối hai exchange/queue thành vòng rồi mong broker tự quyết định khi nào dừng.

## 7. `requeue=true` khác retry có delay và DLQ thế nào?

| Cơ chế | Message đi đâu? | Có delay? | Khi nào dùng? |
| --- | --- | --- | --- |
| `nack(requeue=true)` | Trở lại **queue nguồn** | **Không có delay tự động** | Lỗi tạm thời rất ngắn, số lần thử được kiểm soát ở ứng dụng |
| `nack(requeue=false)` + DLX tới **DLQ** | DLX → queue lỗi cuối | Không bắt buộc | Lỗi vĩnh viễn, cần phân tích/sửa và replay thủ công |
| `nack(requeue=false)` + DLX tới **retry queue** | DLX → retry queue | Chỉ có delay nếu thiết kế TTL/scheduler/plugin phù hợp | Lỗi tạm thời, retry với backoff |
| Consumer tự republish vào retry exchange rồi ACK nguồn | Retry exchange → retry queue | Theo chiến lược retry | Khi cần điều khiển delay/attempts bằng code |
| Channel/connection mất khi Unacked | Broker đưa message lại queue nguồn | Không phải delay có chủ đích | Phục hồi sau crash/network failure |

### 7.1. Một mẫu retry dùng queue TTL

Ví dụ ý tưởng:

```mermaid
flowchart LR
    MAIN["billing.orders.q<br/>consumer"] -->|"nack false"| DX["billing.retry.exchange"]
    DX --> RQ["billing.retry.5s.q<br/>message TTL 5s"]
    RQ -->|"hết TTL, dead-letter"| BACK["orders.events"]
    BACK -->|"orders.created"| MAIN
    MAIN -->|"sau số lần thử tối đa<br/>chuyển vào DLQ"| DLQ["billing.orders.dlq"]
```

**Sơ đồ chỉ là thiết kế logic:** Để chạy được, phải cấu hình thực tế DLX/routing key cho từng queue, loại exchange và các bindings. Không có cờ `requeue=false` nào tự tạo “5s”.

Có một đánh đổi lớn: **consumer gửi `nack(requeue=false)` không truyền được “đây là lần thứ 1 hay lần thứ 4” tới broker chỉ qua tham số nack**. Nếu muốn số lần thử khác nhau có backoff khác nhau, thường cần nhiều retry tiers, retry metadata trong ứng dụng, hoặc một scheduler/sự kiện được republish có kiểm soát.

### 7.2. ACK nguồn sau republish có rủi ro trùng

Một cách retry khác là:

1. Consumer đang giữ original message Unacked.
2. Publisher trong ứng dụng gửi **bản retry** vào exchange/queue khác.
3. Đợi publisher confirm và xử lý mandatory returns cho bản retry.
4. Khi biết bản retry đã được nhận theo hợp đồng, ACK original message.

Nếu ứng dụng crash **sau khi publish retry nhưng trước khi ACK original**, broker có thể giao lại original → **hai bản** tồn tại. Cần idempotency theo `eventId`. Nếu ACK original **trước** khi publish retry được bảo đảm, có nguy cơ mất cả hai. Vì thế không có phép chuyển message giữa queue hoàn toàn nguyên tử chỉ bằng thứ tự hai lệnh đó.

### 7.3. Chiến lược chọn trong production

- **Transient failure rất ngắn:** Có thể requeue, nhưng dùng circuit breaker/rate limit và giới hạn số lần xử lý lại.
- **Transient failure cần chờ:** Ưu tiên đường retry có delay/scheduler hoặc cơ chế tạm dừng consumer phù hợp.
- **Permanent failure:** `requeue=false` tới DLQ đã xác minh cấu hình, hoặc lưu lỗi bền vững vào nơi kiểm toán.
- **Mất phụ thuộc downstream trên diện rộng:** Giảm concurrency/consumer count, tạo backpressure thay vì requeue toàn bộ ngay lập tức.
- **Không chắc nghiệp vụ đã commit:** Dùng idempotency, không suy đoán từ redelivery.

## 8. Java client: lab có thể tự kiểm chứng ba kết quả

Lab sau tạo một bộ tài nguyên **chỉ dành cho thử nghiệm** với tên ngẫu nhiên, tránh đụng queue production. Trong cùng một connection và channel:

1. Publish message vào queue nguồn qua **default exchange**.
2. Lấy bằng `basicGet(..., false)` rồi `basicReject(..., true)`: message có thể lấy lại từ queue nguồn.
3. Lấy lại, `basicNack(..., false, false)`: message được route qua DLX tới DLQ.
4. Tạo thêm queue **không có DLX**, từ chối với `requeue=false`: message không còn trong queue đó.

Đây là thí nghiệm về ACK/NACK, không khuyến nghị dùng `basic.get` trong worker chạy liên tục. Với workload production, ưu tiên `basic.consume`/`@RabbitListener`.

### 8.1. Maven dependency

Trong dự án Java 17+ sử dụng RabbitMQ Java client:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Phiên bản trên chỉ là ví dụ; hãy chọn bản tương thích với dự án và chính sách bảo mật dependency.

### 8.2. Chương trình Java hoàn chỉnh

```java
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

public class NackRoutingLab {

    private static GetResponse waitForMessage(
            Channel channel, String queueName) throws Exception {

        // Chỉ thăm dò hữu hạn, tránh busy polling vô tận.
        for (int attempt = 0; attempt < 30; attempt++) {
            GetResponse response = channel.basicGet(queueName, false);
            if (response != null) {
                return response;
            }
            Thread.sleep(100);
        }
        throw new IllegalStateException(
                "No message within lab timeout on " + queueName);
    }

    private static byte[] bytes(String message) {
        return message.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Lab: guest/guest có thể dùng trên loopback nếu broker cho phép.
        // Production: cấu hình credentials, vhost và TLS an toàn.

        try (Connection connection = factory.newConnection("nack-lab");
             Channel channel = connection.createChannel()) {

            String suffix = UUID.randomUUID().toString().replace("-", "");
            String dlx = "lab.nack.dlx." + suffix;

            // 1. Chuẩn bị DLX và DLQ trước khi khai báo queue nguồn.
            channel.exchangeDeclare(
                    dlx, BuiltinExchangeType.DIRECT, false);

            String deadQueue = channel.queueDeclare(
                    "", false, true, false, null).getQueue();

            channel.queueBind(deadQueue, dlx, "dead");

            // 2. Queue nguồn: nack(false) sẽ chuyển tới DLX này.
            Map<String, Object> sourceArguments = new HashMap<>();
            sourceArguments.put("x-dead-letter-exchange", dlx);
            sourceArguments.put("x-dead-letter-routing-key", "dead");

            String sourceQueue = channel.queueDeclare(
                    "", false, true, false, sourceArguments).getQueue();

            channel.confirmSelect();

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId("evt-" + suffix)
                            .contentType("text/plain")
                            .build();

            // 3. Publish qua default exchange: routing key = tên queue.
            channel.basicPublish(
                    "", sourceQueue, true, props, bytes("order-1001"));
            channel.waitForConfirmsOrDie(5_000);

            // 4. Nhận rồi REQUEUE: message trở lại queue nguồn.
            GetResponse first = waitForMessage(channel, sourceQueue);

            System.out.println("First delivery = "
                    + new String(first.getBody(), StandardCharsets.UTF_8));

            channel.basicReject(
                    first.getEnvelope().getDeliveryTag(), true);

            // Một lần get khác có thể nhận message này lần nữa.
            GetResponse second = waitForMessage(channel, sourceQueue);

            System.out.println("Requeued delivery = "
                    + new String(second.getBody(), StandardCharsets.UTF_8));
            System.out.println("redelivered = "
                    + second.getEnvelope().isRedeliver());

            // 5. KHÔNG REQUEUE: chuyển message qua DLX.
            channel.basicNack(
                    second.getEnvelope().getDeliveryTag(),
                    false, // multiple=false: một delivery
                    false  // requeue=false: dead-letter nếu có DLX
            );

            GetResponse dead = waitForMessage(channel, deadQueue);
            System.out.println("DLQ received = "
                    + new String(dead.getBody(), StandardCharsets.UTF_8));

            Map<String, Object> headers = dead.getProps().getHeaders();
            if (headers != null) {
                System.out.println("x-death = " + headers.get("x-death"));
            }
            channel.basicAck(
                    dead.getEnvelope().getDeliveryTag(), false);

            // 6. Queue KHÔNG có DLX, thử requeue=false.
            String noDlxQueue = channel.queueDeclare(
                    "", false, true, false, null).getQueue();

            channel.basicPublish(
                    "", noDlxQueue, true, props, bytes("discard-demo"));
            channel.waitForConfirmsOrDie(5_000);

            GetResponse toDiscard =
                    waitForMessage(channel, noDlxQueue);

            channel.basicReject(
                    toDiscard.getEnvelope().getDeliveryTag(), false);

            System.out.println("No-DLX queue empty after reject? "
                    + (channel.basicGet(noDlxQueue, false) == null));

            // 7. Dọn đúng tài nguyên do lab tạo.
            channel.queueDelete(sourceQueue);
            channel.queueDelete(deadQueue);
            channel.queueDelete(noDlxQueue);
            channel.exchangeDelete(dlx);
        }
    }
}
```

**Kết quả dự kiến** (tên queue và UUID thay đổi; log của broker có thể có độ trễ):

```text
First delivery = order-1001
Requeued delivery = order-1001
redelivered = true
DLQ received = order-1001
x-death = ...
No-DLX queue empty after reject? true
```

**Vì sao lab sử dụng queue exclusive, non-durable và server-named?** Để tránh tồn tại dữ liệu demo sau khi connection kết thúc. Không áp dụng loại queue này cho event đơn hàng thật cần lưu bền vững.

**Vì sao có publisher confirm?** Để thí nghiệm biết broker đã xử lý publish ban đầu trước khi thử get. **Publisher confirm không thay consumer ACK**, và với queue non-durable trong lab nó cũng không biến message thành persistent.

**Vì sao dùng `basic.get`?** Để mô tả lần lượt từng trạng thái bằng một tiến trình. RabbitMQ khuyến nghị `basic.consume` cho worker liên tục vì `basic.get` đòi request–response mỗi lần lấy; QoS prefetch cũng không áp dụng cho `basic.get`.

### 8.3. Nếu lab không ra kết quả mong đợi

- Nếu get trả `null`, kiểm tra connection/vhost, queue đã được khai báo, publish và routing key; dùng polling hữu hạn như mẫu.
- Nếu không thấy message trong DLQ, kiểm tra **DLX name**, binding key `dead`, cờ `requeue=false` và nguồn có cấu hình `x-dead-letter-exchange`/`x-dead-letter-routing-key` hay không.
- Nếu broker báo `RESOURCE_LOCKED`, bảo đảm không truy cập exclusive queue từ connection thứ hai.
- Nếu broker báo `PRECONDITION_FAILED`, có thể bạn đã redeclare cùng tên với thuộc tính không tương thích hoặc ACK sai tag/channel.
- Nếu nhận lại message nhưng cờ redelivered khác mong đợi, kiểm tra loại queue, số lần xử lý và các lần get; đừng dùng cờ redelivered làm nguồn sự thật nghiệp vụ.
- Nếu lab bị dừng trước bước cleanup, exclusive queues sẽ bị xóa khi connection sở hữu kết thúc; exchange `lab.nack.dlx.<uuid>` có thể tồn tại đến khi bị quản trị viên xóa nếu app crash trước `exchangeDelete`. Chỉ xóa **đúng tên tài nguyên lab** sau khi đối chiếu.

## 9. Java consumer lâu dài: phân loại lỗi rồi quyết định ACK/NACK

Trong production, consumer thường dùng `basic.consume` thay vì `basic.get`. Ví dụ sau minh họa phân loại lỗi:

- Xử lý **thành công hoặc duplicate đã xử lý** → ACK.
- Lỗi **vĩnh viễn** (payload sai schema/vi phạm quy tắc nghiệp vụ không thể phục hồi tự động) → NACK `requeue=false`, với DLX/queue lỗi đã được cấu hình.
- Lỗi **tạm thời** → tùy chiến lược: có thể requeue tạm một lần, hoặc dùng retry có delay (thường phù hợp hơn nếu lỗi kéo dài).

### 9.1. Ví dụ callback Java

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class BillingConsumerExample {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        Connection connection = factory.newConnection("billing-consumer");
        Channel channel = connection.createChannel();

        // Giả định queue tồn tại, owner đã cấu hình DLX/DLQ.
        channel.basicQos(10);

        channel.basicConsume(
                "billing.orders.q",
                false, // manual acknowledgement
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();

                    try {
                        String payload = new String(
                                delivery.getBody(), StandardCharsets.UTF_8);

                        // Thực tế: validate, idempotency, commit DB.
                        if (!payload.startsWith("order-")) {
                            throw new IllegalArgumentException("Bad payload");
                        }

                        System.out.println("Processed " + payload);
                        channel.basicAck(tag, false);

                    } catch (IllegalArgumentException permanent) {
                        // Giả định DLX đã được cấu hình đúng.
                        channel.basicNack(tag, false, false);

                    } catch (Exception temporaryOrUnknown) {
                        // Chỉ là lựa chọn tối giản để minh họa:
                        // requeue ngay có thể gây redelivery loop.
                        channel.basicNack(tag, false, true);
                    }
                },
                consumerTag -> {
                    System.out.println("Consumer cancelled: " + consumerTag);
                }
        );

        System.out.println("Billing consumer started");
        // Production: quản lý lifecycle và graceful shutdown ở service host.
    }
}
```

**Không copy nguyên logic `catch(Exception) → requeue=true` vào production**. Lỗi tạm thời cần có retry budget, backoff/circuit breaker và quan sát; lỗi không xác định có thể xảy ra **sau khi DB đã commit**, vì vậy phải xử lý idempotent.

### 9.2. ACK sau khi commit, không phải chỉ sau khi parse

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Billing Consumer
    participant DB as Database
    R-->>C: Deliver order.created (tag=31)
    C->>DB: Commit hóa đơn + eventId đã xử lý
    DB-->>C: Thành công
    C->>R: basic.ack(31)
    Note over C,R: Nếu mất connection trước ACK,<br/>broker có thể redeliver
```

Nếu consumer ACK **trước** khi DB commit và DB sau đó lỗi, message có thể đã mất khỏi queue. Nếu DB commit trước rồi ACK bị mất trên mạng, message có thể được giao lại. Do vậy **idempotency** với event ID/unique constraint là thiết kế bắt buộc cho nghiệp vụ quan trọng.

### 9.3. Không dùng ACK/NACK `multiple=true` khi xử lý song song

Giả sử channel đã giao tags 10, 11 và 12 cho ba business threads. Task của tag 12 hoàn thành trước:

```text
basicAck(12, true)
    → có thể ACK cả 10, 11, 12 mặc dù 10 và 11 chưa xong.

basicNack(12, true, false)
    → có thể từ chối cả 10, 11, 12 và dead-letter cả batch.

basicAck(12, false)
    → chỉ ACK tag 12.
```

Khi có nhiều worker async, dùng **`multiple=false`** và ACK/NACK trên **chính channel đã nhận**, kể cả khi ứng dụng chuyển xử lý sang executor khác. Cần quản lý channel lifetime và shutdown để task không ACK nhầm channel mới sau reconnect.

## 10. Spring AMQP: exception nào tạo `requeue=true/false`?

Với Spring AMQP, nhiều ứng dụng không gọi `basicNack` trực tiếp. Thay vào đó, listener ném exception, rồi **listener container** quyết định ACK/NACK theo `acknowledgeMode`, `defaultRequeueRejected`, retry interceptor và loại exception.

### 10.1. `AcknowledgeMode.AUTO` của Spring không phải AMQP auto-ack

Trong Spring `AcknowledgeMode.AUTO`, container thường:

1. Nhận message bằng cơ chế có ACK.
2. Gọi listener.
3. **ACK khi listener xử lý thành công** theo cấu hình.
4. Khi listener ném exception, container từ chối message với cờ requeue tùy cấu hình/loại exception.

Điều này khác `AcknowledgeMode.NONE` (tương đương noAck/automatic acknowledgements ở broker), nơi không có delivery Unacked để ứng dụng NACK.

### 10.2. Cấu hình mặc định requeue khi lỗi

Ví dụ Spring Boot với `SimpleMessageListenerContainer`:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

Với `default-requeue-rejected=false`, message bị listener exception có thể được container reject/nack **không requeue**, đưa sang DLX nếu cấu hình. Giá trị mặc định thông thường của Spring listener container là **true**; vì vậy nếu không thay đổi và listener luôn ném lỗi, một message có thể được requeue liên tục.

**Cảnh báo:** Cấu hình Boot khác nhau giữa `simple` và `direct` container. Khi dùng DMLC, đặt thuộc tính trong nhánh `spring.rabbitmq.listener.direct` theo phiên bản Boot tương ứng; đừng giả định một cấu hình `simple` ảnh hưởng mọi container.

### 10.3. Ép chọn hành vi theo loại exception

Spring AMQP hỗ trợ:

- `AmqpRejectAndDontRequeueException`: yêu cầu từ chối **không requeue**, kể cả khi mặc định container cho requeue.
- `ImmediateRequeueAmqpException`: yêu cầu **requeue ngay**, kể cả khi mặc định container không requeue.

Ví dụ:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.ImmediateRequeueAmqpException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(queues = "billing.orders.q")
    public void receive(String payload) {

        try {
            // Phương thức service cần validate, idempotency,
            // xử lý và commit transaction thật.
            processBilling(payload);

        } catch (InvalidBusinessEventException permanent) {
            throw new AmqpRejectAndDontRequeueException(
                    "Cannot process event; send to DLX if configured",
                    permanent);

        } catch (TemporaryDownstreamException temporary) {
            // Chỉ minh họa requeue ngay, không có backoff.
            throw new ImmediateRequeueAmqpException(
                    "Downstream temporarily unavailable",
                    temporary);
        }
    }

    private void processBilling(String payload) {
        // Mã nghiệp vụ thực tế.
    }

    private static class InvalidBusinessEventException
            extends RuntimeException { }

    private static class TemporaryDownstreamException
            extends RuntimeException { }
}
```

**Đây là ví dụ về quyền quyết định requeue, không phải retry policy production.** Một `ImmediateRequeueAmqpException` lặp lại liên tục có thể gây requeue loop. Với lỗi tạm thời thực tế, cân nhắc retry interceptor có giới hạn, recoverer, DLX retry queue hoặc scheduler.

### 10.4. Manual ACK trong Spring

Khi cần quyết định ACK/NACK trực tiếp theo kết quả nghiệp vụ, bạn có thể cấu hình `MANUAL`:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

public class BillingManualAckListener {

    @RabbitListener(
            queues = "billing.orders.q",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            String payload = new String(
                    message.getBody(),
                    java.nio.charset.StandardCharsets.UTF_8);

            // Validate, idempotency, commit.
            System.out.println("Handled " + payload);

            channel.basicAck(tag, false);

        } catch (IllegalArgumentException permanent) {
            channel.basicNack(tag, false, false);

        } catch (Exception temporary) {
            // Chỉ ví dụ: không tự có delay/backoff.
            channel.basicNack(tag, false, true);
        }
    }
}
```

**Lưu ý:** Nếu dùng `MANUAL`, ứng dụng chịu trách nhiệm ACK/NACK đúng một lần và tránh để exception chưa xử lý thoát ra sau khi đã ACK/NACK theo cách khiến container có hành vi không mong muốn. Kết hợp transaction và listener error handler cần được thiết kế, thử nghiệm cụ thể.

### 10.5. Spring Retry, recoverer và poison message

Một mô hình có ý nghĩa hơn cho lỗi tạm thời là:

1. Spring retry interceptor thử lại trong phạm vi **có giới hạn** (có thể có backoff).
2. Nếu vẫn thất bại, **recoverer** ghi nhận lỗi hoặc phát exception phù hợp.
3. Container từ chối với `requeue=false` để message đi DLX/DLQ khi có cấu hình.
4. Hệ thống cảnh báo, phân loại và replay sau khi khắc phục.

Các khái niệm `stateless`/`stateful retry`, transaction và recoverer có ảnh hưởng tới kết quả; đọc tài liệu Spring AMQP tương ứng và kiểm thử tích hợp trước khi áp dụng. Không mặc định rằng cấu hình `retry.enabled=true` nào cũng tự tạo DLQ.

## 11. Cấu hình DLX/DLQ: cần **exchange, queue và binding**

### 11.1. Topology mẫu cho Billing

```text
Exchange nguồn:
  orders.events                (topic)

Queue nghiệp vụ:
  billing.orders.q             (durable)
  binding: orders.events + orders.created

Dead-letter exchange:
  billing.dead.exchange        (direct)

Dead-letter queue:
  billing.orders.dlq           (durable)
  binding: billing.dead.exchange + billing.failed

Queue nguồn:
  DLX = billing.dead.exchange
  dead-letter-routing-key = billing.failed
```

Các bước tạo bằng RabbitMQ Java client (mảnh mã trên `channel` đã mở):

```java
channel.exchangeDeclare(
        "orders.events", "topic", true);
channel.exchangeDeclare(
        "billing.dead.exchange", "direct", true);

channel.queueDeclare(
        "billing.orders.dlq", true, false, false, null);
channel.queueBind(
        "billing.orders.dlq",
        "billing.dead.exchange",
        "billing.failed");

channel.queueDeclare(
        "billing.orders.q", true, false, false, null);
channel.queueBind(
        "billing.orders.q",
        "orders.events",
        "orders.created");
```

**Chưa đủ:** Những lệnh trên mới tạo queue/route. Bạn còn cần đặt **DLX trên queue nguồn**; nên dùng policy nếu tổ chức cho phép.

### 11.2. Ưu tiên policy cho DLX khi phù hợp

RabbitMQ khuyến nghị cấu hình DLX qua **policy** để không phải hardcode `x-arguments` trong code của mọi ứng dụng. Ví dụ do tài khoản quản trị chạy (đã tạo DLX/DLQ/binding):

```bash
rabbitmqctl set_policy -p / \
  BILLING_DLX '^billing\.orders\.q$' \
  '{"dead-letter-exchange":"billing.dead.exchange","dead-letter-routing-key":"billing.failed"}' \
  --apply-to queues
```

**Phân biệt khóa cấu hình:**

- Trong **queue declaration arguments**: `x-dead-letter-exchange` và `x-dead-letter-routing-key`.
- Trong **policy definition**: `dead-letter-exchange` và `dead-letter-routing-key`.

Khi client đã truyền `x-arguments` cùng mục đích, chúng thường có ưu tiên so với user policy; vì vậy hãy chọn **một nguồn sự thật** và kiểm tra policy thực sự có hiệu lực.

Nếu cần khai báo trực tiếp trong Java (ví dụ lab):

```java
Map<String, Object> args = new HashMap<>();
args.put("x-dead-letter-exchange", "billing.dead.exchange");
args.put("x-dead-letter-routing-key", "billing.failed");

channel.queueDeclare(
        "billing.orders.q", true, false, false, args);
```

Đoạn code này **không phải lệnh ALTER** để sửa một queue hiện hữu đã khai báo bằng arguments không tương thích; RabbitMQ có thể trả `PRECONDITION_FAILED` khi redeclare. Trong production, áp policy/migration có kiểm soát thay vì thay đổi arguments tùy ý.

### 11.3. Quyền truy cập khi khai báo DLX

Khi khai báo queue có DLX, RabbitMQ kiểm tra quyền tương ứng, gồm **read trên queue nguồn** và **write trên DLX** tại thời điểm khai báo, ngoài quyền configure cần thiết cho queue. Vì vậy tài khoản dùng để provision topology có thể cần nhiều quyền hơn **runtime consumer chỉ đọc queue**.

Không cấp quyền `configure=.*` cho mọi consumer để xử lý `requeue=false`. Tách provisioner quản lý topology khỏi runtime user khi phù hợp.

## 12. Quorum queue: delivery limit và at-least-once dead-lettering

Trong RabbitMQ, **quorum queue** giúp nhân bản dữ liệu bằng cơ chế quorum và có đặc tính khác classic queue. Đối với requeue:

1. Nhiều lần delivery/redelivery có thể làm message chạm **delivery limit**.
2. Message vượt limit có thể bị **dead-letter hoặc discard** theo cấu hình, dù consumer trước đó yêu cầu requeue.
3. Quorum queue hỗ trợ cơ chế **at-least-once dead-lettering** theo cấu hình riêng, nhằm tăng độ tin cậy khi chuyển message tới queue đích.
4. Chế độ at-least-once có điều kiện về dead-letter strategy, overflow behavior, feature/version và tài nguyên; **không mặc định bật** chỉ bằng cách chọn queue type quorum.
5. Nếu queue đích DLX không sẵn sàng, việc giữ message/chuyển message phụ thuộc chiến lược; có thể ảnh hưởng giới hạn tải và tài nguyên.

### 12.1. Phân biệt bảo đảm của đường chuyển

| Thành phần | Điều nó bảo đảm hoặc không bảo đảm |
| --- | --- |
| Durable source queue | Giữ định nghĩa queue; độ bền message còn phụ thuộc loại queue, persistence và broker |
| `requeue=true` | Yêu cầu đưa message lại **source queue**, không phải lưu vô hạn |
| `requeue=false` + DLX | Yêu cầu dead-letter theo cấu hình, **không tự bảo đảm** đích nhận thành công |
| Quorum delivery limit | Có thể chặn vòng redelivery vô hạn bằng dead-letter/discard |
| Quorum at-least-once dead-lettering (khi cấu hình đúng) | Nâng độ tin cậy chuyển message; cần tài nguyên và điều kiện vận hành |
| Consumer ACK | Xác nhận một delivery đã xử lý; không xác nhận publisher hoặc hệ thống downstream khác |
| Publisher confirms | Xác nhận publish theo cơ chế confirms; không thay consumer ACK |

Không lấy cấu hình default của một bản RabbitMQ cụ thể để suy ra cho mọi bản khác. Khi triển khai production, đọc policy trên broker và thử nghiệm trực tiếp với phiên bản đang sử dụng.

## 13. Quan sát message đi đâu sau ACK/NACK

### 13.1. Metrics hữu ích

| Metric | Khi requeue=true | Khi requeue=false |
| --- | --- | --- |
| Source `messages_ready` | Có thể tăng khi message được đặt lại | Có thể giảm khi message rời nguồn |
| Source `messages_unacknowledged` | Giảm khi broker xử lý NACK, rồi có thể tăng khi redelivery | Giảm cho delivery bị từ chối |
| Redelivery rate | Có thể tăng khi message được giao lại | Không nhất thiết tăng ở queue nguồn |
| Dead-letter rate / DLQ Ready | Thường không tăng chỉ vì requeue true | Có thể tăng nếu DLX route tới DLQ |
| Consumer count | Không đổi chỉ vì ACK/NACK | Không đổi chỉ vì ACK/NACK |
| `x-death` trên message DLQ | Không nhất thiết đổi | Có thể có reason `rejected` |
| Business success/error | Không tự suy ra từ trạng thái queue | Cần ứng dụng ghi log/metrics riêng |

Metrics có thể biến đổi rất nhanh; quan sát `messages_ready` tăng rồi giảm ngay không có nghĩa broker đã “mất” message. Một consumer khác có thể lấy delivery vừa được requeue.

### 13.2. CLI kiểm tra trong lab

Với quyền quản trị broker:

```bash
# Quan sát queue nguồn và DLQ.
rabbitmqctl list_queues -p / \
  name type durable messages_ready messages_unacknowledged consumers

# Kiểm tra exchange/binding phục vụ dead-letter.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key

# Xem policy áp dụng trong vhost.
rabbitmqctl list_policies -p /
```

Trong RabbitMQ Management UI, xem **Queues and Streams**, **Exchanges**, **Bindings**, **Policies** và các rates tương ứng. Tùy phiên bản, trường CLI/metrics có thể khác nhau; nếu lệnh báo field không tồn tại, kiểm tra trợ giúp của broker thực tế.

### 13.3. Log và traces nên ghi gì?

Khi consumer từ chối message, nên log có cấu trúc:

```text
eventId=evt-1001
queue=billing.orders.q
decision=NACK
requeue=false
errorClass=PermanentSchemaError
consumerInstance=billing-2
deliveryTag=53     # chỉ để chẩn đoán trong channel hiện tại
redelivered=true
dlxExpected=billing.dead.exchange
```

Tránh log toàn bộ payload chứa PII/secret. Log **kỳ vọng** dead-letter không chứng minh DLQ đã nhận; cần queue metrics/trace/consumer ở đích.

## 14. Quy trình chẩn đoán khi message “biến mất”

Khi một message đã được consumer NACK và không còn thấy ở queue nguồn, hãy hỏi theo thứ tự:

1. Consumer đã gửi `basicAck`, `basicReject` hay `basicNack`? Các cờ `multiple` và `requeue` là gì?
2. Message đã nhận bằng **manual ack** hay `autoAck=true`? Có ACK/NACK sai tag/channel không?
3. Nếu `requeue=true`, message có thể đã được consumer khác lấy ngay? Metrics Ready/Unacked và redelivery ra sao?
4. Nếu source là quorum queue, `delivery-limit` có thể đã đẩy message sang DLX hoặc discard chưa?
5. Nếu `requeue=false`, queue **có DLX hiệu lực** hay không?
6. DLX có tồn tại, đúng vhost, đúng loại exchange và routing key không?
7. DLQ có binding khớp và đang sẵn sàng không? Có TTL/max-length/consumer xử lý DLQ không?
8. Có retry queue/TTL làm message di chuyển tiếp không?
9. Có thay đổi policy, đổi queue name hoặc deployment mới làm topology drift không?
10. Có lỗi mạng/failover khiến delivery bị requeued tự động và được xử lý ở instance khác không?

### Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `nack(requeue=true)` nhưng queue Ready luôn 0 | Message được giao ngay cho consumer khác, hoặc đã chuyển sang Unacked | Xem redelivery, Unacked, consumer rate |
| Consumer nhận cùng message liên tục | Requeue loop, lỗi xử lý không được phân loại | Backoff/retry budget, circuit breaker, DLQ |
| `nack(requeue=false)` nhưng DLQ không có message | Không cấu hình DLX, DLX không route, queue đích lỗi | Kiểm tra policy, DLX, binding/routing key |
| `x-death` không tăng sau mỗi lần `requeue=true` | Requeue thông thường không đồng nghĩa dead-letter | Không dùng x-death làm bộ đếm general retry |
| Consumer đặt requeue true nhưng message chuyển DLQ | Quorum delivery limit hoặc luồng khác tác động | Xem queue type, delivery-limit, x-death reason |
| `PRECONDITION_FAILED: unknown delivery tag` | ACK/NACK sai channel, tag cũ hoặc trùng | Giữ channel sở hữu delivery, chỉ ACK/NACK một lần |
| Auto ack listener lỗi nhưng không thấy requeue | Consumer đã dùng automatic acknowledgement | Dùng manual ack/Spring AUTO khi cần |
| Spring listener lỗi rồi requeue mãi | `defaultRequeueRejected=true` hoặc ImmediateRequeue exception | Cấu hình có chủ đích, retry giới hạn |
| DLQ chứa message nhưng không biết nguyên nhân | Thiếu event ID/quan sát, header bị thay đổi qua republish | Ghi reason, event ID và trace; kiểm tra x-death |
| Đã sửa binding mà message vẫn đi sai | Policy/queue arguments còn cũ, vhost sai | So actual topology và desired state |
| Requeue true gây tăng CPU và network | Consumer lặp lỗi nóng; nhiều replica cùng thất bại | Giảm concurrency, tạm dừng, backoff và sửa downstream |
| DLX queue backlog làm broker thiếu đĩa | Không có capacity/retention hoặc xử lý DLQ | Giám sát, quota, owner và quy trình drain |

## 15. Bài tập tình huống có đáp án

**Câu 1.** Billing nhận message từ `billing.orders.q` và gọi `basicNack(tag, false, true)`. Không có DLX. Message đi đâu?

**Đáp án:** Được yêu cầu **requeue vào chính `billing.orders.q`**. Không cần DLX cho nhánh này; message có thể được giao lại cho cùng hoặc consumer khác khi broker có điều kiện.

**Câu 2.** Billing gọi `basicNack(tag, false, false)` và queue không có DLX. Có tự xuất hiện queue tên `billing.orders.dlq` không?

**Đáp án:** **Không.** Không có DLX, message bị từ chối không requeue có thể bị discard; RabbitMQ không tự tạo DLQ.

**Câu 3.** Queue có DLX là `billing.dead.exchange` (direct), DLQ bind bằng `billing.failed`, nhưng dead-letter publish giữ routing key ban đầu `orders.created`. DLQ có chắc nhận không?

**Đáp án:** Không. Direct exchange so khớp chính xác; cần binding cho `orders.created` hoặc cấu hình `dead-letter-routing-key=billing.failed`.

**Câu 4.** Có hai consumer A và B cùng consume một queue. A nack requeue true. Có chắc A nhận lại message trước B không?

**Đáp án:** Không. Broker có thể giao lại cho consumer đang có credit/khả năng nhận, bao gồm B.

**Câu 5.** Worker xử lý payload không hợp lệ rồi gọi `nack(requeue=true)`, nhận lại tức thì và lỗi tiếp. Hệ quả?

**Đáp án:** Requeue/redelivery loop. Cần phân loại lỗi vĩnh viễn và đưa qua DLQ hoặc lưu trạng thái lỗi, không retry nóng vô hạn.

**Câu 6.** `basicReject(tag, false)` và `basicNack(tag, false, false)` khác nhau về đích đi cơ bản không?

**Đáp án:** Không, với **một delivery** cả hai đều từ chối không requeue. `basicNack` còn có `multiple` để xử lý nhiều delivery.

**Câu 7.** Một consumer dùng `autoAck=true` nhưng khi parse JSON lỗi, nó gọi `basicNack` với delivery tag nhận được. Đây có phải cách phục hồi đúng?

**Đáp án:** Không. Automatic acknowledgement không để delivery Unacked như manual ack; NACK tag không hợp lệ có thể gây channel error. Dùng manual ack hoặc Spring listener ack mode phù hợp.

**Câu 8.** Consumer NACK `requeue=false`. DLX route tới retry queue có TTL 5 giây, rồi message quay về queue nguồn. Có phải bản thân NACK đã chờ 5 giây?

**Đáp án:** Không. Delay là do retry queue/TTL và topology dead-letter được thiết kế; cờ `requeue=false` chỉ yêu cầu không đưa lại queue nguồn ngay.

**Câu 9.** Quorum queue có delivery limit. Consumer liên tục NACK requeue true. Message có tồn tại mãi trong queue không?

**Đáp án:** Không nhất thiết. Khi đạt delivery limit, RabbitMQ có thể dead-letter/discard theo cấu hình quorum queue.

**Câu 10.** Consumer commit DB thành công nhưng network mất trước ACK. Broker có thể redeliver message không?

**Đáp án:** Có. Các delivery chưa ack khi connection/channel mất có thể được requeue; ứng dụng phải idempotent.

**Câu 11.** Worker xử lý song song tags 21, 22, 23. Tag 23 lỗi vĩnh viễn, còn 21 và 22 đang chạy. Có nên gọi `basicNack(23, true, false)`?

**Đáp án:** Không. `multiple=true` có thể từ chối cả 21, 22, 23 dù hai task kia chưa xử lý xong. Chỉ NACK tag 23 với `multiple=false`.

**Câu 12.** Message đã đi từ queue nguồn tới DLQ và có `x-death reason=rejected`. Có thể kết luận publisher chưa từng nhận confirm không?

**Đáp án:** Không. Publisher confirm là xác nhận publish ban đầu; `rejected` liên quan bước xử lý delivery tại queue về sau.

**Câu 13.** Bạn nhìn thấy `messages_ready=0` ngay sau NACK requeue true. Có chắc message đã bị discard không?

**Đáp án:** Không. Message có thể đang ở trạng thái Unacked tại consumer khác vì broker giao lại rất nhanh.

**Câu 14.** Một app muốn thử lại lỗi downstream sau 30 giây, tối đa ba lần, rồi gửi DLQ. Có nên chỉ dùng `nack(requeue=true)` không?

**Đáp án:** Không. Thiết kế retry delay có giới hạn bằng retry queue/scheduler/policy phù hợp, quản lý attempt và DLQ cuối; `requeue=true` không tự cho delay hoặc retry budget.

## 16. Checklist vận hành ACK/NACK an toàn

- **Đã xác định rõ** mình đang dùng AMQP manual ack, Spring AUTO hay broker autoAck?
- **Đã phân loại lỗi** thành thành công, duplicate, transient và permanent trước khi chọn requeue?
- **ACK sau commit** và có idempotency theo event ID/khóa nghiệp vụ?
- **NACK đúng channel/tag**, tránh `multiple=true` khi xử lý song song?
- **`requeue=true` có giới hạn** và không tạo requeue loop khi downstream lỗi kéo dài?
- **`requeue=false` có DLX được cấu hình** và đích có binding hợp lệ nếu không chấp nhận mất message?
- **Phân biệt DLX với DLQ**; không cho rằng NACK tự đưa vào queue lỗi?
- **Đã kiểm tra DLX routing key** và queue đích có thực sự tồn tại trong đúng vhost?
- **Có retry delay đúng nghĩa** khi cần backoff, không dùng NACK như một timer?
- **Có owner cho DLQ, retry và alerting**, có chính sách xử lý message lỗi tồn đọng?
- **Có giới hạn tải/retention/quorum health** cho cả queue nguồn lẫn queue lỗi?
- **Đã hiểu quorum delivery limit**, không hứa requeue vô hạn?
- **Có theo dõi Unacked, redelivery, dead-letter rates** và ứng dụng ghi event ID/decision reason?
- **Đã kiểm thử mất connection, failover, poison message** và tính đúng đắn của idempotency?
- **Có phân quyền phù hợp** cho runtime consumer và provisioner, bảo mật payload DLQ?
- **Có quy trình replay có kiểm soát**, tránh gửi lại hàng loạt trước khi khắc phục nguyên nhân?

## 17. Tổng kết

**`requeue=true` và `requeue=false` là quyết định ở bước consumer từ chối một delivery; chúng không phải hai cách diễn đạt của “retry ngay” và “retry sau”.**

- Với **`requeue=true`**, broker cố đưa message trở lại **queue nguồn** để giao lại; **không có delay tự động**, không bảo đảm cùng consumer, thứ tự tuyệt đối hay số lần thử vô hạn.
- Với **`requeue=false`**, broker **không đưa message lại queue nguồn**. Message được đưa qua **DLX nếu có cấu hình phù hợp**, và chỉ tới **DLQ khi DLX thực sự route tới queue đó**; nếu không, message có thể bị loại bỏ.
- **Channel/connection mất trước ACK** có thể kích hoạt broker tự requeue, không liên quan đến việc consumer cố ý đặt `requeue=true`.
- **Quorum delivery limit** có thể kết thúc vòng giao lại bằng dead-letter/discard.
- Để retry đáng tin cậy, cần **backoff, giới hạn số lần thử, DLQ, observability và idempotent processing**; để chuyển message qua đường khác còn cần chính sách độ bền, publisher confirms/returns nếu republish và kiểm soát tài nguyên.

Khi triển khai RabbitMQ production, hãy nối đúng chuỗi **publisher → exchange → binding → queue → consumer → ACK/NACK → requeue hoặc DLX**, đồng thời phân biệt rõ publisher confirms, consumer acknowledgements, retry/dead-letter, quorum queue và vận hành cụm.

### Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues and Delivery Limit](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Message Listener Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies)
