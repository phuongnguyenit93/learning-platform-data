# Saga, compensation và xử lý workflow thất bại trên Alibaba Cloud

## 1. Bài toán: giao dịch đơn hàng không nằm trong một database

Một ứng dụng thương mại điện tử chạy **Spring Boot trên Alibaba Cloud ECS/ACK** có các dịch vụ:

- **Order Service:** lưu đơn hàng vào **ApsaraDB RDS/PolarDB**.
- **Inventory Service:** đặt giữ số lượng sản phẩm trong RDS khác.
- **Payment Service:** yêu cầu cổng thanh toán **authorize/hold** một khoản tiền.
- **Shipping Service:** đặt chỗ giao hàng ở hệ thống logistics.
- **Notification Service:** phát sự kiện qua **ApsaraMQ for RocketMQ** để gửi email/SMS.
- **Orchestrator:** điều phối bằng **CloudFlow (Serverless Workflow)** và **Function Compute**, hoặc ứng dụng orchestration tự quản.

Nếu từng dịch vụ dùng database/API riêng, không thể bọc toàn bộ trong một transaction MySQL **BEGIN ... COMMIT/ROLLBACK** duy nhất. Một luồng có thể thực hiện ba thao tác thành công rồi thất bại ở bước thứ tư. Trong môi trường cloud, lỗi còn có dạng **timeout không biết kết quả**, **network partition**, **task chạy trùng**, **webhook đến muộn**, **workflow bị dừng**, **resource throttling** hoặc **dependency tạm ngừng**. Việc chỉ retry không thể chữa mọi trường hợp, và thao tác “rollback” trong Saga **không giống hoàn nguyên ACID**.

**Saga** là mẫu tổ chức một **chuỗi local transactions**, kèm các **compensating actions** khi không thể hoàn thành luồng. Thay vì một transaction toàn cục giữ khóa xuyên nhiều dịch vụ, Saga chấp nhận các trạng thái trung gian và hướng tới **eventual consistency** thông qua tiến độ bền vững, retry, bù trừ, đối soát và can thiệp thủ công khi cần.

Bài **“Saga, compensation và xử lý workflow thất bại”** nằm trong chương **API và điều phối ứng dụng** của dịch vụ học **CLOUD_PROVIDERS_ALIBABA**. Nội dung bám phạm vi xây dựng và vận hành Alibaba Cloud: tài khoản/RAM, VPC, ECS/ACK, RDS, OSS, Function Compute, CloudFlow, EventBridge/ApsaraMQ, kiểm thử, bảo mật, quan sát và kiểm soát chi phí.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **ACID transaction, Saga, compensation, TCC, outbox/inbox, retries và distributed locks**.
2. Thiết kế **orchestration** hoặc **choreography** dựa trên số bước, độ phức tạp, nhu cầu audit/approval và failure domains.
3. Vẽ **forward flow và reverse compensation plan**, hiểu compensation là **nghiệp vụ ngược**, không phải đảo ngược thời gian.
4. Quản lý **trạng thái workflow bền vững**, transaction ID, step ledger, idempotency keys và kiểm tra kết quả chưa rõ.
5. Dùng **CloudFlow new FDL** với Task, Retry, Catch, Choice/Fail khi có ích; phân biệt new/legacy syntax.
6. Thiết kế tích hợp **Function Compute, RocketMQ, EventBridge, RDS, OSS và hệ thống bên ngoài** an toàn.
7. Xử lý các tình huống **transient error, permanent error, timeout, duplicate callbacks, late success, partial compensation**.
8. Áp dụng **timeouts, exponential backoff, retry budgets, circuit breaker, DLQ và human escalation** đúng tầng.
9. Đo **business success, saga duration, compensation success, stuck executions, cost per workflow**.
10. Thực hành một Saga đơn hàng giả có lỗi chủ đích, expected outcomes và rollback/cleanup trong sandbox.

### 1.2. Giới hạn kiến thức và môi trường

- Trọng tâm triển khai là **CloudFlow phiên bản mới** (FDL mới năm 2026) và **Function Compute**, nhưng **Saga là design pattern**, không phải một nút Alibaba Cloud tự động giải quyết mọi giao dịch phân tán.
- **CloudFlow Retry** chỉ thử lại state; **Catch** chuyển sang state xử lý lỗi theo cấu hình. CloudFlow **không tự cung cấp compensation nghiệp vụ** cho các bước đã commit.
- Cú pháp FDL **cũ** dùng các trường chữ thường như **version/type/steps/goto**. FDL **mới** dùng **Type: StateMachine, SpecVersion, StartAt, States, Next, Retry, Catch**. Không trộn hai phiên bản trong cùng YAML.
- Ví dụ function/SQL là **mẫu học tập**; phải kết hợp SDK/auth, timeout, IAM, schemas và chính sách của hệ thống thật trước khi production.
- Không chạy giao dịch thanh toán thật, yêu cầu hoàn tiền thật hoặc xóa kho dữ liệu production để thử Saga.

## 2. Tại sao transaction ACID truyền thống không đủ?

### 2.1. Một transaction chỉ bảo đảm phạm vi resource của nó

Trong **một** MySQL/InnoDB database, có thể dùng local transaction:

~~~sql
START TRANSACTION;

UPDATE inventory SET available = available - 1
WHERE sku = 'SKU-DEMO-1' AND available >= 1;

INSERT INTO inventory_reservation (reservation_id, order_id, sku, qty)
VALUES ('res-001','ord-001','SKU-DEMO-1',1);

COMMIT;
~~~

Phần này có thể bảo đảm **atomicity** nếu schema, row-locking, constraint và transaction usage đúng. Nhưng nếu sau COMMIT cần gọi API cổng thanh toán, RDS **không biết** cổng thanh toán đã authorize khoản tiền hay chưa. ROLLBACK ở RDS **không thể trả lại tiền, xóa email đã gửi hoặc hủy vận đơn ở đối tác**.

### 2.2. Vì sao không đơn giản dùng distributed XA/2PC?

**Two-phase commit (2PC)/XA** có thể phối hợp những resource managers hỗ trợ giao thức, nhưng cần đồng thuận, giữ trạng thái/khóa, recovery coordinator, compatibility và hiệu năng chấp nhận được. Một API logistics hoặc bên thanh toán thường **không phải XA participant**. Workflow kéo dài vài phút/giờ không thích hợp giữ khóa RDS liên tục.

Saga chọn hướng khác: **commit từng local step**, nếu step sau thất bại thì thực hiện **compensating steps**. Phải đối mặt với trạng thái trung gian và không có rollback tức thì giống ACID.

### 2.3. Ví dụ năm local transactions

| Bước forward | Local transaction/side effect | Compensation tương ứng |
|---|---|---|
| T1 — CreatePendingOrder | RDS Orders: NEW → PENDING | C1 — MarkOrderCancelled |
| T2 — ReserveInventory | RDS Inventory: giữ 1 SKU | C2 — ReleaseReservation |
| T3 — AuthorizePayment | Cổng thanh toán giữ tiền, chưa capture | C3 — VoidAuthorization |
| T4 — ReserveShipment | Đối tác logistics giữ slot | C4 — CancelShipmentReservation |
| T5 — ConfirmOrder | RDS Orders: PENDING → CONFIRMED | C5 — Chuyển trạng thái/cancellation workflow theo contract |

Nếu **T4** thất bại và T1–T3 đã commit, thường phải chạy **C3 → C2 → C1**. Nếu T4 báo timeout, phải tra **shipment reservation ID** trước: đối tác có thể đã tạo slot dù client không nhận ACK, khi đó cũng cần **C4**. Không chạy compensation dựa chỉ vào một HTTP status.

**Lưu ý thứ tự:** C4, C3, C2, C1 là **phương án nếu các side effects tương ứng tồn tại**. Không áp C5 sau đơn đã CONFIRMED một cách mù quáng; cần cancellation flow riêng để không phá những hợp đồng giao hàng/đối soát đã bắt đầu.

## 3. Thuật ngữ thiết yếu và ranh giới bảo đảm

| Khái niệm | Diễn giải | Sai lầm thường gặp |
|---|---|---|
| **Saga ID** | Định danh workflow nghiệp vụ, bền qua retries/replay | Dùng requestId HTTP thay đổi mỗi retry |
| **Local transaction** | Thay đổi có ACID trong một resource | Gọi API ngoài bên trong DB transaction dài |
| **Compensation** | Action tạo tác dụng nghiệp vụ ngược để khôi phục invariant | Tin có thể “undo” email đã gửi |
| **Orchestrator** | Thành phần quyết định bước tiếp theo và lưu progress | Chỉ là REST controller chạy tuần tự trong RAM |
| **Choreography** | Dịch vụ phát/nhận events để tự quyết định hành động | Không có owner của flow tổng thể |
| **TCC** | Try–Confirm–Cancel với khả năng giữ tài nguyên | Nhầm TCC với cứ gọi refund sau charge |
| **Idempotency** | Lặp yêu cầu cùng khóa cho kết quả nghiệp vụ không bị lặp | Broker bảo đảm chỉ gửi đúng một lần |
| **Inbox/outbox** | Ghi nhận inbound events/outbound events cùng local transaction | Publish broker sau DB commit không có recovery |
| **Timeout ambiguity** | Hết thời gian chờ nhưng side effect có thể đã xảy ra | Timeout = thất bại chắc chắn |
| **Retry budget** | Số lần/thời gian tối đa để thử lại | Retry vô hạn khiến dependency chết hẳn |
| **Compensation ledger** | Lịch sử step đã làm, cần bù trừ, đang bù trừ | Chỉ lưu state hiện tại của order |
| **Eventual consistency** | Các subsystem nhất quán sau khi hoàn tất/khắc phục | Mọi màn hình đều đúng ngay sau HTTP 202 |
| **Business invariant** | Điều kiện phải luôn/đến cuối được bảo vệ | Tồn kho âm, tiền đã giữ nhưng đơn mất |
| **Quarantine/manual review** | Tình trạng cần người xử lý khi tự động không an toàn | Bỏ qua lỗi và báo Saga succeeded |

### 3.1. Không có “rollback toàn cục tự động”

Ví dụ gửi email “Đơn đã xác nhận” rồi sau đó shipping thất bại. Một compensation gửi email “Đơn bị hủy” **không làm email trước biến mất**. Nếu đã **capture thanh toán**, hành động hoàn tiền có thể mất ngày, phát sinh phí, và hoàn tiền thất bại. Vì vậy **đặt những hành động khó đảo ngược sau cùng** khi có thể.

### 3.2. Trạng thái PENDING là một tính năng, không phải bug

Trong Saga, API có thể trả:

~~~json
{
  "orderId": "ord-001",
  "sagaId": "saga-001",
  "status": "PENDING",
  "statusUrl": "/orders/ord-001/status"
}
~~~

HTTP **202 Accepted** có nghĩa yêu cầu được nhận để xử lý; **không** có nghĩa toàn bộ Saga đã thành công. Consumer/GUI phải đọc progress hoặc nhận sự kiện về **CONFIRMED/CANCELLED/NEEDS_ATTENTION**, thay vì hiển thị thanh toán thành công khi chưa biết bên payment.

## 4. Hai mô hình Saga: orchestration và choreography

### 4.1. Orchestration — điều phối tập trung

~~~mermaid
flowchart TD
  START["Start Saga\nOrderPending"] --> INV["Reserve Inventory T2"]
  INV --> PAY["Authorize Payment T3"]
  PAY --> SHIP["Reserve Shipment T4"]
  SHIP --> CONF["Confirm Order T5"]
  CONF --> DONE["COMPLETED"]
  SHIP -->|fail| CSHIP["CancelShipment if created"]
  PAY -->|fail| CPAY["VoidAuthorization if created"]
  INV -->|fail| CINV["ReleaseReservation if created"]
  CSHIP --> CPAY
  CPAY --> CINV
  CINV --> CORDER["MarkOrderCancelled C1"]
  CORDER --> END["COMPENSATED or MANUAL_REVIEW"]
~~~

Orchestrator quyết định các nhánh và ghi progress. Trên Alibaba Cloud có thể dùng **CloudFlow** để gọi Function Compute hoặc service APIs. Ưu điểm: dễ nhìn toàn bộ luồng, auditing, branching, timeouts, error-handling, human approvals. Nhược điểm: coordinator trở thành nơi chứa logic luồng và version migration; nếu không giữ nhật ký bền vững, một lỗi coordinator vẫn có thể làm mất sự thật nghiệp vụ.

### 4.2. Choreography — dịch vụ tự nghe sự kiện

~~~mermaid
sequenceDiagram
  participant O as Order Service
  participant MQ as ApsaraMQ RocketMQ
  participant I as Inventory
  participant P as Payment
  participant S as Shipping
  O->>MQ: OrderCreated
  MQ->>I: OrderCreated
  I->>MQ: InventoryReserved
  MQ->>P: InventoryReserved
  P->>MQ: PaymentAuthorized
  MQ->>S: PaymentAuthorized
  S->>MQ: ShipmentReservationFailed
  MQ->>P: ShipmentReservationFailed -> VoidAuthorization
  MQ->>I: PaymentVoided -> ReleaseStock
  MQ->>O: InventoryReleased -> CancelOrder
~~~

Choreography giảm coordinator tập trung, các service phản ứng qua event bus. Tuy nhiên **truy vết trạng thái và xử lý lỗi xuyên nhiều consumers khó hơn**, dễ sinh coupling qua event names và “event spaghetti”. Cần **correlation/saga IDs, ownership, schema contract, dead-letter/replay và monitoring toàn chuỗi**. Không được coi chỉ có sự kiện lỗi là compensation đã hoàn tất: phải chờ các sự kiện **PaymentVoided, InventoryReleased** đã được xác minh.

### 4.3. Chọn mô hình

| Tiêu chí | CloudFlow orchestration | Event choreography |
|---|---|---|
| Ít bước, chỉ một service | Có thể overkill | Cũng có thể overkill |
| Nhiều bước, nhánh lỗi rõ | Dễ hình dung, dễ audit | Logic rải ở nhiều services |
| Cần human approval/wait | Phù hợp callback/wait state | Cần tự xây timer/state coordination |
| Hệ thống nhiều teams độc lập | Có thể tạo coupling vào coordinator | Mỗi team quản consumer, cần contracts |
| Phân tích failure path | Execution history khá rõ | Trace/correlation qua MQ là bắt buộc |
| Versioning luồng đang chạy | Cần kiểm tra version/executions | Cần compatibility cho event schemas |
| Độ trễ cực thấp | Express mode là một lựa chọn | Broker/API hops tạo độ trễ |
| Traffic lớn và operations dài | Cân nhắc state transitions/cost, Standard mode | Cân nhắc broker costs/retries |
| Side effects có bù trừ phức tạp | Explicit compensation branch dễ kiểm tra | Saga status phải tổng hợp từ events |

**Lựa chọn thực tế:** với đơn hàng gồm 4–6 bước có business owner rõ, thường bắt đầu bằng **orchestration**. Khi có nhiều subsystems độc lập và sự kiện có hợp đồng ổn định, choreography hoặc **hybrid** (CloudFlow điều phối business lifecycle, MQ phát notifications/analytics) có thể hợp lý.

## 5. Saga khác TCC, transaction message và workflow job

### 5.1. Saga compensation so với TCC

**TCC — Try, Confirm, Cancel**:

- **Try:** đặt giữ tài nguyên, ví dụ tồn kho reservation token hoặc payment authorization.
- **Confirm:** xác nhận dành tài nguyên/hoàn tất (commit business reservation).
- **Cancel:** giải phóng reservation khi không đi tiếp.

TCC hiệu quả khi participant hỗ trợ **reservation semantics**, thường làm rõ isolation và ràng buộc thời gian giữ tài nguyên. Saga tổng quát hơn: mỗi bước là một local transaction có thể đã commit và compensation là một **hành động mới** (refund, hủy booking). Không phải mọi API có “delete/cancel” đều là TCC.

### 5.2. RocketMQ transactional messages giải quyết phần nào?

**ApsaraMQ for RocketMQ 5.x transactional messages** giúp gắn việc publish message với **local transaction** của một producer theo giao thức half-message/checkback. Nó **không bao trùm các bước của một Saga qua Inventory RDS, payment gateway, shipping provider và OSS**. Người học vẫn phải thiết kế idempotency, retry, business state và compensation downstream.

### 5.3. Outbox bảo vệ chuyển trạng thái, không thay Saga

Một transaction ở Order Service có thể ghi đồng thời:

1. Order status = PENDING.
2. Outbox event = OrderCreated.

