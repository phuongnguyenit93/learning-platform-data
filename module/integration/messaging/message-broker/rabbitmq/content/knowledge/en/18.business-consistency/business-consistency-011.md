# Giao dịch bù và ranh giới sử dụng RabbitMQ trong saga

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao giao dịch cục bộ `@Transactional` không thể mở rộng tự động thành một transaction ACID bao trùm Order, Inventory, Payment, Shipping khi chúng có database riêng.
- Mô tả **saga** gồm các giao dịch cục bộ và **giao dịch bù (compensating transactions)**; phân biệt bù ngữ nghĩa nghiệp vụ với `ROLLBACK` database, reverse event và thao tác “xóa message”.
- Nhận diện bước **có thể bù**, bước **pivot/điểm cam kết nghiệp vụ khó đảo ngược**, và bước **không thể bù hoàn toàn**; thiết kế quy tắc hủy, hoàn tiền, giải phóng hàng, hỗ trợ thủ công.
- So sánh **choreography** (dịch vụ phản ứng theo sự kiện) với **orchestration** (coordinator chủ động điều phối), hiểu ưu/nhược điểm và cách phối hợp trong hệ thống RabbitMQ.
- Xác định rõ RabbitMQ bảo đảm những gì ở **lớp vận chuyển message**, những gì thuộc **business state machine, database, outbox/inbox, timeout, compensation workflow**.
- Thiết kế message contracts có `sagaId`, `stepId`, `commandId`, `eventId`, `correlationId`, `causationId`, `aggregateSequence` và phiên bản schema.
- Triển khai ví dụ Java/Spring AMQP với manual consumer acknowledgements, idempotency, transactional outbox, publisher confirms/returns và bù an toàn có thể thử lại.
- Phân tích duplicate, reordering, lost ACK, late success, concurrent cancellations, DLQ, retry và hoạt động khôi phục saga sau crash; kiểm thử bằng failure injection có kiểm soát.

## 1. Vấn đề: một đơn hàng đi qua nhiều hệ thống độc lập

Một quy trình mua hàng gồm:

1. **Order Service:** tạo đơn `PENDING`.
2. **Inventory Service:** giữ tồn kho cho đơn.
3. **Payment Service:** ủy quyền thanh toán.
4. **Shipping Service:** tạo yêu cầu giao hàng.
5. **Order Service:** cập nhật `CONFIRMED`.

Mỗi service có database riêng, deploy/lifecycle riêng và có thể lỗi độc lập. Giả sử Inventory đã giữ hai sản phẩm và Payment đã ủy quyền tiền, nhưng Shipping báo địa chỉ không giao được.

Nếu chỉ đánh dấu Order là `FAILED` mà không làm gì thêm, hệ thống có thể tiếp tục **khóa tồn kho và giữ tiền** dù đơn không được giao.

**Saga** là cách tổ chức nhiều giao dịch cục bộ để đạt **tính nhất quán nghiệp vụ cuối cùng**, dựa trên các bước tiến và các hành động xử lý ngược khi một bước thất bại.

```mermaid
flowchart LR
    O["Order Service<br/>T1: Create PENDING"] --> I["Inventory Service<br/>T2: Reserve"]
    I --> P["Payment Service<br/>T3: Authorize"]
    P --> S["Shipping Service<br/>T4: Create shipment"]
    S --> D["Order Service<br/>T5: Confirm"]
    S -.->|"Lỗi giao vận"| CP["Compensate Payment<br/>Void authorization"]
    CP -.-> CI["Compensate Inventory<br/>Release reservation"]
    CI -.-> CO["Order → CANCELLED"]
```

**Điểm cốt lõi:** RabbitMQ có thể truyền lệnh và sự kiện giữa các services, nhưng **không tự nhớ rằng Inventory đã giữ 2 sản phẩm, không biết Payment phải void hay refund và không quyết định được bồi hoàn cho khách hàng**. Những quyết định đó thuộc domain model và saga workflow.

### 1.1. Một nguồn sự thật cho mỗi dữ liệu nghiệp vụ

| Service | Database sở hữu | Giao dịch cục bộ | Một hành động bù có thể có |
|---|---|---|---|
| Order | `orders`, `order_sagas` | Tạo đơn, chuyển trạng thái | Chuyển đơn sang `CANCELLED`, ghi lý do |
| Inventory | `stock`, `reservations` | Giữ lượng hàng theo reservation ID | `ReleaseReservation` nếu còn giữ và chưa tiêu thụ |
| Payment | `payment_authorizations`, `captures` | Ghi yêu cầu/transaction payment | Void authorization; nếu đã capture thì quy trình refund |
| Shipping | `shipments` | Tạo booking/label | Cancel booking nếu carrier chấp nhận; có thể tốn phí |
| Notification | `messages_sent` | Ghi lịch sử thông báo | Gửi thông báo đính chính, **không thể “thu hồi” email đã đọc** |

Những bước trong bảng không phải luôn đối xứng hoàn hảo. Ví dụ: **refund không khiến tiền quay lại ngay lập tức**, có thể chịu phí, trễ ngân hàng và khác hợp đồng so với **void một authorization chưa capture**.

### 1.2. Ba loại kết quả riêng cần theo dõi

```text
Lớp RabbitMQ:
  command được broker ACK / đã vào queue / được consumer nhận

Lớp local transaction:
  reservation/authorization/booking commit trong DB service

Lớp saga:
  toàn bộ order đã hoàn tất hoặc đã bù xong mọi side effect
```

Không suy từ một `publisher confirm ACK` rằng Payment đã ủy quyền thành công. Cũng không suy từ `basicAck` của consumer rằng saga đã `COMPLETED`.

## 2. Saga không phải distributed ACID transaction

### 2.1. Giao dịch ACID cục bộ

Một method Spring:

```java
@Transactional
public void reserveStock(...) {
    // UPDATE stock
    // INSERT reservation
}
```

có thể commit/rollback những thao tác trên **cùng database/transaction manager**. Nếu rollback trước commit, hàng thường được trả về trạng thái cũ trong database đó.

Nhưng method trên **không** thể mặc nhiên rollback:

- Một `Payment API` đã nhận lệnh authorization.
- Một message mà RabbitMQ đã route tới Payment queue.
- Một booking đã được đối tác giao vận chấp nhận.
- Một email đã được gửi ra ngoài hệ thống.

### 2.2. Định nghĩa saga

Ký hiệu các giao dịch cục bộ:

\[
T_1 \rightarrow T_2 \rightarrow T_3 \rightarrow T_4
\]

Nếu `T4` thất bại sau khi `T1`, `T2`, `T3` đã commit, saga có thể chạy:

\[
C_3 \rightarrow C_2 \rightarrow C_1
\]

Trong đó `C_i` là **giao dịch bù nghiệp vụ** cho tác dụng phụ do `T_i` gây ra. Thứ tự ngược giúp hạn chế phụ thuộc, nhưng không phải quy tắc cứng: **phụ thuộc nghiệp vụ và concurrency** mới quyết định thứ tự hợp lệ.

### 2.3. Tại sao gọi là nhất quán cuối cùng?

Ngay sau khi Shipping báo lỗi:

```text
Order    = CANCELLING
Inventory= RESERVED
Payment  = AUTHORIZED
Shipping = FAILED
```

Các services **tạm thời nhìn thấy trạng thái khác nhau**. Sau khi saga phát lệnh bù và mọi service thực hiện:

```text
Order    = CANCELLED
Inventory= RELEASED
Payment  = VOIDED
Shipping = FAILED/CANCELLED
```

Giữa hai ảnh chụp có thể có nhiều giây hoặc phút, cùng duplicate, retries và sự cố. Đừng gọi `CANCELLING` là `CANCELLED` nếu còn việc phải bù; nên hiển thị rõ trạng thái chờ và có owner khi stuck.

### 2.4. Saga không thay thế mọi yêu cầu nhất quán mạnh

Saga phù hợp khi chấp nhận **trạng thái trung gian và bù ngữ nghĩa**. Nếu một invariant bắt buộc đồng thời trên cùng dữ liệu (ví dụ “tồn kho không âm” trong một kho), hãy giữ invariant đó **ngay trong transaction Inventory** bằng điều kiện update/lock/unique constraint.

Không cố dùng saga để thay thế ràng buộc của DB ở nơi cần atomicity:

```sql
UPDATE inventory
SET available = available - :qty
WHERE sku = :sku AND available >= :qty;
```

Kiểm tra `rows_affected=1` trước khi tạo reservation. Message broker không ngăn được hai Inventory consumers đồng thời trừ quá số tồn nếu DB update không có ràng buộc.

## 3. Giao dịch bù là hành động ngữ nghĩa, không phải `ROLLBACK`

### 3.1. Ví dụ Inventory

`ReserveInventory(orderId, reservationId, qty=2)` đã commit. Sau đó saga hủy:

```text
Reserve:
  available -= 2
  reservation.status = RESERVED

Compensate:
  IF reservation.status == RESERVED:
      available += 2
      reservation.status = RELEASED
  ELSE IF already RELEASED:
      return success/idempotent
  ELSE:
      xử lý trạng thái xung đột theo domain
```

Giao dịch bù **phải có điều kiện trạng thái**. Không dùng `UPDATE inventory SET available=available+2` vô điều kiện mỗi khi message bù redeliver; làm vậy có thể tăng tồn kho hai lần.

### 3.2. Payment: void khác refund

| Payment state | Hành động bù phù hợp | Rủi ro/giới hạn |
|---|---|---|
| Chưa gọi cổng thanh toán | Không cần bù ngoài DB | Có thể cần cancel pending command |
| `AUTHORIZED` nhưng chưa capture | `VoidAuthorization` hoặc expire authorization | Gateway có thể timeout; cần reconcile |
| `CAPTURED` | `RefundPayment` theo chính sách nghiệp vụ | Có thể mất phí, trễ hoàn tiền, cần thông báo khách |
| `REFUNDED` | Không refund lại | Dùng payment/refund idempotency key |
| `CHARGEBACK` / tranh chấp | Xử lý workflow riêng | Không thể “undo” bằng một RabbitMQ event |

**Không viết một method `reversePayment()` giả định mọi trạng thái đều có thể đảo ngay trong cùng transaction.**

### 3.3. Giao vận: đôi khi không thể quay lại trạng thái cũ

Nếu kho đã giao hàng cho carrier và carrier đã quét kiện, `CancelShipment` có thể thất bại. Khi đó saga không tự động “hoàn tác” thế giới vật lý; cần một trong các giải pháp:

- Yêu cầu recall/return-to-sender.
- Tạo return shipment/compensating logistics order.
- Hoàn tiền có điều kiện và tạo ticket xử lý.
- Chuyển saga sang `MANUAL_INTERVENTION` với SLA rõ.

### 3.4. Bù phải là **idempotent** và **retriable**

Một compensation command có thể đến hai lần vì:

- Publisher timeout rồi gửi lại.
- Consumer commit rồi ACK mất.
- Coordinator phục hồi sau crash và reissue command.
- Nhân sự vận hành replay một event từ DLQ.

Do đó compensation cần:

1. `compensationId`/idempotency key ổn định.
2. Local transaction bảo vệ preconditions/status.
3. Unique constraint/log để nhận ra đã thực hiện.
4. Result event rõ: `RELEASED`, `ALREADY_RELEASED`, `CONFLICT`, `RETRYABLE_ERROR`.
5. Retry có backoff và giới hạn; cuối cùng manual remediation.

**“Bù xong” có nghĩa tác dụng phụ đã được xử lý theo business contract**, không phải một consumer đã nhận lệnh bù.

### 3.5. Bù đôi khi cần hoạt động khác với “làm ngược”

| Bước tiến | Tác dụng phụ đã xuất hiện | Bù phù hợp |
|---|---|---|
| Giữ tồn kho | Hàng tạm khóa | Giải phóng reservation |
| Gửi email xác nhận | Khách có thể đã đọc | Gửi email đính chính |
| Khởi tạo shipment label | Phát sinh chi phí label | Hủy label nếu được, ghi phí |
| Capture payment | Tiền đã chuyển | Refund theo quy trình riêng |
| Phát hành hóa đơn pháp lý | Hồ sơ đã ghi nhận | Chứng từ điều chỉnh/hủy theo luật, **không xóa record** |

Đây là lý do người thiết kế saga phải làm việc với domain owner, không để RabbitMQ routing quyết định hình thức bù.

## 4. Forward steps, pivot và các bước không nên bù

Một mô hình hữu ích phân các bước:

- **Compensatable:** đã commit nhưng có cách xử lý ngược hợp lệ (reserve/release).
- **Pivot:** bước mang tính quyết định, sau đó không thể hoặc không nên quay lại lựa chọn cũ; cần xử lý các bước sau theo hướng retry tới hoàn tất.
- **Retryable:** bước sau pivot có thể retry an toàn đến thành công hoặc xử lý ngoại lệ theo chính sách.

### 4.1. Ví dụ chọn điểm pivot

Nếu nghiệp vụ dùng **authorize trước**, **capture khi sẵn sàng giao**, ta có thể:

```text
Create PENDING → Reserve inventory → Authorize payment
                                         ↓
                              Prepare shipment
                                         ↓
                     Pivot: xác nhận xuất hàng/capture
                                         ↓
                      Retry receipt & notification
```

Ở đây lựa chọn pivot là **thiết kế nghiệp vụ minh họa**, không phải quy tắc RabbitMQ. Thứ tự capture/giao hàng và quyền refund/void phải theo contract/payment provider và chính sách kho vận.

### 4.2. Sau pivot cần thay đổi cách xử lý lỗi

Trước pivot, một số bước có thể hủy/bù. Sau pivot, việc cố “bù tất cả” có thể vi phạm pháp lý hoặc không thực hiện được. Saga nên:

- Chuyển sang **forward recovery**: retry các bước còn lại, tạo ticket.
- Phát **compensating business document** thay vì xóa chứng cứ.
- Có trạng thái `PARTIALLY_COMPLETED`/`MANUAL_INTERVENTION`.
- Không tự gọi `CANCELLED` trong Order nếu đã giao hàng và capture tiền thành công.

### 4.3. Deadline không phải lệnh rollback

Một saga có deadline 10 phút. Đến phút thứ mười, coordinator vẫn chưa có `PaymentAuthorized`. Nó có thể chuyển sang `CANCELLING` và gửi `VoidAuthorization` nếu cần, nhưng **Payment có thể hoàn tất muộn**.

```text
T0  → PaymentAuthorizationRequested
T1  → Coordinator timeout → CANCELLING
T2  → VoidAuthorizationRequested
T3  → PaymentAuthorized đến muộn
T4  → Coordinator phải reconcile/cancel/void lần nữa
```

**Timeout chỉ cho biết chưa quan sát được kết quả đúng hạn**, không chứng minh thao tác ngoài hệ thống đã thất bại. Cần kiểm tra status/idempotency key bên Payment Provider trước khi bù hoặc đánh dấu hoàn tất.

## 5. Saga choreography: dịch vụ phối hợp bằng sự kiện

Trong **choreography**, mỗi service quan sát một hoặc nhiều business events rồi tự quyết định bước cục bộ. Không có một trung tâm điều phối tất cả lệnh.

```mermaid
sequenceDiagram
    participant O as Order
    participant E as RabbitMQ exchange
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    O->>O: Tx create PENDING + outbox
    O->>E: OrderCreated
    E-->>I: OrderCreated
    I->>I: Tx reserve + outbox
    I->>E: InventoryReserved
    E-->>P: InventoryReserved
    P->>P: Authorize + state machine
    P->>E: PaymentAuthorized
    E-->>S: PaymentAuthorized
    S->>S: Try create shipment
    S->>E: ShipmentCreationFailed
    E-->>P: ShipmentCreationFailed
    E-->>I: ShipmentCreationFailed
    P->>P: Void authorization
    I->>I: Release reservation
    P->>E: PaymentVoided
    I->>E: InventoryReleased
    E-->>O: PaymentVoided + InventoryReleased
    O->>O: Mark CANCELLED after all required compensation
```

