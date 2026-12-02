# Mô hình bất đồng bộ, hàng đợi và giao tiếp dựa trên sự kiện

## 1. Khi API không thể trả kết quả ngay

Một ứng dụng thương mại điện tử nhận yêu cầu tạo đơn hàng. Sau khi nhận dữ liệu, hệ thống còn phải kiểm tra hàng tồn, giữ hàng, thực hiện thanh toán, phát hành hóa đơn và gửi thông báo. Nếu API cố hoàn thành mọi bước trước khi trả lời HTTP, thời gian chờ có thể dài, một dịch vụ phụ thuộc bị chậm sẽ kéo chậm toàn bộ yêu cầu, và việc thử lại có thể gây thao tác trùng.

**Bất đồng bộ (asynchronous)** cho phép bên gửi và bên xử lý **không nhất thiết chờ nhau hoàn tất công việc trong cùng một lần gọi**. Yêu cầu có thể được tiếp nhận, lưu lại để xử lý và trả kết quả sau qua truy vấn trạng thái, thông báo đẩy, webhook hoặc sự kiện. Đó là một lựa chọn **mô hình tương tác** trong thiết kế API, không phải một kiểu định dạng dữ liệu.

Ví dụ mức khái niệm:

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Order API
    participant Q as Queue
    participant W as Worker
    participant DB as Database
    C->>API: POST /v1/order-requests
    API->>DB: Ghi nhận yêu cầu + trạng thái
    API->>Q: Công bố lệnh xử lý (theo cơ chế tin cậy)
    API-->>C: 202 Accepted + requestId/Location
    Q->>W: Giao message
    W->>DB: Xử lý nghiệp vụ và lưu kết quả
    W-->>Q: Ack sau khi xử lý bền vững
    C->>API: GET /v1/order-requests/{requestId}
    API-->>C: completed / failed / processing
```

Mô hình minh họa trên **chỉ an toàn** khi bước ghi nhận yêu cầu và bước công bố message có cơ chế chống mất dữ liệu giữa chừng, chẳng hạn *transactional outbox*. Việc đặt hai mũi tên cạnh nhau trong sơ đồ không tự làm chúng nguyên tử.

Trong module `INTEGRATION_API_FUNDAMENTALS`, mục tiêu không chỉ là biết dùng một message broker: người thiết kế API phải công bố một **hợp đồng giao tiếp** đủ rõ về thời điểm chấp nhận yêu cầu, kết quả cuối cùng, lỗi, khả năng gửi lặp, thứ tự, bảo mật, hiệu năng và trách nhiệm các bên.

## 2. Phân biệt đồng bộ, bất đồng bộ và dựa trên sự kiện

Ba thuật ngữ thường bị trộn lẫn:

| Khái niệm | Điều cốt lõi | Ví dụ | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Request–response đồng bộ** | Client chờ phản hồi cho thao tác trong cùng cuộc gọi. | `GET /products/42` trả `200` và JSON. | Có thể bị ảnh hưởng bởi latency/timeout của phụ thuộc. |
| **Xử lý tác vụ bất đồng bộ** | Client gửi yêu cầu, nhận mã theo dõi rồi nhận kết quả hoàn tất sau. | `POST /exports` trả `202` và `Location` để tra tiến trình. | `202` không đồng nghĩa “thành công nghiệp vụ”. |
| **Giao tiếp dựa trên sự kiện (event-driven)** | Producer công bố thông tin về một việc đã xảy ra; subscriber phản ứng theo hợp đồng. | `OrderPaid` làm dịch vụ giao vận bắt đầu chuẩn bị. | Event có thể đến muộn, lặp hoặc sai thứ tự tùy hạ tầng. |

Hai chiều phân loại có thể **kết hợp**. Hệ thống có thể dùng HTTP đồng bộ để tiếp nhận lệnh, queue bất đồng bộ để thực hiện và event để thông báo kết quả. Một HTTP endpoint trả `202` không bắt buộc phải sử dụng message broker; ứng dụng có thể dùng job scheduler hoặc database, miễn các cam kết được đáp ứng. Ngược lại, một event consumer có thể gọi HTTP đồng bộ để bổ sung thông tin trong quá trình xử lý.

Điểm phân biệt quan trọng: **bất đồng bộ nói về mối quan hệ thời gian và việc chờ kết quả**; **event-driven nói về việc kích hoạt xử lý khi nhận được thông tin đã xảy ra**. Một hệ thống event-driven thường dùng bất đồng bộ nhưng đây là hai khía cạnh thiết kế khác nhau.

### 2.1. Khi nào dùng mỗi mô hình?

- **Phản hồi nhanh, dữ liệu cần ngay:** đọc thông tin sản phẩm, kiểm tra biểu mẫu đơn giản → request–response thường dễ hiểu.
- **Tác vụ lâu hoặc tốn tài nguyên:** xuất báo cáo, xử lý ảnh, đồng bộ hàng nghìn bản ghi → job bất đồng bộ và API trạng thái.
- **Một sự kiện cần nhiều hệ thống phản ứng độc lập:** thanh toán hoàn tất để kho, hóa đơn, thông báo cập nhật → publish/subscribe.
- **Cần tiếp nhận lưu lượng đột biến:** đệm tác vụ trong queue, worker xử lý theo năng lực, có kiểm soát backlog.

Không nên tự động chuyển mọi API sang bất đồng bộ: người dùng có thể cần xác nhận ngay, độ phức tạp retry/deduplication tăng và **tính nhất quán tức thời khó bảo đảm**.

## 3. Những thành phần cơ bản của hệ thống message

```mermaid
flowchart LR
    P["Producer"] -->|"publish"| B["Broker / Queue / Topic"]
    B -->|"deliver"| W1["Consumer / Worker A"]
    B -->|"deliver"| W2["Consumer / Worker B"]
    W1 --> D[("State / Side effects")]
    W2 --> D
