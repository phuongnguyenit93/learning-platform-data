# Saga điều phối qua RabbitMQ và ranh giới logic nghiệp vụ

Một đơn hàng thương mại điện tử chỉ được xác nhận khi **đặt giữ tồn kho** và **ủy quyền thanh toán** đều thành công. Hai thao tác thường thuộc về hai dịch vụ độc lập, sở hữu database khác nhau. Nếu tồn kho đã được giữ nhưng thanh toán bị từ chối, hệ thống phải giải phóng phần hàng đã giữ. Nếu một dịch vụ không phản hồi, hệ thống không được mặc nhiên kết luận rằng thao tác đã thất bại hay chưa diễn ra.

**Saga** là mẫu phối hợp nhiều **giao dịch cục bộ** để thực hiện một quy trình nghiệp vụ dài, có các bước **bù trừ (compensation)** khi một bước không thể hoàn tất. Trong **orchestration saga**, một thành phần điều phối lưu trạng thái quy trình, gửi **command** đến các dịch vụ tham gia và xử lý **event kết quả** để quyết định bước tiếp theo. **RabbitMQ** đóng vai trò chuyển phát command/event bất đồng bộ; nó **không tự bảo đảm tính nhất quán nghiệp vụ**, không rollback database của nhiều service và không tự quyết định bù trừ.

Bài thuộc chương **RPC và mẫu tích hợp** trong module RabbitMQ. Ta sẽ làm rõ ranh giới trách nhiệm giữa orchestrator, service nghiệp vụ và message broker; triển khai ví dụ Spring Boot/AMQP 0-9-1 qua exchange, queue, binding và routing; sau đó bổ sung transactional outbox, inbox/idempotency, publisher confirms, consumer ACK, timeout, retry, DLQ và các kịch bản sự cố thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **saga orchestration**, saga choreography, RPC đồng bộ và distributed transaction/2PC.
2. Chỉ ra **ai sở hữu quy tắc nghiệp vụ**, ai quyết định thứ tự các bước, ai quản lý tồn kho/tiền và ai chịu trách nhiệm giao nhận.
3. Thiết kế state machine cho luồng `ReserveInventory → AuthorizePayment → ConfirmOrder` và nhánh `ReleaseInventory` khi thanh toán thất bại.
4. Tạo topology RabbitMQ với **command queue riêng cho từng participant** và **event queue cho orchestrator**.
5. Truyền `sagaId`, `messageId`, `causationId` và version; xử lý message trùng, không đúng trạng thái hoặc đến muộn.
6. Giải thích và áp dụng **transactional outbox + inbox**, publisher confirms/returns và ACK sau transaction cục bộ.
7. Phân biệt lỗi tạm thời, từ chối nghiệp vụ, timeout chưa rõ kết quả và tình huống cần can thiệp thủ công.
8. Đánh giá rủi ro compensation, concurrency, isolation, DLQ và khả năng phục hồi orchestrator nhiều instance.

## 2. Vì sao một giao dịch database không đủ?

Giả sử mỗi dịch vụ tự quản lý dữ liệu:

| Dịch vụ | Dữ liệu sở hữu | Giao dịch cục bộ |
|---|---|---|
| **Order / Saga orchestrator** | Đơn hàng, trạng thái saga, các bước đã gửi/đã nhận | Tạo order `PENDING`; đổi trạng thái; ghi outbox |
| **Inventory** | Số lượng khả dụng, reservation theo order/saga | Giữ hoặc giải phóng tồn kho |
| **Payment** | Payment authorization, trạng thái giao dịch với cổng thanh toán | Tạo authorization, void/refund theo quy tắc thanh toán |
| **RabbitMQ** | Exchange, queue, binding và message delivery | Route/persist/deliver message theo cấu hình |

Một database transaction trong Order service **không** bao phủ các database của Inventory và Payment. Nếu Order service phát lệnh `ReserveInventory`, rồi `AuthorizePayment`, thất bại tại bước hai không thể được sửa bằng cách đơn giản `ROLLBACK` transaction SQL của Order service: phần hàng đã giữ là tác động trong **database khác**.

Saga tạo ra **chuỗi các local transactions**, sau đó điều khiển bước tiếp tục hoặc bước bù trừ để đạt **trạng thái nghiệp vụ chấp nhận được**. Đây là **eventual consistency**, không phải ACID transaction bao trùm mọi participant.

**Phân biệt ranh giới:**

- RabbitMQ **biết giao và xác nhận delivery**; không hiểu `stockReserved` có hợp lệ với business rule hay không.
- Inventory **quyết định có còn hàng và có được giữ hàng không**; orchestrator không trực tiếp trừ bảng tồn kho.
- Payment **quyết định authorization/void/refund có hợp lệ không**; orchestrator không tự gán thành công khi chỉ nhận một broker ACK.
- Orchestrator **biết thứ tự các bước và quyết định có tiến tiếp hay bù trừ**; nó không sở hữu các chi tiết logic tính tồn kho, thu tiền hay gửi hàng.

## 3. Orchestration khác choreography và RPC thế nào?

| Tiêu chí | Saga orchestration | Saga choreography | RPC / request-reply |
|---|---|---|---|
| Ai biết toàn bộ workflow? | **Orchestrator** | Phân tán ở các subscriber | Thường caller |
| Giao tiếp | Commands và kết quả bất đồng bộ | Các domain events kích hoạt bước tiếp theo | Request và response tương quan |
| Quản lý tiến độ dài hạn | Saga state machine | Cần correlation/quan sát tổng hợp | Thường timeout của một lời gọi |
| Bù trừ | Orchestrator gửi compensation commands | Participant phản ứng với event thất bại | Caller tự xử lý lỗi/rollback |
| Rủi ro nổi bật | Orchestrator phình to/single point of failure nếu không có lưu trạng thái, HA | Coupling ngầm qua events, khó thấy luồng tổng thể | Timeout, coupling đồng bộ, kéo dài request |
| Nên dùng | Nhiều bước có thứ tự, điều kiện, timeout, compensation | Luồng nhỏ và tương đối độc lập | Tra cứu hoặc thao tác nhanh cần kết quả trực tiếp |

Một hệ thống có thể dùng **RabbitMQ RPC** cho truy vấn nhanh, **pub/sub** để thông báo sự kiện `OrderConfirmed` cho các bên liên quan và **saga orchestration** cho quy trình tạo đơn. Ba mẫu không loại trừ nhau.

### Command khác domain event

- **Command**: yêu cầu một bên cụ thể làm việc, ví dụ `ReserveInventory` gửi đến Inventory. Một nhóm consumer sở hữu queue command và cạnh tranh xử lý; không muốn mọi dịch vụ đều thực thi command này.
- **Event kết quả**: sự thật đã xảy ra, ví dụ `InventoryReserved` hoặc `PaymentDeclined`. Orchestrator subscribe để quyết định bước tiếp; bên khác có thể subscribe phục vụ analytics/monitoring nếu phù hợp.
- **Integration event cuối saga**: `OrderConfirmed` hoặc `OrderCancelled` cho bên ngoài quy trình, chỉ phát sau khi trạng thái nghiệp vụ tương ứng đã được lưu.

Một message có `correlationId` không tự biến thành RPC. Orchestrator có thể nhận response bất đồng bộ trong nhiều phút hoặc lâu hơn, không cần giữ một HTTP request hay thread Java đang chờ.

## 4. Ví dụ nghiệp vụ: tạo đơn, giữ tồn kho và thanh toán

Ta chọn quy trình **giữ hàng trước, ủy quyền thanh toán sau** để minh họa compensation.

```mermaid
sequenceDiagram
    participant O as Order / Saga Orchestrator
    participant Q as RabbitMQ
    participant I as Inventory
    participant P as Payment
    O->>O: Lưu Order PENDING + Saga AWAIT_INVENTORY
    O->>Q: Command ReserveInventory (sagaId)
    Q->>I: ReserveInventory
    I->>I: Local transaction: giữ hàng
    I->>Q: Event InventoryReserved
    Q->>O: InventoryReserved
    O->>O: Saga AWAIT_PAYMENT
    O->>Q: Command AuthorizePayment
    Q->>P: AuthorizePayment
    alt Thanh toán được ủy quyền
        P->>Q: Event PaymentAuthorized
        Q->>O: PaymentAuthorized
        O->>O: Order CONFIRMED, Saga COMPLETED
    else Thanh toán bị từ chối theo business rule
        P->>Q: Event PaymentDeclined
        Q->>O: PaymentDeclined
        O->>O: Saga RELEASING_INVENTORY
        O->>Q: Command ReleaseInventory
        Q->>I: ReleaseInventory
        I->>I: Local transaction: giải phóng reservation
        I->>Q: Event InventoryReleased
        Q->>O: InventoryReleased
        O->>O: Order CANCELLED, Saga COMPENSATED
    end
```