### 5.1. Ưu điểm

- Dịch vụ xử lý sự kiện đúng domain mà nó sở hữu.
- Không có một coordinator application duy nhất điều khiển mọi bước.
- Phù hợp luồng ngắn, ít rẽ nhánh và nhiều subscribers độc lập.
- Pub/sub bằng exchange và queue riêng theo service giúp từng bên giữ tốc độ tiêu thụ riêng.

### 5.2. Hạn chế

- Rất khó tìm “ai biết saga này đã bù hết chưa?” nếu không xây global view.
- Thứ tự các events đồng thời (PaymentVoided và InventoryReleased) khó suy ra từ thời gian nhận.
- Mỗi service cần hiểu một phần điều kiện tiến/bù, dẫn đến **coupling bằng event semantics**.
- Khi số bước, branches, timeouts và manual interventions tăng, luồng trở nên khó debug.
- “Không có coordinator” không có nghĩa “không cần trạng thái saga”; phải có nơi nhận diện end-to-end outcome.

### 5.3. Không dùng pub/sub một queue cho nhiều service

Sai:

```text
Exchange → một queue shared.events → Inventory consumer và Payment consumer
```

Hai consumer trên **cùng queue** là **competing consumers**; mỗi message thường được giao cho một bên, không phải cả hai. Nếu hai service cần cùng event, mỗi service phải có **queue riêng và binding phù hợp**.

```mermaid
flowchart LR
    E{"commerce.events<br/>topic"}
    E -->|"order.created.v1"| I[("inventory.events")]
    E -->|"order.created.v1"| P[("payment.events")]
    E -->|"order.created.v1"| A[("audit.events")]
    I --> IC["Inventory"]
    P --> PC["Payment"]
    A --> AC["Audit"]
```

**Không tự động** để Payment nhận và authorize ngay tại `OrderCreated` nếu nghiệp vụ yêu cầu phải reserve stock trước. Hãy thiết kế **event chain** hoặc coordinator để bảo đảm dependency.

### 5.4. Choreography không loại bỏ đòi hỏi về idempotency

Một `InventoryReserved` có thể được publish lại do outbox worker confirm timeout hoặc consumer redelivery. Payment phải nhận ra `sagaId + command/eventId` đã xử lý, nếu không có thể authorize hai lần.

Với các sự kiện có quan hệ nhân quả, dùng `aggregateSequence` hoặc state/expected step để chặn **event đến trước tiền nhiệm**.

## 6. Saga orchestration: coordinator quản lý tiến độ

Trong **orchestration**, một service điều phối giữ trạng thái saga và phát các **commands** cụ thể. Participant xử lý local transaction, trả lại **events/results**.

```mermaid
sequenceDiagram
    participant A as API/Order
    participant C as Saga Coordinator
    participant B as RabbitMQ
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    A->>C: StartOrder(sagaId)
    C->>C: Persist PENDING + outbox ReserveInventory
    C->>B: ReserveInventory command
    B-->>I: ReserveInventory
    I->>I: Commit reservation + outbox result
    I->>B: InventoryReserved
    B-->>C: InventoryReserved
    C->>C: Persist WAITING_PAYMENT + outbox
    C->>B: AuthorizePayment
    B-->>P: AuthorizePayment
    P->>B: PaymentAuthorized
    B-->>C: PaymentAuthorized
    C->>B: CreateShipment
    B-->>S: CreateShipment
    S->>B: ShipmentCreationFailed
    B-->>C: ShipmentCreationFailed
    C->>C: Persist COMPENSATING + outbox
    C->>B: VoidAuthorization
    B-->>P: VoidAuthorization
    P->>B: PaymentVoided
    B-->>C: PaymentVoided
    C->>B: ReleaseInventory
    B-->>I: ReleaseInventory
    I->>B: InventoryReleased
    B-->>C: InventoryReleased
    C->>C: Persist CANCELLED, audit complete
```

### 6.1. Coordinator cần quản lý những gì?

Ít nhất:

- `sagaId` và business aggregate `orderId`.
- Bước hiện tại, trạng thái hoàn tất/bù của **từng participant**.
- Command ID và expected result để nhận biết duplicate/late events.
- `deadline`/retry budget/next action at.
- Causation/correlation, last error, trace IDs.
- Outbox để phát command sau DB transaction.
- Audit cho trạng thái không thể tự phục hồi và người phụ trách.

### 6.2. Ưu điểm

- Luồng tiến/bù nhìn được trong một state machine.
- Dễ tổng hợp trạng thái `CANCELLING` so với `CANCELLED` và theo dõi từng compensation.
- Dễ đặt timeout, retry budgets, manual intervention và feature flags.
- Khi requirement đổi (ví dụ cần Fraud Check trước Payment), có nơi điều chỉnh workflow.

### 6.3. Hạn chế

- Coordinator cần được vận hành như **một thành phần bền vững, high availability**.
- Nếu không có DB/outbox và recovery, nó dễ trở thành single point of failure.
- Có nguy cơ coupling business commands vào một service điều phối lớn.
- Giao tiếp vẫn **bất đồng bộ và eventually consistent**: coordinator không làm participant DB commits nguyên tử với nhau.

**Một saga orchestrator bền vững cần cơ chế phục hồi tiếp tục từ DB state**, không chỉ lưu state trong biến Java hoặc cache chưa có chiến lược durability.

### 6.4. Chọn choreography hay orchestration

| Tiêu chí | Choreography | Orchestration |
|---|---|---|
| Luồng 2–3 bước, ít branch | Thường đơn giản | Có thể hơi nhiều cấu hình |
| Nhiều nhánh, timeout và bù | Dễ phân tán logic | Dễ nhìn toàn cảnh hơn |
| Quan sát end-to-end | Cần tự xây projection/tracing | Có state machine trung tâm |
| Thêm participant | Binding/event subscription | Coordinator cần thêm command/result |
| Coupling | Bằng event semantics/phản ứng | Bằng command contract/coordinator |
| Recovery after crash | Mỗi service + global projection | Coordinator DB + outbox/reconciliation |
| Thẩm quyền điều hành | Phân tán | Một coordinator |

Có thể **kết hợp**: coordinator điều phối những bước cần consistency chặt, còn `OrderCompleted` được publish tới Analytics/Notification bằng choreography vì chúng là observers độc lập.

## 7. Ranh giới: RabbitMQ làm gì và không làm gì trong saga?

### 7.1. Những việc RabbitMQ giúp được

| Cơ chế RabbitMQ | Giá trị cho saga |
|---|---|
| Exchange/queue/binding | Route commands/events tới đúng participant và coordinator |
| Publisher confirms | Cho publisher biết broker đã xử lý lần publish theo semantics |
| `mandatory` + `basic.return` | Phát hiện không route được tới queue nào |
| Durable queues + persistent messages | Giảm mất message khi broker restart trong những điều kiện durability |
| Quorum queues | Replicated queue/leader failover theo quorum availability |
| Consumer manual ACK | Cho phép ACK sau khi local processing commit |
| Prefetch/QoS | Giới hạn số delivery unacked mỗi consumer, hỗ trợ backpressure |
| DLX/DLQ | Cách ly message không thể xử lý/đã vượt retry policy |
| TTL | Giới hạn thời gian message chờ/triển khai retry delay có hạn chế |
| Routing key/headers | Mang correlation/causation metadata qua nhiều bước |

### 7.2. Những việc RabbitMQ **không tự làm**

RabbitMQ không:

- Khởi tạo/commit một transaction ACID trải rộng các databases.
- Đảm bảo `ReserveInventory`, `AuthorizePayment` và `CreateShipment` cùng thành công hoặc rollback cùng nhau.
- Biết nên `Void` hay `Refund` khi Payment đang ở trạng thái nào.
- Đảm bảo đúng một business side effect khi publisher retry hoặc consumer ACK mất.
- Đảm bảo tất cả participant đã xử lý event khi một publisher nhận ACK.
- Xử lý quyền/phê duyệt hủy một đơn đã xuất hóa đơn hoặc đã giao vận.
- Giữ thứ tự hoàn tất DB transactions chỉ vì queue enqueue FIFO.
- Tự xây deadline, state machine và logic bù saga cho ứng dụng.

### 7.3. Vì sao publisher confirms không phải distributed commit?

```text
Coordinator:
  basic.publish(AuthorizePayment)
     ↓
RabbitMQ publisher confirm ACK
     ↓
Payment queue đã nhận theo semantics
     ↓
Payment Service có thể chưa consume
     ↓
Payment Service có thể timeout/call gateway lỗi
     ↓
Authorization đã xảy ra hoặc chưa, cần result/reconcile
```

Publisher ACK ở đây **không** phải `PaymentAuthorized`. Phải chờ result có `sagaId`/`commandId` và đối chiếu trạng thái local/provider.

### 7.4. Consumer ACK cũng không phải “saga xong”

Một Inventory consumer có thể commit reservation, tạo outbox `InventoryReserved` rồi `basicAck` delivery `ReserveInventory`. Coordinator chưa chắc đã nhận result: outbox worker có thể đang down.

Vì vậy thiết kế bắt buộc có:

- Outbox publisher retry.
- Coordinator chờ result đến deadline.
- Reconciliation/timeout strategy khi result mất/chậm.
- Idempotency với duplicate command/result.

### 7.5. DLQ là hàng chờ điều tra, không phải nút rollback

Nếu `VoidAuthorization` rơi vào DLQ vì schema mismatch, **saga chưa được bù xong**. Coordinator phải để `COMPENSATION_PENDING` hoặc `MANUAL_INTERVENTION`, cảnh báo và giải quyết message, không mặc định DLQ đã có lệnh nghĩa là Payment đã void.

**Cần phân biệt** at-most-once dead-letter transfer mặc định và quorum queue at-least-once DLX khi được bật đúng điều kiện; dù DLQ đã nhận message, vẫn cần worker bù/đối soát.

## 8. Hợp đồng command/result: định danh, version và thứ tự

### 8.1. Một command gửi tới Inventory

```json
{
  "messageId": "cmd-reserve-order-9001-1",
  "messageType": "inventory.reserve.v1",
  "schemaVersion": 1,
  "sagaId": "a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "orderId": "order-9001",
  "commandId": "cmd-reserve-a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "step": "RESERVE_INVENTORY",
  "stepVersion": 1,
  "correlationId": "a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "causationId": "evt-order-9001-created",
  "deadlineAt": "2026-11-28T10:15:00Z",
  "payload": {
    "reservationId": "reservation-order-9001",
    "sku": "SKU-001",
    "quantity": 2
  }
}
```

### 8.2. Kết quả do participant phát

```json
{
  "messageId": "evt-reserve-order-9001-ok",
  "messageType": "inventory.reserved.v1",
  "schemaVersion": 1,
  "sagaId": "a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "orderId": "order-9001",
  "eventId": "evt-reserve-order-9001-ok",
  "commandId": "cmd-reserve-a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "step": "RESERVE_INVENTORY",
  "stepVersion": 1,
  "correlationId": "a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "causationId": "cmd-reserve-a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "payload": {
    "reservationId": "reservation-order-9001",
    "result": "RESERVED"
  }
}
```

### 8.3. Trường nào giải quyết vấn đề gì?

| Trường | Nguồn cấp | Cách dùng |
|---|---|---|
| `sagaId` | Coordinator | Liên kết toàn bộ workflow |
| `orderId` | Order Service | Business aggregate, tra cứu customer state |
| `commandId` | Coordinator cho **một command logic** | Idempotency tại participant; giữ ổn định khi gửi lại |
| `eventId` | Participant cho một kết quả logic | Idempotency tại coordinator |
| `messageId` | Producer | Tracing bản message, có thể tương đương commandId/eventId theo contract |
| `correlationId` | Bên khởi tạo trace/workflow | Theo dõi các bước liên quan |
| `causationId` | Producer message con | Biết command/event nào gây ra kết quả |
| `step` và `stepVersion` | Contract | Bảo vệ state machine trước event đến muộn |
| `schemaVersion` | Contract | Giải mã/validate payload theo phiên bản |
| `deadlineAt` | Workflow | Quyết định tính hợp lệ/thời hạn cần phản hồi |
| `reservationId`/`paymentId` | Participant/domain | Khóa business action và compensation tương ứng |

**Không dùng** `deliveryTag` của RabbitMQ làm saga ID hoặc commandId; tag chỉ có hiệu lực trên channel và thay đổi khi reconnect.

### 8.4. Command ID phải ổn định khi retry

Sai:

```text
Send AuthorizePayment cmdId=UUID-1 → timeout
Retry AuthorizePayment cmdId=UUID-2 → provider nhận như lệnh mới
```

Đúng:

```text
Một thao tác ủy quyền logic:
  commandId = "cmd-auth-order-9001-1"
  gatewayIdempotencyKey = "pay-auth-order-9001-1"

Lần gửi lại vẫn dùng cùng keys.
```

Nếu requirement là một **ủy quyền mới thực sự** sau khi lần trước được void/đóng, nó phải có commandId/generation mới và điều kiện domain khác, không tùy tiện dùng lại key cũ.

### 8.5. Topic routing không thay thế validation

Exchange có thể route `payment.authorize.v1` tới queue Payment, nhưng **Payment phải validate schema, identity, amount/currency, action state, deadline, authorization** trước khi gọi gateway. Một command đã route tới queue không mặc nhiên là một mệnh lệnh hợp lệ.

## 9. Thiết kế state machine cho saga Order

### 9.1. Trạng thái saga

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> WAITING_INVENTORY: persist ReserveInventory command
    WAITING_INVENTORY --> WAITING_PAYMENT: InventoryReserved
    WAITING_INVENTORY --> CANCELLING: InventoryRejected / timeout
    WAITING_PAYMENT --> WAITING_SHIPPING: PaymentAuthorized
    WAITING_PAYMENT --> CANCELLING: PaymentRejected / timeout
    WAITING_SHIPPING --> COMPLETED: ShipmentCreated
    WAITING_SHIPPING --> CANCELLING: ShipmentRejected / timeout
    CANCELLING --> COMPENSATING_PAYMENT: authorization may exist
    CANCELLING --> COMPENSATING_INVENTORY: no payment effect
    COMPENSATING_PAYMENT --> COMPENSATING_INVENTORY: PaymentVoided / reconciled
    COMPENSATING_INVENTORY --> CANCELLED: InventoryReleased / no reservation
    CANCELLING --> CANCELLED: nothing to compensate
    CANCELLING --> MANUAL_INTERVENTION: unresolvable state
    COMPENSATING_PAYMENT --> MANUAL_INTERVENTION: failed/ambiguous compensation
    COMPENSATING_INVENTORY --> MANUAL_INTERVENTION: release conflict
    COMPLETED --> [*]
    CANCELLED --> [*]
    MANUAL_INTERVENTION --> CANCELLING: approved repair/reconciliation