```

- **Producer:** tạo và gửi message đại diện cho yêu cầu hoặc sự kiện. Producer nên tuân theo schema, gắn định danh và chỉ báo công bố thành công khi broker thật sự xác nhận theo mức durability cần thiết.
- **Message:** đơn vị trao đổi gồm payload và metadata như `messageId`, `eventType`, `occurredAt`, `correlationId`, `schemaVersion`. Tên và cấu trúc do contract quy định.
- **Broker:** hạ tầng tiếp nhận, lưu/định tuyến và chuyển giao message. “Queue” hoặc “topic” có ý nghĩa cụ thể tùy sản phẩm; không giả định mọi broker có semantics giống nhau.
- **Consumer/worker:** nhận message, kiểm tra điều kiện, xử lý nghiệp vụ, lưu tác động và xác nhận (`ack`) khi đạt điều kiện an toàn.
- **Dead-letter queue/topic (DLQ):** nơi giữ message không thể xử lý thành công sau chính sách retry hoặc do lỗi cố định, hỗ trợ điều tra và xử lý lại có kiểm soát.

Một broker có thể dùng **push delivery** (đẩy đến consumer) hoặc **pull delivery** (consumer chủ động nhận). Một số broker hỗ trợ message retention và replay bằng offset; broker khác xóa message sau ack hoặc sau thời hạn. Bản chất các cam kết như ack, durability, ordering, redelivery, retention phải lấy từ công nghệ triển khai và cấu hình thực tế.

### 3.1. Queue và pub/sub phục vụ mục đích khác nhau

**Queue với các consumer cạnh tranh** thường hướng đến xử lý mỗi đơn vị công việc bởi một worker thuộc nhóm tại một thời điểm:

```text
Producer -> [Queue: generate-report]
                 |-> Worker A: report 001
                 |-> Worker B: report 002
                 |-> Worker C: report 003
```

Worker A/B/C chia tải. Nếu một worker không ack và broker có chính sách phát lại, message có thể được giao lại cho worker khác; **không có nghĩa mỗi công việc sẽ chỉ chạy một lần**.

**Publish/subscribe (pub/sub)** cho phép nhiều bên nhận cùng một loại sự kiện theo subscription độc lập:

```mermaid
flowchart TB
    O["Order Service: OrderPaid"] --> T["Topic / Event Stream"]
    T --> S1["Inventory Subscriber"]
    T --> S2["Billing Subscriber"]
    T --> S3["Notification Subscriber"]
```

Ở đây, mỗi subscriber có tác động nghiệp vụ riêng. Nếu mỗi dịch vụ có một subscription hoặc consumer group riêng phù hợp cấu hình, cả ba có thể xử lý `OrderPaid`. Nếu cả ba worker cùng nằm trong **một nhóm cạnh tranh**, message thường chỉ được giao cho một thành viên của nhóm đó tại một thời điểm — không đạt fan-out mong muốn.

**Queue**, **topic**, **stream**, **partition** và **consumer group** là những khái niệm liên quan nhưng không phải từ đồng nghĩa. Khi chọn RabbitMQ, Kafka, dịch vụ queue đám mây hay broker khác, cần xác nhận chính xác đường đi message, cách replay và semantics của sản phẩm đã chọn.

## 4. Command, event và notification: khác nhau về ý nghĩa

Một message có thể đại diện cho **yêu cầu thực hiện việc gì** hoặc **thông báo việc đã xảy ra**.

| Loại | Ý nghĩa | Tên ví dụ | Câu hỏi mà consumer đặt ra |
| --- | --- | --- | --- |
| **Command** | Đề nghị một bên có trách nhiệm thực hiện một hành động. | `ReserveInventory` | “Tôi có phải thực hiện lệnh này không; nếu thất bại phản hồi cách nào?” |
| **Event** | Sự kiện nghiệp vụ đã xảy ra theo nhận định của producer. | `InventoryReserved` | “Sự kiện này ảnh hưởng gì đến trạng thái hoặc quy trình của tôi?” |
| **Notification** | Thông báo hoặc tín hiệu để bên khác biết có thay đổi; có thể chứa ít dữ liệu. | `OrderChanged` | “Tôi có cần tải chi tiết trạng thái mới không?” |

`ReserveInventory` là **ý định** và có thể bị từ chối. `InventoryReserved` là **sự kiện kết quả** đã thành công. Không nên đặt tên `InventoryReserved` cho message được phát *trước* khi việc giữ hàng được ghi nhận bền vững.

Thiết kế event tốt:

- Tên mô tả hành động đã xảy ra ở thời quá khứ, ví dụ `OrderPaid`, `InvoiceIssued`.
- Payload có định danh thực thể, định danh sự kiện và dữ liệu cần thiết theo ngữ nghĩa của contract.
- Không buộc consumer biết bảng nội bộ, lớp ORM hoặc trạng thái tạm nội bộ.
- Không gắn consumer cụ thể vào tên event kiểu `SendEmailNow` khi ý định thực sự là thông báo `OrderPaid`.

Event có thể mang dữ liệu đầy đủ để subscriber không phải gọi lại producer (*event-carried state transfer*), hoặc chỉ có ID và yêu cầu subscriber truy vấn (*event notification*). Chọn theo cân bằng giữa độc lập, độ mới dữ liệu, kích thước message, quyền truy cập và nguy cơ dữ liệu nhạy cảm.

## 5. Xây API bất đồng bộ có thể theo dõi kết quả

Giả sử đối tác gửi yêu cầu xuất báo cáo, mất 2–5 phút xử lý. Một hợp đồng HTTP dễ tích hợp có thể là:

**1. Gửi yêu cầu:**

```http
POST /v1/report-jobs HTTP/1.1
Host: reports.example.org
Content-Type: application/json
Idempotency-Key: export-tenant17-20261127-01