### Hai nhánh lỗi không giống nhau

| Lỗi / kết quả | Quyết định đúng |
|---|---|
| `InventoryReservationRejected` do hết hàng | Hủy đơn; **không** gửi `AuthorizePayment` |
| `InventoryReserved` | Chuyển bước và gửi `AuthorizePayment` |
| `PaymentDeclined` rõ ràng vì thẻ bị từ chối | Gửi `ReleaseInventory` để hoàn tác reservation |
| Lệnh thanh toán bị timeout, chưa biết PSP đã xử lý chưa | **Chưa được tự coi là Declined**; tra cứu trạng thái/idempotency trước khi retry/bù trừ |
| `PaymentAuthorized` | Xác nhận đơn nếu state hợp lệ; chuẩn bị void/refund nếu quá trình về sau không thể hoàn tất |
| `InventoryReleased` trong nhánh compensation | Hoàn tất `CANCELLED/COMPENSATED` |
| `ReleaseInventory` liên tục thất bại | Để saga ở trạng thái bù trừ chưa xong, retry có kiểm soát/alert/manual review |

**Compensation không phải rollback vật lý ngược thời gian.** `ReleaseInventory` là **một local transaction mới** làm thay đổi trạng thái reservation; nó có thể thất bại, đến trễ hoặc cần làm nhiều lần an toàn. Với thanh toán, `VoidAuthorization` và `RefundPayment` là hai nghiệp vụ khác nhau, có quy tắc, phí và trạng thái riêng. Đừng áp dụng refund cho một authorization chưa capture tiền.

## 5. Ranh giới logic nghiệp vụ: ai quyết định điều gì?

Một lỗi kiến trúc thường gặp là orchestrator đọc trực tiếp database của Inventory/Payment rồi tự cập nhật kết quả. Khi đó ranh giới sở hữu dữ liệu bị phá vỡ.

| Hành động | Chủ sở hữu đúng | Orchestrator nên làm |
|---|---|---|
| Kiểm tra hàng tồn đủ, trừ available, tạo reservation | **Inventory** | Gửi `ReserveInventory` và chờ event |
| Đánh giá thẻ, gọi PSP, quản lý authorization | **Payment** | Gửi `AuthorizePayment` và chờ event |
| Kiểm tra `Order` có được xác nhận khi đã đủ điều kiện | **Order domain** | Áp quy tắc xác nhận trong transaction của Order service |
| Xác định bước tiếp, retry, timeout/compensation workflow | **Saga orchestrator** | Duy trì state machine và command tiếp theo |
| Route message, queue, redelivery, publisher confirms | **RabbitMQ** | Cấu hình và phản ứng với kết quả broker |
| Gửi email sau khi đơn xác nhận | **Notification** | Consume `OrderConfirmed`, không tham gia bước giữ hàng |

Orchestrator có thể **nằm trong Order service** vì Order sở hữu trạng thái đơn hàng và workflow đặt đơn. Không nhất thiết tạo một "god service" điều phối mọi quy trình của doanh nghiệp. Dùng một orchestrator theo **business process/bounded context**; không nhét thuật toán thanh toán, tính phí vận chuyển hoặc SQL tồn kho vào nó.

### Bất biến cần ghi rõ

- **Không xác nhận đơn** nếu chưa có cả InventoryReserved và PaymentAuthorized tương ứng cùng saga.
- **Không gửi thanh toán** khi InventoryReservationRejected.
- **Không giải phóng hàng** hai lần làm tăng tồn kho gấp đôi.
- **Không thu/ủy quyền thanh toán trùng** khi lệnh đến lại.
- **Không đánh dấu CANCELLED** trước khi các compensation cần thiết được xác nhận, trừ khi có trạng thái riêng như `CANCEL_PENDING`.
- Một bước thành công đến muộn không được khiến saga từ `CANCELLED` quay lại `CONFIRMED`.

Lưu các bất biến trong **domain model/state machine có kiểm tra điều kiện**, không chỉ dựa vào thứ tự callback hay exchange routing.

## 6. State machine của saga

Một saga cần một hàng dữ liệu bền vững với `sagaId`, `orderId`, trạng thái, version và thời điểm deadline. Ví dụ:

```mermaid
stateDiagram-v2
    [*] --> AWAIT_INVENTORY: Start / ReserveInventory
    AWAIT_INVENTORY --> AWAIT_PAYMENT: InventoryReserved / AuthorizePayment
    AWAIT_INVENTORY --> CANCELLED: InventoryRejected
    AWAIT_PAYMENT --> COMPLETED: PaymentAuthorized / ConfirmOrder
    AWAIT_PAYMENT --> RELEASING_INVENTORY: PaymentDeclined / ReleaseInventory
    RELEASING_INVENTORY --> COMPENSATED: InventoryReleased / CancelOrder
    AWAIT_INVENTORY --> NEEDS_RECONCILIATION: Timed out / Query inventory
    AWAIT_PAYMENT --> NEEDS_RECONCILIATION: Timed out / Query payment
    RELEASING_INVENTORY --> MANUAL_REVIEW: Compensation failed persistently
    NEEDS_RECONCILIATION --> AWAIT_INVENTORY: Known not applied, retry safely
    NEEDS_RECONCILIATION --> AWAIT_PAYMENT: Inventory known reserved
    NEEDS_RECONCILIATION --> RELEASING_INVENTORY: Confirmed business decline
```

Trong mô hình đơn giản:

| Trạng thái | Ý nghĩa | Event hợp lệ | Hành động sau transaction |
|---|---|---|---|
| `AWAIT_INVENTORY` | Đã gửi reserve; chờ kết quả | `InventoryReserved` | Ghi `AWAIT_PAYMENT` và outbox `AuthorizePayment` |
| `AWAIT_INVENTORY` | — | `InventoryRejected` | Ghi `CANCELLED` |
| `AWAIT_PAYMENT` | Inventory đã giữ | `PaymentAuthorized` | Ghi `COMPLETED`, Order `CONFIRMED`, outbox `OrderConfirmed` |
| `AWAIT_PAYMENT` | — | `PaymentDeclined` | Ghi `RELEASING_INVENTORY`, outbox `ReleaseInventory` |
| `RELEASING_INVENTORY` | Đang bù trừ | `InventoryReleased` | Ghi `COMPENSATED`, Order `CANCELLED` |
| Trạng thái terminal | Đã kết thúc | Event trùng đã xử lý | Bỏ qua an toàn, không phát thêm command |
| Trạng thái bất kỳ | Event không mong đợi/đến muộn | Kết quả mâu thuẫn | Reconcile hoặc can thiệp, **không tự tiến trạng thái** |

**Lưu ý về event đến muộn:** `PaymentAuthorized` đến sau lúc orchestrator nghĩ đã timeout phải được xử lý theo trạng thái thực của Payment, có thể cần `VoidAuthorization` thay vì chỉ bỏ qua. Bảng trên mô tả luồng thuận với kết quả rõ ràng; **timeout chưa phải business failure**.

### Không dùng số thứ tự delivery của RabbitMQ làm state version

`deliveryTag` chỉ có ý nghĩa trên một AMQP channel. `saga.version` là version của **domain aggregate**, dùng để kiểm soát cập nhật cạnh tranh (optimistic lock) giữa nhiều instance orchestrator. Hai loại này hoàn toàn độc lập.

## 7. Thiết kế message contract: identity và correlation

Một message liên quan saga nên có ít nhất:

```json
{
  "messageId": "evt-9f73",
  "sagaId": "saga-a3e2",
  "orderId": "order-1001",
  "type": "InventoryReserved",
  "causationId": "cmd-6210",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:00:00Z",
  "payload": {
    "reservationId": "res-481",
    "sku": "SKU-7",
    "quantity": 2
  }
}
```