```

**Không máy móc** xem tất cả các nhánh timeout là thất bại đã biết. Trước khi kết luận "không có side effect", coordinator cần hỏi participant/provider theo `commandId` hoặc có compensation bao quát cả trường hợp **success đến muộn**.

### 9.2. State của từng bước cần độc lập

| Step | Local outcome | Compensation status | Bằng chứng |
|---|---|---|---|
| ReserveInventory | `UNKNOWN / RESERVED / REJECTED` | `NONE / RELEASE_PENDING / RELEASED / BLOCKED` | Reservation row/id |
| AuthorizePayment | `UNKNOWN / AUTHORIZED / DECLINED` | `NONE / VOID_PENDING / VOIDED / REFUND_PENDING / BLOCKED` | Gateway transaction/idempotency key |
| CreateShipment | `UNKNOWN / CREATED / FAILED` | `NONE / CANCEL_PENDING / CANCELLED / BLOCKED` | Carrier booking ID |
| ConfirmOrder | `PENDING / CONFIRMED / CANCELLED` | Theo domain | Order row/version |

**Một state duy nhất kiểu `FAILED` là không đủ**: nó không cho biết tiền đã authorize, tồn kho còn khóa hay vận đơn đã tạo.

### 9.3. Terminal states phải có ý nghĩa

- `COMPLETED`: các bước cần thiết đã đạt business outcome, không còn pending command/compensation ảnh hưởng kết quả.
- `CANCELLED`: không thể/không còn tiếp tục order, các side effects cần bù **đã xử lý đầy đủ hoặc đã được chấp thuận xử lý theo hợp đồng rõ ràng**.
- `MANUAL_INTERVENTION`: chưa thể đóng tự động; cần người/đối tác bên ngoài xác minh.

Không tự đổi saga sang `CANCELLED` chỉ vì đã **publish** ba lệnh bù. Phải đợi kết quả từ participant hoặc đối soát trạng thái theo business source of truth.

### 9.4. Bảng chuyển trạng thái phải bảo vệ late/duplicate events

| Saga hiện tại | Event đến | Xử lý |
|---|---|---|
| `WAITING_INVENTORY` | `InventoryReserved` đúng command | Persist result, phát `AuthorizePayment` |
| `WAITING_PAYMENT` | `PaymentAuthorized` đúng command | Persist result, phát `CreateShipment` |
| `WAITING_SHIPPING` | `ShipmentCreated` đúng command | Chuyển `COMPLETED` theo hợp đồng |
| `CANCELLING` | `PaymentAuthorized` đến muộn | Ghi nhận authorization rồi **đảm bảo void/refund** |
| `COMPENSATING_PAYMENT` | `PaymentVoided` đúng command | Tiến sang release inventory |
| `CANCELLED` | `InventoryReserved` cũ đến lại | Không mở lại đơn; đối soát reservation có tồn tại không |
| `COMPLETED` | `ShipmentCreated` trùng | Ignore duplicate sau kiểm chứng |
| Bất kỳ | Event có `sagaId` lạ hoặc schema lỗi | Không chuyển state; cách ly/alert |
| Bất kỳ | Event bị lặp cùng `eventId` | Inbox dedupe trong DB transaction |

### 9.5. Một event late success không được bỏ qua vô điều kiện

Giả sử coordinator timeout Payment rồi gửi `VoidAuthorization`. Event `PaymentAuthorized` đến **sau** khi coordinator đã chuyển sang `CANCELLING`.

Nếu coordinator đơn giản ignore vì state không còn `WAITING_PAYMENT`, Payment có thể giữ authorization chưa void. Cách an toàn:

1. Ghi nhận result "late success" cùng commandId.
2. Đối chiếu Payment status/gateway key với trạng thái compensation.
3. Nếu authorization tồn tại và chưa void, bảo đảm **void command** idempotent được phát/đang pending.
4. Nếu void thực hiện trước authorize và provider từ chối vì chưa có, phải **reconcile lại** sau late success.
5. Chỉ đóng saga khi local effects được giải quyết.

## 10. Một số race conditions quan trọng

### 10.1. Payment result đến muộn

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant B as RabbitMQ
    participant P as Payment
    C->>B: AuthorizePayment(cmd-1)
    B-->>P: AuthorizePayment
    P->>P: Gateway accepts, local result pending
    Note over C: Deadline elapsed, result unseen
    C->>C: Persist CANCELLING
    C->>B: VoidAuthorization(cmd-1)
    B-->>P: VoidAuthorization
    P->>P: Reconcile provider state / void
    P->>B: PaymentVoided
    B-->>C: PaymentVoided
    P->>B: PaymentAuthorized (late/result retry)
    B-->>C: PaymentAuthorized
    C->>C: Do not reopen order; verify void outcome
```

Thứ tự `PaymentVoided` rồi `PaymentAuthorized` trong sơ đồ là **một khả năng quan sát**, không nghĩa gateway được phép xử lý void trước authorize theo mọi provider. Participant phải chuẩn hóa kết quả cuối bằng **provider status/idempotency**.

### 10.2. Duplicate compensation commands

```text
Coordinator:
  Publish ReleaseInventory(commandId=release-order-9001)
  Confirm ACK lost → retry same commandId

Inventory:
  First command: RESERVED → RELEASED, commit + outbox
  Second command: sees RELEASED, returns ALREADY_RELEASED
```

Nhờ transaction/unique reservation ID, inventory không tăng available lần thứ hai.

### 10.3. Cùng orderId xuất hiện ở hai consumers

Một RabbitMQ queue có hai consumers với `prefetch=1` vẫn có thể xử lý hai messages **đồng thời**, do đó DB transactions có thể commit khác thứ tự. Không dùng `prefetch=1` như một bảo đảm “toàn queue chỉ có một transaction đang chạy”.

Giải pháp:

- Dùng row locking/optimistic version trong DB để enforce state transition.
- Với strict per-order ordering, có thể partition theo `orderId` và dùng single active consumer/processing tuần tự.
- Bất kể topology nào, participant vẫn phải kiểm tra expected state/version và nhận biết duplicate/gap.

### 10.4. Compensation có thể bị hủy vì order đã hoàn thành?

Một event `OrderCancelled` không nên làm Inventory release hàng **đã xuất kho/giao**, nếu status reservation đã chuyển `CONSUMED`. Cần quy tắc theo trạng thái:

```text
RESERVED → RELEASED : hợp lệ
RELEASED → RELEASED : idempotent no-op
CONSUMED → RELEASED : không tự làm, cần return/reconciliation
```

Saga nên ghi `BLOCKED`/`MANUAL_INTERVENTION`, không tự cộng tồn kho từ một lệnh quá hạn.

### 10.5. Mất `PaymentAuthorized` event dù payment đã thành công

Nếu Payment Service commit local result mà publish result không an toàn, coordinator có thể timeout và bù. Transactional outbox giảm failure window:

```text
Payment DB transaction:
  INSERT/UPDATE payment authorization state
  INSERT outbox PaymentAuthorized
COMMIT

Outbox relay:
  publish PaymentAuthorized with confirm/return check
  mark published after confirmation
```

Nếu relay crash sau publish nhưng trước mark published, event có thể được gửi lại; coordinator **inbox-dedupe** theo eventId.

## 11. Hai mẫu bền vững: transactional outbox và idempotent inbox

### 11.1. Tại sao dual-write không đủ an toàn?

Không nên:

```java
@Transactional
public void updateAndPublish() {
    jdbcTemplate.update("UPDATE orders SET status = 'PENDING' ...");
    rabbitTemplate.convertAndSend(...);
}
```

**Vì** `@Transactional` của database không tự kéo RabbitMQ publish vào cùng ACID transaction:

- DB commit, publish fail → workflow mất command/result.
- Publish thành công, DB rollback → service khác xử lý event cho trạng thái không tồn tại.
- Publisher ACK mất → không biết broker đã nhận, retry có duplicate.

Thay bằng **local transaction cập nhật business state và outbox row**.

### 11.2. Transactional outbox

```mermaid
sequenceDiagram
    participant S as Local Service
    participant DB as Business DB
    participant O as Outbox Relay
    participant R as RabbitMQ
    S->>DB: BEGIN
    S->>DB: UPDATE business state
    S->>DB: INSERT outbox command/event
    S->>DB: COMMIT
    O->>DB: Claim pending outbox
    O->>R: Publish mandatory + confirms
    R-->>O: ACK / possible RETURN
    O->>DB: Mark SENT only after accepted
    Note over O,R: Crash after ACK before SENT → duplicate possible
```

### 11.3. Idempotent inbox

Đối với một participant nhận command:

```text
BEGIN local transaction
  INSERT inbox(consumer_group, command_id) with unique constraint
  IF already processed:
     find/re-emit durable result if needed; no duplicate side effect
  ELSE:
     validate state & apply local business transition
     INSERT outbox(result event)
COMMIT
basicAck(original delivery)
```

**Lưu ý**: nếu duplicate command nhận nhưng result event lần đầu chưa được relay, participant không nhất thiết phải gửi result mới ngay; result đã nằm trong outbox chờ retry. Nếu result lần đầu đã được gửi nhưng coordinator mất event, relay có thể resend hoặc reconciliation truy vấn participant. Cần bảo đảm **“duplicate acknowledged” không khiến saga chờ vô hạn**.

### 11.4. Cửa sổ thất bại

| Thời điểm hỏng | Tác động | Cơ chế xử lý |
|---|---|---|
| Trước local DB commit | Không có effect; delivery chưa ACK | Redelivery/retry |
| Sau local commit, trước consumer ACK | Message redeliver | Inbox dedupe; result đã có outbox |
| Sau outbox publish, trước mark SENT | Broker có thể nhận hai bản | Stable event ID + coordinator inbox dedupe |
| Publisher confirm timeout | Broker có thể đã nhận | Treat UNKNOWN, retry có cùng ID + idempotency |
| Coordinator commit state/outbox rồi crash | Command chưa publish | Relay tiếp tục từ DB |
| Coordinator nhận result duplicate | Có thể phát lệnh tiếp hai lần nếu không bảo vệ state | Transactional inbox + expected-state CAS |

**Outbox + inbox làm tác dụng phụ nghiệp vụ có thể idempotent, không tạo exactly-once message transport.**

### 11.5. Quy tắc ACK của consumer

**ACK sau DB transaction commit**, không ACK sau khi mới đưa một task vào executor hoặc memory queue. Nếu consumer ACK sớm rồi process crash, broker sẽ không redeliver message đó, và RabbitMQ DLX cũng không tự cứu công việc đã được ACK.

Một command gây side effect gọi provider ngoài DB cần thêm **durable pending state và provider idempotency/reconciliation**; nếu không, giữ local DB inbox lock trong lúc HTTP timeout có thể gây contention và vẫn không có ACID với provider.

## 12. Thiết kế lưu trữ cho coordinator và participants

Ví dụ sử dụng PostgreSQL để thể hiện ranh giới ACID. **Mỗi service thực tế có database/schema thuộc quyền riêng**; các DDL dưới đây được trình bày cùng nhau để tiện đọc, **không có ý yêu cầu Order trực tiếp truy vấn bảng Inventory/Payment**.

### 12.1. Saga coordinator database

```sql
CREATE TABLE order_sagas (
    saga_id UUID PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL CHECK (state IN (
        'PENDING','WAITING_INVENTORY','WAITING_PAYMENT',
        'WAITING_SHIPPING','COMPLETED','CANCELLING',
        'COMPENSATING_PAYMENT','COMPENSATING_INVENTORY',
        'CANCELLED','MANUAL_INTERVENTION'
    )),
    inventory_state TEXT NOT NULL DEFAULT 'UNKNOWN',
    payment_state TEXT NOT NULL DEFAULT 'UNKNOWN',
    shipping_state TEXT NOT NULL DEFAULT 'UNKNOWN',
    reservation_id TEXT,
    payment_authorization_id TEXT,
    shipment_id TEXT,
    version BIGINT NOT NULL DEFAULT 0,
    deadline_at TIMESTAMPTZ NOT NULL,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX order_sagas_by_state
    ON order_sagas (state, deadline_at);

CREATE TABLE saga_received_events (
    consumer_group TEXT NOT NULL,
    event_id TEXT NOT NULL,
    saga_id UUID NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE saga_outbox (
    message_id TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    destination_exchange TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    state TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (state IN ('PENDING','IN_FLIGHT','SENT','UNKNOWN')),
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until TIMESTAMPTZ,
    confirmed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX saga_outbox_due
    ON saga_outbox (next_attempt_at, created_at)
    WHERE state IN ('PENDING','UNKNOWN');
```

**Lưu ý về `UNKNOWN`:** outbox publish timeout không có nghĩa broker chắc chắn chưa nhận. Relay có thể thử lại **cùng `message_id`** sau reconciliation/backoff, với giả định participant idempotent.

### 12.2. Inventory service database