{
  "type": "monthly-revenue",
  "month": "2026-10"
}
```

**2. API xác nhận đã chấp nhận, chưa hoàn thành:**

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/report-jobs/JOB-817
Retry-After: 5

{
  "jobId": "JOB-817",
  "status": "queued",
  "statusUrl": "/v1/report-jobs/JOB-817"
}
```

Theo ngữ nghĩa HTTP, `202 Accepted` là **đã tiếp nhận để xử lý** và yêu cầu có thể cuối cùng không được thực hiện. Header `Location` trong ví dụ là quy ước API để trỏ đến tài nguyên trạng thái; `Retry-After` là gợi ý thời gian trước lần yêu cầu tiếp theo, cần công bố ý nghĩa trong hợp đồng (không có nghĩa sẽ xử lý xong trong 5 giây). HTTP không tự bảo đảm một `202` sẽ tạo message bền vững: đó là trách nhiệm triển khai.

**3. Client theo dõi:**

```http
GET /v1/report-jobs/JOB-817 HTTP/1.1
Host: reports.example.org
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "JOB-817",
  "status": "completed",
  "resultUrl": "/v1/report-jobs/JOB-817/result",
  "completedAt": "2026-11-27T09:40:00Z"
}
```

Nếu xử lý thất bại, API trạng thái có thể trả `status: "failed"` cùng mã lỗi nghiệp vụ và khả năng thử lại. **HTTP `200` khi GET job status chỉ nói lần truy vấn thành công**; nó không có nghĩa job thành công. Client phải đọc trường trạng thái.

Một state machine đơn giản:

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> processing
    processing --> completed
    processing --> retrying: lỗi tạm thời
    retrying --> processing: thử lại
    processing --> failed: lỗi không thể phục hồi
    retrying --> failed: hết giới hạn
    queued --> cancelled: hủy theo hợp đồng
    processing --> cancelled: chỉ nếu hỗ trợ an toàn
    completed --> [*]
    failed --> [*]
    cancelled --> [*]
```

Đây là **mẫu trạng thái**, không phải chuẩn bắt buộc. API cần định nghĩa những chuyển đổi hợp lệ, quyền hủy, cách nhận kết quả, thời gian lưu job, thời điểm xóa kết quả và phản hồi khi `jobId` đã hết hạn.

### 5.1. Client nhận kết quả bằng cách nào?

| Cách | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **Polling GET status** | Dễ tích hợp khi client chỉ kết nối outbound HTTP. | Gây request lặp; cần interval, backoff và giới hạn. |
| **Webhook callback** | Producer chủ động thông báo khi có kết quả. | Bên nhận phải có endpoint công khai và kiểm tra chữ ký; cần retry/deduplication. |
| **SSE/WebSocket** | Thích hợp cập nhật giao diện gần thời gian thực. | Quản lý kết nối dài, resume, authentication và mất kết nối. |
| **Message/event subscription** | Phù hợp các backend đã dùng broker; ít phụ thuộc trực tiếp. | Bên nhận cần hạ tầng consumer và quản lý schema/offset. |

Chọn kênh phù hợp năng lực đối tác; không giả định webhook sẽ đến đúng một lần hoặc đến trước khi client tự truy vấn kết quả.

## 6. Delivery semantics: ack không đồng nghĩa xử lý đúng một lần

Ba nhóm khái niệm phổ biến:

| Mức giao nhận | Mô tả đơn giản | Hệ quả đối với consumer |
| --- | --- | --- |
| **At-most-once** | Broker/cơ chế chuyển giao không tự gửi lại message sau một số loại lỗi. | Có thể mất xử lý; thường giảm duplicate. |
| **At-least-once** | Message được thử chuyển giao lại cho đến khi đạt điều kiện ack/chính sách xử lý. | Consumer phải chịu được message lặp; có thể bị duplicate. |
| **Exactly-once** | Một số hệ thống cung cấp bảo đảm xử lý/ghi kết quả đúng một lần trong **phạm vi rất cụ thể**. | Không được mặc định bao phủ database, email, thanh toán hoặc HTTP ngoài broker. |

Ví dụ quan trọng với at-least-once:

```text
1. Broker giao message M-100 cho worker.
2. Worker ghi trạng thái "đã thanh toán" vào database.
3. Worker gặp sự cố trước khi gửi ack.
4. Broker giao lại M-100.
5. Nếu không kiểm tra trùng, worker có thể chạy tác động nghiệp vụ lần hai.
```

Đó là lý do **ack sau khi tác động bền vững** giúp giảm nguy cơ mất việc, nhưng đồng thời tạo khả năng xử lý lặp. Nếu ack **trước** khi xử lý bền vững, worker có thể chết và message bị coi là hoàn tất dù chưa có kết quả. Thứ tự ack phải được thiết kế cùng tính bền vững dữ liệu.

Một hệ thống broker có thể quảng bá “exactly-once processing” cho một pipeline giao dịch trong broker; nếu trong handler còn gọi dịch vụ thanh toán bên ngoài, bảo đảm ấy **không tự mở rộng** đến cổng thanh toán. Thiết kế tích hợp phải xác định rõ phạm vi transaction và cơ chế chống lặp ở tác động bên ngoài.

### 6.1. Idempotency: chìa khóa để xử lý giao nhận lặp

Một thao tác **idempotent** là thao tác được áp dụng nhiều lần có **hiệu ứng nghiệp vụ cuối cùng tương đương một lần**, trong phạm vi được hợp đồng xác định. Ví dụ “đặt trạng thái đơn thành paid” có thể idempotent; “tăng số điểm khách hàng thêm 100” không idempotent nếu cứ gửi lại là cộng thêm.

Ví dụ SQL khái niệm về bảng chống trùng:

```sql
BEGIN;