Một worker/CDC publish event từ outbox, retry khi broker lỗi. Điều này ngăn **DB commit nhưng mất event**. Nhưng nếu payment thất bại sau khi inventory thành công, vẫn cần **Saga compensation**, không thể chỉ publish outbox rồi bỏ qua.

## 6. Thiết kế một Saga đơn hàng: state machine và business invariants

### 6.1. Trạng thái tổng thể

| Trạng thái | Ý nghĩa | Có thể chuyển tới |
|---|---|---|
| **NEW** | Yêu cầu hợp lệ, chưa bắt đầu | PENDING |
| **PENDING** | Đang làm forward steps | CONFIRMED / COMPENSATING / NEEDS_REVIEW |
| **CONFIRMED** | Mọi forward step cần thiết đã xác nhận | Fulfillment lifecycle riêng |
| **COMPENSATING** | Đang hoàn tác các side effects đã ghi nhận | COMPENSATED / NEEDS_REVIEW |
| **COMPENSATED** | Đã làm các compensations cần thiết; nghiệp vụ hủy | Terminal của Saga |
| **NEEDS_REVIEW** | Không rõ kết quả hoặc bù trừ không hoàn tất | Operator resolution |
| **FAILED** | Lỗi không thể xử lý theo policy, đã ghi nhận nguyên nhân | Manual remediation/restart có kiểm soát |

**FAILED không nên có nghĩa “không còn side effect”**. Cần chứa mã nguyên nhân và compensation status. Nếu cần phân biệt nhiều loại failure, dùng các trường **forwardStatus/compensationStatus/businessOutcome** thay vì chỉ một enum.

### 6.2. Trạng thái mỗi bước

| Field | Ví dụ | Vai trò |
|---|---|---|
| saga_id | saga-20261129-001 | Correlation xuyên services |
| step_name | AUTHORIZE_PAYMENT | Business action định danh |
| step_status | NOT_STARTED / IN_PROGRESS / SUCCEEDED / UNCERTAIN / FAILED | Biết nên tiến/đối soát |
| attempt | 2 | Nhận diện retry, giới hạn |
| idempotency_key | saga-id + step-name | Khóa ổn định qua retry |
| external_reference | auth-9821 | Dùng void/lookup/payment reconciliation |
| result_hash/reference | SHA-256 của output đã được bảo vệ | Đối chiếu không log PII |
| compensation_name | VOID_AUTHORIZATION | Action ngược nếu thành công |
| compensation_status | NOT_NEEDED / PENDING / SUCCEEDED / FAILED | Theo dõi riêng |
| timeout_at | 2026-11-29T08:15:00Z | Deadline theo nghiệp vụ |
| occurred_at/updated_at | UTC timestamp | Audit, timeout sweeper |
| owner / error_code | payment-team / GATEWAY_TIMEOUT | Routing incident |

### 6.3. Bốn invariants tối thiểu

1. **Không trừ tồn hai lần:** một reservation_id/saga_id chỉ chiếm quantity một lần.
2. **Không capture khi chưa đủ điều kiện:** chỉ capture sau trạng thái chuẩn bị được owner xác nhận.
3. **Không hủy một khoản thanh toán đã capture bằng void:** sau capture cần refund workflow riêng, có trạng thái PENDING_REFUND.
4. **Không báo CONFIRMED khi bất kỳ bước bắt buộc còn UNCERTAIN hoặc COMPENSATING**.

Một business state có thể **tạm thời không đồng nhất** giữa các services nhưng phải có **đường rõ ràng tới hoàn tất, bù trừ hoặc manual review**. Nếu chỉ định nghĩa CONFIRMED/FAILED, không thể mô tả các tác vụ thật đang treo.
## 7. Compensation không phải đảo ngược thời gian

### 7.1. Phân loại side effects theo khả năng bù trừ

| Bước | Có thể hoàn tác? | Compensation an toàn |
|---|---|---|
| Giữ tồn kho (reservation) | Thường có | Release đúng reservation token; không tăng tồn tùy tiện |
| Đặt giữ thanh toán (authorize) | Thường có nếu chưa capture | Void đúng authorization ID |
| Đặt giữ slot vận chuyển | Có thể có trước cutoff | Cancel hold, tra trạng thái nếu timeout |
| Ghi object tạm vào OSS | Có thể xóa trong phạm vi sở hữu | Delete/versioned rollback theo key + checksum, không xóa dữ liệu người khác |
| Ghi nội dung vào bảng staging | Thường có nếu isolated | Đánh dấu invalid, dọn có lifecycle thay vì DELETE không kiểm soát |
| Capture tiền | Không thể “uncapture” như chưa từng xảy ra | **Refund** là giao dịch bù mới, có phí/trễ |
| Gửi email/SMS | Không thể thu hồi | Gửi thông báo đính chính, audit |
| Giao hàng đã xuất kho | Thường không thể hủy tức thì | Return Merchandise Authorization/đơn hoàn |

**Compensation phải dựa vào business identity, không dựa vào phép toán ngược đơn giản.** Ví dụ nếu đã đặt giữ 2 SKU, hãy **release reservation_id** thay vì “cộng 2 vào available” bất kể trạng thái; với retry, cộng 2 hai lần sẽ làm tồn kho ảo.

### 7.2. Chạy bù trừ theo thứ tự ngược

Nếu T1 → T2 → T3 → T4 thành công, rồi T5 thất bại, thường chạy **C4 → C3 → C2 → C1**. Mỗi compensation cần biết:

- Bước forward đã **thực sự tạo side effect** chưa?
- Compensation có thể được gọi **nhiều lần** mà vẫn giữ kết quả đúng không?
- Có downstream action nào dựa trên forward output không?
- Nếu compensation lỗi tạm thời, có thể **retry** hoặc cần human escalation không?
- Nếu side effect irreversible, cần **business remediation** gì?
- Có deadline/cutoff nào cấm bù trừ trễ không?

~~~mermaid
sequenceDiagram
  participant W as Workflow/CloudFlow
  participant O as Orders RDS
  participant I as Inventory
  participant P as Payment
  participant S as Shipping
  W->>O: T1 Create PENDING
  O-->>W: OK
  W->>I: T2 Reserve stock
  I-->>W: reservation-001
  W->>P: T3 Authorize payment
  P-->>W: auth-001
  W->>S: T4 Reserve shipping
  S-->>W: Permanent failure
  W->>P: C3 Void authorization auth-001
  P-->>W: Voided
  W->>I: C2 Release reservation-001
  I-->>W: Released
  W->>O: C1 Mark CANCELLED
  O-->>W: COMPENSATED
~~~

**Chỉ bù trừ các bước có side effects cần bù**; nếu payment chưa authorize thì C3 là no-op. **Nhưng** nếu payment trả timeout sau khi thực sự authorize, C3 phải tìm/void authorization theo **idempotency key hoặc external reference**, không coi là chắc chắn không có gì.

### 7.3. Compensation phải idempotent

Với inventory reservation:

- Lần 1 gọi **ReleaseReservation(reservation_id)** thành công nhưng workflow chết trước khi ghi SUCCEEDED.
- Lần 2 retry cùng **reservation_id** phải trả kết quả “already released”, không cộng tồn lại.
- Trường hợp reservation_id không tồn tại: kiểm tra có phải **chưa từng reserve** (safe no-op) hay dữ liệu bị mất/corruption (NEEDS_REVIEW).
- Trường hợp reservation đã được **confirmed/consumed**: không thể release; cần luồng trả hàng/điều chỉnh tồn riêng.

Thiết kế API không nên chỉ dùng **POST /inventory/+2**, mà nên dùng **POST /reservations/{id}/release** với idempotency key và state guard.

### 7.4. Bù trừ có thể thất bại

Ví dụ VoidAuthorization gặp HTTP 503. Không được lập tức mark toàn Saga COMPENSATED. Trạng thái nên là **COMPENSATION_PENDING** hoặc **NEEDS_REVIEW**, rồi:

1. Retry transient theo policy.
2. Tra trạng thái payment bằng idempotency/external ID nếu response không rõ.
3. Sau hết budget, tạo incident/ticket, giữ state không thành công.
4. Chọn liệu có thể release stock độc lập khi payment void còn chờ.
5. Nếu một compensation độc lập với compensation khác, có thể tiếp tục các bước an toàn để giảm thiệt hại, nhưng phải giữ **pending liabilities**.
6. Đối soát sau khi recover và đóng Saga chỉ khi tất cả điều kiện tương ứng đạt.

**Không có bảo đảm mọi compensation cuối cùng sẽ thành công**, đặc biệt với hệ thống bên thứ ba hết hạn authorization, bị khóa account hay mất vùng dịch vụ.

## 8. Thiết kế thứ tự các bước để giảm chi phí bù trừ

### 8.1. Đặt bước không thể đảo ngược cuối cùng

Một trình tự gợi ý:

1. **Validate** order/tenant/schema và quota, chưa có side effect.
2. **Reserve inventory** có thể release.
3. **Authorize payment** (hold, chưa capture) có thể void.
4. **Reserve shipping slot** còn trong thời gian hủy.
5. **Confirm/capture** khi các điều kiện sẵn sàng.
6. **Publish notification** sau khi trạng thái cuối đã bền vững; nếu event publish thất bại dùng outbox.

Ở đây **capture** còn có rủi ro refund; nếu business chỉ cho capture sau khi hàng sẵn sàng thì bước 5 phải có điều kiện rõ. Không bao giờ giả định hoàn tiền tức thì miễn phí.

### 8.2. Khi các bước có thể chạy song song

Có thể đồng thời kiểm tra inventory và rate shipping quotes nếu chúng **chỉ đọc**, nhưng chạy **reserve inventory** và **authorize payment** song song nghĩa là khi một nhánh thất bại, nhánh kia có thể vẫn đang chạy và **hoàn tất trễ**. Phải chờ xác định kết quả từng nhánh trước compensation.

~~~mermaid
flowchart TD
    A["Start parallel reservations"] --> I["Inventory reserve"]
    A --> P["Payment authorize"]
    I --> JOIN["Join / reconcile outcomes"]
    P --> JOIN
    JOIN --> CHK{"Both confirmed?"}
    CHK -->|Yes| NEXT["Confirm order"]
    CHK -->|No or timeout| WAIT["Inspect both results including late success"]
    WAIT --> COMP["Void existing auth, release existing reservation"]
    COMP --> FIN["COMPENSATED or NEEDS_REVIEW"]
~~~

**Parallel state failing** không đồng nghĩa service ở nhánh còn lại không tạo side effect. Nếu CloudFlow stop/cancel chỉ best-effort, vẫn phải truy vấn external resources trước khi đưa Saga về CANCELLED.

### 8.3. Timeout theo business deadline

| Bước | Timeout request | Retry budget | Business deadline minh họa |
|---|---:|---|---|
| Reserve inventory | 2–3 giây | 2–3 lần transient | 30 giây |
| Authorize payment | 5–10 giây | Theo idempotency provider | 2 phút |
| Reserve shipping | 3–5 giây | Theo provider | 2 phút |
| Confirm order | 2–3 giây | Internal retry | 3 phút |
| Void/Release | Tùy service | Có thể dài hơn forward | Escalate sau 5 phút |

**Đây là số minh họa, không phải giới hạn của Alibaba Cloud.** Chính sách phải được owner phê duyệt, xét gateway timeout, SLO, expiry hold và retry. Deadline tổng bao gồm **thực thi + backoff + callback waits + compensation**.

## 9. Phân loại lỗi: không phải mọi lỗi đều phải retry

### 9.1. Ma trận quyết định

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Transient network | FC timeout tới RDS, HTTP 503 | Retry bounded; sau đó tra kết quả |
| Throttling/quota | FC.ResourceThrottled, RocketMQ quota | Backoff+jitter, giảm concurrency |
| Permanent validation | Sai schema, thiếu orderId | Fail-fast, không tạo side effect |
| Business rejection | Hết hàng, payment declined | Compensation các bước trước, mark rejected |
| Timeout ambiguous | Payment authorize timeout | Query provider bằng idempotency key trước khi void/retry |
| Retryable conflict | RDS deadlock/optimistic version conflict | Retry transaction ngắn với backoff |
| Security violation | Tenant mismatch, invalid token | Không retry mù; audit/quarantine |
| Parallel branch failure | Inventory fail nhưng payment vẫn chạy | Join/query completion state rồi bù |
| Compensation failure | Void/Release 503 | Retry và NEEDS_REVIEW khi cạn |
| Workflow stopped | Operator StopExecution | Xác minh external task có side effect, sweeper |
| Duplicate invocation | HTTP retry, MQ redelivery | Idempotency keys + unique DB constraints |
| Late callback | Payment success sau CANCELLED | Reconcile và void/refund/alert theo policy |
| Poison message | Event version không hỗ trợ | DLQ đúng cơ chế và repair |

**Quy tắc:** phân loại lỗi trước khi retry; retry một lỗi dữ liệu **không thể tự sửa** chỉ tăng latency và chi phí.

### 9.2. Retry, Catch, compensation và DLQ khác nhau

- **Retry:** thử lại **chính action** vì lỗi có khả năng tự hết.
- **Catch:** sau khi retry không giải quyết, chuyển luồng sang **state khác** (ví dụ BeginCompensation).
- **Compensation:** business action **tạo side effect ngược** với idempotency riêng.
- **DLQ:** lưu event không xử lý được để điều tra khi có queue; **không phải trạng thái rollback của Saga**.
- **Manual review:** con người quyết định khi kết quả ambiguous hoặc tự động không an toàn.

Một Saga có thể có cả năm cơ chế, nhưng mỗi tầng cần **retry budget độc lập** để tránh **CloudFlow retry × FC async retry × MQ retry × HTTP SDK retry** thành hàng trăm lượt gọi.
## 10. Timeout và sự bất định: “không nhận ACK” không đồng nghĩa “không làm”

### 10.1. Hai nhánh thực tế của một timeout

~~~mermaid
sequenceDiagram
  participant W as CloudFlow
  participant F as Payment Function
  participant G as Payment Gateway
  W->>F: Authorize(saga-001)
  F->>G: HTTP POST with stable idempotency key
  G-->>F: authorization-9821 created
  Note over F,W: Function timed out before returning output
  W-->>W: FnF.TaskTimeout or retry or catch
  W->>G: Lookup by merchant reference / key
  G-->>W: AUTHORIZED auth-9821
  W->>G: VoidAuthorization(auth-9821)
  G-->>W: VOIDED
~~~

Nếu **không có API lookup** và response thất lạc, system có thể không biết có charge/hold. Không nên tự ghi “Payment FAILED” rồi hủy đơn hoàn toàn. Chuyển **UNCERTAIN → NEEDS_REVIEW**, dùng webhook/sao kê/reconciliation job; có thể chờ một khoảng phù hợp trước khi quyết định.

### 10.2. Idempotency key phải ổn định

Một key nên được tạo theo business operation:

~~~text
sagaId:     saga-20261129-001
operation:  AUTHORIZE_PAYMENT
key:        saga-20261129-001:AUTHORIZE_PAYMENT:v1

Retry lần 1: cùng key
Retry lần 2: cùng key
Re-execution có chủ đích tạo operation version mới: cần đối soát
~~~

Không dùng **request ID ngẫu nhiên mới cho mỗi retry** khi gọi payment gateway vì provider có thể hiểu là authorization mới. Idempotency key cần scope theo **tenant/merchant/account** và retention được biết, không giả định provider ghi nhớ mã mãi mãi.

### 10.3. Race: compensation đã bắt đầu thì forward có thể hoàn tất trễ

Giả sử PaymentAuthorize timeout, Saga bắt đầu Void, nhưng PaymentAuthorize cuối cùng báo success qua webhook trễ. Cần cơ chế chống race:

- **State version/CAS:** khi state đã COMPENSATING, không ghi ngược thành AUTHORIZED.
- **Fencing token/execution attempt:** downstream chỉ chấp nhận kết quả version hợp lệ.
- **External reference lookup:** void đúng authorization vừa được tạo.
- **Pending compensation reconciliation:** sau callback success trễ, xác nhận auth đã void hoặc tạo nhiệm vụ void mới.
- **Never mark DONE while liabilities remain:** order không CONFIRMED nếu payment/stock/shipping không nhất quán.

Dùng **optimistic locking** trong RDS theo điều kiện saga_id/version hoặc điều kiện state machine; không tin thứ tự arrival của HTTP callbacks là thứ tự business.

### 10.4. Timeout ở các lớp khác nhau