| Trường | Chức năng | Nguyên tắc |
|---|---|---|
| `messageId` | Định danh **một lần command/event** để dedup | Retry cùng một tác động có thể giữ command ID ổn định; event mới có event ID mới |
| `sagaId` | Nối tất cả command/event thuộc **một phiên saga** | Không thay đổi trong toàn workflow |
| `orderId` | Aggregate nghiệp vụ | Không dùng ID nội bộ của queue làm order ID |
| `type` | Loại command/event | Có version/contract rõ ràng |
| `causationId` | Message nào gây ra message hiện tại | Cho phép truy vết chuỗi bước |
| `schemaVersion` | Tương thích producer-consumer | Cần kế hoạch chuyển phiên bản |
| `occurredAt` | Thời điểm sự kiện xảy ra | UTC/định dạng thống nhất; không thay cho state ordering |
| `payload` | Dữ liệu tối thiểu cần thiết | Tránh gửi thông tin thẻ, token, PII nhạy cảm vào mọi queue |

Có thể gán `AMQP MessageProperties.messageId` cùng `messageId` của envelope và `correlationId` cùng `sagaId` để thuận tiện tracing. **Tuy nhiên broker không tự bảo đảm các giá trị này đúng hay duy nhất**; ứng dụng phải sinh và kiểm tra chúng.

Một saga phải gắn với **một order hiện hữu**. Nếu hai request tạo order gửi cùng một idempotency key, Order service cần ngăn tạo hai saga khác nhau cho cùng một thao tác nghiệp vụ (ví dụ unique constraint theo `clientRequestId`).

## 8. RabbitMQ topology: command riêng, event dùng chung

Trong ví dụ, ta dùng:

- **`demo.saga.commands`**: **direct exchange**. Một command gửi tới một queue của participant cụ thể.
- **`demo.saga.events`**: **topic exchange**. Inventory/Payment publish event kết quả, orchestrator subscribe bằng binding pattern.
- **`demo.saga.inventory.commands.q`**: queue chỉ Inventory xử lý.
- **`demo.saga.payment.commands.q`**: queue chỉ Payment xử lý.
- **`demo.saga.orchestrator.events.q`**: queue nơi Order/Saga orchestrator đọc kết quả.
- **`demo.saga.dead`** và các DLQ: cách ly message có lỗi xử lý/format, không phải tự động bù trừ nghiệp vụ.

```mermaid
flowchart TB
    O["Order Saga Orchestrator"] -->|inventory.reserve / inventory.release| C["Direct: demo.saga.commands"]
    O -->|payment.authorize| C
    C -->|inventory.reserve hoặc inventory.release| IQ["Inventory command queue"]
    C -->|payment.authorize| PQ["Payment command queue"]
    IQ --> I["Inventory service"]
    PQ --> P["Payment service"]
    I -->|inventory.reserved / inventory.rejected / inventory.released| E["Topic: demo.saga.events"]
    P -->|payment.authorized / payment.declined| E
    E -->|inventory.* và payment.*| OQ["Orchestrator event queue"]
    OQ --> O
    IQ -.->|poison message| D["Dead-letter exchange và DLQs"]
    PQ -.->|poison message| D
    OQ -.->|poison message| D
```

**Tại sao ba queue chứ không một queue dùng chung?** Command của Inventory không được Payment xử lý. Mỗi participant có quyền riêng, prefetch riêng, độ trễ và chiến lược retry độc lập. Orchestrator đọc event từ queue riêng để không bỏ sót kết quả khi nó tạm tắt.

**Vì sao dùng topic exchange cho event?** Binding `inventory.*` và `payment.*` cho orchestrator nhận những event kết quả. Những service quan sát như Analytics có thể khai báo **queue khác** để nhận bản sao, không cạnh tranh với orchestrator trên cùng queue.

RabbitMQ chỉ so routing key và binding. Việc `inventory.reserved` có thuộc sagaId đang chờ hay không phải do **state machine** kiểm tra.

## 9. Spring Boot: môi trường và dependency

Ví dụ lab sử dụng **Spring Boot 3.5, Java 17+**, AMQP 0-9-1, với dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Spring Boot 4.x có cách đóng gói starter riêng cho RabbitMQ AMQP 0-9-1; chọn dependency tương ứng theo tài liệu phiên bản đang dùng. Phần code dưới dùng các API ổn định của `org.springframework.amqp.core`, `RabbitTemplate` và `@RabbitListener`.

Khởi động RabbitMQ cục bộ:

```bash
docker run -d --name rabbitmq-saga-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Truy cập Management tại `http://localhost:15672` (broker local thường có `guest/guest`). Không sử dụng account mặc định hoặc port TCP không mã hóa cho production.

```yaml
# application.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
        default-requeue-rejected: false
```

`AUTO` ở Spring là **ACK sau khi listener xử lý thành công**. Nó **không** tương đương broker auto-ack trước khi xử lý. Khi có lỗi, cấu hình `default-requeue-rejected=false` sẽ reject/NACK không requeue; muốn không mất message lỗi, cần DLX/DLQ và quy trình retry thích hợp. Các command nghiệp vụ quan trọng không nên bị đưa thẳng vào DLQ rồi bị bỏ quên.

## 10. Khai báo topology trong Spring AMQP

Để bài lab có thể chạy độc lập, một project chứa cả phần topology. Trong hệ thống production, **mỗi service sở hữu queue và topology của nó**, hoặc dùng provisioning pipeline với contract thống nhất; các service runtime chỉ được quyền cần thiết.

Tạo file `SagaTopology.java`:

```java
package example.saga;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SagaTopology {
    public static final String COMMANDS = "demo.saga.commands";
    public static final String EVENTS = "demo.saga.events";
    public static final String DEAD = "demo.saga.dead";

    public static final String INVENTORY_Q =
            "demo.saga.inventory.commands.q";
    public static final String PAYMENT_Q =
            "demo.saga.payment.commands.q";
    public static final String ORCHESTRATOR_Q =
            "demo.saga.orchestrator.events.q";

    @Bean
    Declarables sagaDeclarables() {
        DirectExchange commands = new DirectExchange(COMMANDS, true, false);
        TopicExchange events = new TopicExchange(EVENTS, true, false);
        DirectExchange dead = new DirectExchange(DEAD, true, false);

        Queue inventory = QueueBuilder.durable(INVENTORY_Q)
                .deadLetterExchange(DEAD)
                .deadLetterRoutingKey("inventory.failed")
                .build();
        Queue payment = QueueBuilder.durable(PAYMENT_Q)
                .deadLetterExchange(DEAD)
                .deadLetterRoutingKey("payment.failed")
                .build();
        Queue orchestrator = QueueBuilder.durable(ORCHESTRATOR_Q)
                .deadLetterExchange(DEAD)
                .deadLetterRoutingKey("orchestrator.failed")
                .build();

        Queue inventoryDlq = QueueBuilder
                .durable("demo.saga.inventory.dlq").build();
        Queue paymentDlq = QueueBuilder
                .durable("demo.saga.payment.dlq").build();
        Queue orchestratorDlq = QueueBuilder
                .durable("demo.saga.orchestrator.dlq").build();

        return new Declarables(
                commands, events, dead,
                inventory, payment, orchestrator,
                inventoryDlq, paymentDlq, orchestratorDlq,

                BindingBuilder.bind(inventory).to(commands)
                        .with("inventory.reserve"),
                BindingBuilder.bind(inventory).to(commands)
                        .with("inventory.release"),
                BindingBuilder.bind(payment).to(commands)
                        .with("payment.authorize"),

                BindingBuilder.bind(orchestrator).to(events)
                        .with("inventory.*"),
                BindingBuilder.bind(orchestrator).to(events)
                        .with("payment.*"),

                BindingBuilder.bind(inventoryDlq).to(dead)
                        .with("inventory.failed"),
                BindingBuilder.bind(paymentDlq).to(dead)
                        .with("payment.failed"),
                BindingBuilder.bind(orchestratorDlq).to(dead)
                        .with("orchestrator.failed")
        );
    }
}
```

Một queue có nhiều binding khác nhau **không làm broker tự lưu nhiều bản của cùng một message vào chính queue đó**. Producer chỉ publish vào exchange tương ứng; các binding quyết định đích.

Trong production, tham số DLX/TTL nên ưu tiên quản trị bằng **RabbitMQ policy** khi cần thay đổi vận hành; x-arguments hard-coded trên queue hiện có có thể gây `PRECONDITION_FAILED` nếu khai báo không tương đương.

## 11. Mẫu message cho lab và giới hạn của nó

Để tập trung vào saga, ví dụ runnable bên dưới dùng **chuỗi văn bản** có định dạng cố định thay vì dựng toàn bộ schema/converter. Tạo `SagaWire.java`:

```java
package example.saga;

public record SagaWire(
        String sagaId,
        String orderId,
        String type,
        String scenario) {

    public String encode() {
        return String.join("|", sagaId, orderId, type, scenario);
    }

    public static SagaWire decode(String text) {
        String[] fields = text.split("\\|", -1);
        if (fields.length != 4) {
            throw new IllegalArgumentException("Malformed saga message");
        }
        return new SagaWire(
                fields[0], fields[1], fields[2], fields[3]);
    }
}
```

Các trường:

- `sagaId`: liên kết những message trong cùng một saga.
- `orderId`: định danh đơn hàng.
- `type`: tên command/event như `inventory.reserve` hoặc `payment.authorized`.
- `scenario`: cờ mô phỏng `OK`, `NO_STOCK` hoặc `PAYMENT_FAIL` trong **lab**, không phải một trường domain event nên có trong production.

**Giới hạn có chủ đích:** chuỗi `|` không có escaping và không chứa messageId/schema version; nó chỉ dùng với nội dung minh họa đã biết trước. Trong hệ thống thật, dùng JSON/Avro/Protobuf có validation, version, messageId, timestamp, causation ID, chữ ký/ACL và chính sách bảo mật phù hợp.

## 12. Orchestrator demo: state machine và command

Đây là demo **in-memory**, dùng `ConcurrentHashMap.compute` để tránh hai event đồng thời trong **một JVM** thay đổi cùng saga sai thứ tự. Nó có thể chạy với worker giả lập của mục 13, nhưng **không chịu được restart/crash/multiple instances**. Ở mục 15–17, ta sẽ thay bằng database + transactional outbox/inbox cho production.

Tạo file `OrderSagaCoordinator.java`:

```java
package example.saga;

import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderSagaCoordinator {

    enum State {
        AWAIT_INVENTORY,
        AWAIT_PAYMENT,
        RELEASING_INVENTORY,
        COMPLETED,
        CANCELLED
    }

    private final RabbitTemplate template;
    private final ConcurrentHashMap<String, State> states =
            new ConcurrentHashMap<>();

    public OrderSagaCoordinator(RabbitTemplate template) {
        this.template = template;
    }

    private void sendCommand(SagaWire message) {
        template.convertAndSend(
                SagaTopology.COMMANDS,
                message.type(),
                message.encode());
    }

    public String start(String orderId, String scenario) {
        String sagaId = UUID.randomUUID().toString();
        states.put(sagaId, State.AWAIT_INVENTORY);
        sendCommand(new SagaWire(
                sagaId, orderId, "inventory.reserve", scenario));
        System.out.println("SAGA STARTED: " + sagaId);
        return sagaId;
    }

    @RabbitListener(queues = SagaTopology.ORCHESTRATOR_Q)
    public void onEvent(String body) {
        SagaWire event = SagaWire.decode(body);
        AtomicReference<SagaWire> next = new AtomicReference<>();

        states.computeIfPresent(event.sagaId(), (id, state) -> {
            switch (state) {
                case AWAIT_INVENTORY -> {
                    if ("inventory.reserved".equals(event.type())) {
                        next.set(new SagaWire(
                                id, event.orderId(),
                                "payment.authorize", event.scenario()));
                        return State.AWAIT_PAYMENT;
                    }
                    if ("inventory.rejected".equals(event.type())) {
                        return State.CANCELLED;
                    }
                }
                case AWAIT_PAYMENT -> {
                    if ("payment.authorized".equals(event.type())) {
                        return State.COMPLETED;
                    }
                    if ("payment.declined".equals(event.type())) {
                        next.set(new SagaWire(
                                id, event.orderId(),
                                "inventory.release", event.scenario()));
                        return State.RELEASING_INVENTORY;
                    }
                }
                case RELEASING_INVENTORY -> {
                    if ("inventory.released".equals(event.type())) {
                        return State.CANCELLED;
                    }
                }
                default -> { /* Event trùng ở trạng thái kết thúc. */ }
            }
            System.err.printf(
                    "Unexpected event saga=%s state=%s type=%s%n",
                    id, state, event.type());
            return state;
        });

        if (next.get() != null) {
            sendCommand(next.get());
        }
        System.out.printf(
                "SAGA RESULT id=%s event=%s state=%s%n",
                event.sagaId(), event.type(),
                states.get(event.sagaId()));
    }
}
```

### Điểm tốt và điểm chưa đủ của demo

- Chuyển trạng thái dựa trên **event đúng với state hiện tại**, không dựa vào thứ tự toàn cục của RabbitMQ.
- Event `payment.declined` chỉ khiến orchestrator gửi `inventory.release`; nó **không tự trừ/cộng hàng**.
- `states.computeIfPresent` bảo đảm một thao tác cập nhật tại một thời điểm **trong một process**, nhưng không hỗ trợ nhiều JVM hoặc state khi restart.
- **Lỗi dual-write có chủ đích:** code đổi state trước khi `RabbitTemplate.convertAndSend`. Nếu process chết ở giữa, saga có thể mắc tại `AWAIT_PAYMENT` mà command thanh toán chưa từng tới broker.
- Lệnh publish không chờ confirm; command có thể không route được mà in-memory state vẫn tiến. Vì vậy đoạn mã này là **bài tập trực quan**, tuyệt đối không dùng nguyên xi cho đơn hàng/tiền thật.
- Không có event dedup bền vững, deadline hay compensation với event thanh toán đến muộn.

Đây chính là lý do orchestrator production phải lưu **state + outbox** trong một DB transaction và dùng **inbox** cho event đã xử lý.

## 13. Participant demo: Inventory và Payment là hai ranh giới

Tạo `SagaDemoParticipants.java`. Ở lab, hai participant chạy chung JVM để thử routing, nhưng vẫn nhận qua **hai queue riêng**. Trong production, chúng phải là **hai service độc lập**, dùng database riêng và có xử lý idempotent thực sự.

```java
package example.saga;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class SagaDemoParticipants {
    private final RabbitTemplate template;

    public SagaDemoParticipants(RabbitTemplate template) {
        this.template = template;
    }

    private void emit(SagaWire event) {
        template.convertAndSend(
                SagaTopology.EVENTS,
                event.type(),
                event.encode());
    }

    @RabbitListener(queues = SagaTopology.INVENTORY_Q)
    public void inventory(String text) {
        SagaWire cmd = SagaWire.decode(text);

        switch (cmd.type()) {
            case "inventory.reserve" -> {
                boolean outOfStock = "NO_STOCK".equals(cmd.scenario());
                String result = outOfStock
                        ? "inventory.rejected"
                        : "inventory.reserved";
                emit(new SagaWire(
                        cmd.sagaId(), cmd.orderId(),
                        result, cmd.scenario()));
            }
            case "inventory.release" -> emit(new SagaWire(
                    cmd.sagaId(), cmd.orderId(),
                    "inventory.released", cmd.scenario()));
            default -> throw new IllegalArgumentException(
                    "Unknown inventory command: " + cmd.type());
        }
    }

    @RabbitListener(queues = SagaTopology.PAYMENT_Q)
    public void payment(String text) {
        SagaWire cmd = SagaWire.decode(text);
        if (!"payment.authorize".equals(cmd.type())) {
            throw new IllegalArgumentException(
                    "Unknown payment command: " + cmd.type());
        }

        String result = "PAYMENT_FAIL".equals(cmd.scenario())
                ? "payment.declined"
                : "payment.authorized";
        emit(new SagaWire(
                cmd.sagaId(), cmd.orderId(),
                result, cmd.scenario()));
    }
}
```

Với listener container `AcknowledgeMode.AUTO`, nếu phương thức hoàn thành bình thường, container sẽ ACK **command delivery**; nhưng trong ví dụ publisher event không có confirm. Kể cả khi participant đã xử lý local DB thật, một sự cố giữa DB commit và publish event vẫn có thể làm orchestrator không được báo kết quả.

**Mỗi participant production phải:**

1. Nhận command có `commandId` và `sagaId` ổn định.
2. Trong **local transaction**: dedup command, kiểm tra business invariant, cập nhật database của mình và ghi **event kết quả vào outbox**.
3. Commit transaction rồi mới ACK command từ RabbitMQ.
4. Relay outbox publish event với publisher confirms/returns và retry có kiểm soát.
5. Chấp nhận command lặp; với cùng `commandId` nên trả lại **kết quả đã quyết định**, không thực hiện side effect lần hai.