```sql
CREATE TABLE stock_items (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE stock_reservations (
    reservation_id TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    order_id TEXT NOT NULL,
    sku TEXT NOT NULL REFERENCES stock_items(sku),
    qty INTEGER NOT NULL CHECK (qty > 0),
    state TEXT NOT NULL CHECK (
        state IN ('RESERVED','RELEASED','CONSUMED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX stock_reservation_one_per_order_sku
    ON stock_reservations (order_id, sku);

CREATE TABLE inventory_inbox (
    command_id TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    command_type TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inventory_outbox (
    event_id TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    destination_exchange TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    state TEXT NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

**Giới hạn của DDL minh họa:** index `(order_id,sku)` chỉ phù hợp nếu mỗi đơn giữ tối đa một reservation trên mỗi SKU. Nếu nghiệp vụ có nhiều waves/warehouse/partial fulfillment, cần thêm `reservation_generation` hoặc business identity phù hợp, không bỏ unique constraint một cách tùy tiện.

### 12.3. Payment service database

Payment thường cần state machine riêng:

```sql
CREATE TABLE payment_operations (
    operation_key TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    order_id TEXT NOT NULL,
    operation_type TEXT NOT NULL CHECK (
        operation_type IN ('AUTHORIZE','VOID','CAPTURE','REFUND')
    ),
    provider_idempotency_key TEXT NOT NULL UNIQUE,
    provider_reference TEXT,
    status TEXT NOT NULL CHECK (
        status IN ('REQUESTED','IN_PROGRESS','SUCCEEDED',
                   'FAILED','UNKNOWN','NEEDS_REVIEW')
    ),
    last_error TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Một Payment operation có thể `UNKNOWN` nếu provider API timeout sau khi đã nhận. Worker **không gọi authorize lần nữa bằng key mới**; phải dùng provider idempotency key cũ, query/reconcile trạng thái, rồi emit kết quả đúng.

### 12.4. Dấu vết cho bù

Nên ghi log theo **saga step** thay vì chỉ đọc RabbitMQ DLQ:

```sql
CREATE TABLE saga_step_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    saga_id UUID NOT NULL,
    step TEXT NOT NULL,
    command_id TEXT,
    event_id TEXT,
    action TEXT NOT NULL,
    from_state TEXT,
    to_state TEXT,
    reason TEXT,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX saga_step_history_by_saga
    ON saga_step_history (saga_id, recorded_at);
```

Ví dụ actions: `INVENTORY_RESERVE_REQUESTED`, `INVENTORY_RESERVED`, `PAYMENT_AUTHORIZE_UNKNOWN`, `COMPENSATION_STARTED`, `PAYMENT_VOIDED`, `INVENTORY_RELEASED`, `MANUAL_INTERVENTION_ASSIGNED`.

Nếu audit là yêu cầu pháp lý, hạn chế quyền `UPDATE/DELETE`, dùng backup, retention và log sink độc lập. **Tên bảng history không tự làm nó bất biến.**

## 13. Tính đúng đắn của Inventory compensation ở mức database

Trong Inventory, `ReleaseReservation` là **một local transaction mới**. Để tránh cộng tồn hai lần, cần khóa reservation row và kiểm tra state.

### 13.1. Đường đi reserve

```mermaid
flowchart TD
    C["ReserveInventory(commandId, reservationId)"] --> I{"inbox commandId đã xử lý?"}
    I -->|"Có"| R["Không làm effect mới; result trong outbox"]
    I -->|"Chưa"| S{"ReservationId đã tồn tại?"}
    S -->|"Có, hợp đồng khớp"| R
    S -->|"Có, mâu thuẫn"| E["Conflict + alert"]
    S -->|"Chưa"| U{"UPDATE available >= qty thành công?"}
    U -->|"Không"| N["Ghi InventoryRejected + outbox"]
    U -->|"Có"| V["INSERT reservation RESERVED + outbox InventoryReserved"]
    V --> A["COMMIT rồi ACK delivery"]
    N --> A
```

**Kiểm tra business contract** trước khi dedupe: nếu cùng `commandId` nhưng payload/quantity khác nhau, phải báo conflict/audit, không âm thầm coi như cùng thao tác.

### 13.2. Release reservation idempotently

Mẫu PostgreSQL transaction:

```sql
BEGIN;

SELECT reservation_id, sku, qty, state
FROM stock_reservations
WHERE reservation_id = :reservation_id
FOR UPDATE;

-- Nếu state = 'RESERVED':
UPDATE stock_reservations
SET state = 'RELEASED', updated_at = now()
WHERE reservation_id = :reservation_id
  AND state = 'RESERVED';

-- Chỉ khi update ở trên đổi đúng 1 row:
UPDATE stock_items
SET available = available + :qty
WHERE sku = :sku;

-- INSERT inventory_outbox(InventoryReleased) trong cùng tx.
COMMIT;
```

**Pseudocode này cần branch trong ứng dụng**: không được chạy `UPDATE stock_items` nếu reservation đã là `RELEASED`/`CONSUMED` hoặc không tồn tại. Nếu không tồn tại, phải xác minh liệu `ReserveInventory` chưa tới, đã thất bại hay đang chạy, không tự báo `RELEASED` mà không có bằng chứng.

### 13.3. Một implementation Spring JDBC

```java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ReleaseResult(String code, String reservationId) {}

@Service
class InventoryCompensationService {
    private final JdbcTemplate jdbc;

    InventoryCompensationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReleaseResult release(
            UUID sagaId, String commandId, String reservationId) {
        // Inbox idempotency cùng transaction.
        int first = jdbc.update(
            """
            INSERT INTO inventory_inbox(command_id, saga_id, command_type)
            VALUES (?, ?, 'RELEASE_RESERVATION')
            ON CONFLICT (command_id) DO NOTHING
            """, commandId, sagaId);

        if (first == 0) {
            // Duplicate command; event kết quả trước đó nằm trong outbox.
            return new ReleaseResult("DUPLICATE", reservationId);
        }

        List<Row> rows = jdbc.query(
            """
            SELECT reservation_id, saga_id, sku, qty, state
            FROM stock_reservations
            WHERE reservation_id = ?
            FOR UPDATE
            """,
            (rs, n) -> new Row(
                rs.getString("reservation_id"),
                (UUID) rs.getObject("saga_id"),
                rs.getString("sku"),
                rs.getInt("qty"),
                rs.getString("state")),
            reservationId);

        if (rows.isEmpty()) {
            // Không hoàn tất bù khi effect chưa rõ.
            throw new IllegalStateException(
                "Reservation not found; reconcile before closing saga");
        }

        Row existing = rows.get(0);
        if (!existing.sagaId().equals(sagaId)) {
            throw new IllegalStateException(
                "Reservation belongs to another saga");
        }

        String result;
        if ("RESERVED".equals(existing.state())) {
            int changed = jdbc.update(
                """
                UPDATE stock_reservations
                SET state='RELEASED', updated_at=now()
                WHERE reservation_id=? AND state='RESERVED'
                """, reservationId);
            if (changed != 1) {
                throw new IllegalStateException(
                    "Concurrent reservation transition");
            }
            jdbc.update(
                "UPDATE stock_items SET available=available+? WHERE sku=?",
                existing.qty(), existing.sku());
            result = "RELEASED";
        } else if ("RELEASED".equals(existing.state())) {
            result = "ALREADY_RELEASED";
        } else {
            throw new IllegalStateException(
                "CONSUMED reservation needs separate return workflow");
        }

        String eventId = "evt-inv-release-" + commandId;
        String body = """
            {"eventId":"%s","sagaId":"%s","commandId":"%s",
             "reservationId":"%s","result":"%s","schemaVersion":1}
            """.formatted(
                eventId, sagaId, commandId, reservationId, result);

        jdbc.update(
            """
            INSERT INTO inventory_outbox(
                event_id,saga_id,destination_exchange,routing_key,payload)
            VALUES (?,?,'saga.events','inventory.release.result.v1',
                    CAST(? AS jsonb))
            ON CONFLICT (event_id) DO NOTHING
            """, eventId, sagaId, body);

        // Spring transaction COMMIT diễn ra khi method return qua proxy.
        return new ReleaseResult(result, reservationId);
    }

    record Row(
        String reservationId, UUID sagaId, String sku, int qty,
        String state) {}
}
```

### 13.4. Giới hạn của code

- Đây là service dùng ở **Inventory database** với các bảng phần 12, không phải microservice hoàn chỉnh.
- `commandId` cần được validate (đúng saga, action và payload fingerprint), không chỉ kiểm tra unique. Với các hệ có nguy cơ client gửi lại same ID/different body, lưu thêm command hash/inbox contract và so sánh.
- Nếu `reservationId` chưa có vì reserve command đang xử lý muộn, code ném exception để giữ transaction chưa commit; coordinator/participant phải có **reconciliation**, không cho release báo hoàn tất giả.
- Nếu bước `ReserveInventory` có thể chạy **sau** một lệnh cancel/void, Inventory cần **tombstone/cancellation intent** hoặc serialized state để không giữ tồn kho muộn sau khi saga đóng. Chỉ throw ở trên chưa giải quyết hoàn toàn late reserve.
- `inventory_outbox` phải được relay bằng confirms; method này **chưa publish trực tiếp lên RabbitMQ**.
- Unique keys/state machine phải phản ánh domain khi partial reservations hoặc nhiều kho; không áp dụng nguyên xi nếu một order có nhiều reservation generations.

### 13.5. Vì sao release hai lần không cộng tồn kho hai lần?

```text
T1  release command C tới lần đầu
    reservation RESERVED → RELEASED
    available += qty
    outbox InventoryReleased
    COMMIT

T2  RabbitMQ redeliver command C
    INSERT inbox(command_id=C) conflict
    return DUPLICATE
    KHÔNG UPDATE available

T3  Một command C2 khác cùng reservation
    thấy reservation RELEASED
    không tăng available, có thể báo ALREADY_RELEASED
```

**Cả inbox unique key và reservation state guard đều có giá trị.** Inbox bảo vệ duplicate của **cùng command**, state guard bảo vệ các commands mới cùng nhắm một tác dụng phụ đã được bù.

## 14. Spring AMQP — xử lý result ở saga coordinator

Ví dụ sau minh họa **một lát cắt của orchestration**: coordinator nhận `InventoryReserved`, ghi inbox, cập nhật saga và tạo `AuthorizePayment` trong cùng PostgreSQL transaction.

### 14.1. Trình tự an toàn của coordinator

```text
RabbitMQ delivery InventoryReserved
    ↓
Parse + validate schema / sagaId / commandId
    ↓
BEGIN coordinator DB transaction
    INSERT inbox(eventId) UNIQUE
    SELECT saga FOR UPDATE
    Check step, commandId, current state
    Update saga state
    INSERT outbox AuthorizePayment
COMMIT
    ↓
basicAck(deliveryTag,false) trên chính channel nhận
```

Nếu crash sau DB commit trước ACK, message có thể được redeliver; inbox chặn phát command tiến hai lần về mặt logic.

### 14.2. DTO của result

```java
import java.util.UUID;

record InventoryReservedResult(
    String eventId,
    UUID sagaId,
    String commandId,
    String reservationId,
    String orderId,
    int schemaVersion
) {}
```

**Trong production**, result cần được xác thực nguồn, kiểm tra `sagaId`/`commandId` với step đang pending, contract `reservationId`, hợp đồng `sku/qty` và schema version; không tin một JSON tự nhận là `InventoryReserved`.

### 14.3. Coordinator service dùng transaction

```java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class SagaInventoryResultService {
    private final JdbcTemplate jdbc;

    SagaInventoryResultService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public String accept(InventoryReservedResult event) {
        int first = jdbc.update(
            """
            INSERT INTO saga_received_events(
                consumer_group,event_id,saga_id)
            VALUES ('order-saga',?,?)
            ON CONFLICT (consumer_group,event_id) DO NOTHING
            """, event.eventId(), event.sagaId());

        if (first == 0) {
            return "DUPLICATE_EVENT";
        }

        List<SagaRow> rows = jdbc.query(
            """
            SELECT saga_id,order_id,state,reservation_id
            FROM order_sagas WHERE saga_id=? FOR UPDATE
            """,
            (rs, n) -> new SagaRow(
                (UUID) rs.getObject("saga_id"),
                rs.getString("order_id"),
                rs.getString("state"),
                rs.getString("reservation_id")),
            event.sagaId());

        if (rows.isEmpty()) {
            throw new IllegalStateException(
                "Unknown saga: reconcile/quarantine event");
        }
        SagaRow saga = rows.get(0);
        if (!saga.orderId().equals(event.orderId())) {
            throw new IllegalArgumentException(
                "Result belongs to different order");
        }
        String expectedCmd =
                "cmd-reserve-" + event.sagaId();
        if (!expectedCmd.equals(event.commandId())) {
            throw new IllegalArgumentException(
                "Unexpected Inventory commandId");
        }

        if ("WAITING_INVENTORY".equals(saga.state())) {
            jdbc.update(
                """
                UPDATE order_sagas
                SET state='WAITING_PAYMENT',
                    inventory_state='RESERVED',
                    reservation_id=?,
                    version=version+1,
                    updated_at=now()
                WHERE saga_id=?
                """, event.reservationId(), event.sagaId());

            String commandId = "cmd-auth-" + event.sagaId();
            String payload = """
                {"messageType":"payment.authorize.v1",
                 "schemaVersion":1,
                 "commandId":"%s","sagaId":"%s",
                 "orderId":"%s","paymentOperationKey":"auth-%s"}
                """.formatted(
                    commandId,event.sagaId(),
                    event.orderId(),event.sagaId());

            jdbc.update(
                """
                INSERT INTO saga_outbox(
                    message_id,saga_id,destination_exchange,
                    routing_key,payload)
                VALUES (?,?,'saga.commands',
                        'payment.authorize.v1',CAST(? AS jsonb))
                ON CONFLICT (message_id) DO NOTHING
                """, commandId,event.sagaId(),payload);

            return "ADVANCED_TO_PAYMENT";
        }

        if ("CANCELLING".equals(saga.state())
                || "COMPENSATING_INVENTORY".equals(saga.state())
                || "COMPENSATING_PAYMENT".equals(saga.state())
                || "CANCELLED".equals(saga.state())) {

            // Late reservation: không reopen workflow thành công.
            // Nếu đã terminal CANCELLED, phải mở case remediation
            // trước khi công nhận đã bù hết.
            jdbc.update(
                """
                UPDATE order_sagas
                SET state=CASE WHEN state='CANCELLED'
                               THEN 'MANUAL_INTERVENTION'
                               ELSE state END,
                    inventory_state='RESERVED',
                    reservation_id=?,
                    version=version+1,
                    updated_at=now()
                WHERE saga_id=?
                """, event.reservationId(),event.sagaId());

            // Lệnh bù mới ổn định theo reservation;
            // Inventory vẫn phải idempotent theo reservation state.
            String releaseId = "cmd-release-late-"
                    + event.sagaId() + "-" + event.reservationId();
            String payload = """
                {"messageType":"inventory.release.v1",
                 "schemaVersion":1,
                 "commandId":"%s","sagaId":"%s",
                 "orderId":"%s","reservationId":"%s"}
                """.formatted(
                    releaseId,event.sagaId(),
                    event.orderId(),event.reservationId());

            jdbc.update(
                """
                INSERT INTO saga_outbox(
                    message_id,saga_id,destination_exchange,
                    routing_key,payload)
                VALUES (?,?,'saga.commands',
                        'inventory.release.v1',CAST(? AS jsonb))
                ON CONFLICT (message_id) DO NOTHING
                """, releaseId,event.sagaId(),payload);
            return "LATE_RESERVED_REQUIRES_RELEASE";
        }

        // Event không khớp bước đang đợi: không dùng nó
        // để tiến saga; cần so sánh expected state/version.
        return "IGNORED_UNEXPECTED_STATE";
    }

    record SagaRow(
        UUID sagaId,String orderId,String state,String reservationId) {}
}
```

### 14.4. Một giới hạn quan trọng trong nhánh late result

Code trên là **mẫu minh họa về inbox/outbox cùng transaction và cách không mở lại saga đã hủy**. Nó **chưa đủ để đóng saga production** trong tất cả trường hợp:

- Nếu saga đã `CANCELLED` rồi một `InventoryReserved` hợp lệ đến muộn, code chuyển `MANUAL_INTERVENTION` để buộc xử lý remediation và theo dõi release; **không giữ nguyên trạng thái terminal như thể sạch side effects**.
- Nếu một `ReleaseInventory` trước đó đã được gửi **trước khi reservation tồn tại**, phát một command với ID mới theo reservation có thể mở lại việc bù; nhưng phải kiểm tra kết quả/thứ tự và **không tự đóng saga** chỉ vì đã đặt một outbox row. Nếu business yêu cầu payment void trước khi release, hãy **hoãn release tới khi nhận kết quả void**, thay vì cho hai compensation chạy song song như ví dụ đơn giản.
- Nếu result event cùng meaning tới với event ID mới, phải kiểm tra **commandId/step state** ngoài inbox unique event ID.
- Nếu Inventory service đã gửi `InventoryReleased` nhưng event bị trễ, không được tự suy từ `inventory_state=RESERVED` rằng vẫn cần release vô hạn.

**Bài học quan trọng:** việc đặt một outbox row không tự chứng minh participant đã làm compensation. Hệ thống phải theo dõi **effect generation, pending command/result và state reconciliation** trước khi đóng saga.

### 14.5. Listener MANUAL ACK

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class SagaInventoryResultListener {
    private final ObjectMapper mapper;
    private final SagaInventoryResultService service;

    SagaInventoryResultListener(
            ObjectMapper mapper, SagaInventoryResultService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
        queues = "saga.coordinator.inventory-results",
        containerFactory = "sagaManualFactory")
    public void onResult(Message message, Channel channel)
            throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        InventoryReservedResult result;

        try {
            result = parse(message);
        } catch (IllegalArgumentException invalid) {
            // Quarantine/DLQ nếu queue có DLX hợp lệ.
            channel.basicReject(tag,false);
            return;
        }

        // Service chạy trong Spring @Transactional proxy:
        // commit hoàn tất trước khi đi tới basicAck.
        service.accept(result);
        channel.basicAck(tag,false);
    }

    private InventoryReservedResult parse(Message message) {
        if (!"application/json".equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException("Expected JSON");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body size");
        }

        JsonNode n;
        try {
            n = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException("Malformed JSON",ex);
        }
        if (n == null || !n.isObject()
                || !"inventory.reserved.v1".equals(
                    n.path("messageType").asText())
                || !n.path("eventId").isTextual()
                || !n.path("sagaId").isTextual()
                || !n.path("commandId").isTextual()
                || !n.path("reservationId").isTextual()
                || !n.path("orderId").isTextual()
                || n.path("eventId").asText().isBlank()
                || n.path("commandId").asText().isBlank()
                || n.path("reservationId").asText().isBlank()
                || n.path("orderId").asText().isBlank()
                || !n.path("schemaVersion").isIntegralNumber()
                || !n.path("schemaVersion").canConvertToInt()
                || n.path("schemaVersion").intValue()!=1) {
            throw new IllegalArgumentException("Invalid contract");
        }
        if (!n.path("eventId").asText().equals(
                message.getMessageProperties().getMessageId())) {
            throw new IllegalArgumentException(
                "AMQP messageId != eventId");
        }
        try {
            return new InventoryReservedResult(
                n.path("eventId").asText(),
                UUID.fromString(n.path("sagaId").asText()),
                n.path("commandId").asText(),
                n.path("reservationId").asText(),
                n.path("orderId").asText(),
                n.path("schemaVersion").intValue());
        } catch (IllegalArgumentException invalidId) {
            throw new IllegalArgumentException(
                "Invalid saga ID",invalidId);
        }
    }
}
```

Nếu `service.accept` lỗi DB transient, đoạn listener **không ACK**. Trong production, cấu hình retry/dead-letter/recovery của listener container phải có giới hạn, tránh tái giao nóng vô hạn. Không tự catch mọi exception rồi `basicAck` trong `finally`.

### 14.6. Listener container factory

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SagaListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory sagaManualFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

**Spring `AcknowledgeMode.AUTO` khác AMQP autoAck=true**: AUTO của Spring thường ACK khi listener return thành công; MANUAL dùng explicit ACK/NACK. Prefetch/concurrency chỉ điều tiết deliveries, không bảo đảm transaction state machine đúng.

## 15. Outbox relay — broker confirms và returns, không dual-write

Ở mỗi service, outbox worker lấy các rows chờ và publish tới exchange RabbitMQ. Một mẫu **Java Client** minh họa mỗi lần xử lý **một** outbox item/confirm window để đơn giản hóa callback correlation.

### 15.1. Cấu hình publish đáng tin cậy

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

class ConfirmedOutboxPublish {
    static void send(
            Channel channel,
            String exchange,
            String routingKey,
            String messageId,
            String jsonBody) throws Exception {

        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener(
            (code, reason, ex, key, props, body) -> {
                returned.set(true);
                System.err.printf(
                    "UNROUTABLE msg=%s exchange=%s key=%s reason=%s%n",
                    messageId,ex,key,reason);
            });
        channel.confirmSelect();

        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(messageId)
                .contentType("application/json")
                .contentEncoding("utf-8")
                .deliveryMode(2)
                .build();

        channel.basicPublish(
            exchange,routingKey,true,props,
            jsonBody.getBytes(StandardCharsets.UTF_8));

        // Chỉ một outstanding publish trên channel này.
        channel.waitForConfirmsOrDie(10_000);
        if (returned.get()) {
            throw new IllegalStateException(
                "Message not routed to any queue");
        }
    }
}
```