-- event_id có UNIQUE constraint.
INSERT INTO processed_messages (consumer_name, event_id)
VALUES ('loyalty-service', 'EVT-100')
ON CONFLICT DO NOTHING;

-- Chỉ cộng điểm NẾU câu INSERT thực sự tạo bản ghi mới.
-- Thực hiện cộng điểm và ghi processed_messages trong cùng transaction.

COMMIT;
```

Điều kiện `UNIQUE (consumer_name, event_id)` cùng transaction là phần quan trọng. Ví dụ trên minh họa cơ chế, chưa bao gồm câu cập nhật điểm cụ thể; một triển khai không được cộng điểm khi `INSERT` không tạo bản ghi mới. Nếu side effect là gửi email hoặc gọi cổng thanh toán, cần cơ chế khác phù hợp, ví dụ **idempotency key được dịch vụ đích hỗ trợ**, hoặc một workflow theo dõi tác động đã hoàn thành.

**Phân biệt hai khóa:** `messageId` dùng phát hiện một message bị giao lại, còn `businessOperationId` hoặc `Idempotency-Key` có thể gộp các **yêu cầu nghiệp vụ tương đương** được gửi dưới message ID khác nhau. Dùng khóa đúng theo phạm vi deduplication.

## 7. Thứ tự, phân vùng và tính nhất quán cuối cùng

Giao tiếp qua queue thường làm hệ thống trở thành **eventually consistent**: bên tạo sự kiện đã xác nhận thay đổi, nhưng các projection hoặc subscriber khác sẽ cập nhật sau. Điều này không có nghĩa dữ liệu “tùy ý sai”; cần có giới hạn và cách xử lý phù hợp quy trình.

Ví dụ order lifecycle:

```text
OrderCreated(orderId=O-19, version=1)
OrderPaid(orderId=O-19, version=2)
OrderCancelled(orderId=O-19, version=3)
```

Nếu `OrderCancelled` đến trước `OrderPaid` ở consumer, việc chỉ cập nhật state theo thứ tự nhận có thể làm đơn bị “thanh toán” sau khi đã hủy. Một số broker hỗ trợ bảo đảm thứ tự **trong một partition hoặc theo message group**, nhưng không tự bảo đảm thứ tự trên toàn hệ thống.

Các cách xử lý:

- Chọn **partition/message-group key theo aggregate ID** như `orderId` khi cần thứ tự trên từng đơn và broker hỗ trợ cơ chế này.
- Đưa `aggregateVersion` hoặc số thứ tự nghiệp vụ vào event để consumer nhận biết event cũ, trùng hoặc thiếu.
- Cập nhật projection bằng điều kiện version; nếu nhận `v3` khi thiếu `v2`, có chính sách chờ, truy vấn snapshot hoặc đưa vào hàng xử lý lại.
- Thiết kế operation có điều kiện tiền trạng thái. Không mặc định event luôn đến đúng thứ tự hoặc đúng thời điểm.

**Ví dụ:** nếu một projection chỉ cho phép cập nhật từ version (n) lên (n+1), event có version nhỏ hơn hoặc bằng version hiện tại có thể được bỏ qua sau khi xác minh tính hợp lệ; event nhảy vượt version cần cơ chế lấp khoảng trống thay vì ghi đè tùy tiện.

### 7.1. Replay không giống xử lý lần đầu

Một hệ thống stream có thể replay sự kiện cũ để dựng lại trạng thái. **Không được tự động gửi lại email, trừ tiền hoặc kích hoạt webhook bên ngoài khi replay**, trừ khi có cơ chế kiểm soát rõ ràng. Hãy phân biệt handler dùng cho **xây dựng projection từ event** và handler gây **tác động không thể đảo ngược**. Retention, offset, snapshot và quản lý phiên bản event ảnh hưởng khả năng replay về lâu dài.

## 8. Giảm rủi ro mất message bằng transactional outbox

Một lỗi phổ biến khi sản xuất event:

```text
1. Ghi đơn hàng vào database -> COMMIT thành công.
2. Publish OrderCreated lên broker -> lỗi mạng.
3. Đơn tồn tại nhưng hệ thống khác không hề biết có đơn mới.
```

Đảo thứ tự không giải quyết hoàn toàn: publish trước, database commit sau mà commit thất bại có thể tạo event cho một đơn chưa tồn tại. Hai hệ thống lưu trữ độc lập **không trở thành một transaction chỉ nhờ gọi tuần tự**.

**Transactional outbox** ghi thay đổi nghiệp vụ và bản ghi sự kiện vào **cùng transaction của một database**; một relay/CDC sau đó công bố event từ outbox lên broker:

```mermaid
flowchart LR
    API["Order API"] --> TX["DB transaction: order + outbox"]
    TX --> DB[("Orders DB / Outbox")]
    DB --> RELAY["Outbox Relay / CDC"]
    RELAY --> BROKER["Event Broker"]
    BROKER --> C["Consumer idempotent"]
```

Ví dụ SQL khái niệm:

```sql
BEGIN;

INSERT INTO orders (id, status)
VALUES ('O-19', 'created');