| Timeout | Thực sự có nghĩa gì? | Có tự hủy side effect không? |
|---|---|---|
| HTTP client connect timeout | Chưa kết nối được trong thời hạn | Không chứng minh request chưa tới |
| HTTP read timeout | Chờ kết quả quá hạn | **Không** |
| Function Compute invocation timeout | Runtime không hoàn tất kịp thời | External API có thể đã làm |
| CloudFlow Task Timeout | Workflow không nhận trạng thái thành công trong thời hạn | Không chắc; cần reconcile |
| CloudFlow overall Timeout | Execution quá business/runtime limit | Không tự rollback các bước trước |
| MQ message visibility timeout | Message có thể được giao lại | Worker cũ có thể vẫn chạy |
| Provider hold expiry | Reservation/payment hold hết hạn | Phải xác nhận trạng thái thực |

Khi nhiều timers chồng nhau, **shortest timeout** có thể gây phản hồi lỗi trước khi provider hoàn tất, dẫn đến retry tạo duplicate. Timeout budget phải thống nhất từ API Gateway/ALB/CloudFlow đến FC và bên thứ ba, đồng thời có idempotency.

## 11. Durable Saga journal: tiến độ phải sống sót sau restart

### 11.1. RDS schema tối giản

~~~sql
-- Dùng database thử nghiệm MySQL/InnoDB, không chạy production.
CREATE TABLE saga_instance (
  saga_id VARCHAR(128) NOT NULL PRIMARY KEY,
  order_id VARCHAR(128) NOT NULL,
  status VARCHAR(40) NOT NULL,
  version BIGINT NOT NULL DEFAULT 0,
  deadline_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  UNIQUE KEY uk_saga_order (order_id)
) ENGINE=InnoDB;

CREATE TABLE saga_step (
  saga_id VARCHAR(128) NOT NULL,
  step_name VARCHAR(80) NOT NULL,
  forward_status VARCHAR(32) NOT NULL,
  compensation_status VARCHAR(32) NOT NULL DEFAULT 'NOT_NEEDED',
  attempt_count INT NOT NULL DEFAULT 0,
  operation_key VARCHAR(255) NOT NULL,
  external_reference VARCHAR(255) NULL,
  error_code VARCHAR(100) NULL,
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (saga_id, step_name),
  UNIQUE KEY uk_step_operation (operation_key)
) ENGINE=InnoDB;
~~~

**Cần bổ sung production:** tenant_id, data masking, encryption, audit retention, ownership/region, outbox table, lookup indexes, dữ liệu phân vùng/TTL và policy credential rotation. Không lưu payment token, card number, PII nguyên bản trong saga_step.

### 11.2. Optimistic transition

~~~sql
-- Chỉ cập nhật khi vẫn ở trạng thái mong đợi và version đúng.
UPDATE saga_instance
SET status='COMPENSATING', version=version+1
WHERE saga_id='saga-20261129-001'
  AND status='PENDING'
  AND version=3;

-- Kiểm tra ROW_COUNT trên cùng connection ngay sau UPDATE.
SELECT ROW_COUNT() AS affected_rows;
~~~

Trong **MySQL**, ROW_COUNT() phải đọc ngay sau UPDATE trên **cùng connection**. Nếu affected_rows=0, đọc trạng thái mới và quyết định retry/duplicate/conflict; không ghi đè bất chấp version. Không nên giữ một DB transaction mở trong khi đang chờ Function Compute gọi external API trong nhiều phút.

### 11.3. Journal không chỉ dùng cho logging

CloudFlow lưu execution history theo dịch vụ, nhưng **business ledger** có vai trò khác:

- Dùng **saga_id** để tìm Order khi request HTTP thất bại nhưng workflow có thể vẫn chạy.
- Xác định **step đã tạo side effect** và external reference cần bù.
- Tránh chạy compensation hai lần khi người vận hành restart workflow.
- Đối soát với RDS/partner khi workflow history hết retention hoặc metadata thiếu.
- Lưu quyết định **manual review** và người phê duyệt.
- Bảo vệ invariant khi nhiều executions/callbacks đua trên cùng một order.

Không ghi JSON payload đầy đủ hay secrets vào CloudFlow state input/output. Chỉ mang **IDs, trạng thái, checksum và references**; dữ liệu nhạy cảm truy từ RDS/OSS private bằng quyền kiểm soát.

### 11.4. Journal write nên atomic với local business effect

Ví dụ Inventory Service có bảng **inventory_reservation** và **inbox_event** trong một RDS. Một handler nên:

1. Bắt đầu local transaction.
2. INSERT idempotency key vào inbox (unique constraint).
3. Kiểm tra available quantity và reservation state.
4. Giữ stock và INSERT reservation record.
5. Ghi Saga step result/reply outbox trong **cùng transaction nếu chung database**.
6. COMMIT.
7. Trả thông tin reference/ACK cho orchestrator.
8. Nếu response mất, retry dùng cùng key, truy lại reservation ID cũ.

Nếu Saga journal ở database khác với resource đã commit, **không có atomicity tự động** giữa hai DB; cần outbox/reconciliation và trạng thái **UNCERTAIN**, không cam kết tất cả cùng commit.

### 11.5. Trạng thái compensation phải độc lập

Một bảng saga_step có thể có:

~~~text
step=RESERVE_STOCK
forward_status=SUCCEEDED
compensation_status=SUCCEEDED

step=AUTHORIZE_PAYMENT
forward_status=SUCCEEDED
compensation_status=FAILED
error_code=PAYMENT_GATEWAY_503

saga_instance.status=NEEDS_REVIEW
~~~

Không mark toàn Saga COMPENSATED khi còn một bước bù lỗi. Việc ReleaseStock thành công không khiến PaymentVoid cũng thành công; operator phải xem toàn bộ **liabilities** còn treo.
## 12. CloudFlow (Serverless Workflow) làm orchestrator trên Alibaba Cloud

### 12.1. CloudFlow giải quyết điều gì?

**CloudFlow** là dịch vụ quản lý state và execution cho workflows trên Alibaba Cloud. Mỗi flow có các Task states, nhánh Choice, Parallel/Map, Wait, Success/Fail và cơ chế Retry/Catch. Các Task có thể gọi **Function Compute** hoặc Alibaba Cloud API được tích hợp. Dịch vụ lưu execution history và theo dõi trạng thái step theo khả năng của product.

Một kiến trúc áp dụng:

~~~mermaid
flowchart LR
    USER["User / Client"] --> GATE["API Gateway / ALB"]
    GATE --> ORDER["Spring Boot Order API\nRDS PENDING + outbox"]
    ORDER --> START["StartExecution\nsagaId/orderId"]
    START --> FLOW["CloudFlow execution\nstate machine"]
    FLOW --> FC["Function Compute\nbusiness adapters"]
    FC --> RDS["RDS/PolarDB\nSaga journal + local TX"]
    FC --> PAY["Payment provider API"]
    FC --> SHIP["Logistics API"]
    FC --> OSS["OSS / encrypted evidence"]
    FLOW --> MQ["ApsaraMQ / EventBridge\nstatus events"]
    FLOW -.-> OBS["CloudMonitor + SLS/ARMS"]
    MQ --> WORKER["ACK/ECS consumers\nidempotent inbox"]
~~~

**Vai trò CloudFlow:** quyết định đường chạy và retry/catch, lưu trạng thái execution. **Vai trò Function Compute/Service:** kiểm tra business invariants, ghi local transactions, gọi external APIs và tạo compensation. **Vai trò RDS Saga Journal:** giữ trạng thái business/side effects đủ để recover độc lập với lịch sử execution của workflow.

### 12.2. New FDL so với legacy FDL

Theo tài liệu Alibaba Cloud cập nhật tháng 03/2026, CloudFlow đã nâng cấp FDL:

| Ý nghĩa | Legacy FDL | New FDL |
|---|---|---|
| Khai báo flow | type: flow | **Type: StateMachine** |
| Version | version: v1 | **SpecVersion: v1** |
| Các bước | steps | **States** và **StartAt** |
| Bước tiếp | goto | **Next** |
| Dữ liệu đầu vào | inputMappings | **InputConstructor** |
| Dữ liệu đầu ra | outputMappings | **OutputConstructor** |
| Lặp | foreach | **Map** |
| Thời gian retry | multiplier | **BackoffRate** |
| Mã lỗi | error/cause | **Code/Detail** |

**Không trộn cú pháp**: ví dụ YAML cũ trong tài liệu dùng chữ thường và FnF legacy khác. Bài này sử dụng **new FDL Type: StateMachine**; nếu Console đã triển khai flow cũ thì phải dùng công cụ chuyển đổi và xác minh trong Workflow Studio trước khi sửa.

### 12.3. State types và nơi nên đặt xử lý lỗi

| State | Vai trò | Lưu ý với Saga |
|---|---|---|
| **Task** | Gọi FC hoặc service API | Đặt Retry/Catch theo error class |
| **Choice** | Rẽ nhánh theo state/result | Phân biệt verified success và unknown |
| **Parallel** | Nhiều nhánh đồng thời | Một nhánh lỗi không chắc ngừng side effect nhánh khác |
| **Map** | Xử lý danh sách items | Bù trừ từng item, giữ ledger |
| **Wait** | Chờ thời gian/callback | Không giữ RDS transaction mở |
| **Pass** | Chuyển/reshape dữ liệu | Không thay thế write business state |
| **Succeed** | Kết thúc thành công | Chỉ khi tất cả invariants đạt |
| **Fail** | Kết thúc có lỗi | Có thể dùng mã NEEDS_REVIEW hoặc SAGA_COMPENSATED |

**Bẫy:** CloudFlow Retry/Catch được định nghĩa trên **Task, Parallel, Map** theo tài liệu. Một lỗi do Flow timeout hoặc StopExecution cần **operator/sweeper** bổ sung; không nên trông chờ mọi kết thúc bất thường sẽ tự rẽ vào compensation branch.

## 13. Ví dụ CloudFlow new FDL: Saga đặt giữ tồn kho và payment

Ví dụ dưới đây minh họa **hướng điều phối** gồm giữ tồn, authorize payment, xác nhận đơn và các compensation. Giả định **Order đã được tạo PENDING bền vững trước StartExecution**, và mỗi FC adapter tra Saga journal bằng sagaId, có idempotency và quyền hạn phù hợp.

~~~yaml
# New CloudFlow FDL (2026). Chỉ dùng với FC functions SANDBOX.
# Thay ARN placeholders bằng ARN đúng region/account, role đủ quyền.
Type: StateMachine
Name: order-saga-009
SpecVersion: v1
Description: Reserve, authorize and compensate a demo order
Timeout: 900
StartAt: ReserveStock
States:
  - Type: Task
    Name: ReserveStock
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/reserve-stock/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.ResourceExhausted
          - FC.InternalServerError
        Description: retry transient reserve errors
        MaxAttempts: 2
        IntervalSeconds: 2
        BackoffRate: 2
        MaxBackoffSeconds: 8
    Catch:
      - Errors:
          - FnF.ALL
        Description: reserve failed or its outcome is uncertain
        OutputConstructor:
          reason: RESERVE_FAILED
        Next: ReleaseStockIfPresent
    Next: AuthorizePayment

  - Type: Task
    Name: AuthorizePayment
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/authorize-payment/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.ResourceExhausted
        Description: retry before invocation only
        MaxAttempts: 2
        IntervalSeconds: 3
        BackoffRate: 2
    Catch:
      - Errors:
          - FnF.ALL
        Description: reconcile possible authorization and compensate
        OutputConstructor:
          reason: AUTHORIZE_FAILED_OR_UNCERTAIN
        Next: VoidAuthorizationIfPresent
    Next: ConfirmOrder

  - Type: Task
    Name: ConfirmOrder
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/confirm-order/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Catch:
      - Errors:
          - FnF.ALL
        Description: confirm outcome uncertain; inspect before any refund
        OutputConstructor:
          reason: CONFIRM_UNCERTAIN
        Next: RecordManualReview
    Next: Finished

  - Type: Task
    Name: VoidAuthorizationIfPresent
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/void-auth-if-present/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.InternalServerError
        Description: bounded void retry
        MaxAttempts: 3
        IntervalSeconds: 5
        BackoffRate: 2
    Catch:
      - Errors:
          - FnF.ALL
        Description: leave liability for manual investigation
        Next: RecordManualReview
    Next: ReleaseStockIfPresent

  - Type: Task
    Name: ReleaseStockIfPresent
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/release-stock-if-present/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Catch:
      - Errors:
          - FnF.ALL
        Description: release or inventory status unknown
        Next: RecordManualReview
    Next: MarkCancelled

  - Type: Task
    Name: MarkCancelled
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/mark-order-cancelled/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Catch:
      - Errors:
          - FnF.ALL
        Description: status update failed
        Next: RecordManualReview
    Next: CompensationFinished

  - Type: Task
    Name: RecordManualReview
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/record-manual-review/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Next: ManualFailure

  - Type: Fail
    Name: ManualFailure
    Code: SAGA_NEEDS_REVIEW
    Detail: Saga requires reconciliation or manual compensation
    End: true

  - Type: Fail
    Name: CompensationFinished
    Code: SAGA_COMPENSATED
    Detail: Forward operations cancelled by compensations
    End: true

  - Type: Pass
    Name: Finished
    End: true
~~~

### 13.1. Ý nghĩa của ví dụ

- Sau **ReserveStock**, nếu không chắc có reservation, **ReleaseStockIfPresent** phải **lookup** và release-idempotent, không tăng tồn vô điều kiện.
- Sau **AuthorizePayment**, nếu lỗi/timeout, **VoidAuthorizationIfPresent** tìm authorization theo stable key trước khi void. Nếu chưa có authorization, nó trả safe no-op.
- Sau **ConfirmOrder**, kết quả timeout có thể là **đơn đã CONFIRMED**; ví dụ chuyển **NEEDS_REVIEW** thay vì tự void payment. Trong production có thể thêm một FC **ReconcileOrderConfirmation** trả trạng thái xác thực và Choice để tiếp tục/compensate.
- **RecordManualReview** phải ghi state/ticket bền vững. Nó cũng có thể thất bại; khi ấy CloudFlow execution failed nhưng **sweeper định kỳ** vẫn phải tìm các Saga chưa đóng trong RDS.
- Kết thúc **CompensationFinished** dùng state **Fail** để metrics phân biệt business cancellation với workflow completed. Không phải cứ có Fail state là compensation đã thất bại; Saga journal cần ghi business outcome.
- **CloudFlow không tự biết Saga journal**; các FC functions phải triển khai chính xác các kiểm tra và trạng thái. Việc ví dụ gọi tên “IfPresent” không tự làm nó idempotent.

### 13.2. Những thứ chưa được một tệp YAML bảo đảm

- FC functions tồn tại, ARN đúng, RAM role được cấp invocation permissions.
- Saga journal được cập nhật **atomic với local transaction** hoặc có reconciliation khi không thể atomic.
- Không duplicate side effects khi FC/CloudFlow retry hoặc người vận hành restart workflow.
- Catch không biến business decline thành transient retry.
- Deadline tổng và các retries không làm client mất thông tin sagaId.
- Callback/payment response có signature validation.
- Các step outputs **không chứa secrets/PII**, và workflow data passing đúng schema.
- Manual review có owner/on-call, durable queue/ticket và kế hoạch xử lý.
- Gia hạn/thu hồi resource và xóa artifacts lab sau khi hoàn tất.

### 13.3. Bẫy về InputConstructor/OutputConstructor

**CloudFlow new FDL** có cơ chế truyền **Input, Output, Context và Global**. Một Task có Catch có thể tạo output mới; **failed Task không có success output**. Nếu không dùng **Catch OutputConstructor**, bước kế tiếp có thể thiếu thông tin lỗi. Trong ví dụ, các FC actions lấy đầu vào gốc qua **$Context.Execution.Input**, còn **Catch OutputConstructor.reason** là metadata để quan sát/nhánh downstream. Không nên giả định một Task tự giữ toàn bộ fields input qua mọi phép mapping.

Mẫu tham số một Task thường:

~~~yaml
Parameters:
  resourceArn: acs:fc:{regionId}:{accountId}:functions/myfunction/LATEST
  invocationType: Sync
  body.$: $Context.Execution.Input
~~~

Nếu cần truyền riêng **reservationId/authorizationId**, hãy lấy từ **RDS Saga journal** hoặc dùng input/output mapping mới đã được kiểm chứng trong Workflow Studio. Không lưu mã token thanh toán hoặc customer data trong Workflow execution input, vì execution history có thể được người vận hành xem.

## 14. CloudFlow Retry và Catch: thứ tự, lỗi và ranh giới

### 14.1. Retry luôn được đánh giá trước Catch

Theo tài liệu chính thức **CloudFlow Error handling** cập nhật tháng 03/2026:

1. Task/Parallel/Map gặp lỗi.
2. So các **Retry** rules theo thứ tự khai báo.
3. Thực hiện retry theo **MaxAttempts, IntervalSeconds, BackoffRate, MaxBackoffSeconds** nếu match.
4. Khi retries không giải quyết được, so các **Catch** rules theo thứ tự.
5. Chuyển **Next** tương ứng; nếu không match, lỗi lan ra execution theo runtime semantics.

**Rules cụ thể phải đứng trước FnF.ALL** để không vô tình retry validation errors. Chỉ đặt retry cho những lỗi **an toàn gọi lại**; lỗi timeout mơ hồ của payment cần idempotency+lookup trước khi retry.

### 14.2. Ví dụ Retry/Catch riêng biệt

~~~yaml
Retry:
  - Errors:
      - FC.ResourceThrottled
      - FC.ResourceExhausted
    Description: temporary capacity retry
    MaxAttempts: 3
    IntervalSeconds: 2
    BackoffRate: 2
    MaxBackoffSeconds: 16
Catch:
  - Errors:
      - FnF.TaskTimeout
    Description: timeout may have caused external side effect
    OutputConstructor:
      reason: TIMEOUT_UNCERTAIN
    Next: ReconcileExternalOutcome
  - Errors:
      - FnF.ALL
    Description: other failures
    OutputConstructor:
      reason: UNKNOWN_ERROR
    Next: RecordManualReview
~~~

Trong ví dụ, **ReconcileExternalOutcome** và **RecordManualReview** phải là các states tồn tại trong flow thực. Không dán phần snippet rời rạc rồi nghĩ nó là state machine deploy được.

### 14.3. Mã lỗi cần ánh xạ về logic nghiệp vụ

| Error | Gợi ý xử lý | Có retry mặc định? |
|---|---|---|
| **FC.ResourceThrottled** | Giảm rate/concurrency, backoff | Có nếu an toàn |
| **FC.ResourceExhausted** | Quota/capacity; dùng budget/backoff | Có giới hạn |
| **FC.InternalServerError** | Lỗi nội bộ tạm thời | Có thể retry nếu idempotent |
| **FC.Unknown** | Function error không phân loại | Không nên mù quáng |
| **FnF.TaskTimeout** | Task không hoàn tất theo deadline | **Reconcile trước** nếu side effect |
| **FnF.Timeout** | Toàn flow timeout | Sweeper/manual review; không chắc Catch chạy |
| **FnF.ALL** | Catch-all | Chỉ dùng cuối danh sách |
| **Payment.Declined** | Từ chối nghiệp vụ | No retry, compensate |
| **Inventory.InsufficientStock** | Hết hàng | No retry, mark terminal |
| **Order.InvalidTenant** | Vi phạm access | No retry, security audit |
| **Payment.GatewayTimeout** | Không biết auth đã tạo hay chưa | Lookup, idempotency, then decide |

Các **custom error names** chỉ có tác dụng khi function/adapters ném/ánh xạ đúng error code sang CloudFlow. Không tin HTTP 200 có JSON body error sẽ tự được Catch: adapter phải chuyển **business failure** thành state failure hoặc explicit Choice phù hợp.

## 15. Chọn CloudFlow integration mode đúng bước

New CloudFlow hỗ trợ ba chế độ tích hợp:

| Chế độ | Khi nào dùng | Cảnh báo |
|---|---|---|
| **RequestComplete** | API ngắn, Function Compute synchronous | Trả response không chứng minh side effect hoàn tất nếu FC chỉ enqueue async |
| **WaitForSystemCallback** | Cloud service job async hỗ trợ báo kết quả | Stop execution có thể không hủy job bên dưới |
| **WaitForCustomCallback** | External system/human approval/task token callback | Token bảo mật, callback duplicate/late, timeout/fencing |

### 15.1. RequestComplete

Task gọi FC sync, chờ response và đi tiếp. Chỉ dùng khi function **thực sự hoàn tất business action và ghi journal bền vững** trước khi trả success. Nếu function chỉ publish một event rồi trả về ngay, Saga chỉ chứng minh **enqueue accepted**, không chứng minh payment/stock đã được xử lý.

### 15.2. WaitForSystemCallback

Dành cho job async có khả năng báo completion tự động. Theo tài liệu 2026, khi dừng workflow, CloudFlow thử cancel underlying job **best-effort**. Một job không hủy được vẫn chạy và **tiếp tục tính phí**, thậm chí có thể commit side effect sau khi Saga đã bắt đầu compensate. Phải có **task identity, cancellation token, state reconciliation và budget**.

### 15.3. WaitForCustomCallback

Orchestrator phát **task token** cho worker bên ngoài (ECS/ACK) hoặc tác vụ human approval, rồi chờ **ReportTaskSucceeded/ReportTaskFailed**. Thiết kế:

1. Token chỉ gửi qua kênh được xác thực, không đưa vào public URL/log.
2. Worker ghi local transaction và outbox/job result bền vững.
3. Callback phải chứa **sagaId + stepName + attempt/fencing version**.
4. Callback đến trễ sau timeout/cancel phải bị kiểm tra state, không tự chuyển order thành CONFIRMED.
5. Callback trùng phải idempotent.
6. Nếu callback không bao giờ đến, sweeper đọc journal/job state và xử lý NEEDS_REVIEW.
7. Với Approval human, lưu who/when/decision và deadline; không dùng token hết hạn để phê duyệt muộn.

### 15.4. Không gọi API third-party tùy ý mà bỏ qua bảo mật

CloudFlow hỗ trợ **HTTP:Request** trong các tích hợp nhất định, nhưng với payment API cần quản credential, mTLS/TLS, tenant isolation, idempotency và audit. Thường nên dùng **Function Compute adapter** để áp policy, input validation và secret retrieval. Không đưa raw gateway secret vào FDL Parameters hoặc execution history.

### 15.5. Standard mode so với Express mode

Theo tài liệu **CloudFlow Standard mode and Express mode** cập nhật tháng 03/2026:

| Khía cạnh | Standard mode | Express mode |
|---|---|---|
| Mục tiêu | Long-running durable workflows | High-throughput/low-latency API orchestration |
| Thời gian tối đa nêu trong tài liệu | **1 năm** | **5 phút** |
| Execution | Asynchronous, lưu trạng thái mỗi bước | Synchronous, trả kết quả khi hoàn tất |
| Delivery | **At-least-once**, một step có thể chạy hơn một lần | Retry system errors, client phải có retry policy phù hợp |
| Callback modes | RequestComplete, WaitForSystemCallback, WaitForCustomCallback | **RequestComplete only** |
| Execution history | Full history qua APIs | Khả năng history/queries khác theo release |
| Use case Saga | Chờ phê duyệt, shipment lâu, recovery sau gián đoạn | Saga ngắn khi tất cả steps hoàn tất trong vài giây/phút |

Với mẫu new FDL ở mục 13 đặt **Timeout: 900 giây (15 phút)**, cần **chọn Standard mode**; dán vào Express mode giới hạn 5 phút sẽ không phù hợp. **Với Saga Standard, idempotency là bắt buộc** vì nền tảng có thể chạy lại step khi phục hồi. Nếu dùng callback từ ACK/ECS hoặc con người, cũng phải chọn Standard mode theo tài liệu. Kiểm tra quota/thời hạn hiện hành của region và loại workload trước khi deploy.
## 16. Local transaction trong RDS: reserve/release tồn kho an toàn

### 16.1. Schema đặt giữ tồn kho

Mỗi reservation gắn với **saga_id + sku** để thực hiện một side effect duy nhất. Ví dụ đơn hàng chỉ có một SKU; đơn có nhiều SKU cần khóa hoặc ledger theo từng item.

~~~sql
-- Chỉ thực thi trong database sandbox.
CREATE TABLE inventory_balance (
  sku VARCHAR(64) PRIMARY KEY,
  on_hand BIGINT NOT NULL,
  reserved BIGINT NOT NULL DEFAULT 0
) ENGINE=InnoDB;

CREATE TABLE inventory_reservation (
  saga_id VARCHAR(128) NOT NULL,
  sku VARCHAR(64) NOT NULL,
  qty BIGINT NOT NULL,
  status VARCHAR(24) NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
     ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY(saga_id, sku)
) ENGINE=InnoDB;

INSERT INTO inventory_balance (sku, on_hand, reserved)
VALUES ('SKU-DEMO-1', 10, 0);
~~~

**Không thể đặt quantity âm hoặc zero**; kiểm tra input trước DB và bảo vệ concurrency. Các cột balance nên có validation/constraints thích hợp, đồng thời vẫn dùng conditional update để ngăn oversell.

### 16.2. Reserve — hai bước nằm trong cùng RDS transaction

~~~text
INPUT: sagaId, sku, qty > 0
BEGIN TRANSACTION
  INSERT inventory_reservation(sagaId,sku,qty,'PENDING')
      -- Nếu duplicate primary key:
      -- đọc reservation cũ; cùng qty và status HELD => idempotent success
      -- nếu qty khác => conflict/manual review
  UPDATE inventory_balance
      SET reserved=reserved + qty
      WHERE sku=? AND on_hand-reserved >= qty
  IF affected_rows != 1:
      ROLLBACK => business outcome OUT_OF_STOCK
  UPDATE inventory_reservation
      SET status='HELD'
      WHERE saga_id=? AND sku=? AND status='PENDING'
  COMMIT
OUTPUT: reservation key (sagaId, sku)
~~~

**Quy tắc:** INSERT PENDING và balance update phải cùng một transaction, nên nếu UPDATE không thành công thì reservation insert cũng rollback. Đối với concurrent duplicate requests, unique key chặn một bản thứ hai; handler chờ/đọc lại row cũ sau transaction theo isolation. Nếu có **multiple line items**, cần lock ordering ổn định để giảm deadlocks và thiết kế rollback toàn bộ đơn khi một SKU thiếu.

### 16.3. Release — bù trừ đúng một lần

~~~text
INPUT: sagaId, sku
BEGIN TRANSACTION
  SELECT reservation FOR UPDATE WHERE saga_id=? AND sku=?
  IF reservation missing:
      classify never-reserved vs data inconsistency
  IF status='RELEASED':
      COMMIT => idempotent success
  IF status='HELD':
      UPDATE inventory_balance SET reserved=reserved-qty
      WHERE sku=? AND reserved >= qty
      UPDATE reservation SET status='RELEASED'
      COMMIT => compensation success
  IF status='CONSUMED'/'SHIPPED':
      ROLLBACK => cannot release; manual process
~~~

**Không dùng** lệnh bù trừ đơn thuần UPDATE balance SET reserved=reserved-qty không kèm reservation state. Nếu CloudFlow retry một lần release đã commit nhưng response timeout, balance sẽ bị giảm lần nữa. Thiết kế dùng **SELECT ... FOR UPDATE và trạng thái RELEASED** để lần hai trở thành no-op.

### 16.4. Tại sao compensation cần condition/constraints?

Một worker khác có thể thực hiện **confirm inventory** sau reserve trước khi compensation bắt đầu. Nếu status đã chuyển HELD → CONSUMED, release không thể giả vờ đưa stock về available mà không ảnh hưởng đơn đã xuất. Cần version/fencing, workflow ownership và cancellation cutoff. Với tồn kho đặt giữ có TTL, scheduler tự expire có thể chạy song song; release/expire phải hợp nhất một state transition duy nhất.

### 16.5. Java Spring Boot service method minh họa

Mẫu sau dùng Spring transaction + JDBC. Đây là **đoạn xử lý nghiệp vụ** (chưa bao gồm REST controller, repository/exception classes/DI) để minh họa idempotency:

~~~java
// Giả định Spring Boot 3.x, JdbcTemplate đã inject.
// Không dùng transaction quanh HTTP payment/CloudFlow call.
@Transactional
public void releaseStock(String sagaId, String sku) {
    Reservation r = repository.findForUpdate(sagaId, sku);
    if (r == null) {
        throw new UnknownReservationException(sagaId);
    }
    if ("RELEASED".equals(r.status())) {
        return; // Duplicate compensation safely handled.
    }
    if (!"HELD".equals(r.status())) {
        throw new InvalidReservationStateException(r.status());
    }
    int updated = jdbc.update(
        "UPDATE inventory_balance SET reserved=reserved-? " +
        "WHERE sku=? AND reserved>=?",
        r.qty(), sku, r.qty()
    );
    if (updated != 1) {
        throw new InconsistentInventoryException(sku);
    }
    int changed = jdbc.update(
        "UPDATE inventory_reservation SET status='RELEASED' " +
        "WHERE saga_id=? AND sku=? AND status='HELD'",
        sagaId, sku
    );
    if (changed != 1) {
        throw new OptimisticLockingFailureException("State changed");
    }
}
~~~

**Điều kiện:** repository.findForUpdate thực hiện **SELECT ... FOR UPDATE** trên cùng connection và transaction. Lỗi RuntimeException phù hợp phải rollback transaction theo cấu hình Spring. **Unknown reservation** có thể là safe no-op nếu journal xác minh step chưa chạy, nhưng không được tự xem mọi record mất là an toàn.

## 17. Payment authorization và compensation ở bên thứ ba

### 17.1. Authorize khác capture

| Action | Tác dụng | Compensation |
|---|---|---|
| **Authorize/hold** | Giữ quyền thu tiền trong thời hạn | Void/release hold khi chưa capture |
| **Capture** | Chuyển sang thu tiền thực | Refund mới, có thời gian/phí |
| **Void** | Hủy authorization chưa capture | Không áp cho captured payment |
| **Refund** | Hoàn tiền sau capture | Có thể pending, fail, bị reject |
| **Lookup** | Tra trạng thái theo reference/idempotency key | Không thay đổi state, rất quan trọng sau timeout |

Nếu hệ thống dùng payment provider có **chỉ một API charge ngay**, compensation cần quy trình refund phức tạp hơn, vì vậy business owner nên cân nhắc **authorize-then-capture** nếu provider và quy định hỗ trợ.

### 17.2. Pseudocode adapter chống timeout

~~~java
// Pseudocode minh họa, KHÔNG phải client SDK của nhà cung cấp.
PaymentResult authorizePayment(Saga s) {
    String key = s.sagaId() + ":AUTHORIZE_PAYMENT:v1";
    PaymentRecord previous = repository.findPaymentByOperationKey(key);
    if (previous != null && previous.isAuthorized()) return previous.asResult();

    try {
        // Same idempotency key on every retry.
        PaymentResult response = paymentGateway.authorize(
            s.orderId(), s.totalVnd(), key);
        repository.storeAuthorizationState(s.sagaId(), key, response);
        return response;
    } catch (HttpTimeoutException uncertain) {
        PaymentResult confirmed = paymentGateway.lookupByKey(key);
        if (confirmed.isAuthorized()) {
            repository.storeAuthorizationState(s.sagaId(), key, confirmed);
            return confirmed;
        }
        if (confirmed.isDefinitelyNotCreated()) {
            throw new RetryableGatewayException("No authorization yet");
        }
        repository.markStepUncertain(s.sagaId(), "AUTHORIZE_PAYMENT");
        throw new NeedsReconciliationException("Payment outcome uncertain");
    }
}
~~~

Một số payment providers **không có lookup-by-key**, hoặc lookup có eventual consistency. Khi đó ghi UNCERTAIN, chờ webhook/reconciliation, không tự động gửi authorization mới với key khác.

### 17.3. Void chỉ khi trạng thái hỗ trợ

~~~text
voidPaymentIfPresent(sagaId):
  lookup payment operation key / authorization ID
  if NONE and source confirms never created:
      return SAFE_NOOP
  if AUTHORIZED:
      void authorization with stable compensation key
      verify VOIDED or wait for signed callback
      return SUCCESS
  if ALREADY_VOIDED:
      return IDEMPOTENT_SUCCESS
  if CAPTURED:
      return NEEDS_REFUND_WORKFLOW (not VOIDED)
  if UNKNOWN:
      return NEEDS_REVIEW (do not mark compensated)
~~~

**Đừng biến Payment.CAPTURED thành SUCCESS khi gọi Void** chỉ để workflow đi tiếp. Nếu đã capture, phải thiết kế **refund Saga** với RDS ledger/outbox và customer communication, đặc biệt khi refund pending kéo dài.

### 17.4. Webhook đến muộn

Sau khi Saga chuyển COMPENSATING, payment provider gửi webhook **Authorized** trễ 30 giây. Adapter phải:

1. Xác minh chữ ký và timestamp của webhook; kiểm tra chống replay attack.
2. Map external ID về đúng sagaId/tenant/merchant.
3. Ghi audit event và cập nhật journal bằng **CAS/version check**.
4. Nếu Saga đang COMPENSATING/COMPENSATED mà auth tồn tại, lập yêu cầu void (hoặc refund nếu captured).
5. Không chuyển Saga về PENDING/CONFIRMED chỉ vì webhook có chữ “success”.
6. Alert nếu người dùng đã được thông báo CANCELLED nhưng vẫn có khoản giữ tiền.

## 18. Thiết kế HTTP API cho Saga: không trả kết quả sai ngữ nghĩa

### 18.1. Start Saga không nên chờ tất cả service quá lâu

Ví dụ endpoint:

~~~http
POST /v1/orders
Authorization: Bearer <access-token>
Idempotency-Key: order-client-8831
Content-Type: application/json

{
  "cartId": "cart-demo-001",
  "shippingOption": "STANDARD"
}
~~~

Server xác minh auth/tenant, tạo một order PENDING + outbox trong RDS, kích hoạt CloudFlow qua **StartExecution** hoặc worker; response gợi ý:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/orders/ord-demo-001
Content-Type: application/json

{
  "orderId": "ord-demo-001",
  "sagaId": "saga-demo-001",
  "status": "PENDING",
  "pollAfterSeconds": 2
}
~~~

**202 là request được tiếp nhận**, không phải cam kết Order CONFIRMED. Đối với API client retry, cùng **Idempotency-Key + tenant + request fingerprint** phải trả cùng order/saga; nếu cùng key nhưng payload thay đổi, trả lỗi conflict thay vì tạo đơn mới. CloudFlow execution name phải được thiết kế tránh tạo hai Saga cho một order.

### 18.2. GET status và trạng thái không rõ

~~~http
GET /v1/orders/ord-demo-001
Authorization: Bearer <access-token>
~~~

~~~json
{
  "orderId": "ord-demo-001",
  "sagaId": "saga-demo-001",
  "status": "NEEDS_REVIEW",
  "lastUpdatedAt": "2026-11-29T08:30:00Z",
  "actionableByCustomer": false,
  "message": "Chúng tôi đang xác minh trạng thái giao dịch."
}
~~~

Không trả **nội bộ paymentGatewayError/ARN/AccessKey/stack trace** ra public API. Client chỉ thấy trạng thái và hướng dẫn an toàn; team on-call tra lỗi chi tiết qua hệ thống quan sát có quyền.

### 18.3. Endpoint tác vụ vận hành phải tách biệt

Những action như **POST /internal/sagas/{id}/retry**, **compensate**, **force-close**, **replay** cần:

- Internal network/private auth, RBAC và multi-party approval khi ảnh hưởng tiền/tồn kho.
- Validate current state/version (CAS), business invariants và idempotency.
- Ticket ID, who/why, audit và max retry budget.
- Rate limiting và hạn chế truy cập production.
- Không dùng **DELETE /orders/{id}** như API “rollback” vì sẽ xóa lịch sử cần reconciliation.

Nếu API Gateway, ALB, MSE Gateway hoặc Spring Security đều có timeout, cần khớp với **workflow asynchronous lifecycle**: request timeout có thể xảy ra sau khi order PENDING đã commit. Client phải tra theo Idempotency-Key hoặc orderId, **không tự gửi yêu cầu thanh toán khác**.
## 19. EventBridge, RocketMQ, outbox/inbox và Saga choreography

### 19.1. Outbox bảo vệ publish từ database

Một lỗi thường gặp của Order Service:

~~~text
UPDATE orders SET status='PENDING'; COMMIT
PUBLISH OrderCreated TO RocketMQ
          ↑ Broker timeout hoặc process chết
=> Order tồn tại nhưng Saga không được kích hoạt.
~~~

**Transactional outbox** giải quyết bằng cách ghi cùng local transaction:

~~~sql
-- Chỉ là table schema minh họa, sandbox.
CREATE TABLE outbox_event (
  event_id VARCHAR(128) NOT NULL PRIMARY KEY,
  aggregate_id VARCHAR(128) NOT NULL,
  event_type VARCHAR(80) NOT NULL,
  schema_version INT NOT NULL,
  payload_json JSON NOT NULL,
  status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
  publish_attempts INT NOT NULL DEFAULT 0,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;
~~~

Trong local transaction tạo Order PENDING, **INSERT outbox_event** chứa SagaStarted/OrderCreated. Một publisher/CDC đọc rows chưa publish, gửi RocketMQ/EventBridge, sau broker ACK mới mark PUBLISHED. Nếu response ACK mất, publisher có thể publish **trùng**; phía subscriber cần **inbox idempotency**.

### 19.2. Inbox bảo vệ consumer nhận trùng

~~~sql
CREATE TABLE inbox_event (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  processed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
~~~

Một consumer ghi **inbox row và business update** trong cùng local transaction. Nếu broker redeliver sau DB COMMIT nhưng trước ACK, unique key ngăn side effects lặp. Đừng dùng một Redis SETNX tách khỏi RDS transaction rồi tin chắc có atomicity: Redis thành công nhưng RDS rollback có thể khiến event hợp lệ bị bỏ qua.

### 19.3. Saga event envelope

~~~json
{
  "eventId": "evt-123",
  "sagaId": "saga-demo-001",
  "orderId": "ord-demo-001",
  "eventType": "InventoryReserved",
  "schemaVersion": 1,
  "step": "RESERVE_STOCK",
  "operationKey": "saga-demo-001:RESERVE_STOCK:v1",
  "occurredAt": "2026-11-29T08:15:00Z",
  "traceId": "trace-demo-123",
  "payload": {
    "reservationId": "res-demo-001",
    "status": "HELD"
  }
}
~~~

Các trường **eventId, sagaId, operationKey, schemaVersion, occurredAt, traceId** hỗ trợ dedupe, routing và reconciliation. Không đưa raw card data, full customer profile, access token hoặc plaintext secret vào event body: message có thể được lưu trong **retry/DLQ** và log.

### 19.4. RabbitMQ/Kafka/RocketMQ khác gì ở failure handling?

| Sản phẩm | Tiến độ tiêu thụ | Retry/DLQ | Liên hệ Saga |
|---|---|---|---|
| **ApsaraMQ for RocketMQ 5.x** | Consumer group progress, Push SUCCESS/FAILURE hoặc Simple ACK | Group retry; **Retain DLQ** có thể mặc định tắt | Bảo vệ event delivery, không tự bù giao dịch |
| **ApsaraMQ for Kafka** | Committed offset theo partition/group | App/framework tạo retry/dead-letter topics | Commit sau local transaction; dedupe |
| **ApsaraMQ for RabbitMQ** | AMQP ACK/NACK | Queue DLX, TTL/retry policies | Không có Kafka-style retained offset reset |
| **EventBridge** | Event bus/rule/delivery result | Rule delivery retry/failed target theo cấu hình | Trigger/publish events, không thay Saga journal |
| **Message Integration task** | Task-level status | Retry/DLQ chính sách riêng | Không trộn với RocketMQ consumer retry |
| **Function Compute async invocation** | FC task result/status | Async retry/destination | Không trộn với CloudFlow Retry |

**ApsaraMQ retry ≠ Saga compensation.** Một consumer retry chỉ cố hoàn thành **cùng message handler**, không biết toàn bộ Order đã sang COMPENSATING hay hệ thống khác đã refund. Consumer phải tra **Saga state/version** trước side effect.

### 19.5. Ba tầng retry chồng nhau

Một CloudFlow Task gọi Function Compute, trong FC gọi payment API, và FC có HTTP SDK retry. Nếu:

- CloudFlow MaxAttempts = 3,
- HTTP client retry = 3,
- Message Integration trigger retry = 3,

thì một logical operation có thể bị gọi nhiều hơn số tưởng tượng nếu mỗi tầng retry độc lập. Trong ví dụ minh họa, **3 × 3 × 3 = 27 lượt attempt** trước khi tính callback/timeout. Cần thiết kế **end-to-end budget**, deadline, stable operation key và biết tầng nào chịu trách nhiệm retry chính.

Theo tài liệu Function Compute 2026, **synchronous invocation không tự retry**, trong khi **asynchronous invocation có retry mặc định cho lỗi ứng dụng**; trigger tự quản còn có policy riêng. Không giả định các mặc định này giống CloudFlow Task Retry. Với các payment operations không idempotent, tuyệt đối không bật retry rộng chỉ vì “sợ mất yêu cầu”.

## 20. Bảo mật Saga trên Alibaba Cloud

### 20.1. Phân quyền theo từng tầng

| Tầng | Identity/quyền | Quy tắc |
|---|---|---|
| **API Gateway/ALB** | JWT/OIDC/caller identity, throttle | Tenant phải được xác thực trước Start Saga |
| **CloudFlow** | Execution RAM role | Chỉ gọi FC/functions và APIs cần thiết |
| **Function Compute** | Function execution role | Quyền RDS/Secrets/OSS/MQ tối thiểu |
| **RDS/PolarDB** | Database user/schema grants | Order service không được sửa dữ liệu của payment service tùy ý |
| **ApsaraMQ RocketMQ** | RAM quản cloud + instance ACL cho client | Producer/consumer đúng topic/group |
| **OSS** | Bucket/prefix policies, private ACL, KMS | Chỉ lưu evidence theo retention, không public |
| **Secrets** | Secret manager/KMS integration | Không lưu gateway password/AccessKey trong FDL |
| **External callback** | Signature/mTLS/nonce/timestamp | Không tin callback chỉ vì mang sagaId |
| **Operations** | RBAC, MFA, approval, audit | Reset/replay/force-compensate phải có owner |

**RAM role dùng để CloudFlow gọi FC không tự động là tài khoản RDS hoặc client ACL publish RocketMQ**. Quyền phải được cấp đúng resource plane. Đồng thời, FC có thể truy cập private endpoint qua VPC cấu hình; không mở public RDS ingress để thử một flow.

### 20.2. Bảo vệ workflow input/output

CloudFlow execution history có thể lưu **state input, output, error context**; operator có quyền xem lịch sử có thể nhìn thấy chúng. Vì vậy:

- Chỉ đưa **sagaId, orderId, tenantId dạng không nhạy cảm, operation key** và references.
- Tránh đưa **card PAN, CVV, toàn bộ địa chỉ, OAuth bearer token, raw payload đã ký hoặc signed OSS URL**.
- Dữ liệu nhạy cảm nằm trong RDS/OSS private, truy theo quyền của FC.
- Mask logs/traces và giới hạn retention; audit ai xem dữ liệu.
- Nếu business cần xóa PII, xác định các bản sao trong MQ/DLQ/CloudFlow history/SLS/OSS.

### 20.3. Giả mạo callback và cross-tenant Saga

Kẻ tấn công không nên có thể gọi “PaymentAuthorized” với sagaId của tenant khác. Kiểm tra **HMAC/signature, certificate, issuer, amount/currency/orderId, merchant account, timestamp/nonces và replay window**. Có thể hash external reference để liên kết logs mà không lộ token. Callback hợp lệ còn phải kiểm tra **current saga state/version**; chữ ký tốt không biến một event đến muộn thành lệnh cập nhật trạng thái mới bất chấp logic.

### 20.4. Quyền vận hành cần tối thiểu

- **Developer:** xem logs redacted của dev/test, không ForceComplete production.
- **On-call:** đọc progress và tạo review ticket; retry an toàn theo runbook.
- **Payment operator:** phê duyệt void/refund có giới hạn và audit.
- **Platform admin:** manage CloudFlow/FC/RAM policies, không cần xem raw customer data.
- **Auditor:** xem history/approval records, không cần bí mật gateway.

Hành động **force-close saga** là một thay đổi nghiệp vụ có thể để lại tiền bị giữ hoặc stock sai, không nên chỉ cần một quyền “Admin” chung.

## 21. Observability, SLO và bằng chứng phục hồi

### 21.1. CloudFlow cung cấp gì?

Tài liệu CloudFlow 2026 nêu metrics từ **CloudMonitor**, gồm:

- **ExecutionsStarted / ExecutionsSucceeded / ExecutionsFailed / ExecutionsTimedOut**.
- **StateTransitions** (hoặc Step Transformation Count trong một số trang/giao diện).
- **ExecutionExecTimeMs** hoặc flow execution duration.
- Execution details/history theo state: start/end, input/output được phép xem, error/cause.
- CloudFlow Console cho phép xem Execution Records và đặt cảnh báo trên metrics.

Những metric này phản ánh **workflow engine**, không tự chứng minh business transaction hoàn tất chính xác. Một flow có thể Succeeded vì FC trả HTTP 200 nhưng RDS/partner vẫn chưa commit nếu adapter code sai.

### 21.2. Business metrics của Saga phải thiết kế thêm

| Metric | Ví dụ nhãn | Dùng để phát hiện |
|---|---|---|
| saga_started_total | flow, tenant class, version | Throughput, duplicate starts |
| saga_confirmed_total | flow, business type | Success thật |
| saga_compensated_total | reason, version | Business cancellations |
| saga_needs_review_total | errorClass, owner | Liabilities chưa được giải quyết |
| saga_stuck_count | state, age_bucket | Saga quá deadline |
| saga_duration_seconds | p50/p95/p99 | SLO end-to-end |
| step_duration_seconds | stepName, outcome | Bottleneck |
| step_retry_total | stepName, errorClass | Retry storms |
| compensation_failed_total | stepName, provider | Không bù được |
| unknown_external_outcome_total | provider, age_bucket | Payment/booking uncertain |
| outbox_pending_age_seconds | sourceService | Event publication lag |
| inbox_deduped_total | consumerName | Duplicate deliveries |
| finance_reconciliation_mismatch | payment/currency | Business integrity |
| dlq_untriaged_age_seconds | eventType | Message lỗi tồn đọng |

**Không đưa sagaId, orderId, userId, payment reference vào labels có cardinality cao** của hệ metrics. Dùng chúng ở **traces/logs có retention phù hợp**; metrics tổng hợp theo flow/version/errorClass.

### 21.3. Tracing xuyên nhiều dịch vụ

~~~mermaid
flowchart LR
   API["HTTP POST /orders\ntraceId + sagaId"] --> CF["CloudFlow execution"]
   CF --> F1["FC ReserveStock\nstepId + attempt"]
   CF --> F2["FC AuthorizePayment\nstepId + attempt"]
   F1 --> RDS["RDS local TX + journal"]
   F2 --> P["Payment API + external reference"]
   CF --> MQ["RocketMQ event status"]
   MQ --> ECS["ACK/ECS consumer\ninbox dedupe"]
   API -.-> OBS["SLS / ARMS / CloudMonitor"]
   CF -.-> OBS
   F1 -.-> OBS
   F2 -.-> OBS
   ECS -.-> OBS
~~~

Mỗi service nên log các trường **traceId, sagaId, orderId dạng đã mask, stepName, attempt, operationKey hash, state transition, errorClass và duration**. Không đưa raw payload payment/PII lên distributed tracing vì operator có thể đọc.

### 21.4. SLO minh họa

| SLO nội bộ | Mục tiêu ví dụ | Cách xác minh |
|---|---|---|
| Order Saga hoàn tất | 99,9% CONFIRMED hoặc COMPENSATED trong 5 phút | RDS saga journal + business status |
| Payment uncertain | 100% có owner/ticket trong 10 phút | NEEDS_REVIEW queue |
| Compensation coverage | 100% forward side effects có disposition | Step ledger đối soát |
| Duplicate stock decrements | 0 | Inventory reservation invariants |
| Failed compensations | Không quá error budget trong 24 giờ | Alerts + reconciliation |
| Manual review backlog | Không item nào quá 1 giờ chưa được phân loại | Ticket queue age |
| Outbox delivery | 99% events < 30 giây | Outbox age + MQ ACK |
| Secret exposure | 0 raw tokens/PII trong logs | Security scanning/audit |

Các mục tiêu là **ví dụ**, không phải SLA CloudFlow. Business owner phải quyết định deadline phù hợp với payment provider, logistics và pháp lý. **Một Saga COMPENSATED sau 2 ngày** có thể đúng về state cuối nhưng vẫn là **vi phạm SLO**, cần đo duration.

### 21.5. Cảnh báo cần ưu tiên business liability

- **ExecutionsFailed/TimedOut tăng** hoặc giảm tỷ lệ success.
- **NEEDS_REVIEW** tăng với payment authorizations chưa void.
- **Compensation stuck** ở VoidAuthorization quá 5 phút.
- **Outbox pending** tăng do broker outage.
- **Late callbacks** sau trạng thái CANCELLED.
- **Không khớp** Orders CONFIRMED với InventoryReservation/PaymentCapture.
- **StateTransitions tăng đột biến** sau deploy, có thể do retry loop/branch bug và tăng phí.

Một dashboard **workflow executions succeeded** không đủ để tuyên bố giao dịch ổn; kết hợp **RDS journal + partner reconciliation + CloudFlow metrics**.
## 22. Chi phí CloudFlow, Function Compute và compensation

### 22.1. Workflow không chỉ có phí CloudFlow

| Hạng mục | Cơ chế tính phí/nguồn | Khuyến nghị |
|---|---|---|
| **CloudFlow** | Số **step transitions**, pay-as-you-go | Giảm loops/retries vô nghĩa, version workflows |
| **Function Compute** | Invocations, compute time/memory và tài nguyên theo mode | Hạn chế timeout dài, giữ functions nhỏ |
| **RDS/PolarDB** | Instance/storage/IO, connection pool, backup | Dùng local transactions ngắn |
| **RocketMQ/EventBridge** | Instance/messages/retention/delivery theo sản phẩm | Outbox dedupe, DLQ retention hợp lý |
| **ACK/ECS** | Pods/nodes và scale theo tải | Bounded concurrency, đúng VPC |
| **OSS** | Storage, requests, networking | Lưu evidence tối thiểu, lifecycle |
| **SLS/ARMS/CloudMonitor** | Ingestion/logs/traces/alerts theo sản phẩm | Sampling, masking, retention |
| **Secrets Manager/KMS** | Secrets API/keys theo model | Tái sử dụng caching hợp lệ, rotate |
| **Third-party payment/shipping** | API calls, auth holds, refund/cancel fees | Không retry không idempotent |
| **Human review/incident** | Chi phí nhân sự/operational overhead | Giảm ambiguous outcomes, cải thiện runbooks |

**Đừng chỉ đo số tiền trên hóa đơn CloudFlow.** Một lỗi retry loop tốn 2 USD CloudFlow có thể gây 2.000 USD phí gateway hoặc sai tồn kho nghiêm trọng.

### 22.2. Giá CloudFlow tham chiếu năm 2026

Tài liệu chính thức **CloudFlow Billing Overview** cập nhật **15/06/2026** ghi:

- **Pay-as-you-go**, tính theo **step transitions**.
- **5.000 transitions miễn phí/tháng/account** theo tài liệu tham chiếu.
- **0,25 USD / 10.000 transitions** sau quota, là **giá tham khảo**, không nhất thiết là giá commercial hiện hành cho mọi account/region.
- Một **Parallel** state có các branches tính transition riêng; **Choice** tính lần nhánh thực chạy.
- Functions/MaxCompute/OSS/RDS và integrations được **tính phí riêng**.

Bài toán giả định 100.000 Saga/tháng, trung bình **9 step transitions/Saga**:

\[
N_{\text{transitions}}=100000\times 9=900000
\]

\[
C_{\text{CloudFlow,ref}}=
\frac{\max(900000-5000,0)}{10000}\times0.25
=22.375\ \mathrm{USD/tháng}
\]

Đây **chỉ là phí CloudFlow theo giá/quota tham khảo**, chưa tính FC, RDS, MQ, partner, logs, network, thuế/discounts và các mode khác. Mọi tính toán production phải lấy **bảng giá/entitlement ở region/account tại thời điểm mua**.

### 22.3. Retry/compensation làm thay đổi số transitions

Giả sử một Saga thông thường 5 steps, còn một Saga lỗi payment dùng thêm 2 retries + VoidPayment + ReleaseStock + MarkCancelled + ManualReview/Fail. Trung bình transitions sẽ tăng theo **error rate và path length**. Không có một giá “mỗi Saga” cố định nếu các nhánh, retries và callback khác nhau.

Để tối ưu:

1. **Fail fast** input validation trước khi tạo saga.
2. Đặt những bước dễ hủy trước bước khó hủy.
3. Không retry validation/permanent errors.
4. Bounded backoff và **retry budget** theo error class.
5. Lưu idempotency để duplicate calls không tạo side effects.
6. Chạy batch/parallel **chỉ khi state reconciliation đủ vững**.
7. Giảm data payload trong workflow state, dùng reference tới RDS/OSS.
8. Đặt alert khi **StateTransitions per execution** tăng bất thường.

### 22.4. Capacity planning theo service yếu nhất

Giả sử hệ thống nhận **1.000 Saga/phút**, mỗi Saga có một authorize payment. Payment provider chỉ chịu được **10 authorization/s** thì capacity lý thuyết là **600 Saga/phút** nếu không tối ưu/contract khác. Thêm 100 FC instances không giúp đạt 1.000/phút, mà tạo throttling và retries.

Một backlog tăng khi:

\[
\lambda_{\mathrm{incoming}}>\mu_{\mathrm{completed}}
\]

Nếu incoming 1.000 Saga/phút và completed 600 Saga/phút, backlog tăng **400 Saga/phút**. Tối ưu cần **admission control, rate limits, queue buffering, business waiting state hoặc provider capacity upgrade**, không chỉ scale orchestrator.

### 22.5. Stop execution vẫn có thể phát sinh phí

Theo CloudFlow Service Integration Modes, khi stop **WaitForSystemCallback** job, việc cancel underlying task là **best-effort**; job có thể tiếp tục chạy và tính phí. Với một workflow chi phối EMR/MaxCompute/FC batch dài, cần manual cleanup của job, cloud resources, temporary OSS objects và financial compensation.

## 23. Runbook xử lý một Saga thất bại

### 23.1. Ưu tiên an toàn trước khi sửa

Giả sử lúc 12:05 báo động: Saga **saga-001** đã chuyển **NEEDS_REVIEW** sau timeout ở AuthorizePayment. Người vận hành:

1. Xác minh **saga_id, order_id, tenant, environment, region và workflow version**.
2. Kiểm tra business state hiện tại, không chỉ CloudFlow execution state.
3. Truy execution history theo **state/time/error**, kiểm tra FC logs/trace (không mở raw PII).
4. Đọc Saga journal **forward/compensation statuses** và external references.
5. Tra trạng thái payment theo idempotency key/authorization ID; tra reservation inventory.
6. Xác định side effects đã commit, còn ambiguous hay irreversible.
7. Phân loại **retry safely, compensate, wait for webhook, manual intervention**.
8. Chặn các **retry/replay đồng thời** có thể làm state tệ hơn; dùng CAS/lease/fencing.
9. Ghi change ticket và owner approval cho thao tác tiền/tồn kho.
10. Thực hiện một thao tác nhỏ, có rate limit và theo dõi event/result.
11. Reconcile state sau thao tác; chỉ close khi mọi business liabilities được ghi nhận/giải quyết.
12. Ghi incident và cập nhật test/alert thresholds.

**Không làm:** reset toàn bộ message offset về latest, xóa saga ledger, force-confirm đơn chưa thanh toán, chạy refund lặp không có idempotency hoặc sửa trực tiếp rows production để dashboard xanh.

### 23.2. Decision tree vận hành

~~~mermaid
flowchart TD
    A["Saga FAILED / TIMED_OUT / NEEDS_REVIEW"] --> Q{"Có xác định được kết quả bước lỗi?"}
    Q -->|No| L["Lookup external reference\nwait signed callback/reconcile"]
    L --> U{"Kết quả giờ rõ chưa?"}
    U -->|No| M["NEEDS_REVIEW\nowner ticket + deadline"]
    U -->|Yes| B["Choose action based on state"]
    Q -->|Yes| B
    B --> S{"Forward side effects toàn vẹn?"}
    S -->|Yes| C["Continue/confirm if allowed"]
    S -->|No| D["Compensate verified steps\nreverse order"]
    D --> E{"All compensations confirmed?"}
    E -->|Yes| F["COMPENSATED\nreconcile and close"]
    E -->|No| M
    C --> V["Validate invariant, status, audit"]
~~~

### 23.3. Ví dụ RDS queries chỉ đọc để điều tra

~~~sql
-- Queries chỉ đọc trong database đã có quyền.
SELECT saga_id, order_id, status, version, deadline_at, updated_at
FROM saga_instance
WHERE saga_id='saga-001';

SELECT step_name, forward_status, compensation_status,
       attempt_count, external_reference, error_code, updated_at
FROM saga_step
WHERE saga_id='saga-001'
ORDER BY updated_at;
~~~

Dùng **read replica** cho báo cáo nếu có, nhưng với một incident cần consistency mới nhất có thể phải đọc primary hoặc xác minh replication lag. Không in external payment token nếu field nhạy cảm; bảo vệ ID/reference trong SLS, ticket.

### 23.4. Kết thúc workflow khác business closure

| CloudFlow execution | RDS Saga state | Diễn giải |
|---|---|---|
| Succeeded | CONFIRMED | Bình thường khi invariants đạt |
| Failed (CompensationFinished Fail state) | COMPENSATED | **Business đã hủy an toàn**, cần tính vào cancellation metric |
| Failed | NEEDS_REVIEW | Còn ambiguity/liability |
| TimedOut | PENDING | **Stuck**, sweeper phải điều tra |
| Aborted | COMPENSATING | Stop workflow không chắc side effects ngừng |
| Succeeded | PENDING | **Bug/contract mismatch**, cần điều tra |
| Failed | CONFIRMED | Có thể ConfirmOrder đã commit nhưng response mất; verify bằng journal/partner |

Chính vì vậy alert nên nhìn **kết hợp execution state và business state**; nếu chỉ đếm ExecutionsFailed sẽ coi tất cả Saga bù trừ thành công là “lỗi hệ thống tương đương”.

## 24. Ma trận lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra và giải pháp |
|---|---|---|
| Hai đơn cho cùng một thao tác POST | Client retry sau HTTP timeout, thiếu idempotency | Request fingerprint/unique order key |
| Hai authorization payment | Retry với idempotency key khác | Reconcile gateway, stable operation key |
| Stock bị giữ hai lần | Duplicate reservation, thiếu unique key | RDS reservation state + inbox |
| Stock bị trả lại hai lần | Release không idempotent | Release reservation by ID/transition guard |
| Payment đã authorize nhưng Order CANCELLED | Timeout mất ACK, late callback | Query/void, update NEEDS_REVIEW |
| Capture tiền nhưng Void “success” | Adapter coi CAPTURED như voidable | Refund Saga riêng |
| CloudFlow Retry chạy nhiều quá | Cấu hình Retry quá rộng hoặc nested retry | Throttle, classify errors, budget |
| Catch chạy nhưng không có sagaId | Failed state không có Output | Use InputConstructor/OutputConstructor/Context, journal |
| Workflow Succeeded nhưng Order PENDING | FC return sớm, không commit | Durable handler, verify business state |
| Order CONFIRMED dù shipping fail | Race/late callback, thiếu CAS | Optimistic version + invariant gate |
| Compensation dừng ở bước Void | Payment gateway outage | Retry bounded, NEEDS_REVIEW, operator |
| StopExecution xong còn FC/EMR chạy | Cancellation best-effort | Cancel underlying jobs, reconcile side effects |
| DLQ trống nhưng event mất | Retain DLQ disabled, ACK sớm, publish failure | Outbox, traces, enable correct DLQ |
| Event callback đến trễ làm “hồi sinh” Saga | Không kiểm tra saga version/status | Ignore/repair late callback, fencing |
| Manual review tồn nhiều ngày | Không có sweeper/owner/alert | Periodic scan by age and severity |
| RDS deadlock khi reserve nhiều SKU | Lock order khác nhau | Consistent lock ordering, retry short TX |
| API trả 200 nhưng Step bị hỏng | Application trả success với error JSON | Adapter throws domain errors/Choice |
| Không tìm thấy old Saga | Retention logs ngắn, không có journal | Keep business ledger, audit policy |
| Chi phí FC tăng đột biến | Retry storm, calls to external provider | Rate limit, backoff, circuit breaker |
| Secrets xuất hiện trong trace | Payload quá lớn, logging raw response | Redact logs, rotate secrets, incident |
| Workflow version mới phá Saga cũ | Rename state/schema/contract | Versioned workflows and adapters |
| Payment refund và stock release tranh nhau | Compensation dependency không rõ | Compensation plan/ledger and per-step states |
| Một branch Parallel vẫn commit sau failure | Cancel best-effort, external jobs | Inspect every branch, delayed compensation |
| FC không tới RDS private | VPC/ENI/SG/whitelist sai | Network route/DNS and least privilege |
| EventBridge trigger lặp | At-least-once delivery, retries | Stable eventId + inbox |
| Replay sửa sai nhưng double charge | Không có original business key | Operation key and reconciliation |

### 24.1. Sơ đồ điều tra từ business invariant

Nếu một khách báo “đã bị giữ tiền nhưng đơn vẫn pending”, không bắt đầu bằng việc force-complete. Trình tự đúng:

1. **Payment lookup** theo merchant reference.
2. **Order RDS state** và version.
3. **Saga journal** step trạng thái, timeout và compensation.
4. **CloudFlow execution history** để tìm nơi mất ACK.
5. **Idempotency** và provider webhook log để loại duplicate.
6. Quyết định **continue Saga** nếu tất cả invariants còn hợp lệ, hoặc **void/refund** nếu đã chuyển cancellation.
7. Đóng ticket khi đối soát 2 hệ thống và thông báo người dùng đúng trạng thái.
## 25. Kiểm thử Saga trước production: không chỉ kiểm tra happy path

### 25.1. Ma trận kiểm thử bắt buộc

| Test | Fault injection | Kết quả đúng |
|---|---|---|
| Happy path | Không lỗi | CONFIRMED, không compensation |
| Inventory rejected | Không đủ stock | C1 mark canceled, không gửi payment |
| Payment declined | Provider từ chối rõ | ReleaseStock, Order CANCELLED |
| Payment timeout trước side effect | Không tạo authorization | Lookup NONE, no-op void, release |
| Payment timeout sau authorize | Provider đã tạo authorization nhưng mất ACK | Lookup auth, Void, Release |
| Confirmation ambiguous | DB commit nhưng FC response timeout | NEEDS_REVIEW/lookup, không auto-void |
| Compensation transient 503 | Void lần 1 lỗi, lần 2 thành công | Không double void, COMPENSATED |
| Compensation permanent | Void không thể hoàn tất | NEEDS_REVIEW, có ticket và owner |
| Duplicate StartExecution | Hai HTTP requests cùng idempotency key | Một Order/Saga duy nhất |
| Duplicate consumer event | MQ redelivery sau DB commit | Inbox skip, không side effect mới |
| Late webhook | Callback success đến sau COMPENSATING | No state reversal, reconcile |
| Parallel branch late completion | Payment hoàn tất sau inventory fail | Void payment trễ, không leak hold |
| Workflow StopExecution | Stop giữa FC external call | Không giả định external call đã bị hủy |
| Region/network outage | FC không reach RDS/Payment | Retry/budget, manual review, DR |
| Rate limit | Payment 429/FC throttle | Backoff, bounded concurrency |
| RDS deadlock | Transaction retryable conflict | Retry local TX ngắn; no duplicate reserve |
| Expired Saga | Vượt deadline cả flow | Sweeper đánh dấu, đối soát side effects |
| Schema version upgrade | Old Saga đang chạy qua version mới | Tương thích và version pinning |

### 25.2. Một lời gọi HTTP timeout cần được thử hai cách

Trong sandbox, mock payment adapter cần có các chế độ:

- **FailBeforeCommit:** chưa tạo authorization, trả timeout.
- **CommitThenLoseResponse:** tạo auth-xxx nhưng không trả ACK cho caller.
- **PermanentDecline:** trả rejection có mã rõ.
- **Success:** tạo auth và trả reference.
- **DuplicateRequest:** cùng idempotency key trả cùng auth.
- **LateCallback:** webhook Authorized đến sau timeout hoặc sau khi Saga COMPENSATING.

Hai ca timeout có **cùng symptom bên ngoài** nhưng cần quyết định khác nhau; nếu chỉ test FailBeforeCommit, một implementation non-idempotent vẫn có thể lọt qua kiểm thử.

### 25.3. Kiểm thử luồng bù không thể rollback

Nếu mock payment đã **CAPTURED**, Void phải trả **CannotVoidCapturedPayment**, không được báo success. Saga phải chọn **refund flow** riêng theo hợp đồng business hoặc NEEDS_REVIEW. Nếu đã gửi notification, bù trừ là gửi correction event và lưu audit, không “xóa” tin đã gửi.

### 25.4. Tính đúng đắn dưới concurrency

- Chạy 2 requests cùng orderId/idempotency key đồng thời.
- Chạy ReleaseStock hai lần cùng reservation ID.
- Gửi Authorized và Void callback đảo thứ tự.
- Chạy retry khi operator đang thực hiện compensation.
- Bật autoscale ACK/FC và mô phỏng restart worker giữa DB COMMIT và ACK.
- Quan sát CAS/version và unique constraints thực sự ngăn double effects.
- Thử trường hợp xử lý song song nhiều SKU với lock ordering khác nhau, kiểm tra deadlock handling.

**Tiêu chí:** side effects không bị nhân đôi, trạng thái terminal phù hợp, mọi khoản giữ tiền/tồn được giải thích qua journal, không có Saga “mồ côi”.

### 25.5. Kiểm thử bảo mật

1. User tenant A không được đọc Saga tenant B.
2. Webhook giả/không có signature bị từ chối.
3. FC execution role không có permission xóa bucket OSS tùy ý.
4. Người dùng bình thường không được gọi manual retry/force-compensate.
5. Payment gateway secrets không xuất hiện trong CloudFlow history/SLS.
6. DLQ reader không được phép query raw PII nếu không có business need.
7. Log errors chỉ giữ metadata cần triage.
8. Audit lưu được who/what/when cho approved compensation.

## 26. Lab thực hành: Saga đơn hàng giả trên CloudFlow + Function Compute

**Mục tiêu:** người học triển khai hoặc mô phỏng một Saga có **ReserveStock → AuthorizePayment → ConfirmOrder** và các compensation **VoidAuthorizationIfPresent → ReleaseStockIfPresent → MarkCancelled**. Lab yêu cầu minh chứng **happy path, timeout sau side effect, duplicate requests và compensation failure**.

### 26.1. Phạm vi, quyền và chi phí

| Tài nguyên | Yêu cầu |
|---|---|
| Alibaba Cloud account | **Sandbox** với owner/budget/region được duyệt |
| CloudFlow | Quyền tạo flow/StartExecution và xem execution history |
| Function Compute | Functions mock, role invocation tối thiểu |
| Database | RDS MySQL lab hoặc DB giao dịch mô phỏng, không dùng production |
| Messaging | Không bắt buộc; RocketMQ/EventBridge tùy chọn |
| Monitoring | CloudMonitor và logs sandbox đã che dữ liệu nhạy cảm |
| IAM/Networking | Private RDS endpoint, FC VPC access, Secret Manager nếu có |
| Data | Chỉ sử dụng orderId, sku, amount **giả**; không dùng gateway thật |
| Cost cap | Giới hạn executions, retries, FC concurrency, storage/log retention |
| Cleanup | Chỉ xóa resources do lab tạo, không chạm shared services |

Nếu không có quyền tạo resource, thực hành **trên giấy** với bảng state transitions và SQL/FDL trong bài, vẫn phải điền expected results và phân tích lỗi. Không tự yêu cầu người dùng cung cấp AccessKey vào chat.

### 26.2. Sơ đồ lab và những mock APIs

~~~mermaid
flowchart TD
    START["StartExecution\nsagaId=saga-lab-001"] --> RS["FC ReserveStock"]
    RS --> PAY["FC AuthorizePayment (mock)"]
    PAY --> CONF["FC ConfirmOrder"]
    CONF --> HAPPY["CONFIRMED"]
    RS -->|fail or uncertain| RELEASE["FC ReleaseStockIfPresent"]
    PAY -->|fail or uncertain| VOID["FC VoidAuthorizationIfPresent"]
    VOID --> RELEASE
    RELEASE --> CANCEL["FC MarkCancelled"]
    CANCEL --> COMP["COMPENSATED"]
    VOID -->|compensation fail| REVIEW["NEEDS_REVIEW"]
    RELEASE -->|compensation fail| REVIEW
    CONF -->|unknown| REVIEW
~~~

**Mock adapters** phải truy/tạo state ở **sandbox RDS**; hàm ReserveStock dùng unique reservation key, payment mock dùng stable operation key, Void/Release là idempotent. ConfirmOrder mark trạng thái business khi hoàn tất, không tự capture tiền thật.

### 26.3. Chuẩn bị dữ liệu

Trên sandbox RDS tạo **saga_instance**, **saga_step** (mục 11) và **inventory_balance**, **inventory_reservation** (mục 16). Thêm bảng payment mock:

~~~sql
CREATE TABLE payment_mock_authorization (
  operation_key VARCHAR(255) NOT NULL PRIMARY KEY,
  saga_id VARCHAR(128) NOT NULL,
  amount_vnd BIGINT NOT NULL,
  auth_status VARCHAR(30) NOT NULL,
  auth_reference VARCHAR(128) NOT NULL UNIQUE,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

-- Chỉ trên các bảng lab đang rỗng:
INSERT INTO inventory_balance(sku,on_hand,reserved)
VALUES ('SKU-DEMO-1',10,0);
~~~

**Lưu ý:** mỗi lần chạy lab cần một sagaId/orderId mới; không blind INSERT/DELETE trên shared schema. Hãy ghi baseline on_hand=10, reserved=0. Với hệ thống thật, cần bảng orders và logic index/tenant, nhưng lab có thể mô phỏng order status bằng **saga_instance**.

### 26.4. Tạo Function Compute mock handlers

Thiết kế mỗi function chỉ nhận:

~~~json
{
  "sagaId": "saga-lab-001",
  "orderId": "order-lab-001",
  "sku": "SKU-DEMO-1",
  "quantity": 1,
  "amountVnd": 150000,
  "testScenario": "SUCCESS"
}
~~~

**Các function lab** (logic phải được người học hiện thực hoặc mock theo môi trường):

| Function | Input | Output/side effect |
|---|---|---|
| reserve-stock | sagaId, sku, qty | Ghi reservation HELD + increment reserved đúng một lần |
| authorize-payment | sagaId, amount | Ghi payment mock AUTHORIZED hoặc fault injection |
| confirm-order | sagaId | Mark CONFIRMED khi reservation HELD + payment AUTHORIZED |
| void-auth-if-present | sagaId | Lookup authorization, VOID nếu AUTHORIZED, no-op nếu NONE |
| release-stock-if-present | sagaId, sku | Release HELD một lần, no-op nếu already RELEASED |
| mark-order-cancelled | sagaId | Mark COMPENSATED/CANCELLED sau compensations |
| record-manual-review | sagaId | Ghi NEEDS_REVIEW + reason/ticket |

**Fault injection** thực hiện trong các mock functions bằng một trường testScenario chỉ được phép trong **sandbox**, không triển khai nó trong code production. Mọi mock phải giữ **stable operation key** để retry không sinh thêm authorization mới.

### 26.5. Tạo CloudFlow trong Console

1. Mở **CloudFlow Console** tại region sandbox.
2. Chọn **Create Workflow → Blank Canvas** hoặc YAML editor phù hợp, **chọn Standard mode** cho ví dụ có Timeout 900 giây và các trường hợp recovery/callback.
3. Chọn **new FDL Spec**; không dán cú pháp legacy. **Không dùng Express mode** với ví dụ vượt giới hạn 5 phút.
4. Dán mẫu **Type: StateMachine** ở mục 13, thay các ARN placeholders bằng ARN functions lab thực, chọn execution role có quyền invoke đúng.
5. Xem graph trong Workflow Studio, xác minh tất cả **Next/Catch** chỉ đến states có tồn tại.
6. Xác nhận **Retry** chỉ match transient errors; nếu mock throw permanent errors, để đi Catch.
7. Kiểm tra flow Timeout, per-task timeout, FC memory/concurrency, VPC và Secrets.
8. Lưu flow version trong change record; **không** sửa flow production.
9. Bật CloudMonitor/SLS nếu được cấp và thiết lập cost limit/alert.
10. Chạy thử một input lab từ Console **Start Execution**.

**Khi chưa có FC functions thật**, YAML có placeholders và không thể chạy hoàn chỉnh; sử dụng **Workflow Studio validation** cho cấu trúc và làm bài trên giấy, không báo đã chạy thực tế.

### 26.6. Ca A — Thành công

Input:

~~~json
{
  "sagaId": "saga-lab-a",
  "orderId": "ord-lab-a",
  "sku": "SKU-DEMO-1",
  "quantity": 1,
  "amountVnd": 150000,
  "testScenario": "SUCCESS"
}
~~~

Expected:

| Đối tượng | Trạng thái mong đợi |
|---|---|
| ReserveStock | SUCCEEDED, reservation HELD |
| AuthorizePayment | SUCCEEDED, authorization AUTHORIZED |
| ConfirmOrder | SUCCEEDED |
| CloudFlow | Finished/Successful |
| Saga journal | CONFIRMED |
| Inventory (lab) | on_hand=10, reserved=1 |
| Compensation | Không chạy |
| Duplicate reservations | 0 |

**Giải thích:** trong bài lab, CONFIRMED chỉ có nghĩa order đã được chấp nhận; **reserved=1** còn giữ stock, chưa tiêu thụ/hủy. Một **fulfillment workflow riêng** phải chuyển reservation HELD → CONSUMED và xử lý capture/settlement theo business policy hoặc tự động release nếu expiry. Không coi việc giữ tồn kho vô thời hạn là production-complete.

### 26.7. Ca B — Payment từ chối rõ ràng

Input khác sagaId:

~~~json
{
  "sagaId": "saga-lab-b",
  "orderId": "ord-lab-b",
  "sku": "SKU-DEMO-1",
  "quantity": 1,
  "amountVnd": 150000,
  "testScenario": "PAYMENT_DECLINED"
}
~~~

Expected:

1. ReserveStock tạo reservation HELD.
2. Payment mock trả permanent decline, **không tạo authorization**.
3. CloudFlow đi Catch → VoidAuthorizationIfPresent (no-op) → ReleaseStockIfPresent → MarkCancelled.
4. Saga journal là **COMPENSATED**, Order là CANCELLED theo mock contract.
5. Inventory balance không thay đổi thêm so với baseline của chính scenario; **reserved=0** nếu chạy trong schema/reset baseline riêng.
6. Flow có thể kết thúc tại **Fail state SAGA_COMPENSATED**, dù business compensation thành công.
7. Không có manual review item hoặc payment held liability.

**Đừng dùng cùng inventory row đã bị Ca A giữ reserved=1 để suy kết quả tuyệt đối của Ca B**; mỗi ca nên chạy trong schema riêng hoặc lập baseline riêng và so **delta**.

### 26.8. Ca C — Timeout sau khi payment đã authorize

Input:

~~~json
{
  "sagaId": "saga-lab-c",
  "orderId": "ord-lab-c",
  "sku": "SKU-DEMO-1",
  "quantity": 1,
  "amountVnd": 150000,
  "testScenario": "PAYMENT_COMMIT_THEN_TIMEOUT"
}
~~~

Mock authorize tạo **auth-reference** bền vững rồi trả timeout. Expected:

- Không tạo authorization mới với key khác khi retry.
- Catch chuyển **VoidAuthorizationIfPresent**, hàm này tra theo stable key và void existing auth.
- Sau Void thành công, ReleaseStock và MarkCancelled chạy.
- Saga **COMPENSATED**, mock auth status **VOIDED**, reserved delta trở về 0.
- Nếu lookup không xác nhận được auth hiện hữu, workflow **NEEDS_REVIEW**, không tự báo COMPENSATED.
- Ghi traceId, step attempt count và reconciliation evidence đã ẩn data nhạy cảm.

### 26.9. Ca D — Compensation thất bại

Input:

~~~json
{
  "sagaId": "saga-lab-d",
  "orderId": "ord-lab-d",
  "sku": "SKU-DEMO-1",
  "quantity": 1,
  "amountVnd": 150000,
  "testScenario": "VOID_FAILS"
}
~~~

Mock payment authorize thành công rồi một bước sau chủ động báo lỗi. Khi CloudFlow gọi VoidAuthorizationIfPresent, adapter gặp lỗi 503 kéo dài vượt Retry budget:

- **RecordManualReview** ghi saga status **NEEDS_REVIEW** và ticket.
- Không đánh dấu saga COMPENSATED.
- Payment mock có thể còn AUTHORIZED; reserved stock có thể còn HELD vì flow dừng trước ReleaseStock theo chính sách mẫu.
- Nhóm vận hành phải tra auth và stock theo journal rồi tiếp tục bù có kiểm soát.
- SLO cảnh báo phải phát hiện Saga stuck/compensation failed.
- Không “sửa” bằng cách force-mark COMPENSATED trong RDS mà không void tiền.

### 26.10. Ca E — Duplicate và late callback

1. Gửi cùng input **sagaId/orderId** hoặc cùng HTTP Idempotency-Key hai lần đồng thời.
2. Chứng minh **chỉ một Saga business ID** được tạo, unique constraints phát huy tác dụng.
3. Gọi ReleaseStockIfPresent hai lần cùng reservation ID; lần hai trả “already released”, không giảm reserved lần nữa.
4. Gửi webhook mock Authorized sau khi Saga đã COMPENSATING/CANCELLED.
5. Xác minh state không trở ngược CONFIRMED; nếu auth mới phát hiện, tạo nhiệm vụ void/reconcile.
6. Chụp kết quả **DB row counts, version, CloudFlow history và logs**, không dùng PII thật.

### 26.11. Ca F — Overall timeout hoặc stop execution

1. Tạo một mock external task ngủ/quay về sau deadline trong sandbox, không dùng payment thật.
2. Stop execution hoặc đặt overall Timeout nhỏ có kiểm soát.
3. Xác minh workflow **Aborted/TimedOut** nhưng external mock có thể vẫn hoàn tất.
4. Chạy **sweeper/reconciliation** (hoặc mô phỏng bằng SQL đọc journal) để xác định state và liability.
5. Không giả định Catch được gọi tự động khi toàn flow bị stop.
6. Ghi evidence rằng hệ thống cần **out-of-band recovery** dù CloudFlow đã dừng.

### 26.12. Bảng nộp bài và cleanup

| Hạng mục | Bằng chứng cần nộp |
|---|---|
| New FDL valid | Workflow Studio và graph |
| Happy path | Order CONFIRMED + reservation/payment records |
| Payment decline | Compensated path, no hold |
| Timeout after side effect | Same operation key, auth VOIDED |
| Compensation failure | NEEDS_REVIEW, unresolved liability visible |
| Duplicate | No double reservation/authorization |
| Late callback | No invalid state transition |
| Stop/timeout | Unfinished external work được phát hiện |
| Security | RAM least privilege, no secrets/PII in logs |
| Monitoring | Saga business states + CloudFlow metrics |
| Cost | Step transition count + FC/RDS/MQ estimates |
| Cleanup | Chỉ resources lab bị gỡ, không ảnh hưởng shared |

Cleanup: dừng executions/tests, xác nhận không còn tasks mock đang chạy, lưu audit redacted, thu hồi temporary roles/secrets/VPC whitelist entries, xóa mock FC/flow/dedicated DB theo owner approval, đối chiếu bills ở CloudFlow/FC/RDS/SLS. **Không xóa Flow/DB shared**, không xóa Saga ledger production, không dùng StopExecution như bằng chứng tất cả side effects đã được undo.

**Tiêu chí đạt:** chứng minh cả Saga thành công, Saga được bù, outcome không rõ, duplicate và bù thất bại; mọi khoản giữ tiền/tồn được phân loại, không có compensation chạy hai lần gây double effect.
## 27. Sáu tình huống thực tế và lựa chọn thiết kế

### 27.1. E-commerce: giữ hàng, giữ tiền, giao hàng

**Bài toán:** một đơn có nhiều SKU, phương thức thanh toán quốc tế, hãng vận chuyển chỉ trả kết quả sau vài phút.

- **Orchestration:** CloudFlow Standard mode vì workflow có thể đợi lâu; Function Compute adapters gọi các dịch vụ.
- **Forward:** ReserveAllItems → AuthorizePayment → ReserveShipment → ConfirmOrder.
- **Compensation:** CancelShipmentIfPresent → VoidAuthorizationIfPresent → ReleaseAllReservations.
- **Ràng buộc:** mỗi SKU có reservation record; nhiều line items có thể rollback cả order nếu một SKU thiếu.
- **Ambiguity:** nếu shipping timeout sau khi đã tạo booking, lookup trước khi cancel.
- **Hard-to-undo:** nếu payment đã captured hoặc shipment đã dispatch, thay bằng refund/return business workflow, không đơn giản void.

**Đánh đổi:** latency cao và nhiều compensation paths; chọn Saga vì external providers không hỗ trợ XA chung.

### 27.2. Nạp video lên OSS và transcode bằng Function Compute

**Bài toán:** người dùng tải video lên **OSS**, hệ thống cần quét virus, transcode nhiều định dạng, tạo thumbnail rồi publish.

- **Forward:** ReceiveOSSObject → Scan → Transcode → GenerateMetadata → Publish.
- **Compensation:** xóa **temporary** transcode objects do workflow tạo, rollback publish pointer hoặc mark upload FAILED.
- **Không thể undo:** nếu người dùng đã nhận CDN URL hoặc đã xem video, xóa file không thu hồi nội dung khỏi cache/thiết bị.
- **Timeout:** asynchronous transcoding có thể tiếp tục sau workflow stop; cần cancel underlying task và kiểm tra output.
- **An toàn:** OSS key naming theo sagaId và version, lifecycle temp objects, private bucket và least-privilege Put/DeleteObject.
- **Chi phí:** FC compute, OSS storage/requests, media processing, CloudFlow transitions, CDN invalidations.

**Đánh đổi:** Saga thích hợp cho nhiều bước compute dài; retry từng task nếu idempotent theo object version/content hash.

### 27.3. Provisioning hạ tầng ECS/ACK và cấp DNS

**Bài toán:** self-service developer tạo một environment, gồm ECS/ACK namespace, RDS database, OSS bucket và DNS.

- **Forward:** ValidateQuota → CreateResources → ConfigureIAM/Network → DeployApp → HealthCheck.
- **Compensation:** khi health check fail, gỡ **chỉ resources được tạo bởi sagaId**, theo dependency inverse (DNS → app → database → network).
- **Nguy cơ:** nhiều resource API trả timeout sau khi cloud vẫn tạo resource; cần query tags/IDs rồi mới quyết định.
- **Không xóa chung:** nếu RDS bị sử dụng bởi environment khác hoặc có dữ liệu, không auto-delete chỉ vì flow thất bại.
- **Chính sách:** resource tags, expiration, budget, human approval cho destructive cleanup.

**Đánh đổi:** metadata/ownership và safety quan trọng hơn speed. CloudFlow kết hợp Alibaba Cloud OpenAPI giúp điều phối, nhưng **không tự thay Terraform state hay cloud resource tagging**.

### 27.4. Onboarding đối tác qua API Gateway và human approval

**Bài toán:** thêm đối tác, cần KYC, tạo RAM identity/tenant profile, chờ phê duyệt, kích hoạt quyền API.

- **Forward:** RegisterProfile → VerifyDocuments → RequestApproval → ProvisionCredentials → Activate.
- **Compensation:** vô hiệu hóa credentials/API access, revoke role, mark REJECTED; hồ sơ KYC có thể cần lưu audit theo pháp lý chứ không xóa ngay.
- **Callback:** CloudFlow **WaitForCustomCallback** với token và deadline; phải dùng **Standard mode**.
- **Security:** người duyệt được xác thực, token không lộ, callback duplicate/late bị chặn bởi version.
- **Failure:** nếu credential đã phát hành nhưng Activation thất bại, revoke phải idempotent và có audit.

**Đánh đổi:** workflow sống nhiều giờ/ngày, không thể giữ HTTP request hay RDS transaction mở.

### 27.5. Đặt phòng/vé với expiry holds

**Bài toán:** giữ nhiều ghế/vé cùng một booking, hold hết hạn sau 10 phút.

- **Forward:** ReserveSeats → AuthorizePayment → ConfirmSeats.
- **Compensation:** CancelReservations và VoidAuthorization.
- **Race:** hold auto-expire đúng lúc ConfirmSeats đến; cần compare-and-set/version và deadline trên resource owner.
- **Risk:** một seat đã confirm rồi không được release như seat HELD; phải business cancel/refund theo contract.
- **SLO:** nếu quá hạn, Saga FAILED/COMPENSATING được xử lý có kiểm soát, không replay event cũ vượt cutoff.

### 27.6. Tài chính và chuyển tiền

**Bài toán:** chuyển khoản giữa hai hệ thống tài chính độc lập.

Không được giả định Saga compensation là phép **đảo một giao dịch tài chính đã ghi sổ**. Với thanh toán thật cần ledger, settlement state, regulatory audit, dual authorization, reconciliation và giao thức từ nhà cung cấp. Một bút toán ngược là **giao dịch mới**, không xóa dấu vết giao dịch cũ. Nếu không thể đảm bảo invariants, có thể cần **một source of truth ledger** hoặc giao thức mạnh hơn Saga, và manual review trước khi xử lý tiếp.

**Đánh đổi:** ưu tiên tính đúng đắn và audit hơn liveness. Không dùng một ví dụ stock reservation rồi mặc định áp dụng nguyên xi cho money movement.

## 28. Câu hỏi tự đánh giá

1. Vì sao RDS transaction không rollback được API thanh toán ngoài RDS?
2. Saga khác XA/2PC ở điểm nào?
3. Compensation có phải đưa tất cả hệ thống về trạng thái như chưa từng xảy ra không?
4. Nêu ví dụ side effect không thể hoàn tác bằng DELETE.
5. Vì sao nên xếp bước khó đảo ngược vào cuối luồng?
6. Orchestration khác choreography ở cách ai ra quyết định?
7. Trường hợp nào CloudFlow phù hợp hơn event choreography thuần?
8. TCC Try–Confirm–Cancel khác Saga compensation tổng quát ra sao?
9. RocketMQ transactional message có bao trùm toàn Saga RDS/payment/shipping không?
10. Transactional outbox và Saga giải quyết hai vấn đề khác nhau thế nào?
11. Saga journal phải lưu những trường nào để hỗ trợ compensation?
12. Tại sao RDS saga_step và external provider có thể lệch trạng thái?
13. Thế nào là timeout ambiguous?
14. Vì sao retry payment dùng **cùng idempotency key**?
15. Nếu payment đã AUTHORIZED nhưng ACK thất lạc, làm gì trước khi Void?
16. Vì sao không coi CAPTURED là trạng thái có thể Void?
17. Vì sao ReleaseReservation chỉ được tăng available một lần?
18. Compensation nên chạy theo thứ tự nào?
19. Nếu một compensation 503, Saga có được mark COMPENSATED không?
20. Khi nào có thể bù trừ song song và khi nào phải chờ?
21. Vì sao một Parallel branch fail không đảm bảo branch kia chưa commit?
22. Trong CloudFlow new FDL dùng những trường nào ở root?
23. Cú pháp legacy type/steps/goto khác new FDL thế nào?
24. CloudFlow Retry và Catch chạy theo thứ tự nào?
25. Vì sao không để FnF.ALL Retry đứng trước các lỗi cụ thể?
26. FnF.TaskTimeout khác FnF.Timeout như thế nào?
27. Vì sao Catch không tự có state output của task đã fail?
28. CloudFlow StopExecution có tự hủy mọi external asynchronous job không?
29. Khi nào dùng RequestComplete, WaitForSystemCallback và WaitForCustomCallback?
30. Standard mode khác Express mode về workflow duration và callback như thế nào?
31. Tại sao không đặt secrets/payment payload trong CloudFlow execution state?
32. RAM role cho CloudFlow gọi FC có tự cấp SQL permission trên RDS không?
33. Webhook hợp lệ về chữ ký có được chuyển một Saga đã CANCELLED sang CONFIRMED không?
34. API trả HTTP 202 Accepted có nghĩa Order đã CONFIRMED không?
35. Cùng Idempotency-Key với payload khác cần xử lý thế nào?
36. Vì sao saga state PENDING phải có deadline/sweeper?
37. Vì sao cloud execution history không thay được business saga journal?
38. Những metric nào phản ánh business outcome khác với CloudFlow success?
39. Lượng StateTransitions tăng đột ngột có thể gợi ý lỗi gì?
40. Trạng thái COMPENSATED và NEEDS_REVIEW khác gì?
41. Vì sao một flow kết thúc ở Fail SAGA_COMPENSATED có thể không phải lỗi bù trừ?
42. Lỗi schemaVersion permanent có nên retry 100 lần?
43. Vì sao việc bật nhiều tầng retry có thể gây retry storm?
44. Với sagaId mới, có cần tạo operation keys mới không?
45. DLQ có thay thế compensation ledger không?
46. Vì sao lưu raw PII vào message/DLQ có rủi ro?
47. Dùng API manual force-close cần những quyền và audit gì?
48. Trong lab, stock reserved phải thế nào sau PaymentDeclined?
49. Sau payment commit rồi timeout, vì sao kết quả phải kiểm chứng bằng mock authorization table?
50. Nếu VoidAuthorization thất bại, lab phải chuyển Saga về trạng thái nào?

**Đáp án gợi ý theo nhóm:**

| Câu | Nội dung trọng tâm |
|---|---|
| 1–5 | Local ACID chỉ bao trùm resource tham gia; Saga dùng compensating business actions, không rollback thời gian |
| 6–10 | Orchestration tập trung, choreography events, TCC reservation; outbox ngăn mất event |
| 11–17 | Journal/operation keys, timeout không biết side effect, lookup và idempotent compensation |
| 18–21 | Reverse order, nếu fail compensation cần NEEDS_REVIEW; Parallel side effects có thể late |
| 22–27 | New FDL StateMachine/States/StartAt, Retry rồi Catch, Input/Output mapping và timeout |
| 28–33 | Stop là best-effort, integration mode và Standard/Express, IAM/callback security |
| 34–40 | HTTP 202 chưa CONFIRMED, client idempotency, sweeper, metrics business và states |
| 41–47 | Compensation result vs execution result, retry budgets, DLQ không thay ledger và manual controls |
| 48–50 | PaymentDeclined → release reserved; commit+timeout → lookup/void; Void fail → NEEDS_REVIEW |
## 29. Tài liệu chính thức Alibaba Cloud

Các nguồn dưới đây được đối chiếu khi soạn bài **29/11/2026**, tập trung vào CloudFlow **new FDL** và những dịch vụ thường phối hợp Saga. **Tài liệu cùng sản phẩm có thể chứa cả cú pháp legacy và new FDL**: trước khi sao chép code, kiểm tra tiêu đề, ngày cập nhật, version, mode, SDK và region. Mọi giá, quota và limits có thể thay đổi theo account/region/edition.

### 29.1. CloudFlow new FDL và workflow design

- [What is CloudFlow?](https://www.alibabacloud.com/help/en/serverless-workflow/latest/what-is-cloudflow) — state management, checkpoints, distributed task orchestration.
- [Flow Definition Language — New Spec](https://www.alibabacloud.com/help/en/serverless-workflow/latest/process-definition-introduction) — Type: StateMachine, StartAt, States, Next/End, state types.
- [Legacy vs New CloudFlow compatibility](https://www.alibabacloud.com/help/en/serverless-workflow/latest/differences-and-compatibility-between-old-and-new-versions-of-serverless) — bảng thay đổi YAML syntax, migration.
- [Create workflow via Studio/YAML](https://www.alibabacloud.com/help/en/serverless-workflow/latest/create-workflow) — tạo flow, kiểm tra graph và execution role.
- [CloudFlow Error Handling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/error-handling) — Retry trước Catch, MaxAttempts, BackoffRate, OutputConstructor, error types.
- [Task state integrations](https://www.alibabacloud.com/help/en/serverless-workflow/latest/task-task) — FC:InvokeFunction, HTTP:Request, parameters, TaskMode.
- [Input/output construction](https://www.alibabacloud.com/help/en/serverless-workflow/latest/input-and-output) — InputConstructor, OutputConstructor, Context/Global.
- [Fail state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/fail) — Code, Detail và terminal failure.
- [Choice state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/select-choice) — conditional branching.
- [Standard and Express Modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/standard-workflow-and-express-workflow) — 1 năm vs 5 phút theo giới hạn tham chiếu, callback availability và durability.
- [Service integration modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/service-integration-pattern) — RequestComplete, WaitForSystemCallback, WaitForCustomCallback, best-effort cancellation.
- [CloudFlow execution role](https://www.alibabacloud.com/help/en/serverless-workflow/latest/create-exxcution-fole) — policy/RAM role và resource-level permission.
- [Alibaba Cloud OpenAPI integration](https://www.alibabacloud.com/help/en/serverless-workflow/latest/general-integration) — gọi service APIs trực tiếp.

### 29.2. Execution, quan sát và vận hành

- [Start and inspect CloudFlow executions](https://www.alibabacloud.com/help/en/serverless-workflow/latest/execution-process) — manual, scheduled, event-driven, StartExecution/StartSyncExecution/DescribeExecution.
- [Manage workflow executions](https://www.alibabacloud.com/help/en/serverless-workflow/latest/process-execution-management) — execution records, StopExecution, quản trạng thái.
- [Stop an execution](https://www.alibabacloud.com/help/en/serverless-workflow/latest/stop-an-execution) — Aborted/StopExecution semantics.
- [View execution history](https://www.alibabacloud.com/help/en/serverless-workflow/latest/view-the-execution-history) — events và state input/output/history.
- [CloudFlow metrics](https://www.alibabacloud.com/help/en/serverless-workflow/latest/monitoring-indicators) — ExecutionsStarted/Succeeded/Failed/TimedOut, StateTransitions và duration.
- [View metrics and configure alerts](https://www.alibabacloud.com/help/en/serverless-workflow/latest/view-metrics-and-set-monitoring-alarm-rules) — CloudMonitor integration.
- [CloudFlow Billing Overview](https://www.alibabacloud.com/help/en/serverless-workflow/latest/billing-billing) — step-transition pay-as-you-go, pricing và free quota **tham khảo**.

### 29.3. Function Compute, callbacks và retries

- [Function Compute retries](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2) — sync không tự retry; async retries tùy error.
- [Function Compute asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) — async result callback/destinations và message lifetime.
- [Function Compute asynchronous task mode](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task) — task statuses, idempotent task ID và observability.
- [FC trigger advanced features](https://www.alibabacloud.com/help/en/functioncompute/advanced-features-of-triggers) — retry/fault-tolerance/DLQ cho custom event triggers.
- [Callbacks for asynchronous tasks](https://www.alibabacloud.com/help/en/serverless-workflow/latest/perform-callbacks-on-asynchronous-tasks) — callback patterns và token-based waiting; **lưu ý trang có thể dùng legacy FDL**.
- [CloudFlow troubleshooting](https://www.alibabacloud.com/help/en/serverless-workflow/latest/troubleshooting) — FC errors, retry/catch, các ví dụ có cả syntax legacy.

### 29.4. ApsaraMQ và giao dịch hướng sự kiện

- [RocketMQ 5.x transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages) — local transaction + message delivery, giới hạn downstream eventual consistency.
- [RocketMQ message sending retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling) — broker throttling, retry may duplicate, app idempotency.
- [RocketMQ consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — state machine, retry attempts và protocol limitations.
- [RocketMQ dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — **Retain Dead-letter Messages mặc định tắt**, topic restrictions và bảo vệ events lỗi.
- [Message Integration task-level retry and DLQ](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/retry-and-dead-letter) — retry ở tầng Message Integration **không phải** consumer group retry.
- [RocketMQ message retention](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-storage-and-cleanup) — retention giới hạn replay.

### 29.5. Tám điều phải nhớ khi vận hành

1. **Không hứa transaction xuyên nhiều services** chỉ vì đã dùng CloudFlow/Saga.
2. **Mỗi forward step và compensation phải idempotent**, có identity ổn định.
3. **Timeout không chứng minh thất bại**; cần lookup/reconcile external side effect.
4. **Retry trước Catch**; Catch phải chuyển sang nhánh bù trừ/review **đã thiết kế sẵn**.
5. **Compensation không phải xóa lịch sử**; refund/notification là transaction mới.
6. **CloudFlow execution history và business Saga journal bổ sung cho nhau**, không thay thế.
7. **Manual review là trạng thái đúng** khi không đủ bằng chứng để xác nhận đã bù trừ.
8. **Kiểm tra Standard/Express mode, RAM role, VPC, metrics, cost và cleanup** trước khi triển khai.

**Kết luận:** Một Saga đáng tin cậy trên Alibaba Cloud không chỉ là một biểu đồ các Task gọi API, mà là **hợp đồng xử lý thất bại xuyên nhiều hệ thống**. Thiết kế tốt phải xác định **business invariants**, ghi từng local transaction và compensation bằng ID bền vững, chấp nhận event delivery at-least-once, xử lý timeout như trạng thái bất định, dùng **CloudFlow Retry/Catch cùng Function Compute, RDS Saga journal, outbox/inbox, ApsaraMQ/EventBridge** đúng chức năng và có runbook cho **NEEDS_REVIEW**. Khi các tác vụ bù trừ và đối soát có thể được kiểm chứng, hệ thống mới có nền tảng để mở rộng an toàn mà không đánh đổi sự chính xác của đơn hàng, tiền và tồn kho.