**Điều kiện sử dụng:** tạo publisher channel riêng cho từng đơn vị xử lý tuần tự hoặc quản lý listener/correlation đúng khi dùng lại channel. Nếu publish nhiều messages song song, một `AtomicBoolean returned` chung sẽ **không đủ** để gắn return/confirm đúng message; phải dùng `publish sequence number`/correlation ID và callback đồng bộ hóa an toàn.

### 15.2. Claim outbox không giữ DB transaction mở qua network

Mẫu SQL PostgreSQL cho **một relay worker** lấy một item:

```sql
WITH picked AS (
    SELECT message_id
    FROM saga_outbox
    WHERE (
       state IN ('PENDING','UNKNOWN')
       AND next_attempt_at <= now()
    ) OR (
       state = 'IN_FLIGHT'
       AND lease_until < now()
    )
    ORDER BY created_at, message_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE saga_outbox o
SET state='IN_FLIGHT',
    attempts=attempts+1,
    lease_until=now()+interval '2 minutes'
FROM picked
WHERE o.message_id = picked.message_id
RETURNING o.message_id,o.destination_exchange,
          o.routing_key,o.payload,o.attempts;
```

**Mẫu claim này là điểm xuất phát, không phải implementation đầy đủ.** Cần transactions, security, retry budget, handling khi `attempts` vượt ngưỡng và **fencing/lease ownership** nếu worker A hết lease nhưng vẫn còn đang publish trong khi worker B claim lại.

### 15.3. Khi publish thành công

```sql
UPDATE saga_outbox
SET state='SENT',
    confirmed_at=now(),
    lease_until=NULL
WHERE message_id = :message_id
  AND state='IN_FLIGHT';
```

Chỉ mark `SENT` khi broker **confirm ACK** và không có mandatory return (với topology đã xác minh). `SENT` không phải `participant DONE`.

### 15.4. Khi publish lỗi hoặc timeout

```sql
UPDATE saga_outbox
SET state='UNKNOWN',
    lease_until=NULL,
    next_attempt_at = now() + interval '15 seconds'
WHERE message_id = :message_id
  AND state='IN_FLIGHT';
```

Khi result là `UNKNOWN`, relay có thể **retry cùng messageId/commandId** theo chính sách đã kiểm tra và với receiver idempotent. Không tạo ID mới và không gọi lại provider với idempotency key mới chỉ vì outbox publish chậm.

Nếu bắt buộc “không có duplicate ở downstream” mà downstream không idempotent, phải có **reconciliation/approval** thay vì auto retry; RabbitMQ không cung cấp exactly-once business effects.

### 15.5. Đặc điểm bất khả tránh: duplicate

```text
Outbox relay publish cmd-1
  ↓
RabbitMQ confirm ACK
  ↓
Relay crash trước UPDATE saga_outbox state='SENT'
  ↓
Lease hết hạn, relay mới claim cmd-1
  ↓
Publish cmd-1 lần nữa
  ↓
Inventory inbox unique(command_id=cmd-1) ngăn effect trùng
```

Đây là lý do **outbox relay và inbox idempotency phải được thiết kế cùng nhau**, không đánh giá từng thành phần như đủ để có exactly-once.

## 16. Payment gateway: ranh giới nguy hiểm nhất của saga

Đối với cổng thanh toán, một API HTTP không tham gia ACID transaction của Payment Service; timeout sau khi gửi request không cho biết provider đã thực hiện hay chưa.

### 16.1. Mẫu thao tác an toàn

```mermaid
flowchart TD
    C["AuthorizePayment(commandId)"] --> I{"Có payment operation cũ?"}
    I -->|"Có, SUCCEEDED"| OK["Trả kết quả đã ghi; không gọi lại"]
    I -->|"Có, UNKNOWN"| REC["Query/reconcile provider bằng idempotency key"]
    I -->|"Chưa"| P["Tx INSERT operation REQUESTED + COMMIT"]
    P --> H["HTTP authorize cùng idempotency key"]
    H --> R{"Provider outcome"}
    R -->|"SUCCESS"| DB["Tx mark SUCCEEDED + outbox PaymentAuthorized"]
    R -->|"DECLINED chắc chắn"| N["Tx mark FAILED + outbox PaymentDeclined"]
    R -->|"Timeout/unclear"| U["Tx mark UNKNOWN + retry reconciliation"]
    REC --> R
```

### 16.2. Thực hiện HTTP ngoài database transaction dài

Sai:

```text
BEGIN database transaction
  SELECT payment row FOR UPDATE
  gọi provider HTTP trong 30 giây
  UPDATE row
COMMIT
```

Điều này giữ lock quá lâu và **vẫn không tạo atomicity** với provider. Thay vào đó:

1. Commit durable operation intent và idempotency key.
2. Gọi provider với key không đổi.
3. Commit outcome + outbox event trong transaction riêng.
4. Nếu timeout, query provider/đối soát cho đến khi đủ bằng chứng.
5. Sau deadline, tiến hành bù theo trạng thái **đã xác minh**, không đoán.

### 16.3. Void authorization không phải refund capture

Nếu status ở provider là:

- `AUTHORIZED` chưa capture: có thể `VOID` theo khả năng provider.
- `CAPTURED`: có thể phải tạo `REFUND` (có SLA/fees).
- `VOIDED`: lệnh void trùng phải no-op/idempotent.
- `UNKNOWN`: **không gửi một refund mù** khi chưa biết có capture.

Provider-specific idempotency keys, thời hạn key và cách query status phải theo hợp đồng của gateway; không suy từ tài liệu RabbitMQ.

### 16.4. Lỗi không thể tự phục hồi

Nếu provider từ chối void vì đã settle, hoặc thiếu dữ liệu đủ xác minh, saga chuyển `MANUAL_INTERVENTION`/`REFUND_PENDING` và có owner, deadline, audit. Không coi `basicAck` của command là “tiền đã hoàn trả”.

## 17. Topology RabbitMQ cho saga: commands, results và DLQ

Một topology hợp lý cần tách:

- **Commands:** một participant sở hữu một hành động cụ thể, ví dụ `inventory.reserve.v1`.
- **Results/events:** coordinator và observers nhận kết quả cục bộ, ví dụ `inventory.reserved.v1`.
- **Parking:** các messages sai contract/hết retry cần điều tra; không trộn với normal event stream.

```mermaid
flowchart LR
    C["Order Saga Coordinator"] --> CE{"saga.commands<br/>topic"}
    CE -->|"inventory.*.v1"| IQ[("inventory.commands")]
    CE -->|"payment.*.v1"| PQ[("payment.commands")]
    CE -->|"shipping.*.v1"| SQ[("shipping.commands")]
    IQ --> I["Inventory"]
    PQ --> P["Payment"]
    SQ --> S["Shipping"]
    I --> EE{"saga.events<br/>topic"}
    P --> EE
    S --> EE
    EE --> RQ[("saga.coordinator.results")]
    RQ --> C
    IQ -->|"dead letter"| DLX{"saga.dlx"}
    PQ -->|"dead letter"| DLX
    SQ -->|"dead letter"| DLX
    RQ -->|"dead letter"| DLX
    DLX --> PARK[("saga.parking")]
```

### 17.1. Mẫu Spring AMQP Declarables

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SagaRabbitTopology {
    @Bean
    Declarables sagaTopology() {
        TopicExchange commands =
            new TopicExchange("saga.commands",true,false);
        TopicExchange events =
            new TopicExchange("saga.events",true,false);
        DirectExchange dead =
            new DirectExchange("saga.dlx",true,false);

        Queue inventory = QueueBuilder
            .durable("saga.inventory.commands")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("inventory.invalid")
            .build();
        Queue payment = QueueBuilder
            .durable("saga.payment.commands")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("payment.invalid")
            .build();
        Queue shipping = QueueBuilder
            .durable("saga.shipping.commands")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("shipping.invalid")
            .build();
        Queue inventoryResults = QueueBuilder
            .durable("saga.coordinator.inventory-results")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("coordinator.invalid")
            .build();
        Queue compensationResults = QueueBuilder
            .durable("saga.coordinator.compensation-results")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("coordinator.invalid")
            .build();
        Queue paymentResults = QueueBuilder
            .durable("saga.coordinator.payment-results")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("coordinator.invalid")
            .build();
        Queue shippingResults = QueueBuilder
            .durable("saga.coordinator.shipping-results")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("coordinator.invalid")
            .build();
        Queue parking = QueueBuilder
            .durable("saga.parking")
            .build();

        return new Declarables(
            commands,events,dead,
            inventory,payment,shipping,
            inventoryResults,compensationResults,
            paymentResults,shippingResults,parking,
            BindingBuilder.bind(inventory)
                .to(commands).with("inventory.*.v1"),
            BindingBuilder.bind(payment)
                .to(commands).with("payment.*.v1"),
            BindingBuilder.bind(shipping)
                .to(commands).with("shipping.*.v1"),
            BindingBuilder.bind(inventoryResults)
                .to(events).with("inventory.reserved.v1"),
            BindingBuilder.bind(compensationResults)
                .to(events).with("inventory.release.result.v1"),
            BindingBuilder.bind(paymentResults)
                .to(events).with("payment.*.v1"),
            BindingBuilder.bind(shippingResults)
                .to(events).with("shipping.*.v1"),
            BindingBuilder.bind(parking)
                .to(dead).with("inventory.invalid"),
            BindingBuilder.bind(parking)
                .to(dead).with("payment.invalid"),
            BindingBuilder.bind(parking)
                .to(dead).with("shipping.invalid"),
            BindingBuilder.bind(parking)
                .to(dead).with("coordinator.invalid")
        );
    }
}
```

**Lưu ý:** queue `saga.coordinator.inventory-results` chỉ bind `inventory.reserved.v1`, khớp với listener minh họa ở phần 14. `inventory.release.result.v1` được route vào `compensation-results` riêng; Payment/Shipping cũng có result queues riêng. Những queues này cần **listener/state handler tương ứng** trước khi vận hành một saga production; mã bài học chưa xây đầy đủ những handlers đó. Không bật một listener chỉ hiểu `InventoryReserved` để consume `PaymentAuthorized`, `InventoryReleased` hay `ShipmentCreated` rồi reject nhầm message hợp lệ.

### 17.2. Vì sao không dùng một queue chung cho mọi command?

Nếu Inventory, Payment và Shipping dùng cùng queue `saga.commands` với competing consumers, một `AuthorizePayment` có thể được giao cho Inventory consumer, là sai domain routing. Mỗi participant có **command queue riêng**, và exchange routing/binding bảo đảm đúng target.

### 17.3. Policy hay queue arguments?

`QueueBuilder.deadLetterExchange` tạo optional arguments khi khai báo queue. Trong production, RabbitMQ thường khuyến nghị cấu hình DLX bằng **policy** để có thể thay đổi mà không redeclare queue với arguments không tương đương.

Nếu đã hardcode x-arguments, chúng có thể ưu tiên hơn user policies. Không cố thay một queue production có dữ liệu bằng cách xóa và khai báo lại chỉ để đổi DLX.

### 17.4. Quorum queue và bảo đảm dead-letter

Nếu các command/compensation messages đặc biệt quan trọng, cân nhắc **quorum source queues** với policy phù hợp. Nhưng nhớ:

- Quorum queues **mặc định dead-letter at-most-once**, không tự bảo đảm chuyển an toàn sang DLQ.
- Cơ chế **at-least-once dead-lettering** cho quorum source cần prerequisites như `dead-letter-strategy=at-least-once` và `overflow=reject-publish`, DLX/target/broker hỗ trợ.
- Khi target không nhận, source có thể giữ pending và tạo disk/backpressure; duplicate ở target vẫn có thể xảy ra.
- **Một compensation command ở DLQ chưa được thực hiện**. Saga phải có alert, owner và kết quả bù thực tế.

Đừng nói “dùng quorum là payment chắc chắn đã được void” — quorum chỉ hỗ trợ durability/delivery trong những điều kiện xác định.

### 17.5. Cấu hình credentials

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Với `RabbitTemplate`, `CorrelationData` giúp liên kết publisher confirms với message ID. Nếu dùng custom outbox relay Java Client, confirmed/mandatory semantics phải được cấu hình ở relay đó. Không coi YAML này là câu trả lời cho business transaction boundaries.

## 18. Timeout scheduler, compensation retries và recovery

Saga coordinator cần xử lý cả những trường hợp **không nhận được result**. Deadline/timer không chỉ tồn tại trong memory; nếu coordinator restart, vẫn phải biết các saga quá hạn.

### 18.1. Durable timeout scan

Ví dụ coordinator lưu `deadline_at`. Worker quét:

```sql
SELECT saga_id, order_id, state, deadline_at
FROM order_sagas
WHERE state IN (
    'WAITING_INVENTORY','WAITING_PAYMENT','WAITING_SHIPPING',
    'COMPENSATING_PAYMENT','COMPENSATING_INVENTORY')
  AND deadline_at <= now()