Ví dụ Inventory nên có unique constraint trên `reservation.saga_id` hoặc khóa nghiệp vụ tương đương. Payment nên truyền idempotency key ổn định đến PSP để retry authorization không trừ/giữ tiền hai lần; nếu provider không hỗ trợ, cần tra cứu giao dịch và reconciliation.

## 14. Khởi chạy ba luồng saga trong lab

Tạo `SagaDemoApplication.java`:

```java
package example.saga;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Profile;

@SpringBootApplication
public class SagaDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(SagaDemoApplication.class, args);
    }

    @Bean
    @Profile("saga-lab")
    ApplicationRunner demo(OrderSagaCoordinator coordinator) {
        return new ApplicationRunner() {
            @Override
            public void run(ApplicationArguments args) {
                coordinator.start("ORDER-OK", "OK");
                coordinator.start("ORDER-NO-STOCK", "NO_STOCK");
                coordinator.start("ORDER-PAYMENT-FAIL", "PAYMENT_FAIL");
            }
        };
    }
}
```

Chạy Spring Boot với profile `saga-lab`. Nếu `RabbitAdmin` được Spring Boot tự tạo và tài khoản có quyền, topology khai báo khi connection được mở. Trong triển khai thật, nên provision exchange/queue/binding trước khi publisher bắt đầu gửi.

### Kết quả kỳ vọng

| Order | Dòng sự kiện | Trạng thái cuối |
|---|---|---|
| `ORDER-OK` | InventoryReserved → PaymentAuthorized | `COMPLETED` |
| `ORDER-NO-STOCK` | InventoryRejected | `CANCELLED` |
| `ORDER-PAYMENT-FAIL` | InventoryReserved → PaymentDeclined → InventoryReleased | `CANCELLED` sau compensation |

Quan sát log Java và RabbitMQ Management. Một order có thể đi qua nhiều message và nhiều queue, nhưng **không giữ một SQL transaction mở** trong suốt luồng. Nếu chạy lại cả chương trình, dữ liệu map mới sẽ trống và không thể khôi phục saga cũ — đó là nhược điểm **cố ý** của demo, được giải quyết bằng thiết kế bền vững phía sau.

## 15. Thiết kế production: Transactional outbox + inbox

Đây là ranh giới quan trọng nhất của saga qua broker:

> **Cập nhật state saga và quyết định phát command tiếp theo phải được lưu bền vững trong cùng một local database transaction.**

Nếu gọi `RabbitTemplate.convertAndSend` ngay giữa transaction DB, có thể xảy ra hai lỗi:

1. **Publish thành công, DB rollback:** participant nhận command dù trạng thái saga chưa bao giờ được lưu.
2. **DB commit, publish thất bại hoặc process crash:** saga đã tiến nhưng participant không nhận được command.

**Transactional outbox** lưu message cần gửi vào bảng `outbox_message` cùng transaction cập nhật domain state. Worker riêng gửi các bản ghi outbox sang RabbitMQ và chỉ đánh dấu đã gửi **sau khi có xác nhận phù hợp**. Phía nhận dùng **inbox / processed_message** để dedup.

```mermaid
sequenceDiagram
    participant R as RabbitListener / API
    participant DB as Order DB
    participant RELAY as Outbox relay
    participant MQ as RabbitMQ
    participant INV as Inventory participant
    R->>DB: BEGIN
    R->>DB: Kiểm tra inbox / state / version
    R->>DB: UPDATE order_saga + INSERT outbox(command)
    R->>DB: COMMIT
    R-->>MQ: ACK delivery cũ sau commit
    RELAY->>DB: Lấy outbox PENDING
    RELAY->>MQ: Publish command + messageId
    MQ-->>RELAY: Publisher confirm (+ return nếu unroutable)
    RELAY->>DB: Đánh dấu SENT sau confirm hợp lệ
    MQ->>INV: Deliver command
    INV->>INV: Local transaction + inbox + result outbox
    INV-->>MQ: ACK sau commit
```

**Không dùng một DB transaction xuyên qua cả lời gọi RabbitMQ** rồi kết luận là atomic distributed transaction. Publisher confirms không phải 2PC giữa DB và RabbitMQ; chúng xác nhận trách nhiệm của broker đối với publish, không rollback các side effect database.

### Lược đồ dữ liệu tham khảo

```sql
CREATE TABLE order_saga (
    saga_id        VARCHAR(100) PRIMARY KEY,
    order_id       VARCHAR(100) NOT NULL,
    state          VARCHAR(50) NOT NULL,
    version        BIGINT NOT NULL DEFAULT 0,
    deadline_at    TIMESTAMP WITH TIME ZONE,
    updated_at     TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE processed_message (
    consumer_name  VARCHAR(100) NOT NULL,
    message_id     VARCHAR(120) NOT NULL,
    processed_at   TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);

CREATE TABLE outbox_message (
    message_id     VARCHAR(120) PRIMARY KEY,
    saga_id        VARCHAR(100) NOT NULL,
    exchange_name  VARCHAR(255) NOT NULL,
    routing_key    VARCHAR(255) NOT NULL,
    payload        TEXT NOT NULL,
    status         VARCHAR(30) NOT NULL,
    attempts       INT NOT NULL DEFAULT 0,
    created_at     TIMESTAMP WITH TIME ZONE NOT NULL,
    published_at   TIMESTAMP WITH TIME ZONE
);

CREATE INDEX ix_outbox_pending
    ON outbox_message(status, created_at);
```

Schema minh họa dùng cú pháp SQL gần với PostgreSQL; điều chỉnh theo hệ quản trị đang dùng. `status='PENDING'`/`SENT` thuộc **việc gửi**, không phải `saga.state` thuộc **nghiệp vụ**.

### Ví dụ transaction xử lý InventoryReserved

Đoạn Java sau là **pseudocode có chủ đích** để tập trung vào transaction boundary; `SagaRepository`, `InboxRepository` và `OutboxRepository` là các thành phần bạn phải triển khai bằng JPA/JDBC và constraint ở trên. Đừng copy class này rồi cho rằng đã có ứng dụng chạy được:

```java
@Transactional
public void onInventoryReserved(SagaEvent event) {
    // INSERT unique (consumer_name, message_id).
    // Nếu đã có: return mà không phát lệnh thanh toán thêm lần nữa.
    if (!inboxRepository.recordIfNew(
            "order-saga", event.messageId())) {
        return;
    }

    // SELECT ... FOR UPDATE hoặc optimistic locking @Version.
    Saga saga = sagaRepository.lockById(event.sagaId());
    if (saga == null) {
        throw new IllegalArgumentException("Unknown saga");
    }
    if (saga.state() != State.AWAIT_INVENTORY) {
        handleUnexpectedEvent(saga, event);
        return;
    }

    saga.moveTo(State.AWAIT_PAYMENT);
    sagaRepository.save(saga);

    Command cmd = Command.authorizePayment(
            saga.id(), saga.orderId(), event.messageId());
    outboxRepository.insert(cmd.messageId(),
            "demo.saga.commands", "payment.authorize",
            serialize(cmd), "PENDING");

    // Commit state + inbox + outbox cùng nhau.
    // Không publish RabbitMQ ngay trong transaction này.
}
```

**Chú ý:** nếu `handleUnexpectedEvent` chỉ ghi log rồi return, inbox vẫn có thể được commit với event đến muộn. Trong production, phải xác định event nào có thể bỏ qua và event nào cần **reconciliation/compensation**. Ví dụ PaymentAuthorized đến muộn sau quyết định hủy có thể buộc Payment void authorization; không được đánh dấu "processed, ignore" một cách máy móc.

### Outbox relay phải chống gửi trùng thế nào?

Một relay an toàn theo nguyên tắc:

```text
for each claimed PENDING outbox row:
    publish(exchange, routingKey, payload, messageId)
    wait for publisher confirm
    if confirm ACK AND no mandatory return:
        mark SENT
    else:
        leave/requeue PENDING with backoff, alert if repeated
```

Trong Spring AMQP có thể gắn `CorrelationData(messageId)` cho từng publish và chờ `correlationData.getFuture()` trong relay. Nếu `publisher-confirm-type: correlated` và `publisher-returns: true`, `template.mandatory=true`, cần kiểm tra **cả confirm và return**.

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.connection.CorrelationData;

// Pseudocode trong một outbox relay, với template đã cấu hình confirms.
CorrelationData correlation = new CorrelationData(row.messageId());
Message message = buildPersistentMessage(row);

rabbitTemplate.send(
        row.exchangeName(),
        row.routingKey(),
        message,
        correlation);