INSERT INTO outbox_events (id, event_type, aggregate_id, payload)
VALUES (
  'EVT-19',
  'OrderCreated',
  'O-19',
  '{"orderId":"O-19","version":1}'
);

COMMIT;
```

Relay công bố `EVT-19`, rồi đánh dấu đã phát sau khi broker xác nhận. Relay có thể chết sau khi publish nhưng trước khi ghi trạng thái “đã phát”, dẫn đến **publish lại**. Vì vậy outbox giảm mất sự kiện nhưng **consumer vẫn cần idempotency**. Đồng thời phải thiết kế retry relay, monitoring backlog, dọn bản ghi cũ và thứ tự phát với cùng aggregate khi cần.

Một cách bổ sung ở consumer là **inbox/deduplication table** ghi message đã xử lý cùng transaction nghiệp vụ của consumer. Outbox ở producer và inbox/idempotency ở consumer giải quyết hai mặt khác nhau của độ tin cậy.

## 9. Retry, backoff, DLQ và chống quá tải

Broker có thể giao lại message do lỗi mạng, consumer crash, timeout hoặc lỗi tạm thời ở hệ thống phụ thuộc. Consumer cần **phân loại lỗi** trước khi thử lại.

| Lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Tạm thời** | Database timeout, dịch vụ phụ thuộc trả `503`. | Retry có giới hạn, exponential backoff và jitter. |
| **Giới hạn tải** | Downstream trả `429`. | Giảm concurrency, tuân thủ `Retry-After` nếu có, áp dụng backpressure. |
| **Dữ liệu/hợp đồng không hợp lệ** | Message thiếu trường bắt buộc hoặc schema sai. | Không lặp vô hạn; đưa vào kênh lỗi, cảnh báo và khắc phục dữ liệu hoặc consumer. |
| **Xung đột nghiệp vụ có thể là kết quả cuối** | Không đủ hàng, thanh toán bị từ chối hợp lệ. | Lưu trạng thái thất bại nghiệp vụ; không xem là lỗi hệ thống để retry vô hạn. |
| **Lỗi chưa rõ nguyên nhân** | Handler bug sau khi triển khai. | Giới hạn retry, DLQ/alert, điều tra; chỉ reprocess khi an toàn. |

**Exponential backoff** là chờ lâu dần sau các lần thử, ví dụ 1 giây, 2 giây, 4 giây, 8 giây (có giới hạn tối đa), kết hợp **jitter** để nhiều worker không thử lại cùng lúc. Những con số trên chỉ minh họa, không phải cấu hình áp dụng cho mọi hệ thống.

Các bẫy cần tránh:

- **Poison message:** cùng một message luôn lỗi; retry tức thì vô hạn khiến queue bị nghẽn.
- **Retry storm:** downstream đang quá tải lại nhận thêm các lần gọi lặp từ nhiều consumer.
- **DLQ như “thùng rác” không ai xem:** message bị chuyển sang DLQ nhưng không có người phụ trách, cảnh báo, quy trình phân loại và replay.
- **Replay thiếu idempotency:** sửa xong lỗi rồi phát lại DLQ có thể làm tác động nghiệp vụ trùng.
- **Bỏ qua quá hạn:** công việc đặt hàng đã hết hạn vẫn được worker thực hiện sau nhiều giờ nếu không kiểm tra deadline/business validity.

### 9.1. Backpressure và mở rộng consumer

Nếu producer gửi 10.000 message/phút nhưng worker chỉ xử lý 2.000 message/phút, backlog sẽ tăng đều. Queue có thể làm **đệm tạm thời** nhưng không tạo ra năng lực xử lý vô hạn. Cần xác định:

- Tốc độ message vào/ra, backlog count và **oldest message age**.
- Concurrency tối đa, số worker, số partition, connection pool và tải downstream.
- Retry rate, tỷ lệ DLQ, giới hạn message size và retention.
- Chính sách admission control/rate limit khi hệ thống đã đầy.

Tăng worker không luôn tăng throughput: có thể chỉ tạo thêm cạnh tranh tài nguyên hoặc vượt giới hạn của đối tác. Nếu mức vào thường xuyên vượt mức xử lý, phải tăng năng lực thực hoặc giảm/cắt lưu lượng theo chính sách.

## 10. Saga: phối hợp nhiều bước mà không có transaction toàn cục

Khi quy trình đi qua nhiều dịch vụ độc lập, không nên giả định có thể bọc mọi thao tác bằng một transaction database chung. **Saga** tổ chức các bước nghiệp vụ và **hành động bù (compensation)** khi bước sau thất bại.

Ví dụ luồng đặt hàng:

```mermaid
flowchart TD
    A["Tạo đơn Pending"] --> B["Giữ hàng"]
    B --> C{"Giữ hàng thành công?"}
    C -->|Không| D["Đơn Failed / hết hàng"]
    C -->|Có| E["Thực hiện thanh toán"]
    E --> F{"Thanh toán thành công?"}
    F -->|Có| G["Đơn Confirmed"]
    F -->|Không| H["Phát lệnh hoàn trả giữ hàng"]
    H --> I["Đơn Failed / cần đối soát nếu bù lỗi"]