ORDER BY deadline_at
LIMIT 100
FOR UPDATE SKIP LOCKED;
```

**Dùng trong DB transaction** để claim/bảo vệ state; không giữ row lock trong lúc publish hay gọi provider network.

### 18.2. Timeout decision có điều kiện

Khi quét thấy `WAITING_PAYMENT` quá hạn:

1. Lock row saga, kiểm tra state và version chưa đổi.
2. Ghi event `PAYMENT_RESULT_TIMEOUT` vào step history.
3. Chuyển `CANCELLING`/`PAYMENT_OUTCOME_UNKNOWN`, không tự giả định `DECLINED`.
4. Ghi durable outbox command `QueryPaymentStatus` hoặc `VoidAuthorization` idempotent **theo hợp đồng Payment**, không phát “refund mù”.
5. Commit, rồi outbox relay publish.
6. Khi kết quả query/void về, chuyển tiếp compensation.
7. Nếu quá nhiều lần không rõ, chuyển `MANUAL_INTERVENTION` và page owner.

### 18.3. Race giữa timer và result event

```text
Thread A: timeout worker thấy WAITING_PAYMENT
Thread B: message listener nhận PaymentAuthorized
```

Hai worker phải phối hợp bằng **row lock** hoặc optimistic version:

```sql
UPDATE order_sagas
SET state='CANCELLING',
    version=version+1,
    updated_at=now()
WHERE saga_id=:id
  AND state='WAITING_PAYMENT'
  AND version=:expected_version;
```

Nếu `rows_affected=0`, worker phải đọc lại state và quyết định tiếp, không cố ghi đè kết quả của bên kia. Cả hai paths phải kiểm tra late-result/compensation semantics.

### 18.4. Retry compensation cần backoff

Ví dụ chính sách:

| Attempt | Delay | Hành động |
|---|---:|---|
| 1 | Ngay sau quyết định bù | Gửi command với stable idempotency key |
| 2 | 5 giây + jitter | Kiểm tra status, retry nếu transient |
| 3 | 30 giây + jitter | Retry có kiểm soát |
| 4 | 2 phút + jitter | Retry + cảnh báo nếu quá SLA |
| 5 | Theo business deadline | Escalate/`MANUAL_INTERVENTION` |

Những số trên chỉ là **ví dụ**, không phải chuẩn chung. Đối với payment provider, tuân thủ retry policy/rate limits của provider và tránh tạo nhiều operations với idempotency keys mới.

### 18.5. Dùng DLX/TTL cho delayed retries có giới hạn

Một topology:

```text
Compensation queue
    │ lỗi transient + theo retry budget
    ↓
Retry delay queue (TTL)
    │ expired, broker DLX
    ↓
Compensation queue
    │ hết attempts / poison message
    ↓
Parking DLQ + alert
```

Nhưng TTL/DLX **không phải scheduler chính xác**; expired messages có thể xử lý trễ do head-of-line/queue semantics. Điều kiện giữ/đổi retry state phải ở **database/application**, không chỉ trong `x-death.count`.

Với compensation liên quan payment/fulfillment, cân nhắc scheduler dựa trên `next_attempt_at` DB và outbox thay vì topology vòng lặp TTL phức tạp; broker giữ transport, database giữ workflow state.

### 18.6. Khôi phục coordinator sau restart

Sau crash, coordinator cần:

- Đọc các saga chưa terminal và các step states từ DB.
- Chạy outbox relay cho commands/results chưa được broker xác nhận.
- Scan deadlines và compensation retry plans.
- Đối soát các pending payment/shipping operations có outcome `UNKNOWN`.
- Truy vấn các participant với `commandId`/business key khi event result bị thiếu.
- Không tự ý phát lại một command mới ID khác khi trạng thái cũ không rõ.
- Ghi audit và metrics cho mọi recovery action.

**In-memory queue hoặc `CompletableFuture` chưa lưu bền vững không phải nơi lưu trạng thái saga đáng tin khi process restart.**

## 19. Quan sát saga end-to-end và kiểm toán compensation

### 19.1. Trace identifiers

Một transaction flow nên giữ:

```json
{
  "sagaId": "saga-order-9001",
  "orderId": "order-9001",
  "step": "COMPENSATE_PAYMENT",
  "commandId": "cmd-void-saga-order-9001",
  "eventId": "evt-payment-voided-9001",
  "causationId": "evt-shipment-failed-9001",
  "correlationId": "saga-order-9001",
  "outcome": "VOIDED",
  "workflowState": "COMPENSATING_INVENTORY",
  "at": "2026-11-28T10:20:00Z"
}
```

Đây là **log ứng dụng minh họa**, không phải RabbitMQ tự tạo sẵn toàn bộ fields. Logs chứa trace không được ghi các bí mật thanh toán/PII ngoài nhu cầu có kiểm soát.

### 19.2. Các chỉ số có ý nghĩa

| Metric | Mục đích |
|---|---|
| `saga_started_total` | Số workflow mới |
| `saga_completed_total` | Tỷ lệ thành công nghiệp vụ |
| `saga_cancelled_total` | Workflow kết thúc sau bù |
| `saga_manual_intervention_total` | Việc không thể tự động giải quyết |
| `saga_compensation_pending_age_seconds` | Phát hiện bù bị kẹt lâu |
| `saga_step_latency_seconds` | Xác định bước/participant chậm |
| `saga_late_results_total` | Đo event thành công đến sau timeout/cancel |
| `saga_duplicate_commands_total` | Đo tần suất gửi lặp/ACK mất |
| `outbox_pending/unknown_count` | Phát hiện worker publish lỗi |
| `inbox_conflict_total` | Duplicate ID nhưng payload khác hoặc state conflict |
| `rabbitmq_messages_ready/unacked` | Tải trên queue và consumer |
| `dlq_compensation_messages` | Số lệnh bù cần điều tra |
| `payment_provider_unknown_age` | Cảnh báo chưa biết authorization/refund đã thực hiện |

Các metric names là **đề xuất instrumentation**, không phải tất cả đều tồn tại mặc định trong RabbitMQ exporter. Tránh `sagaId` hoặc `orderId` làm label Prometheus vì cardinality lớn; dùng trace/log/DB để tra theo ID cụ thể.

### 19.3. Dashboard nào giúp người trực vận hành?

Một dashboard saga cần trả lời:

1. Có bao nhiêu saga `COMPLETED`, `CANCELLING`, `COMPENSATING_*`, `MANUAL_INTERVENTION`?
2. Saga nào bị kẹt quá deadline, và **bước nào còn side effect chưa bù**?
3. Bao nhiêu `PaymentAuthorize UNKNOWN` chưa được provider đối soát?
4. Outbox relay nào có UNKNOWN/NACK/returns, có queue thiếu binding không?
5. Compensation DLQ có message gì, tuổi lớn nhất và owner xử lý?
6. Có spike duplicates/late results sau reconnect/failover không?

Đừng chỉ monitor “mọi RabbitMQ queue đều empty”: queue rỗng có thể do một worker đã ACK trước DB commit, không phải tất cả sagas đã hoàn tất.

### 19.4. Audit phải nối được business với transport

Các bản ghi tốt cần đối chiếu:

```text
Saga state history
    ↕ sagaId / step / commandId
Outbox publish attempt + confirm/return
    ↕ messageId / routingKey
RabbitMQ delivery / redelivery / DLQ
    ↕ eventId / causationId
Participant inbox + local transaction
    ↕ reservationId / paymentOperationKey
Provider/carrier reconciliation outcome
```

Message `x-death` giúp biết lý do message bị dead-letter, **không** phải audit đầy đủ ai phê duyệt void/refund, ai xác nhận hoàn tiền hoặc đã bù đúng số lượng.

### 19.5. Runbook cho compensation bị kẹt

Nếu Payment void không xong:

- Xem `sagaId` và `paymentOperationKey`/provider reference.
- Xác minh gateway có authorization/capture hay chưa.
- Đối chiếu message `VoidAuthorization` đã publish/ACK tại broker và Payment inbox/outbox.
- Kiểm tra error category: transient, invalid contract, auth error, settlement conflict.
- Giữ saga ở `COMPENSATING_PAYMENT`/`MANUAL_INTERVENTION`; **không** tự đánh dấu `CANCELLED`.
- Nếu phải sửa/replay, dùng **yêu cầu có phê duyệt, attempt ID, stable business idempotency key và audit trail**.
- Khi provider xác nhận đã void/refund, phát result event idempotent hoặc operator reconcile state theo workflow đã kiểm soát.

## 20. Bảo mật command, quyền hạn và phạm vi bù

Một command `RefundPayment`, `VoidAuthorization` hay `ReleaseInventory` có thể tác động tới tiền và tài sản. Việc một service có thể publish message vào RabbitMQ **không đồng nghĩa nó có quyền nghiệp vụ** để làm thao tác đó.

### 20.1. Ràng buộc quyền ở hai lớp

**Lớp broker:**

- Coordinator chỉ có quyền write tới `saga.commands` theo cấu hình được phép.
- Inventory/Payment/Shipping chỉ có quyền read các command queues thuộc service và write event exchanges.
- DLQ reader/replay executor tách khỏi consumer bình thường, hạn chế quyền read dữ liệu nhạy cảm.
- Quản lý configure/policy/queue deletion theo team hạ tầng, không cấp `administrator` cho mọi app.
- Dùng TLS, secrets manager và credential rotation trên mạng production.

**Lớp nghiệp vụ:**

- Participant xác minh command thuộc `sagaId`/`orderId` hợp lệ.
- Payment xác minh amount/currency/provider operation key, trạng thái capture/authorization trước khi void/refund.
- Inventory xác minh reservation thực sự thuộc saga và có status có thể release.
- Shipping xác minh shipment/cancel policy của carrier.
- Mọi compensation có audit/correlation và idempotency.

### 20.2. Message không phải chứng chỉ quyền

Một JSON:

```json
{
  "messageType": "payment.refund.v1",
  "sagaId": "a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "orderId": "order-9001",
  "amountMinor": 10000000,
  "currency": "VND",
  "commandId": "cmd-refund-9001"
}
```

không đủ chứng minh người phát message được phép hoàn 10.000.000 đơn vị tiền tệ nhỏ nhất theo hợp đồng provider. Payment phải xác minh invoice/payment status, số tiền được phép refund, previous refunds, approval policy và provider state. Với hệ có yêu cầu nghiêm ngặt, có thể cần **authenticated producer identity, message signatures hoặc service-to-service authorization**.

### 20.3. Data minimization và audit

Đừng đưa card numbers, secret API keys, token xác thực hoặc PII quá mức vào event body/headers. Nếu cần tham chiếu giao dịch thanh toán:

- Gửi `paymentOperationKey`/provider reference đã phân quyền thay vì dữ liệu thẻ.
- Redact logs và cảnh báo.
- Đặt retention cho DLQ và audit theo chính sách.
- Không cho công cụ replay DLQ tự bỏ qua schema/security checks.

### 20.4. Quyền replay compensation

Phát lại `VoidAuthorization` từ DLQ có thể an toàn nếu idempotency/provider status được kiểm tra. Nhưng phát lại `RefundPayment` có thể tạo hoàn tiền trùng nếu lần trước đã thành công nhưng event result mất.

Vì vậy replay tool phải:

1. Tìm đúng saga/operation/command ID.
2. Đối soát với Payment DB và provider.
3. Yêu cầu approval nếu tác động tài chính hoặc domain policy cần.
4. Gửi lại command với stable idempotency key, không tự cấp key mới.
5. Ghi audit request/attempt/result và người chịu trách nhiệm.

**Không dùng “purge DLQ” làm cách đóng các saga compensation chưa xong.**

## 21. Các anti-pattern phổ biến và cách sửa

| Anti-pattern | Vì sao nguy hiểm? | Thay thế |
|---|---|---|
| Gọi `@Transactional` quanh DB update và RabbitMQ publish rồi tin là atomic | Hai resource không mặc định cùng DB transaction | Local transaction + transactional outbox |
| Coi publisher confirm ACK là bước Payment đã thành công | Broker chỉ xác nhận publish | Chờ `PaymentAuthorized` + provider outcome |
| ACK consumer trước business commit | Crash làm mất cơ hội redelivery | ACK sau commit |
| Dùng `basicAck(tag,true)` vô tình ACK nhiều deliveries | Có thể ACK những bước chưa commit | ACK riêng `multiple=false` hoặc coordinator chặt |
| Đổi `commandId` mỗi lần retry | Provider/participant có thể coi là operation mới | Stable command ID/idempotency key |
| ReleaseInventory vô điều kiện mỗi khi nhận lệnh bù | Tăng tồn kho trùng | Row lock + reservation status guard + inbox |
| Payment timeout = DECLINED | Provider có thể đã authorize | `UNKNOWN` + query/reconciliation |
| Void authorization đã capture | Có thể phải refund, không thể void | State machine theo provider contract |
| Gửi compensation command rồi đánh dấu CANCELLED | Command có thể còn ở queue/DLQ | Chờ result được commit hoặc đối soát |
| Ignore tất cả late success | Side effect có thể tồn tại không được bù | Late-result guard và remediate |
| Dùng event timestamp làm causal ordering duy nhất | Clock skew, concurrent publish | Per-aggregate sequence/version |
| Một queue chung cho mọi participant | Competing consumers nhận sai command | Queue riêng/bindings |
| Mặc định mọi quorum DLX transfer at-least-once | Quorum source default vẫn at-most-once | Kiểm tra strategy/prerequisites |
| Retry mọi lỗi với `requeue=true` mãi | Hot poison loop, starvation | Backoff + cap + DLQ/manual |
| Giữ saga state trong JVM memory | Crash làm mất tiến độ | Durable DB state machine |
| Dùng RabbitMQ DLQ để chứng minh nghiệp vụ đã bù | DLQ là message storage/transport, không phải effect | Participant business status + audit |
| Hai workers claim cùng outbox item và thay nhau mark `SENT` | Race/duplicate/lease expiry | Atomic claim + fencing/condition + idempotent receiver |
| Xóa saga history sau compensation | Mất khả năng giải thích business repair | Append-only history, retention phù hợp |
| Gửi compensating event cho email đã gửi để “undo” | Email không thu hồi được | Thông báo đính chính |
| “Thử lại tới khi hết lỗi” không có deadline | Chi phí/API limits, saga kẹt mãi | Retry budget + escalation |

### 21.1. Dấu hiệu thiết kế đang nhầm transport với business

Hãy xem kỹ những câu phát biểu:

> “Queue không còn message, nghĩa là đơn đã thanh toán và giao xong.”

Sai vì consumer có thể ACK lỗi, DLX chuyển message sang parking, hoặc business operation còn pending.

> “Payment timeout tức là chưa lấy tiền; gửi authorize lần mới.”

Sai vì request đầu có thể đã đến provider. Cần giữ idempotency key và reconcile.

> “Gửi ReleaseInventory vào RabbitMQ xong là có thể hoàn tất đơn hủy.”

Sai vì lệnh có thể chưa được consume, bị DLQ hoặc bị participant từ chối. Cần event/result đã xác minh.

> “Chỉ cần quorum queue là saga không mất dữ liệu và không có duplicate.”

Sai vì queue durability/confirmed publish/ACK/deduplication/compensation là các ranh giới khác nhau; quorum không tạo exactly-once business outcome.

## 22. Lab theo kịch bản — saga bù khi Shipping thất bại

Lab tập trung vào **quan sát state transitions và invariants**, không tạo thanh toán/hóa đơn thật. Cần môi trường:

- RabbitMQ test vhost `rabbitmq_lab`, user được cấp quyền cho exchanges/queues trong bài.
- Java 17+, Spring Boot với `spring-boot-starter-amqp`, `spring-boot-starter-jdbc` và PostgreSQL test database.
- Cấu hình `RABBITMQ_PASSWORD` và JDBC credentials qua env/secrets.
- Mỗi participant dùng local DB/schema riêng hoặc môi trường giả lập được cách ly theo service.
- Payment Gateway **mock/stub** chấp nhận `idempotency key` và có endpoint query status; không gọi gateway thật.

### 22.1. Dữ liệu giả lập ban đầu

```sql
-- Inventory DB lab:
INSERT INTO stock_items(sku, available)
VALUES ('SKU-001', 10);