var confirm = correlation.getFuture().get(10, TimeUnit.SECONDS);
if (!confirm.isAck() || correlation.getReturn() != null) {
    throw new IllegalStateException("Publish not confirmed or unroutable");
}

// Trong transaction DB riêng: mark row SENT.
outboxRepository.markSent(row.messageId());
```

**Vẫn có một cửa sổ gửi trùng:** broker confirm thành công nhưng relay crash trước khi `markSent`; khi khởi động lại nó publish **cùng message** lần nữa. Đây là hành vi **at-least-once**; participant phải dedup bằng `commandId/messageId`. Ở cụm relay nhiều instance, cần claim row bằng cơ chế như `SELECT FOR UPDATE SKIP LOCKED`, lease hoặc cập nhật trạng thái có điều kiện để tránh tranh cùng một row; phải có cơ chế thu hồi claim hết hạn.

**Không** đặt toàn bộ network call chờ confirm trong DB transaction giữ lock lâu. Hãy tách thao tác claim, gửi broker, và mark SENT theo những transaction thích hợp.

### Inbox và kết quả từ participant

Participant Inventory nên thực hiện:

```text
BEGIN local transaction (Inventory DB)
    INSERT processed_command(command_id) UNIQUE
    IF đã tồn tại:
        sử dụng kết quả đã lưu trước đó / không giữ hàng lần hai
    ELSE:
        kiểm tra available stock + tạo reservation
        ghi kết quả InventoryReserved hoặc InventoryRejected vào outbox
COMMIT
ACK command delivery
```

Nếu `commandId` đã được xử lý nhưng lần trước publish result chưa thành công, kết quả phải **vẫn còn ở outbox** hoặc có khả năng dựng lại từ trạng thái bền vững. Nếu chỉ "bỏ qua duplicate command" mà kết quả đã mất vĩnh viễn, saga có thể không tiến tiếp dù participant đã làm xong.

## 16. Publisher confirm, mandatory return và consumer ACK

Ba loại xác nhận phải tách biệt:

| Tín hiệu | Ai phát ra? | Có nghĩa là | **Không** có nghĩa là |
|---|---|---|---|
| **Publisher confirm ACK** | RabbitMQ → publisher | Broker đã chấp nhận trách nhiệm publish theo semantics của queue đích | Inventory/Payment đã làm xong |
| **Basic.Return** khi `mandatory=true` | RabbitMQ → publisher | Message không route được đến queue nào theo topology tại thời điểm publish | Chắc chắn tất cả subscriber đích có mặt nếu không return |
| **Consumer ACK** | Participant/container → RabbitMQ | Delivery này đã được consumer settle | Toàn bộ saga hoàn tất, hoặc command tiếp theo đã được gửi |
| **Business result event** | Participant → orchestrator | Một local operation có kết quả nghiệp vụ được công bố | Event được xử lý duy nhất một lần mà không cần inbox |

**Cực kỳ quan trọng:** RabbitMQ có thể **publisher-confirm ACK ngay cả khi message không route được**, vì exchange đã xử lý nó. Vì thế dùng `mandatory=true` + publisher returns để phát hiện `NO_ROUTE`. Cũng không được chuyển trạng thái `PAYMENT_AUTHORIZED` chỉ vì lệnh `AuthorizePayment` nhận publisher confirm.

Spring AMQP configuration điển hình:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Với consumer:

- `AcknowledgeMode.AUTO` của Spring AMQP nghĩa là container ACK sau khi handler/transaction xử lý bình thường.
- Nếu DB transaction lỗi, handler phải ném exception để container không ACK như thể mọi thứ hoàn tất.
- Nếu producer event thất bại sau DB commit mà không có outbox, ACK command có thể tạo trạng thái participant thành công nhưng orchestrator không bao giờ biết.
- Với `AcknowledgeMode.MANUAL`, ACK/NACK phải chính xác trên channel/delivery tag nhận được; tránh ACK trước commit hoặc ACK trùng.
- Retry/redelivery có thể tạo duplicate; đó là lý do inbox và idempotency không tùy chọn với payment/inventory.

Khi dùng **quorum queue**, publisher confirms và replica quorum nâng tính bền vững cho message. Tuy vậy loại queue/replication cũng không bảo đảm exactly-once business side effects và không thay thế saga state machine.

## 17. Compensation có trạng thái riêng, không đồng nghĩa DLQ

Một **dead-letter queue** chứa message không được consumer chấp nhận theo chính sách RabbitMQ (reject, TTL, delivery limit...). Nó là một công cụ vận hành để **cô lập delivery lỗi**. Một **compensating transaction** là nghiệp vụ đã được định nghĩa, ví dụ `ReleaseInventory`.

| Tình huống | Hành động kỹ thuật | Hành động nghiệp vụ |
|---|---|---|
| JSON command không parse được | Reject vào DLQ, alert | Chưa biết nên bù trừ gì; điều tra producer/schema |
| Database Inventory timeout | Retry có backoff, giữ command để xử lý lại | Không phát `InventoryRejected` nếu chưa chứng minh hết hàng |
| Inventory kiểm tra và xác định hết hàng | ACK command sau commit + outbox `InventoryRejected` | Orchestrator hủy order |
| Payment từ chối hợp lệ | ACK command + event `PaymentDeclined` | Orchestrator gửi `ReleaseInventory` |
| ReleaseInventory gọi DB thất bại | Retry/alert, message có thể vào DLQ sau giới hạn | Saga vẫn `RELEASING_INVENTORY`, chưa thể `COMPENSATED` |
| Payment gateway trả timeout | Status unknown / reconciliation | Không tự hủy và cộng tồn kho ngay nếu authorization có thể đã xảy ra |

**Không viết listener "bất kỳ exception nào cũng gửi PaymentDeclined"**. `PaymentDeclined` là **quyết định nghiệp vụ đã biết**; timeout, broker lỗi, database lỗi hay lỗi deserialize cần đường xử lý kỹ thuật riêng.

### Compensation có thể không đảo ngược chính xác tác động

Ví dụ `ReleaseInventory` chỉ có thể giải phóng reservation chưa được fulfill; nếu hàng đã xuất kho hoặc đã giao, phải dùng **return/reconciliation** chứ không được tăng `available_stock` tùy ý. Với payment đã capture, cần refund chứ không chỉ void. Một số tác động như email, SMS, gọi đối tác ngoài có thể **không bù trừ được**, nên ưu tiên thực hiện **sau điểm xác nhận** hoặc phát event cuối saga.

**Compensation phải idempotent:** hai command `ReleaseInventory` cùng `sagaId` không được làm tăng tồn kho gấp đôi. Xây state transition theo reservation: `RESERVED → RELEASED` một lần; nếu đã `RELEASED` thì trả cùng kết quả.

## 18. Timeout, kết quả không rõ và xử lý event đến muộn

Timeout là một trong những lỗi khó nhất của saga:

```text
Orchestrator gửi AuthorizePayment
       |
       +-- Payment đã gọi PSP và PSP đã authorize?
       |        |
       |        +-- Có, nhưng event chưa tới saga
       |        +-- Không, command vẫn đang chờ queue
       |        +-- Không rõ, PSP trả timeout sau khi xử lý
       |
       +-- Orchestrator không nhận event trước deadline
                |
                +-- Không được tự suy ra "PaymentDeclined"
                +-- Query status / reconcile theo idempotency key
                +-- Retry an toàn nếu biết trạng thái phù hợp
                +-- Void/refund nếu biết tiền đã được giữ/thu