```

Có hai hướng phối hợp:

- **Choreography:** mỗi dịch vụ phản ứng với event và phát event mới; giảm bộ điều phối trung tâm nhưng luồng dài khó quan sát.
- **Orchestration:** một thành phần điều phối quyết định bước tiếp, timeout, retry và compensation; dễ nhìn toàn bộ tiến trình nhưng phải bảo vệ độ tin cậy của orchestrator.

Compensation **không phải rollback ACID**. Ví dụ đã gửi email không thể “thu hồi” một cách chắc chắn; đã capture payment có thể cần refund, kéo theo độ trễ và chính sách nghiệp vụ riêng. Mọi bước có thể được gọi lại nên cần định danh transaction, trạng thái, idempotency và nhật ký đối soát.

Saga phù hợp khi **một giao dịch nghiệp vụ trải qua nhiều dịch vụ**; không phải mọi hệ thống dùng queue đều cần saga.

## 11. Hợp đồng event: schema, phiên bản và khả năng tương thích

Mỗi event được phát là một phần giao diện tích hợp có thể sống lâu hơn code của producer. Ví dụ envelope JSON mang thông tin sự kiện:

```json
{
  "eventId": "EVT-20261127-00019",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "occurredAt": "2026-11-27T09:00:00Z",
  "aggregateId": "O-19",
  "aggregateVersion": 2,
  "correlationId": "REQ-817",
  "data": {
    "orderId": "O-19",
    "paymentId": "PAY-91",
    "currency": "VND",
    "paidAmount": 125000
  }
}
```

Đây là **schema minh họa do ứng dụng tự định nghĩa**. Nó không mặc nhiên tuân thủ CloudEvents. Nếu chọn [CloudEvents](https://cloudevents.io/), cần sử dụng đúng các attribute được chuẩn hóa như `id`, `source`, `specversion`, `type`, `time` và các ràng buộc định dạng/transport tương ứng. Tài liệu **AsyncAPI** có thể mô tả channels, messages, operations và schemas của giao tiếp bất đồng bộ.

Hợp đồng event cần quy định:

| Nhóm | Cần làm rõ |
| --- | --- |
| **Danh tính và ngữ nghĩa** | Event type, `eventId`, `aggregateId`, ý nghĩa “đã xảy ra” và ranh giới phát sự kiện. |
| **Thời gian** | `occurredAt` là thời điểm sự kiện nghiệp vụ hay lúc producer publish; đồng hồ có thể lệch. |
| **Schema** | Trường bắt buộc/tùy chọn, enum, nullable, đơn vị đo, định dạng ngày và quy tắc mở rộng. |
| **Giao nhận** | Nơi subscribe, delivery guarantee, ordering scope, retention, replay, thời gian tối đa chờ theo cam kết. |
| **Thất bại** | Retry, DLQ, poison messages, cách sửa lỗi và khả năng xử lý lại. |
| **Bảo mật** | Quyền publish/consume, mã hóa, tính xác thực, phân loại dữ liệu nhạy cảm và retention. |
| **Phiên bản** | Ai sở hữu schema, thay đổi nào tương thích, thời gian hỗ trợ reader cũ. |

### 11.1. Thay đổi tương thích không chỉ là thêm trường

Thêm trường tùy chọn thường **dễ tương thích hơn** nếu các consumer bỏ qua trường không biết. Nhưng một consumer đang dùng schema validator strict vẫn có thể bị lỗi. Đổi kiểu `paidAmount` từ integer sang string, đổi đơn vị tiền tệ, xóa event type, đổi ý nghĩa “paid” từ *authorized* thành *captured* đều có thể phá vỡ hệ thống dù JSON còn parse được.

Các hướng triển khai: thiết kế schema evolution rule, kiểm tra compatibility trong CI, chạy consumer-driven contract test, thêm version event mới khi thay đổi lớn, hỗ trợ chuyển tiếp trong một khoảng thời gian. **Không để consumer đọc trực tiếp định dạng bảng CDC nội bộ** như thể nó là API ổn định, trừ khi đã thỏa thuận rõ đây chính là contract.

### 11.2. Tên event và ranh giới domain

Event công bố ra ngoài miền nghiệp vụ (integration event) thường cần tính ổn định cao hơn sự kiện nội bộ của một service. Nên phát event sau khi dữ liệu nghiệp vụ đã commit hoặc qua outbox. Tránh phát từng thay đổi cột database như `CustomerPhoneColumnChanged` rồi khiến subscriber phải hiểu cấu trúc lưu trữ.

## 12. Bảo mật cho queue, event và webhook

Mô hình bất đồng bộ không miễn trừ các yêu cầu bảo mật của API:

1. **Xác thực và phân quyền:** producer có quyền publish topic nào, consumer được subscribe loại event nào, webhook receiver có kiểm tra danh tính người gửi không?
2. **Bảo vệ payload:** dùng transport encryption khi cần, mã hóa dữ liệu nhạy cảm tại nơi lưu, giới hạn thông tin cá nhân và token xuất hiện trong message.
3. **Chữ ký webhook:** xác minh chữ ký trên bytes/payload theo định dạng đã cam kết, kiểm tra timestamp và chống replay bằng event ID hoặc nonce với thời gian lưu phù hợp.
4. **Giới hạn dữ liệu và thời gian lưu:** broker, DLQ, log, trace và bản sao event đều có thể lưu dữ liệu lâu hơn dự tính; cần retention và quyền truy cập tương ứng.
5. **Không tin dữ liệu bên ngoài:** validate schema, kiểm tra kích thước, định dạng, quyền nghiệp vụ; không biến payload thành câu lệnh hay URL tải dữ liệu không kiểm soát.
6. **Quản lý secret:** credential kết nối broker, khóa ký webhook và token cần cơ chế lưu trữ/luân chuyển phù hợp, không nhúng vào event hoặc log.

Ví dụ webhook receiver có thể trả `2xx` **chỉ sau khi đã lưu bền vững** event hoặc một công việc xử lý nó (tùy contract). Nếu receiver trả `2xx` trước khi bảo đảm message được giữ, nhà cung cấp sẽ coi là đã giao dù phía nhận có thể mất event. Nếu trả lỗi sau khi đã xử lý nhưng trước khi response về producer, producer có thể retry: cần idempotency.

## 13. Vận hành, quan sát và đo chất lượng giao tiếp

Trong hệ thống đồng bộ, trace một request thường đi qua các service gần nhau về thời gian. Với queue và event, xử lý bị tách thành nhiều tiến trình và có thể kéo dài nhiều phút. Vì thế phải nối được các bước qua **correlation ID** và thông tin message.

| Tín hiệu quan sát | Ý nghĩa vận hành |
| --- | --- |
| Publish success/failure | Producer có thực sự ghi message vào broker theo cam kết không? |
| Queue depth / lag / oldest age | Việc tồn đọng đang lớn đến mức nào và chậm bao lâu? |
| Processing time, end-to-end latency | Từ lúc nhận yêu cầu đến khi hoàn tất mất bao lâu? |
| Retry/redelivery count | Có lỗi tạm thời hoặc lỗi handler dẫn đến xử lý lặp không? |
| DLQ count và tuổi message | Có việc tồn đọng cần can thiệp không? |
| Consumer throughput và error rate | Năng lực xử lý so với tải vào và tỷ lệ thất bại. |
| Outbox lag, relay failures | Có sự kiện đã commit nhưng chưa đến broker không? |
| Idempotency conflict / duplicate count | Message lặp có được chặn đúng theo hợp đồng không? |

Một bản trace có thể liên kết `requestId=REQ-817`, `jobId=JOB-817`, `eventId=EVT-...` và `correlationId=REQ-817`. Không dùng một id cho mọi mục đích nếu ý nghĩa khác nhau; giữ mối liên hệ để điều tra được nguồn gốc và kết quả.

Cam kết hiệu năng nên nói về **độ trễ đầu cuối** và mức bách phân vị như p95/p99, thay vì chỉ độ trễ gửi broker. Ví dụ định nghĩa mục tiêu nội bộ “95% báo cáo loại nhỏ hoàn thành trong 2 phút kể từ lúc được tiếp nhận, với tải tới N jobs/phút” có thể đo được; con số thật phải dựa vào năng lực hệ thống và nhu cầu nghiệp vụ, không được suy từ việc đã có queue.

Độ tin cậy còn gồm quy trình **đối soát**: định kỳ phát hiện đơn được nhận nhưng job không chuyển trạng thái, event trong outbox chưa phát, DLQ chưa xử lý và việc đã phát nhưng không có subscriber hoàn thành. Đừng chỉ dựa vào hệ thống báo “message đã gửi thành công”.

## 14. Thiết kế một tích hợp bất đồng bộ từ đầu đến cuối

### 14.1. Tình huống: tiếp nhận đơn qua API

Đối tác cần gửi đơn, hệ thống xử lý tồn kho và thanh toán, gửi trạng thái cuối. Đề xuất contract:

```text
POST /v1/order-requests                 -> 202 + requestId
GET  /v1/order-requests/{requestId}     -> queued | processing | completed | failed
GET  /v1/orders/{orderId}               -> đơn đã tạo thành công
Event OrderConfirmed                    -> subscriber nhận kết quả thành công
Event OrderRejected                     -> subscriber nhận kết quả từ chối
```

Các quyết định cần thống nhất trước khi code:

1. **Tiếp nhận:** validate cơ bản trước khi trả `202`, lưu yêu cầu bền vững, chống gửi lặp theo `Idempotency-Key` hoặc định danh nghiệp vụ.
2. **Xử lý:** dùng job record và queue/relay tin cậy; xác định ai là owner của trạng thái, retry, deadline, giới hạn concurrency.
3. **Nghiệp vụ:** nếu hết hàng, ghi `failed` có `reasonCode=OUT_OF_STOCK`; nếu lỗi hạ tầng, retry theo chính sách và ghi trạng thái minh bạch.
4. **Phát event:** chỉ phát `OrderConfirmed` sau khi trạng thái xác nhận được ghi bền vững; dùng outbox nếu transaction và broker độc lập.
5. **Nhận thông báo:** subscriber idempotent theo event ID/operation ID; cần quy tắc xử lý duplicate và thứ tự nếu một đơn có nhiều event.
6. **Phục hồi:** có DLQ, cảnh báo backlog, đối soát và khả năng xử lý lại an toàn.
7. **Tương thích:** version schema và tài liệu API, công bố các trạng thái cuối, thời hạn lưu trạng thái, bảo mật và giới hạn tải.

**Không nhất thiết** phải triển khai mọi thành phần ngay từ ngày đầu. Với một số lượng nhỏ báo cáo nội bộ, job table + background worker + polling có thể đủ. Với dòng sự kiện mà nhiều hệ thống cần nhận độc lập, pub/sub và schema registry/AsyncAPI có thể có ích. Chọn mức độ phức tạp phù hợp với tải và cam kết.

### 14.2. Bảng lựa chọn mô hình tương tác

| Yêu cầu chính | Mẫu thường phù hợp | Câu hỏi quyết định |
| --- | --- | --- |
| Cần dữ liệu ngay để hiển thị | HTTP đồng bộ | Có đáp ứng được timeout và SLO không? |
| Tác vụ lâu, trả kết quả sau | HTTP `202` + job status | Ai lưu trạng thái và client nhận kết quả thế nào? |
| Chia đều nhiều công việc độc lập | Queue + competing consumers | Mỗi việc có idempotent không; backlog được kiểm soát không? |
| Nhiều bên phản ứng cùng sự kiện | Pub/sub hoặc event stream | Mỗi subscriber có subscription độc lập không? |
| Xây lại projection từ lịch sử | Event log có retention/replay phù hợp | Schema/offset/version và side effect khi replay thế nào? |
| Quy trình nhiều service có compensation | Saga | Ai điều phối, khi lỗi thì bù và đối soát ra sao? |

## 15. Bài tập vận dụng và đáp án

**Bài 1 – Đồng bộ hay bất đồng bộ?** API tạo video cần vài phút để render. Người dùng đóng trình duyệt rồi mở lại vẫn phải thấy trạng thái. Hãy đề xuất hai endpoint HTTP, status trả khi nhận và cách xác định kết quả cuối.

**Bài 2 – Queue hay pub/sub?** Có ba worker xử lý ảnh với cùng logic, và ba dịch vụ độc lập (billing, analytics, notification) cùng cần biết `InvoicePaid`. Mỗi tình huống nên dùng mô hình nào? Vì sao?

**Bài 3 – Ack và gửi lặp.** Consumer trừ 100 điểm tài khoản rồi chết trước khi ack. Broker phát lại cùng event. Làm sao tránh trừ 200 điểm? Điều gì sẽ xảy ra nếu ack trước khi trừ điểm?

**Bài 4 – Ghi DB và publish.** Service cập nhật đơn hàng vào DB thành công nhưng broker không truy cập được. Nếu code chỉ gọi `commit()` rồi `publish()`, có rủi ro gì? Hãy đề xuất một cơ chế bù đắp khoảng hở này.

**Bài 5 – Thứ tự event.** Consumer nhận `OrderCancelled(version=3)` trước `OrderPaid(version=2)`. Có nên cập nhật thẳng state theo event nhận sau cùng không? Nêu điều kiện để xử lý chính xác.

**Bài 6 – Thay schema.** Producer đổi `paidAmount` từ số nguyên VND thành chuỗi biểu diễn USD nhưng vẫn dùng event type và version cũ. Vì sao nguy hiểm ngay cả khi JSON hợp lệ?

<details>
<summary>Gợi ý đáp án</summary>

1. `POST /v1/video-jobs` trả `202 Accepted` kèm `jobId` và `Location`; `GET /v1/video-jobs/{jobId}` trả `queued/processing/completed/failed`. Kết quả video chỉ sẵn sàng khi trạng thái `completed`, với URL và thời hạn truy cập theo contract.
2. Ba worker làm cùng một loại việc → queue với competing consumers để chia tải. Ba dịch vụ độc lập cùng cần `InvoicePaid` → pub/sub với subscription hoặc consumer group độc lập cho từng dịch vụ.
3. Đặt unique constraint cho event ID theo consumer và ghi bản ghi đã xử lý cùng transaction trừ điểm; nếu đã xử lý thì ack nhưng không trừ lại. Ack trước khi transaction thành công có thể làm mất việc nếu worker chết.
4. Đơn đã commit nhưng event chưa phát khiến các subscriber bỏ lỡ. Dùng transactional outbox ghi cùng transaction với đơn, relay phát sau; consumer idempotent vì relay có thể phát lại.
5. Không nên cập nhật tùy thứ tự nhận. Cần định nghĩa state machine, version/ordering scope, chặn event cũ, xử lý khoảng trống version hoặc rebuild từ nguồn tin cậy. Tính chính xác còn phụ thuộc semantics hủy và thanh toán.
6. Cùng field nhưng khác kiểu, đơn vị và ý nghĩa sẽ gây lỗi parse hoặc tính sai tiền. Cần quản trị schema/version, migration, kiểm thử consumer và event contract rõ ràng.

</details>

## 16. Ghi nhớ và tài liệu tham khảo

Những nguyên tắc nên giữ xuyên suốt thiết kế API tích hợp:

- **Bất đồng bộ tách thời điểm tiếp nhận và hoàn thành.** Trả `202` không phải lời cam kết nghiệp vụ đã thành công.
- **Queue giúp phân phối công việc, pub/sub giúp fan-out sự kiện.** Phải cấu hình subscription/consumer group đúng mục tiêu.
- **Thông điệp có thể bị gửi lặp, trễ và không đúng thứ tự.** Thiết kế idempotency, ordering scope, deadline và replay ngay từ hợp đồng.
- **Outbox xử lý khoảng hở DB–broker; inbox/dedup bảo vệ consumer.** Không hiểu nhầm broker ack là một transaction trải dài mọi hệ thống.
- **Độ tin cậy là kết quả đầu cuối.** Đo backlog, latency, retry, DLQ, đối soát và tình trạng xử lý nghiệp vụ.
- **Event cũng là API contract.** Cần schema, version, ngữ nghĩa, chính sách bảo mật và tương thích như API HTTP.

Tài liệu tra cứu:

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ngữ nghĩa HTTP, `202 Accepted`, `429`, `503` và `Retry-After`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): cách biểu diễn lỗi có cấu trúc cho API HTTP.
- [CloudEvents Specification](https://github.com/cloudevents/spec): schema/event context chuẩn hóa cho khả năng liên thông sự kiện.
- [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest): mô tả contract cho event, message, channel và hoạt động bất đồng bộ.
- [Enterprise Integration Patterns](https://www.enterpriseintegrationpatterns.com/): các mẫu Message Channel, Publish–Subscribe Channel, Dead Letter Channel, Idempotent Receiver và Process Manager.

**Câu hỏi kết thúc:** Nếu cùng một message đến hai lần, đến sau hai giờ hoặc đến lệch thứ tự, hệ thống có còn tạo **đúng một kết quả nghiệp vụ hợp lệ**, báo trạng thái rõ ràng và khôi phục được không? Câu trả lời cho biết mô hình bất đồng bộ của bạn đã đủ vững để tích hợp thực tế hay chưa.