-- Coordinator DB lab:
INSERT INTO order_sagas(
    saga_id,order_id,state,deadline_at
) VALUES (
    'a393748d-1c72-4ef2-96d3-49af113ac0fe',
    'order-9001',
    'PENDING',
    now() + interval '10 minutes'
);
```

**Chỉ dùng trong database/vhost test trống.** Dữ liệu trùng từ một lần thực hành trước cần được xử lý bằng tenant/test ID mới, không `TRUNCATE` dữ liệu dùng chung.

### 22.2. Hành trình thành công qua Inventory và Payment

1. Coordinator transaction `PENDING→WAITING_INVENTORY` và insert outbox `ReserveInventory`.
2. Relay publish command tới `saga.inventory.commands`, chờ publisher confirm và kiểm tra mandatory return.
3. Inventory consumer validate `commandId/sagaId/reservationId`; commit stock available `10→8`, reservation `RESERVED` và outbox `InventoryReserved` trong **một DB transaction**.
4. Consumer Inventory ACK command sau commit.
5. Inventory relay publish result; coordinator inbox-dedupe, chuyển `WAITING_PAYMENT` và tạo outbox `AuthorizePayment`.
6. Payment mock nhận authorize với stable provider idempotency key; commit operation status `SUCCEEDED` và outbox `PaymentAuthorized`.
7. Coordinator nhận result và chuyển `WAITING_SHIPPING`, tạo outbox `CreateShipment`.

**Điểm kiểm tra:** Inventory `available=8`, một reservation, Payment có một operation thành công, saga `WAITING_SHIPPING`. Không coi queue lengths bằng 0 là điều kiện duy nhất.

### 22.3. Cho Shipping trả lỗi cố định

Đặt Shipping mock trả `ShipmentCreationFailed(reason=UNDELIVERABLE_ADDRESS)` cho `order-9001`.

Coordinator phải:

1. Ghi result/event inbox và chuyển `CANCELLING`.
2. Quyết định compensation hợp lệ: Payment chưa capture ⇒ `VoidAuthorization`.
3. Sau Payment response `PaymentVoided`, tạo outbox `ReleaseInventory`.
4. Inventory `RESERVED→RELEASED`, cộng `available=8→10` trong transaction, ghi outbox `InventoryReleased`.
5. Coordinator chỉ chuyển `CANCELLED` khi đã thấy/đối soát tất cả compensation results.

```mermaid
flowchart LR
    F["ShipmentCreationFailed"] --> C["Saga CANCELLING"]
    C --> VP["VoidAuthorization"]
    VP --> V["PaymentVoided"]
    V --> RI["ReleaseInventory"]
    RI --> R["InventoryReleased"]
    R --> FIN["Saga CANCELLED"]
```

**Đường bù phía trên là lựa chọn thứ tự theo business contract lab**. Nếu Inventory có thể release song song với Payment void, cần định nghĩa rõ khi nào saga được xem là hết trách nhiệm và cách reconcile hai responses.

### 22.4. Những lỗi cố ý inject trong lab

| Lỗi mô phỏng | Hành vi cần thấy |
|---|---|
| Outbox relay crash trước publish | Row vẫn pending, relay phục hồi gửi sau |
| Relay crash sau confirm trước mark SENT | Command trùng; Inventory inbox no-op |
| Inventory crash sau DB commit trước ACK | RabbitMQ redeliver; stock không trừ lần hai |
| Payment API timeout sau khi gateway đã authorize | Operation UNKNOWN, query provider rồi phát result; không authorize key mới |
| Shipping result đến hai lần | Coordinator inbox/state guard không phát void hai lần |
| VoidPayment result chậm | Saga vẫn COMPENSATING_PAYMENT; không tự CANCELLED |
| ReleaseInventory command đến hai lần | Available chỉ tăng lại đến 10, không thành 12 |
| `InventoryReserved` đến sau `CANCELLING` | Coordinator phát hiện late side effect, đảm bảo release/remediation |
| Release command rơi vào DLQ | Saga BLOCKED/MANUAL_INTERVENTION + alert, không đóng |
| Coordinator restart sau outbox commit | Relay tiếp tục phát từ DB, không mất command |

### 22.5. Câu truy vấn quan sát

```sql
-- Coordinator DB:
SELECT saga_id,order_id,state,inventory_state,payment_state,
       shipping_state,version,last_error
FROM order_sagas
WHERE order_id='order-9001';

SELECT message_id,routing_key,state,attempts,confirmed_at
FROM saga_outbox
WHERE saga_id='a393748d-1c72-4ef2-96d3-49af113ac0fe'
ORDER BY created_at;

SELECT step,command_id,event_id,action,from_state,
       to_state,recorded_at
FROM saga_step_history
WHERE saga_id='a393748d-1c72-4ef2-96d3-49af113ac0fe'
ORDER BY history_id;

-- Inventory DB:
SELECT reservation_id,state,sku,qty
FROM stock_reservations
WHERE order_id='order-9001';

SELECT sku,available FROM stock_items WHERE sku='SKU-001';
```

**Không chạy những SELECT trên một DB hợp nhất nếu production tách services**. Mẫu cho thấy **mỗi owner có dữ liệu tương ứng**, việc đối soát tổng hợp phải qua APIs/observability được cấp quyền.

### 22.6. Broker CLI tham khảo trong môi trường container lab

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
```

Các lệnh chỉ minh họa cách kiểm tra topology và backlog; chúng **không chứng minh** Payment đã void hoặc Inventory đã release. Cần đọc business DB và provider/carrier result.

## 23. Ma trận kiểm thử tính nhất quán saga

Các trường hợp dưới đây mô tả **kỳ vọng cần kiểm chứng**, không phải log của một lần chạy thật. Chỉ inject lỗi trên broker, database và payment/carrier mocks ở môi trường test cô lập.

| ID | Tình huống | Kết quả và invariant cần kiểm tra |
|---|---|---|
| T1 | Saga mới được tạo | `PENDING`/`WAITING_INVENTORY` có outbox tương ứng trong cùng DB transaction |
| T2 | Insert outbox lỗi trong transaction tạo saga | Cả cập nhật business và outbox rollback; không có saga “đang đợi” mà thiếu command |
| T3 | Relay không publish được vì broker down | Outbox vẫn pending/unknown; không mất command |
| T4 | Relay publish ACK, crash trước mark SENT | Command có thể gửi lại với cùng ID; participant dedupe |
| T5 | Publish tới exchange có thật nhưng không binding | Mandatory return; không mark SENT như đã route thành công |
| T6 | Exchange route tới một queue khác nhưng không đúng participant | Return có thể không xảy ra; topology contract phải được kiểm chứng |
| T7 | Inventory nhận duplicate `ReserveInventory` cùng commandId | Available chỉ trừ một lần, result có thể resend từ outbox |
| T8 | Inventory nhận cùng commandId nhưng qty khác | Báo contract conflict; không xử lý im lặng |
| T9 | Hai orders cùng reserve SKU gần hết hàng | Conditional update đảm bảo available không âm |
| T10 | Inventory local DB commit rồi consumer ACK mất | Redelivery; inbox ngăn reserve lần hai |
| T11 | Inventory commit reservation nhưng outbox event insert lỗi | Cùng transaction rollback; không có effect không có event intent |
| T12 | Inventory relay publish `InventoryReserved` trùng | Coordinator inbox/state guard không phát authorize hai lần |
| T13 | Result có sagaId hoặc commandId không khớp | Không chuyển state; cách ly/alert |
| T14 | Result được publish khi saga ở bước khác | Không áp dụng transition trái state machine |
| T15 | Payment provider timeout sau khi đã authorize | Operation UNKNOWN; reconcile cùng provider key |
| T16 | Payment request retry với **idempotency key mới** | Test phải phát hiện thao tác sai, tránh double authorization |
| T17 | Payment result đến trễ sau coordinator timeout | Không mở lại order; cần void/reconcile |
| T18 | Void command chạy trước khi authorize hoàn tất | Participant giữ cancellation intent/đối soát late authorization |
| T19 | Payment void thành công nhưng result event mất/chậm | Outbox relay/resend hoặc coordinator query state |
| T20 | Void command bị gửi hai lần | Provider/Payment operation idempotent, không void/refund thêm |
| T21 | Payment đã capture, coordinator vẫn gửi void | Participant từ chối/định tuyến refund workflow phù hợp |
| T22 | Payment capture đã settle và refund cần thủ công | Saga `MANUAL_INTERVENTION`/`REFUND_PENDING`, không tự CANCELLED |
| T23 | Shipping create thất bại vĩnh viễn | Saga bắt đầu bù, không giữ Inventory/Payment state mãi |
| T24 | Shipping label đã tạo rồi `CreateShipment` result timeout | Coordinator query carrier trước khi cancel, không tạo label mới tùy tiện |
| T25 | Carrier không cho cancel shipment đã giao | Không tuyên bố rollback; tạo return/manual workflow |
| T26 | Coordinator phát `ReleaseInventory` hai lần | Inventory state guard chỉ cộng stock một lần |
| T27 | Hai command IDs khác nhau release cùng reservation | `RESERVED→RELEASED` một lần, lần sau `ALREADY_RELEASED` |
| T28 | Release tới reservation đã `CONSUMED` | Không tự tăng available; escalate domain return |
| T29 | Release tới reservation không tồn tại | Không báo thành công bừa; reconcile late reserve |
| T30 | `InventoryReserved` đến sau saga `CANCELLED` | Mở remediation/compensation, không giữ terminal state sai |
| T31 | Hủy saga và event PaymentAuthorized chạy đồng thời | Row lock/version CAS bảo vệ transition, late success được bù |
| T32 | Hai coordinator instances cùng consume results | Inbox unique và row lock chống double advance |
| T33 | `prefetch=1` trên hai competing consumers | Vẫn có concurrency; DB state guard bảo vệ invariant |
| T34 | Consumer ACK trước local commit rồi crash | Nhận diện thiết kế sai; work có thể mất mà không DLQ |
| T35 | Consumer ACK sau commit nhưng ACK mất | Message redeliver; business effect không nhân đôi |
| T36 | Compensation message vào DLQ | Saga chưa complete; alert/owner/replay có phê duyệt |
| T37 | Quorum source dùng DLX mặc định at-most-once | Không suy ra DLQ chắc nhận message chỉ vì quorum |
| T38 | Quorum source dùng at-least-once DLX đúng prerequisites, target down | Source có thể giữ pending; cảnh báo resource/backpressure |
| T39 | Đổi dead-letter strategy khi còn pending | Kiểm tra nguy cơ xóa outstanding dead letters và change approval |
| T40 | Retry loop `basicNack(requeue=true)` không giới hạn | Không đạt; cần backoff/max attempts/parking |
| T41 | Coordinator restart khi WAITING_PAYMENT | Recovery từ DB deadlines/outbox; không mất state |
| T42 | Outbox lease hết khi worker cũ vẫn publish | Có thể duplicate; fencing/receiver idempotency |
| T43 | Publisher confirm timeout | Không coi broker chắc chắn không nhận; retry stable command ID |
| T44 | Command/result đến sai schemaVersion | Không apply trạng thái mù; cách ly và ghi lỗi |
| T45 | Notification đã gửi email trước saga cancel | Không “undo” email; gửi thông báo đính chính nếu cần |
| T46 | Một command thuộc saga khác nhưng cùng orderId | Validate ownership/generation; không bù nhầm |
| T47 | Compensating step succeeded, audit DB chưa commit | Không tự ACK/đóng saga trước khi durable state đúng |
| T48 | Saga deadline hết khi participant đang xử lý | Timeout không bằng failure; reconcile/late result |
| T49 | Một saga bị kẹt bù quá SLO | Alert + `MANUAL_INTERVENTION`, không tự mark CANCELLED |
| T50 | Đã `COMPLETED` nhưng nhận event cũ `ShipmentCreated` | Dedupe/ignore sau kiểm tra; không phát compensation mới |

### 23.1. Tập trung kiểm thử **bất biến**, không chỉ status string

Sau một testcase có reject/retry/duplicate, kiểm tra:

\[
\text{stock.available} \geq 0
\]

và (trong lab một reservation):

\[
\text{stock.available} + \text{qty đang RESERVED} = \text{tổng tồn trong scope lab}
\]

Nếu đã reserve 2 từ available 10 rồi release đúng một lần, available phải trở về **10, không phải 12**.

Ngoài ra:

- Một `commandId` không tạo hai business side effects.
- Một saga chỉ chuyển tiếp bước có expected state/version hợp lệ.
- Saga `CANCELLED` không còn authorized payment/active reservation chưa được đối soát, trừ khi có một trạng thái ngoại lệ business đã phê duyệt và biểu diễn rõ.
- `COMPLETED` phải khớp business state, không chỉ broker ACK.

### 23.2. Phân biệt “at-least-once message delivery” với “business once”

Một testcase có **hai deliveries** của `ReserveInventory` nhưng **một reservation record** là **thành công**, không phải RabbitMQ sai. Mục tiêu thực tế là **idempotent effect** dưới duplicate, không phải cố ép broker không bao giờ redeliver.

### 23.3. Ghi thông tin test có thể tái lập

Mẫu:

```text
testId
rabbitmqVersion / queueType / confirmMode / DLXPolicy
springAmqpVersion / JavaClientVersion
sagaId / orderId / commandId / eventId
initialSagaState / inventoryState / paymentState
faultInjectedAt = BEFORE_COMMIT | AFTER_COMMIT_BEFORE_ACK | ...
expectedStateTransitions
observedDBRows / outboxRows / queueDepth / DLQ
expectedInvariants
PASS / FAIL / unresolved
```

Không công bố “đã đạt 50 tests” khi chỉ có **bảng kế hoạch kiểm thử**. Cần thực thi và lưu bằng chứng trong môi trường test thật ở bước QA/triển khai sau.

## 24. Bài tập thực hành có đáp án

### Bài 1 — Local rollback có bù được Payment?

Order Service có `@Transactional`. Nó publish `AuthorizePayment` rồi update Order status; update lỗi làm DB rollback.

**Hỏi:** Có chắc Payment không authorize không?

**Đáp án:** Không. RabbitMQ publish và Payment API không mặc định tham gia DB transaction của Order. Dùng outbox và saga state machine; nếu side effect đã xảy ra, dùng bù/đối soát.

### Bài 2 — Reservation bị release hai lần

Inventory có available=8, reservation qty=2 status RESERVED. Hai `ReleaseInventory` commands đến do publisher retry.

**Hỏi:** available cuối đúng là bao nhiêu?

**Đáp án:** **10**, không phải 12. Cần row lock, state `RESERVED→RELEASED` và inbox idempotency; lần hai là no-op/ALREADY_RELEASED.

### Bài 3 — Payment timeout

Coordinator gửi authorize rồi đợi 5 giây không thấy result, nhưng provider đã nhận request.

**Hỏi:** Có được gửi một authorize command với provider key mới không?

**Đáp án:** Không. Mark outcome UNKNOWN, query/reconcile provider bằng key cũ; timeout không chứng minh thất bại.

### Bài 4 — Chọn void hay refund

Order bị hủy. Payment state `CAPTURED`, đã settle.

**Đáp án:** Không dùng void của authorization chưa capture. Cần refund/adjustment theo provider và nghiệp vụ, trạng thái `REFUND_PENDING` nếu chưa xác nhận xong.