```

Thiết kế cần:

1. **Deadline bền vững** trong saga row, ví dụ `deadline_at`; scheduler có thể chạy lại sau restart.
2. **Correlation** theo `sagaId` và `commandId` để biết command nào đang chờ.
3. **Truy vấn trạng thái participant** hoặc `ReconcilePayment` command khi kết quả chưa rõ.
4. **Retry có kiểm soát** với idempotency key ổn định thay vì tạo giao dịch thanh toán mới mỗi lần.
5. **State cho kết quả không rõ**, ví dụ `NEEDS_RECONCILIATION`, không ép tất cả vào success/failure.
6. **Late event handling**: event cũ có thể xuất hiện sau khi timeout scheduler đã chạy hoặc khi compensation đang tiến hành.

### Race condition điển hình

Orchestrator thấy timeout, chuẩn bị `ReleaseInventory`. Ngay sau đó `PaymentAuthorized` đến từ Payment. Nếu dùng state machine đơn giản, chỉ bỏ qua event vì "đã quá hạn" có thể làm Payment vẫn giữ tiền. Cần có quy tắc **fencing/reconciliation**: xác thực kết quả payment, quyết định void/refund hoặc tiến quy trình nếu vẫn hợp lệ, rồi lưu quyết định trong saga DB. Nếu hai instance orchestrator xử lý đồng thời, dùng optimistic locking/version hoặc row lock để một quyết định thắng và quyết định còn lại đọc lại trạng thái.

**Không dùng broker TTL như đồng hồ nghiệp vụ duy nhất.** TTL có thể dead-letter message chưa được xử lý, nhưng không biết PSP đã charge hay chưa. Deadline domain phải được lưu và quan sát ở orchestrator.

## 19. Concurrency, isolation và nhiều instance orchestrator

Saga **không có isolation xuyên nhiều database**. Hai saga cùng mua đơn vị tồn kho cuối cùng có thể chạy song song; Inventory phải áp dụng khóa/version/constraint của chính nó. Orchestrator không được giải quyết oversell bằng cách chỉ giảm concurrency tại queue, vì còn các producer, instance và luồng ngoài.

Một số kỹ thuật:

| Vấn đề | Biện pháp |
|---|---|
| Hai event cùng saga xử lý song song | Saga row `@Version`/optimistic locking hoặc `SELECT ... FOR UPDATE` |
| Hai orchestrator cùng gửi bước tiếp theo | State transition có điều kiện + unique outbox commandId |
| Duplicate event từ RabbitMQ | Inbox unique `(consumer, messageId)` |
| Duplicate payment command | Payment idempotency key và lưu kết quả |
| Hai đơn cùng giữ tồn kho cuối | Inventory transaction với row lock/version/unique reservation |
| Saga bị xử lý sau khi đã hủy | Kiểm tra state/version, xử lý late result theo business policy |
| Message cùng saga đến lệch thứ tự | Không dựa vào queue toàn cục; kiểm tra expected state, lưu/reconcile sự kiện cần thiết |
| Một orchestrator instance crash | State bền vững trong DB + outbox relay/consumer khác |

Ở RabbitMQ, hai consumer đọc **cùng một queue** là competing consumers. Nếu chỉ có một orchestrator event queue và nhiều instance, broker phân phối các delivery cho các instance; nó **không khóa sagaId** giúp ứng dụng. Dùng **database concurrency control** để xử lý đúng khi event của cùng saga đến nhiều worker khác nhau.

Nếu cần thứ tự theo aggregate ở lưu lượng cao, có thể partition queue hoặc stream theo `orderId/sagaId`; vẫn phải có idempotency và state guard, vì retry/reconnect có thể gây redelivery.

## 20. Retry, DLQ và giới hạn tải

Một saga có thể tồn tại hàng phút hoặc giờ, nhưng message broker không nên giữ một Java thread hay RabbitMQ delivery chưa ACK trong suốt thời gian đó. **Mỗi bước** là một command/event ngắn, được ACK sau local transaction; trạng thái quy trình nằm ở database.

### Ba loại retry

| Loại | Ai thực hiện? | Ví dụ |
|---|---|---|
| **Retry kỹ thuật ngắn** | Spring AMQP/Spring Retry, có backoff | DB connection reset thoáng qua |
| **Retry trì hoãn** | Retry queue + TTL/DLX, scheduler/outbox, hoặc cơ chế delay phù hợp | Payment API outage vài phút |
| **Retry nghiệp vụ / compensation** | Saga state machine | ReleaseInventory sau PaymentDeclined, reconcile Payment |

Phải có **giới hạn số lần**, deadline, cảnh báo và DLQ/parking lot cho lỗi vĩnh viễn. Không đặt `basicNack(..., requeue=true)` trong vòng vô hạn vì poison message sẽ lặp nóng. Không coi "message vào DLQ" là "saga đã bù trừ thành công".

### Prefetch và sự cố toàn hệ thống

- Prefetch quá cao khiến nhiều command chưa ACK giữ trong bộ nhớ consumer.
- Nhiều saga bị kẹt ở `RELEASING_INVENTORY` có thể tạo backlog, không nên bị ẩn đi bằng việc đánh dấu `CANCELLED` sớm.
- Nếu Payment không sẵn sàng lâu, có thể dừng phát command mới/circuit breaker ở orchestration, đợi recovery thay vì lấp đầy broker.
- Disk/memory alarm, queue-length policy và broker backpressure có thể ảnh hưởng tất cả participants; chia queue logic **không** tách biệt tài nguyên vật lý.
- RabbitMQ quorum queue giúp tăng data safety, nhưng có chi phí replication/latency; chọn theo RPO/RTO và đo lường thực tế.

Khi sử dụng quorum queue với dead-letter at-least-once, cần cấu hình broker đúng (bao gồm DLX, `dead-letter-strategy` và các điều kiện đi kèm). Không suy luận rằng DLX trên mọi queue mặc định đều có chuyển tiếp exactly-once.

## 21. Bài thực hành kiểm thử sự cố

### Kịch bản cơ bản

1. Chạy RabbitMQ và ứng dụng Spring Boot trong mục 9–14.
2. Quan sát exchange, ba queue chính và DLQ qua Management.
3. Chạy profile `saga-lab`, kiểm tra ba order lần lượt kết thúc `COMPLETED`, `CANCELLED` do hết hàng và `CANCELLED` sau giải phóng tồn kho.
4. Kiểm tra consumer count, `Ready`, `Unacked` và log; một command `inventory.release` chỉ xuất hiện sau `payment.declined`.
5. Dừng Payment listener, gửi saga mới: Inventory có thể trả `reserved` còn Payment command nằm ở queue chờ; khi Payment trở lại, workflow tiếp tục.

### Failure injection có kiểm soát

| Kịch bản | Quan sát trong demo | Điều cần có ở production |
|---|---|---|
| Process orchestrator chết sau khi cập nhật state nhưng trước publish command | Saga không được khôi phục vì in-memory state; command có thể không gửi | Transactional outbox |
| Payment thực thi authorization rồi chết trước publish event | Orchestrator chờ mãi | Payment local outbox + reconciliation |
| Publisher confirm mất trên mạng | Không biết broker đã nhận command chưa | Retry outbox cùng commandId; participant dedup |
| Inventory nhận `inventory.release` hai lần | Stub demo không cập nhật DB nên chưa kiểm tra idempotency | Reservation state + unique key |
| Event `payment.authorized` đến sau khi timeout | Demo chưa có timeout branch | Late-event handling, void/refund và state reconciliation |
| DLX hoặc binding thiếu | Message lỗi có thể không vào DLQ | Provisioning, publisher mandatory/returns, cảnh báo |
| Orchestrator chạy nhiều instance | State map riêng từng process sẽ mâu thuẫn | Shared DB + version lock + inbox/outbox |
| Broker restart giữa chuỗi saga | Queue durable có thể giữ message phù hợp, demo mất map nếu app restart | Durable saga state, publisher confirms, consumer ACK/idempotency |

**Không thử failure injection trên Payment thật hoặc đơn hàng thật.** Dùng sandbox PSP, dữ liệu giả và cơ chế reset test environment.

### Kiểm tra trên broker

```bash
docker exec rabbitmq-saga-lab \
  rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

docker exec rabbitmq-saga-lab \
  rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key