### Bài 5 — Shipping đã bàn giao carrier

`CancelShipment` trả “cannot cancel after handoff”.

**Đáp án:** Saga không thể đơn giản rollback. Chuyển sang workflow return/recall/compensation và `MANUAL_INTERVENTION` có owner/SLA nếu cần.

### Bài 6 — Hai services cần cùng event

Inventory và Notification cùng nghe `OrderCreated` trên **một queue**.

**Đáp án:** Sai topology nếu cả hai cần nhận đầy đủ. Dùng **mỗi service một queue** bind cùng exchange; một queue có competing consumers chia message.

### Bài 7 — Publisher confirm có phải PaymentAuthorized?

Coordinator publish `AuthorizePayment` và nhận confirm ACK.

**Đáp án:** Không. Chỉ là broker xử lý publish. Chờ `PaymentAuthorized` có sagaId/commandId đúng và provider/local business outcome.

### Bài 8 — ACK sau commit bị mất

Inventory commit reservation và outbox event, gửi ACK nhưng connection mất.

**Đáp án:** Broker có thể redeliver; inbox unique command ID và reservation guard giúp không trừ stock lần hai, outbox vẫn đảm bảo result.

### Bài 9 — Compensation message trong DLQ

`VoidAuthorization` bị reject vì schema sai, vào parking DLQ; Coordinator đã gửi lệnh.

**Đáp án:** Không mark saga CANCELLED. Chưa có bằng chứng void; cần sửa contract/replay có phê duyệt và provider reconciliation.

### Bài 10 — Event cũ đến sau CANCELLING

Saga timeout Payment và bắt đầu bù. `PaymentAuthorized` đến muộn.

**Đáp án:** Không reopen đơn; xác minh authorization có tồn tại rồi đảm bảo void/refund idempotent theo provider, cập nhật saga compensation state.

### Bài 11 — Tiền đã thu và email đã gửi

Sau lỗi Shipping, hệ thống muốn undo payment capture và email xác nhận.

**Đáp án:** Payment có thể cần refund/credit note; email không thể xóa khỏi hộp thư người nhận, nên gửi thông báo đính chính. Hai hành động bù khác nhau về semantics.

### Bài 12 — Dùng delivery tag làm khóa

Một consumer lưu `deliveryTag=12` để chống trùng result event.

**Đáp án:** Sai. Delivery tag chỉ có phạm vi channel; sau reconnect tag có thể lặp. Dùng `eventId`/`commandId` và DB unique constraints.

### Bài 13 — Một saga có hai instances coordinator

Cả hai cùng nhận `InventoryReserved`.

**Đáp án:** Transactional inbox unique và `SELECT ... FOR UPDATE`/CAS state version ngăn hai lần transition, outbox message ID ổn định.

### Bài 14 — Khi nào dùng choreography?

Ba services gửi notifications độc lập sau `OrderCompleted`, không có bù lẫn nhau.

**Đáp án:** Choreography/pub-sub có thể phù hợp: mỗi service queue riêng, tự idempotent. Nhưng core order/payment/inventory consistency vẫn có thể cần orchestrated saga.

### Bài 15 — Không thể recover trong 24 giờ

Payment operation UNKNOWN một ngày, provider chưa cho xác minh vì outage.

**Đáp án:** Không tự coi là FAILED/CANCELLED. Đặt `MANUAL_INTERVENTION`/`PAYMENT_OUTCOME_UNKNOWN`, có owner, deadline, audit và quy trình đối soát/safe compensation.

### Bài 16 — Quorum queue có tự bảo đảm bù?

Hệ thống dùng quorum queue cho tất cả commands.

**Đáp án:** Không. Quorum giúp message storage/availability theo điều kiện quorum; business state, compensation correctness, provider idempotency và DLX transfer strategy vẫn phải thiết kế riêng.

### Bài 17 — Reservation đã CONSUMED

Một `ReleaseInventory` tới sau khi đơn đã xuất kho.

**Đáp án:** Không cộng available như reservation còn giữ. Cần return/stock adjustment workflow có chứng cứ, có thể manual intervention.

### Bài 18 — Chọn ranh giới saga

Flow yêu cầu đảm bảo “không thu tiền khi không có hàng”. Đặt `AuthorizePayment` trước `ReserveInventory` có phù hợp không?

**Đáp án:** Có thể hợp lệ với một số doanh nghiệp nếu authorization dễ void và quản lý hold, nhưng thường cần đánh giá tradeoffs. Nếu muốn tránh giữ tiền khi không có hàng, có thể reserve trước rồi authorize; state transition/order dependencies phải explicit, không do RabbitMQ tự quyết định.

## 25. Câu hỏi ôn tập nhanh

**Câu 1.** Saga có phải một transaction ACID kéo dài qua nhiều databases?

**Đáp án:** Không. Saga phối hợp **nhiều local transactions** và compensating actions để đạt nhất quán nghiệp vụ cuối cùng.

**Câu 2.** RabbitMQ có tự rollback Payment khi Shipping fail không?

**Đáp án:** Không. Nó chuyển lệnh/sự kiện; business service/coordinator phải quyết định void/refund phù hợp.

**Câu 3.** Giao dịch bù có phải `ROLLBACK` giao dịch cục bộ đã commit không?

**Đáp án:** Không. Đó là một **giao dịch nghiệp vụ mới**, có side effects, có thể thất bại và phải idempotent.

**Câu 4.** Vì sao refund khác void?

**Đáp án:** Void áp dụng cho authorization chưa capture theo khả năng gateway; refund xử lý tiền đã capture/settle và có thể chịu phí/SLA.

**Câu 5.** Có thể “bù” email đã gửi bằng cách xóa message RabbitMQ không?

**Đáp án:** Không. Email đã đến người nhận; nếu cần, gửi đính chính và lưu lịch sử.

**Câu 6.** Điểm pivot dùng để làm gì?

**Đáp án:** Phân biệt vùng còn có thể bù và vùng sau cam kết nghiệp vụ khó đảo ngược, nơi thường cần forward recovery/compensation khác.

**Câu 7.** Choreography và orchestration khác nhau thế nào?

**Đáp án:** Choreography để services phản ứng theo events; orchestration có coordinator phát commands và giữ saga state machine.

**Câu 8.** Choreography có thể không cần lưu state không?

**Đáp án:** Không mặc nhiên. Các services vẫn phải lưu local processing/idempotency, và hệ cần cách quan sát end-to-end outcome.

**Câu 9.** Một queue chung có giúp ba services đều nhận `OrderCreated`?

**Đáp án:** Không. Consumer cùng queue cạnh tranh; mỗi subscriber cần queue/binding riêng nếu cần đủ events.

**Câu 10.** Publisher confirm ACK cho `AuthorizePayment` chứng minh điều gì?

**Đáp án:** Broker đã xử lý publish theo semantics, không chứng minh provider đã authorize.

**Câu 11.** Manual consumer `basicAck` nên xảy ra khi nào?

**Đáp án:** Sau local DB transaction commit hoặc sau khi trách nhiệm đã được lưu bền vững vào một workflow tương đương; không ACK ngay khi chỉ nhận/gửi sang memory queue.

**Câu 12.** Nếu ACK mất sau DB commit, điều gì có thể xảy ra?

**Đáp án:** Redelivery. Inbox unique key/state guard bảo vệ side effect khỏi lặp.

**Câu 13.** Vì sao không dùng delivery tag làm idempotency key?

**Đáp án:** Tag chỉ có phạm vi channel, có thể reset/số giống nhau trên channels khác.

**Câu 14.** Khi outbox relay timeout, có được tạo commandId mới không?

**Đáp án:** Không nếu vẫn là cùng logical operation. Giữ commandId, retry có backoff và receiver idempotent; đối soát nếu effect không thể lặp an toàn.

**Câu 15.** Nếu hai `ReleaseInventory` commands trùng nhau đến, có thể cộng stock hai lần không?

**Đáp án:** Không được. Unique inbox và reservation status `RESERVED→RELEASED` dưới DB transaction/lock bảo vệ invariant.

**Câu 16.** Nếu `ReleaseInventory` tới trước `ReserveInventory`, có thể báo bù thành công không?

**Đáp án:** Không khi effect chưa rõ. Cần cancellation intent/tombstone và reconciliation để tránh late reserve giữ hàng sau khi order bị hủy.

**Câu 17.** Payment HTTP timeout có nghĩa bị từ chối chắc chắn không?

**Đáp án:** Không. Outcome `UNKNOWN`; dùng stable provider key và query/reconciliation.

**Câu 18.** Saga ở `CANCELLING` đã tương đương `CANCELLED` chưa?

**Đáp án:** Chưa. Có thể còn void/refund/release/return chưa hoàn tất.

**Câu 19.** Compensation message đang ở DLQ có nghĩa đã bù xong?

**Đáp án:** Không. Nó đang bị cách ly chờ điều tra/retry, saga cần owner và trạng thái blocked.

**Câu 20.** Quorum queues có làm saga exactly once không?

**Đáp án:** Không. Quorum hỗ trợ lưu/replication/availability theo điều kiện, không tự dedupe business effect hoặc tạo distributed ACID transaction.

**Câu 21.** Tại sao event `PaymentAuthorized` đến sau timeout vẫn cần xử lý?

**Đáp án:** Authorization có thể tồn tại, phải void/refund/reconcile; ignore event có thể để lại tiền bị giữ.

**Câu 22.** Nếu saga đã `CANCELLED` rồi Inventory báo `Reserved` muộn?

**Đáp án:** Mở remediation/compensation state và release reservation theo business guard; không giữ terminal success giả.

**Câu 23.** Một outbox row có cần đồng transaction với cập nhật business state không?

**Đáp án:** Có trong transactional outbox: atomic local DB commit bảo đảm effect và intent gửi result/command tồn tại cùng nhau.

**Câu 24.** Outbox + inbox bảo đảm không có duplicate message không?

**Đáp án:** Không. Chúng giúp **business effects idempotent** và phục hồi sau lỗi dù message có thể được gửi/giao lại.

**Câu 25.** Một saga có nhiều events đồng thời thì dùng gì để bảo vệ transition?

**Đáp án:** Row-level lock hoặc optimistic version/CAS trong coordinator DB, với schema/command validation và inbox unique.

**Câu 26.** Chọn per-order sequence hay timestamp để chống xử lý sai thứ tự?

**Đáp án:** Sequence/version do nguồn có thẩm quyền cấp phù hợp hơn khi cần causal ordering; timestamp client có thể bị clock skew.

**Câu 27.** Đặt `prefetch=1` cho hai consumers có làm mọi DB commits FIFO không?

**Đáp án:** Không. Hai consumers vẫn có thể xử lý song song; cần per-key ordering/state guards ở application.

**Câu 28.** Vì sao không nên gọi Payment provider trong một DB transaction kéo dài?

**Đáp án:** Giữ locks lâu gây contention mà vẫn không tạo atomicity với HTTP provider. Persist intent, gọi provider bằng idempotency key, rồi persist outcome.

**Câu 29.** Hệ thống có thể đóng saga chỉ nhờ mọi RabbitMQ queue trống không?

**Đáp án:** Không. Cần đối chiếu business DB, provider/carrier outcomes, compensation results và pending outbox/DLQ.

**Câu 30.** Saga thất bại sau pivot có phải luôn chạy bù ngược tất cả steps?

**Đáp án:** Không. Một số tác dụng phụ không thể đảo hoặc cần regulatory adjustment; thiết kế forward recovery/manual intervention theo domain contract.

## 26. Tài liệu tham khảo

Tài liệu về saga là **mẫu kiến trúc ứng dụng**, còn RabbitMQ docs mô tả cơ chế vận chuyển và bảo đảm broker. Khi triển khai, phải đối chiếu **RabbitMQ version, queue type, Java Client/Spring AMQP version và API contract của payment/shipping provider**.

- [Microsoft Learn — Saga distributed transactions pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/saga): orchestration, choreography, compensations và các bước không thể bù.
- [Microservices.io — Saga pattern](https://microservices.io/patterns/data/saga.html): nhiều local transactions, choreography/orchestration, semantic locking và isolation concerns.
- [Microservices.io — Transactional outbox](https://microservices.io/patterns/data/transactional-outbox.html): giải quyết dual-write giữa business DB và broker.
- [Microservices.io — Idempotent consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html): duplicate handling và processed message IDs.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): xác nhận của consumer/publisher, manual ACK, delivery tag, NACK.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`/`basic.return`, unroutable publish và reliability của producer.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, FIFO enqueue, multiple consumers và các giả định ordering.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn outstanding deliveries.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, routing/policies và giới hạn transfer.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limit và điều kiện at-least-once dead lettering.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failures, redeliveries, duplicate, restart/recovery.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, consumer callbacks, confirms, returns và recovery.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): MANUAL/AUTO ACK, concurrency và prefetch.
- [Spring AMQP — Listener Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): error handling, retry/reject semantics.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlation data, publisher confirms/returns.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): local transaction boundaries và `@Transactional`.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks và `SELECT ... FOR UPDATE`.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): concurrency/consistency trong local database.

### 26.1. Những câu hỏi cần chứng minh trong dự án thực tế

| Câu hỏi | Kiểm tra ở đâu? |
|---|---|
| Payment có authorize/void/capture/refund thật không? | Payment DB + provider status/idempotency API |
| Inventory release có đúng số lượng và không trùng? | Reservation DB, transaction/unique keys |
| Coordinator có phát command sau DB commit không? | Saga DB + outbox, relay confirmations |
| Result event có được xử lý đúng một lần về effect? | Inbox + saga version history |
| Message nào không route hoặc đang DLQ? | Exchange bindings, returns, source/DLQ metrics |
| Consumer đã ACK sau commit hay trước? | Code path, transaction integration tests |
| Timeout do network hay business failure? | Participant/provider tracing và reconciliation |
| Workflow sau pivot có cần forward recovery? | Domain policy, carrier/provider legal obligations |
| Có thể replay command bù an toàn không? | Operation state, idempotency key, approval và audit |
| Saga nào stuck quá SLO? | Durable saga state, deadline monitor, manual queue |

## 27. Tổng kết

**Saga là một phương pháp đạt tính nhất quán nghiệp vụ qua nhiều local transactions; RabbitMQ là lớp truyền lệnh và sự kiện, không phải bộ điều phối transaction phân tán.** Khi Inventory đã reserve, Payment đã authorize và Shipping thất bại, hệ thống phải **thực hiện các compensating business transactions hợp lệ** như void authorization và release reservation, đồng thời ghi nhận những bước không thể đảo ngay (refund, return shipment, credit note, email đính chính).

Thiết kế saga đáng tin cần **state machine bền vững, hợp đồng command/result với định danh ổn định, transactional outbox + idempotent inbox, manual ACK sau local commit, publisher confirms/returns, retry/backoff, timeout reconciliation, xử lý late success và kiểm soát compensation theo trạng thái domain**. Coordinator không được đánh dấu `CANCELLED` chỉ vì đã publish lệnh bù; phải có result/đối soát đủ để chứng minh các side effects đã được giải quyết.

Quorum queues, DLX/DLQ, prefetch, routing và confirms giúp xây pipeline đáng tin hơn, nhưng **không tự biến at-least-once messaging thành exactly-once business effects**. Một saga chỉ thực sự an toàn khi cùng lúc bảo vệ **database invariants, provider idempotency, compensation correctness, observability và quyền thao tác**. Kết quả cần đo không phải “mọi queue đã trống”, mà là **Order, Inventory, Payment, Shipping và những nghĩa vụ bù còn tồn đọng đã đạt một trạng thái nghiệp vụ nhất quán, có thể kiểm chứng và khôi phục**.