```

Không đo toàn bộ tiến độ saga chỉ bằng queue depth. Với outbox, một command có thể đang `PENDING` trong database nhưng chưa xuất hiện trong RabbitMQ. Theo dõi cả **saga state**, **outbox lag**, **inbox dedup**, **broker backlog** và **participant state**.

## 22. Observability, bảo mật và vận hành

Một hệ thống saga cần khả năng trả lời câu hỏi: **đơn hàng O-1001 đang ở bước nào, đang chờ ai, đã gửi lệnh nào, vì sao bù trừ và đã bù trừ xong chưa?**

| Metric / tín hiệu | Gợi ý theo dõi |
|---|---|
| Số saga theo state | `AWAIT_INVENTORY`, `AWAIT_PAYMENT`, `RELEASING_INVENTORY`, `NEEDS_RECONCILIATION`, `COMPLETED` |
| Tuổi saga theo state | Phát hiện stuck saga, SLO vượt hạn |
| Outbox `PENDING` và tuổi bản ghi cũ nhất | Phát hiện relay không publish được |
| Retry / NACK / mandatory returns | Phát hiện broker/route sai hoặc downstream hỏng |
| Inbox duplicate rate | Đánh giá số message phát/giao lại |
| Compensation attempts, success, failure | Phát hiện đơn còn giữ tồn kho/tiền |
| Payment reconciliation backlog | Theo dõi kết quả chưa rõ |
| RabbitMQ queue depth, Unacked, consumer count | Phát hiện backlog và slow consumers |
| DB optimistic lock conflict | Phát hiện saga events cập nhật cạnh tranh |

Log/tracing nên mang `sagaId`, `orderId`, `messageId` và `causationId`. Không dùng các ID này làm **metric labels có cardinality cao**. Với tracing nhiều service, truyền `traceparent` theo chuẩn quan sát phân tán nếu hạ tầng hỗ trợ.

### Bảo mật theo ranh giới

- Inventory account chỉ consume queue command của Inventory và publish event của Inventory.
- Payment account chỉ consume Payment command và publish Payment result, kết nối TLS và bảo vệ secrets.
- Orchestrator account publish commands và consume result queue, không cần quyền trực tiếp sửa dữ liệu Payment/Inventory.
- Provisioning topology nên có tài khoản riêng được cấp `configure/write/read` theo đúng scope.
- Không đưa số thẻ, CVV, access token PSP hoặc thông tin nhạy cảm vào body/event headers/log.
- Với `@RabbitListener`, không tin tưởng tuyệt đối `type`/`sagaId` từ payload; validate schema, source, quyền và business state.

## 23. Anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Cách thay thế |
|---|---|---|
| Orchestrator tự trừ `inventory.available` trong DB của Inventory | Phá ranh giới ownership, khó giữ invariant | Inventory sở hữu reservation API/command |
| `RabbitTemplate.convertAndSend` trong `@Transactional` rồi cho rằng atomic | Crash window giữa DB và broker | Transactional outbox |
| Đánh dấu Payment thành công khi broker confirm lệnh authorize | Confirm chỉ là xác nhận publish | Chờ `PaymentAuthorized` từ Payment |
| Bất kỳ timeout nào cũng phát `PaymentDeclined` | PSP có thể đã authorize nhưng event thất lạc | Reconciliation/idempotent status query |
| Bất kỳ listener exception nào cũng khởi chạy compensation | Lỗi kỹ thuật không đồng nghĩa business failure | Retry kỹ thuật trước, compensation khi có quyết định nghiệp vụ rõ |
| DLQ được coi là trạng thái cuối của saga | DLQ chỉ cách ly delivery lỗi, không undo side effect | Saga state `COMPENSATING/MANUAL_REVIEW` |
| Trùng command vẫn giữ hàng/thu tiền lại | Redelivery và relay retry là bình thường | Inbox + idempotency key |
| Dùng một queue chung cho Inventory và Payment | Hai consumer cạnh tranh xử lý command không cùng chức năng | Queue riêng cho participant |
| Chỉ lưu saga state trong RAM | Restart là mất tiến độ | Database bền vững, outbox/inbox |
| Orchestrator tự quyết định business rule của Payment | Bounded context bị phụ thuộc chặt | Payment phát kết quả theo rule của mình |
| Dùng một `@RabbitListener` chạy cả giờ để đợi phản hồi | Giữ delivery/connection/thread, dễ timeout | Bất đồng bộ, lưu saga state và nhận event ở callback khác |
| Cho `CANCELLED` dù `ReleaseInventory` chưa hoàn tất | Tạo trạng thái sai và bỏ quên tồn kho đang giữ | `CANCEL_PENDING/RELEASING_INVENTORY`, alert và reconciliation |

## 24. Câu hỏi tự kiểm tra

1. Tại sao RabbitMQ không thể tự rollback phần tồn kho đã giữ khi Payment thất bại?
2. Saga orchestration khác choreography ở đâu? Khi nào nên chọn mỗi loại?
3. Khi Inventory trả `InventoryRejected`, orchestrator có nên gửi `AuthorizePayment` không?
4. `ReleaseInventory` khác database rollback cục bộ ở điểm nào?
5. Tại sao lệnh `AuthorizePayment` cần idempotency key cố định xuyên các lần retry?
6. Khi outbox relay đã nhận publisher confirm nhưng crash trước `markSent`, điều gì có thể xảy ra?
7. Vì sao cần cả `processed_message` unique key và `saga.version`?
8. Publisher confirm ACK có chứng minh PSP đã thu tiền thành công không?
9. Vì sao timeout trả lời của Payment không đủ để kết luận `PaymentDeclined`?
10. Khi `PaymentAuthorized` đến trễ sau quyết định cancel, trạng thái nào hoặc hành động nào cần xem xét?
11. Khi một `ReleaseInventory` command nằm trong DLQ, saga đã được bù trừ chưa?
12. Dùng hai consumer orchestrator trên cùng queue có giữ được thứ tự thao tác trên cùng sagaId không?
13. Tại sao cùng một `orderId` vẫn cần phân biệt `messageId` và `sagaId`?
14. Sự khác biệt giữa rollback SQL, compensating transaction và retry kỹ thuật là gì?
15. Thiết kế như thế nào để participant có thể phục hồi kết quả đã xử lý nếu command được giao lại?

**Gợi ý đáp án:** (1) Broker không sở hữu database Inventory; (2) orchestration có state/coordinator trung tâm, choreography phân tán qua events; (3) không; (4) là giao dịch nghiệp vụ mới trong DB participant; (5) tránh authorize trùng khi retry; (6) publish trùng nên cần dedup; (7) inbox ngăn message trùng, version ngăn concurrent state update; (8) không; (9) trạng thái PSP có thể chưa rõ; (10) reconcile và có thể void/refund; (11) chưa, cần xử lý tiếp; (12) không bảo đảm, dùng DB locking/state guard; (13) order là aggregate, saga là workflow instance, message là từng command/event; (14) SQL rollback chỉ trong một transaction, compensation tác động mới, retry thử lại lỗi tạm thời; (15) lưu outcome + outbox bền vững và trả lại cùng kết quả theo commandId.

## 25. Tóm tắt

- **Saga orchestration** dùng một thành phần điều phối quản lý **trạng thái quy trình**, gửi command đến participant và nhận result event, không phải database transaction bao trùm mọi service.
- **Orchestrator sở hữu thứ tự các bước; Inventory/Payment sở hữu business rules và local transactions; RabbitMQ sở hữu vận chuyển message.**
- Compensation như `ReleaseInventory` hay `VoidAuthorization` là **giao dịch nghiệp vụ mới**, có thể chậm/thất bại và phải idempotent.
- **Không suy diễn business outcome từ broker ACK, publisher confirm hoặc timeout**. Cần result event hợp lệ và reconciliation khi chưa rõ.
- **Transactional outbox + inbox + idempotency + publisher confirms/returns + consumer ACK sau commit** là các thành phần bổ trợ quan trọng để tránh mất lệnh/kết quả và chịu được duplicate.
- Saga state cần bền vững, có version/concurrency control, deadline và theo dõi các bước bù trừ, để một instance crash không làm mất tiến độ.
- **DLQ xử lý lỗi delivery, không tự hoàn tất saga hoặc bù trừ dữ liệu**. Giám sát stuck saga, compensation backlog, outbox lag và lỗi routing bên cạnh broker queue metrics.

## Tài liệu tham khảo

- [AWS Prescriptive Guidance — Saga orchestration pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-orchestration.html): orchestration, local transactions, compensation, isolation và idempotency.
- [AWS Prescriptive Guidance — Saga patterns](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-patterns.html): so sánh orchestration và choreography.
- [Microservices.io — Saga pattern](https://microservices.io/patterns/data/saga.html): mô hình saga, coordinator và các giao dịch bù trừ.
- [Microservices.io — Transactional outbox pattern](https://microservices.io/patterns/data/transactional-outbox): vấn đề dual-write, outbox relay và giao trùng.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): giới hạn publisher confirms, consumer ACK, redelivery và dữ liệu bền vững.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory returns, unroutable messages và publisher failure.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, TTL, reject và dead-letter policies.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, publisher confirms, delivery limits và dead-letter at-least-once.
- [Spring AMQP — AmqpTemplate / Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData`, publisher confirm future và returned message.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): exchange/queue/binding qua `Declarables` và `RabbitAdmin`.
- [Spring AMQP — Asynchronous Annotation-driven Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` và listener container.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): cấu hình Spring Boot cho RabbitMQ AMQP 0-9-1.
