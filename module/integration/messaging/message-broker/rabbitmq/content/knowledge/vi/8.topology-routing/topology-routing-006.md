# Thiết kế routing key theo miền nghiệp vụ và loại sự kiện

> **Chương:** Topology và định tuyến  
> **Bài học:** Thiết kế routing key theo miền nghiệp vụ và loại sự kiện  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — thiết kế hệ thống nhắn tin bất đồng bộ với RabbitMQ, trao đổi sự kiện qua exchange–queue–binding, gửi/nhận bằng Java hoặc Spring AMQP, xử lý publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu và kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt **routing key của một lần publish**, **binding key/pattern của queue**, **exchange name** và **event type trong JSON**.
2. Đề xuất quy ước routing key nhất quán theo **miền nghiệp vụ – đối tượng nghiệp vụ – sự kiện**, thay vì tên lớp Java, queue hay tên thao tác kỹ thuật.
3. Giải thích và dự đoán chính xác cách `topic exchange` so khớp `*` và `#`; khi nào dùng `direct`, `fanout` hoặc topic.
4. Tổ chức topology để từng dịch vụ nhận **đúng loại sự kiện cần xử lý**, không phải lọc mọi thứ bằng mã Java sau khi đã nhận.
5. Thiết kế quy trình versioning và migration khi đổi tên miền, loại sự kiện hay mẫu binding mà không âm thầm làm mất message.
6. Thực hành Java Client/Spring AMQP, đối chiếu Routing → Queue bằng Management UI và CLI; nhận biết **unroutable messages**, publisher returns và confirms.
7. Tránh những anti-pattern như routing key chứa ID đơn hàng, dữ liệu nhạy cảm, số phiên bản lớp Java hoặc thông tin môi trường không thuộc hợp đồng nghiệp vụ.

**Kết quả nghiệm thu:** xây một topic exchange với bốn queue và những binding riêng; gửi sáu sự kiện mẫu, dự đoán đúng queue nào nhận mỗi sự kiện, đo số message thực tế và giải thích vì sao key không phù hợp không được giữ lại nếu không có đích/alternate exchange.

## 2. Routing key nằm ở đâu trong AMQP?

Publisher gửi message vào **exchange** bằng `basic.publish`, trong đó có hai giá trị quan trọng:

- **Exchange name:** xác định exchange nào chịu trách nhiệm định tuyến.
- **Routing key:** một chuỗi do publisher đặt, để exchange xem xét theo cơ chế định tuyến của nó.

Broker so khớp routing key với **binding** giữa exchange và queue. **Consumer không cần nhận toàn bộ message từ exchange rồi mới quyết định có cần hay không**: việc định tuyến đã được RabbitMQ thực hiện **trước khi message được đưa vào queue**.

```mermaid
flowchart LR
    P["Order / Payment / Logistics\nPublisher"] -->|"routingKey = commerce.payment.completed"| E{"lab.business.events\nTopic exchange"}
    E -->|"Binding: commerce.payment.*"| Q1[("lab.routing.billing.q")]
    E -->|"Binding: commerce.#"| Q2[("lab.routing.audit.q")]
    E -.->|"Không khớp commerce.order.created"| Q3[("lab.routing.fulfillment.q")]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Audit consumer"]
```

Từ một lần publish, **mỗi queue khớp binding nhận một bản sao**. ACK message ở queue Billing không ACK thay cho Audit. Nếu Billing có nhiều worker cùng subscribe **một queue**, chúng chia nhau delivery; không phải mỗi worker nhận một bản sao.

### 2.1 Bốn khái niệm thường bị nhầm

| Thành phần | Ví dụ | Trách nhiệm |
|---|---|---|
| Exchange | `lab.business.events` | Định nghĩa “điểm phát” và chiến lược routing, chẳng hạn `topic`. |
| **Routing key** trên message | `commerce.payment.completed` | Diễn tả **định tuyến mong muốn** trong ngôn ngữ nghiệp vụ, được đưa vào `basic.publish`. |
| **Binding key/pattern** | `commerce.payment.*` | Quy tắc subscription nối queue với exchange. |
| Payload `eventType` | `"commerce.payment.completed"` | Hợp đồng dữ liệu để consumer hiểu **ý nghĩa** của sự kiện. |

Routing key **không phải tên queue**. Queue có thể được đặt theo mục đích tiêu thụ (`billing.events.q`, `audit.events.q`); producer nên biết **event mà mình công bố**, không phải danh sách queue của mọi dịch vụ downstream.

Routing key cũng **không phải tên lớp Java**. Một producer `com.example.payment.PaymentCompletedEvent` có thể đổi package, chuyển sang Kotlin hoặc Go, còn contract `commerce.payment.completed` vẫn giữ nguyên.

### 2.2 Exchange type quyết định routing key có ý nghĩa gì

| Exchange type | Cách sử dụng routing key | Khi nào phù hợp |
|---|---|---|
| `direct` | So khớp **chính xác** với binding key. | Một số ít key cố định; cần định tuyến chính xác. |
| **`topic`** | So khớp từng từ phân tách bằng dấu chấm và wildcard `*`/`#` ở **binding**. | Muốn subscription theo miền/aggregate/event với nhóm sự kiện linh hoạt. |
| `fanout` | **Bỏ qua routing key**, đưa message đến tất cả queue đã bind. | Mọi subscriber cần toàn bộ message. |
| `headers` | Dựa trên message headers/arguments thay vì routing key. | Routing theo tổ hợp metadata tương đối đặc biệt. |
| Default exchange `""` | Một `direct exchange` có binding tự động theo tên queue. | Gửi thẳng theo tên queue trong bài lab/luồng đơn giản. |

**Bài này ưu tiên `topic exchange`** vì cấu trúc routing key có thể chứa thông tin miền nghiệp vụ, cho phép nhiều consumer đăng ký tập con sự kiện theo nhu cầu.

## 3. Thiết kế routing key từ ngôn ngữ nghiệp vụ

### 3.1 Quy ước đề xuất: `domain.aggregate.event`

Ví dụ:

```text
<domain>.<aggregate-or-entity>.<event>
```

- **`domain`:** bounded context/miền nghiệp vụ ổn định, chẳng hạn `commerce`, `logistics`, `identity`.
- **`aggregate-or-entity`:** đối tượng hoặc khái niệm nghiệp vụ phát sinh sự kiện, chẳng hạn `order`, `payment`, `shipment`.
- **`event`:** hành động/trạng thái đã xảy ra, thường diễn đạt bằng **quá khứ** trong event notification, chẳng hạn `created`, `completed`, `cancelled`, `dispatched`.

Ví dụ:

| Routing key | Miền | Đối tượng | Sự kiện |
|---|---|---|---|
| `commerce.order.created` | Commerce | Order | Đơn hàng được tạo |
| `commerce.order.cancelled` | Commerce | Order | Đơn hàng bị hủy |
| `commerce.payment.completed` | Commerce | Payment | Thanh toán hoàn tất |
| `commerce.payment.failed` | Commerce | Payment | Thanh toán thất bại |
| `logistics.shipment.dispatched` | Logistics | Shipment | Kiện hàng đã rời kho |
| `identity.user.registered` | Identity | User | Người dùng đăng ký |

Quy ước ba đoạn là **lựa chọn kiến trúc để dễ quản lý**, không phải định dạng bắt buộc của RabbitMQ. Topic exchange cho phép số đoạn khác nhau, nhưng dùng một cấu trúc nhất quán giúp các đội viết binding chính xác và giảm lỗi.

### 3.2 Ràng buộc tên nên viết thành hợp đồng

Một chính sách nội bộ thực dụng:

- Dùng **chữ thường ASCII**, chẳng hạn `commerce.payment.completed`. Topic matching phân biệt hoa/thường; `Commerce.Payment.Completed` **khác** `commerce.payment.completed`.
- Dùng dấu chấm `.` để **ngăn cách cấp ý nghĩa**, không để trộn lẫn với dữ liệu tự do.
- Không dùng dấu cách, dấu chấm liên tiếp, dấu chấm ở đầu/cuối hoặc đoạn rỗng.
- Chọn **danh từ số ít** cho aggregate và từ thể hiện sự kiện đã xảy ra; dùng cùng một thuật ngữ trong code, schema và tài liệu.
- Đặt `*`/`#` trong **binding pattern**, không coi chúng là ký hiệu để producer “phát mọi thứ”.
- Giữ số lượng đoạn vừa đủ. Routing key AMQP 0-9-1 có giới hạn **255 byte**, không phải 255 ký tự Unicode bất kỳ. Quy ước ngắn gọn, có ý nghĩa ổn định dễ vận hành hơn key quá dài.
- **Không nhét dữ liệu bí mật hoặc PII** như email, số thẻ, access token, tên người dùng vào routing key. Metadata routing có thể lộ qua logs, monitoring và quyền quan sát hệ thống.

Nếu một tổ chức dùng quy ước khác, ví dụ `sales.order.v1.created`, vẫn có thể vận hành được. Quan trọng là có **quy chuẩn rõ, sở hữu rõ, compatibility tests**, chứ không phải mọi hệ thống bắt buộc dùng chính xác ba đoạn.

### 3.3 Event và command cần phân biệt

Một **event** kể về điều đã xảy ra:

```text
commerce.order.created
commerce.payment.completed
logistics.shipment.dispatched
```

Một **command** yêu cầu thành phần khác làm việc:

```text
commerce.payment.capture.requested
logistics.shipment.create.requested
```

Command có thể cần một đích xử lý được xác định, cơ chế retry và idempotency riêng; event có thể được nhiều dịch vụ quan tâm. Tránh trộn event và command trong cùng một tập key mà không ghi rõ semantics. Với sự kiện `commerce.payment.completed`, producer không cần biết Billing, Notifications hay Analytics sẽ tiêu thụ.

### 3.4 Một domain hay tên microservice?

Miền nghiệp vụ nên thể hiện **ý nghĩa** thay vì tên deployment. Ví dụ:

| Khuyến nghị | Nên tránh | Vì sao |
|---|---|---|
| `commerce.order.created` | `order-service-v2.created` | Service có thể đổi tên, tách/gộp hoặc triển khai phiên bản khác. |
| `commerce.payment.failed` | `paymentController.exception` | Exception nội bộ không phải lúc nào là sự kiện nghiệp vụ. |
| `logistics.shipment.dispatched` | `rabbitmq.delivery.queue1` | Không gắn contract với công nghệ hoặc tên queue downstream. |
| `identity.user.registered` | `UserRegisteredEvent.class` | Java class name không phải giao thức đa ngôn ngữ. |

Khi ranh giới bounded context đổi thực sự, đó có thể là **thay đổi hợp đồng routing** và cần migration, không nên âm thầm đổi chuỗi trong code.

## 4. Quy tắc topic exchange: `*` và `#`

Với **topic exchange**, routing key là các **từ (words)** được phân tách bởi dấu `.`. Binding key có thể dùng hai wildcard:

- `*`: khớp **đúng một từ**.
- `#`: khớp **không hoặc nhiều từ**.

Ví dụ:

| Binding key | Nhận `commerce.order.created`? | Nhận `commerce.payment.completed`? | Nhận `logistics.shipment.dispatched`? |
|---|---|---|---|
| `commerce.order.created` | Có | Không | Không |
| `commerce.order.*` | Có | Không | Không |
| `commerce.*.completed` | Không | Có | Không |
| `commerce.#` | Có | Có | Không |
| `*.shipment.*` | Không | Không | Có |
| `#` | Có | Có | Có |
| `commerce.payment.*` | Không | Có | Không |

### 4.1 Wildcard không khớp mọi độ sâu

Ví dụ:

```text
Binding: commerce.payment.*

Khớp:
  commerce.payment.completed
  commerce.payment.failed

KHÔNG khớp:
  commerce.payment
  commerce.payment.completed.card
```

Ngược lại:

```text
Binding: commerce.payment.#

Khớp:
  commerce.payment
  commerce.payment.completed
  commerce.payment.completed.card
```

`*` và `#` ở đây có **ý nghĩa trong binding của topic exchange**. Đừng áp dụng quy tắc wildcard này vào `direct` hoặc `fanout`; chúng có cơ chế định tuyến khác.

### 4.2 Một queue có nhiều binding thì sao?

Một queue có thể đăng ký nhiều patterns:

```text
billing.q
  ├── commerce.payment.*
  └── commerce.order.created
```

Nếu một routing key khớp nhiều binding của **cùng một queue**, RabbitMQ không phát hai bản sao độc lập của cùng một lần publish vào queue đó. Muốn hai nhóm chức năng nhận mọi sự kiện, tạo **hai queue riêng**. Nếu nhiều worker chung một queue, chúng **cạnh tranh** nhận delivery.

### 4.3 Bind quá rộng sẽ gây gì?

Một queue audit có binding `commerce.#` nhận **mọi sự kiện thuộc miền Commerce**, kể cả những loại chưa tồn tại tại thời điểm bạn viết code. Điều này có ích với audit nếu có nhu cầu thật, nhưng cũng kéo theo:

- Backlog tăng mỗi khi có event mới trong domain.
- Consumer cũ có thể không hỗ trợ schema mới.
- Dữ liệu nhạy cảm hoặc không liên quan có thể đến một subscriber quá rộng.
- Các tác vụ xử lý sai loại sự kiện dễ bị reject/requeue liên tục.

Do đó, với consumer nghiệp vụ, ưu tiên **pattern hẹp nhất đáp ứng đúng nhu cầu**. `#` không phải giải pháp mặc định cho mọi queue.

## 5. Thiết kế topology theo nhu cầu của subscriber

Xét hệ thống gồm bốn nhóm xử lý:

- **Fulfillment:** chỉ cần biết đơn hàng mới tạo để bắt đầu chuẩn bị hàng.
- **Billing:** xử lý những thay đổi trạng thái thanh toán.
- **Audit:** ghi nhận mọi sự kiện trong miền Commerce.
- **Shipment Tracking:** theo dõi những sự kiện về shipment trong miền Logistics.

Ta dùng **một topic exchange** tên `lab.business.events` và **bốn queue độc lập**.

```mermaid
flowchart TB
    P["Producers:\nCommerce + Logistics"] --> E{"Topic exchange\nlab.business.events"}
    E -->|"commerce.order.created"| F[("lab.routing.fulfillment.q")]
    E -->|"commerce.payment.*"| B[("lab.routing.billing.q")]
    E -->|"commerce.#"| A[("lab.routing.audit.q")]
    E -->|"logistics.shipment.*"| T[("lab.routing.tracking.q")]
    F --> FC["Fulfillment worker"]
    B --> BC["Billing worker"]
    A --> AC["Audit worker"]
    T --> TC["Tracking worker"]
```

### 5.1 Bảng binding

| Queue đích | Binding pattern | Ý nghĩa subscription |
|---|---|---|
| `lab.routing.fulfillment.q` | `commerce.order.created` | Chỉ đơn hàng mới tạo. |
| `lab.routing.billing.q` | `commerce.payment.*` | Các sự kiện payment gồm một từ cuối sau `payment`. |
| `lab.routing.audit.q` | `commerce.#` | Mọi routing key trong miền Commerce, kể cả các event mới. |
| `lab.routing.tracking.q` | `logistics.shipment.*` | Các thay đổi shipment đúng cấu trúc ba đoạn. |

**Không cần** publisher biết tên bốn queue. Publisher chỉ chọn exchange và routing key đúng hợp đồng. Các subscriber sở hữu binding theo nhu cầu và quyền hạn đã thống nhất.

### 5.2 Ma trận dự đoán kết quả

| Routing key publish | Fulfillment | Billing | Audit | Tracking | Tổng queue |
|---|:---:|:---:|:---:|:---:|---:|
| `commerce.order.created` | ✓ | – | ✓ | – | 2 |
| `commerce.order.cancelled` | – | – | ✓ | – | 1 |
| `commerce.payment.completed` | – | ✓ | ✓ | – | 2 |
| `commerce.payment.failed` | – | ✓ | ✓ | – | 2 |
| `logistics.shipment.dispatched` | – | – | – | ✓ | 1 |
| `support.ticket.opened` | – | – | – | – | 0 |

Khi gửi **mỗi key đúng một lần**, tất cả queue khởi đầu rỗng và **không có consumer**, tổng cuối cùng được dự đoán:

| Queue | Ready | Unacked | Total |
|---|---:|---:|---:|
| Fulfillment | 1 | 0 | 1 |
| Billing | 2 | 0 | 2 |
| Audit | 4 | 0 | 4 |
| Tracking | 1 | 0 | 1 |

Tổng cộng **8 bản sao ở mức queue** từ **5 lần publish được route**. Sự kiện thứ sáu `support.ticket.opened` không khớp binding nào; nếu không có alternate exchange, broker không giữ nó để chờ subscription tương lai.

**Lưu ý:** đây là số lượng tồn đọng giả định chưa có consumer, TTL/length limit hoặc publisher khác. Khi consumer ACK, Ready/Total giảm theo từng queue. `Total` không phải số message từng publish trong lịch sử.

### 5.3 Tách queue theo mục đích, không theo từng instance

Nếu Billing cần ba worker để tăng throughput, cả ba có thể subscribe **`lab.routing.billing.q`**; message trong queue được phân phối cho một worker tại một thời điểm, có thể redelivery khi chưa ACK rồi gặp lỗi. Không tạo một queue mới cho từng instance Billing trừ khi **mọi instance** thực sự cần một bản sao riêng.

Nếu **Billing** và **Fraud Detection** đều cần `commerce.payment.completed`, mỗi nhóm nên có **queue riêng** và binding tương ứng. Đó là sự khác biệt giữa pub/sub và competing consumers.

## 6. Routing key và JSON message contract

Routing key chọn **đích định tuyến**; payload mô tả **dữ liệu của sự kiện**. Hai thứ nên nhất quán nhưng không đồng nhất:

```json
{
  "eventId": "f1d57cf6-e766-4cb6-bf25-acd23bbad291",
  "eventType": "commerce.payment.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T04:00:00Z",
  "paymentId": "pay-0204",
  "orderId": "ord-1001",
  "amountMinor": 4990,
  "currency": "USD"
}
```

Khi publish ví dụ trên:

```java
channel.basicPublish(
        "lab.business.events",
        "commerce.payment.completed",
        properties,
        jsonBytes
);
```

Broker dùng `"commerce.payment.completed"` ở lời gọi publish để route. RabbitMQ không cần parse JSON hay kiểm tra `eventType` có khớp với routing key hay không. **Producer phải giữ nhất quán**, consumer nên validate eventType và schemaVersion trước khi xử lý.

### 6.1 Metadata nào nên nằm ở đâu?

| Thông tin | Nơi đề xuất | Lý do |
|---|---|---|
| Miền/loại sự kiện dùng routing | **Routing key** | Cho exchange topic quyết định queue đích. |
| Event type nghiệp vụ | JSON `eventType` và có thể AMQP `type` | Hợp đồng tiêu thụ, đọc được dù chuyển sang hệ vận chuyển khác. |
| Phiên bản schema | JSON `schemaVersion` và/hoặc header đã thống nhất | Consumer chọn parser/validation tương ứng. |
| ID sự kiện duy nhất | JSON `eventId` và có thể `messageId` | Correlation và chống xử lý trùng. |
| Thời điểm xảy ra | JSON `occurredAt` dạng ISO 8601 UTC | Phục vụ nghiệp vụ và replay; không dùng clock của broker thay nguồn sự kiện. |
| ID order/payment | JSON body | Dữ liệu nghiệp vụ; tránh đặt trong routing key. |
| Media type | AMQP `contentType=application/json` | Khai báo định dạng body, không có nghĩa broker đã validate. |
| Cách lưu persistent | AMQP `deliveryMode=2` | Liên quan độ bền message theo queue type. |
| Trace context | Headers theo chuẩn theo dõi phân tán | Nên có quy tắc bảo mật và correlation. |

**Không gửi Java FQCN vào routing key** như `com.company.OrderCreatedEvent`. Nếu dùng Spring AMQP converter có type headers như `__TypeId__`, phải tránh để các service bị phụ thuộc vào tên package/class nội bộ; có thể dùng JSON bytes, DTO cục bộ hoặc alias hợp đồng ổn định.

### 6.2 Không dùng routing key để chứa tham số nghiệp vụ tùy ý

Ví dụ kém:

```text
commerce.order.ord-1001.created
commerce.payment.pay-0204.completed
commerce.customer.email.name@example.com.updated
```

Tác hại:

1. Số lượng key khác nhau tăng theo từng order/payment/customer; không còn dạng event type ổn định.
2. Binding `commerce.order.*` không khớp nữa vì số từ đã đổi.
3. Nếu muốn subscribe theo từng order, phải tạo nhiều binding động hoặc lọc phức tạp.
4. ID/PII có thể rò rỉ qua logs/metrics hoặc quy tắc phân quyền.
5. Việc đổi định dạng ID tác động trực tiếp topology.

Đặt `orderId`, `paymentId`, `customerId` trong **body**; routing key chỉ chứa những **thuộc tính phân loại có cardinality thấp và ổn định**. Nếu routing theo tenant hoặc khu vực là yêu cầu thực, cân nhắc vhost/exchange tách biệt, quyền truy cập, số segment và chi phí binding như một quyết định kiến trúc riêng.

## 7. Xây dựng quy ước đặt tên và bảng contract

Một tổ chức có nhiều team nên quản lý routing key gần như API công khai.

### 7.1 Bảng đăng ký sự kiện mẫu

| Event type/routing key | Producer owner | Ý nghĩa | Schema | Các nhóm quan tâm |
|---|---|---|---|---|
| `commerce.order.created` | Order domain | Order được tạo hợp lệ | `order-created.v1` | Fulfillment, Audit |
| `commerce.order.cancelled` | Order domain | Order đã bị hủy | `order-cancelled.v1` | Audit, Notifications |
| `commerce.payment.completed` | Payment domain | Thanh toán hoàn tất | `payment-completed.v1` | Billing, Audit, Fraud |
| `commerce.payment.failed` | Payment domain | Thanh toán thất bại | `payment-failed.v1` | Billing, Audit |
| `logistics.shipment.dispatched` | Logistics domain | Shipment được bàn giao vận chuyển | `shipment-dispatched.v1` | Tracking, Notifications |

Tài liệu contract cần có thêm:

- Định nghĩa chính xác **khi nào event được phát** (sau commit DB? sau external API thành công?).
- Tên exchange và vhost cho môi trường (cấu hình deployment), schema location, ví dụ payload.
- Độ bền message, kỳ vọng publisher confirms, consumer ACK, retry và DLQ.
- Chủ sở hữu event, quy trình review thay đổi và deprecation.
- Dữ liệu nhạy cảm được phép/không được phép có trong body/headers.

### 7.2 Kiểm tra tên trước publish

Một helper Java có thể ngăn typo phổ biến:

```java
import java.util.Set;

public final class BusinessRoutingKeys {
    public static final String ORDER_CREATED =
            "commerce.order.created";
    public static final String ORDER_CANCELLED =
            "commerce.order.cancelled";
    public static final String PAYMENT_COMPLETED =
            "commerce.payment.completed";
    public static final String PAYMENT_FAILED =
            "commerce.payment.failed";
    public static final String SHIPMENT_DISPATCHED =
            "logistics.shipment.dispatched";

    private static final Set<String> ALLOWED = Set.of(
            ORDER_CREATED,
            ORDER_CANCELLED,
            PAYMENT_COMPLETED,
            PAYMENT_FAILED,
            SHIPMENT_DISPATCHED
    );

    public static void requireKnown(String key) {
        if (!ALLOWED.contains(key)) {
            throw new IllegalArgumentException(
                    "Unknown business routing key: " + key);
        }
    }
}
```

**Bài lab bên dưới** vẫn cho phép một key cố ý không có binding để quan sát message unroutable; không nên hiểu đó là gợi ý cho phép publisher production dùng key tùy ý.

Với nhiều ngôn ngữ, đừng coi một Java class chứa constants là “nguồn sự thật” duy nhất. Có thể đặt registry/schema/contract tests ở một vị trí dùng chung và tạo mã từng ngôn ngữ nếu phù hợp.

## 8. Lab A — Tạo topic exchange và binding trên Management UI

**Chuẩn bị:** RabbitMQ đang chạy, Management Plugin khả dụng (ví dụ `http://127.0.0.1:15672`), có tài khoản được cấp quyền tạo exchange, queue và binding trong vhost lab. Sử dụng **tên tài nguyên bắt đầu bằng `lab.`**, không dùng chung với production.

### 8.1 Tạo exchange

1. Mở **Exchanges** → **Add a new exchange**.
2. Chọn vhost `/` hoặc vhost lab của bạn.
3. Đặt tên `lab.business.events`.
4. Chọn **Type: topic**, **Durable: true**, **Auto delete: false**.
5. Tạo và kiểm tra loại exchange là **topic**.

Nếu exchange cùng tên đã có nhưng loại `direct`/`fanout`, không thể đổi thành topic bằng cách khai báo lại với type khác; cần kế hoạch migration hoặc dùng tên lab mới. Lỗi bất đồng thuộc tính có thể gây `PRECONDITION_FAILED` và đóng channel.

### 8.2 Tạo bốn queue

Trong **Queues and Streams**, tạo lần lượt:

```text
lab.routing.fulfillment.q
lab.routing.billing.q
lab.routing.audit.q
lab.routing.tracking.q
```

Chọn queue type **classic** cho lab đơn giản, `durable=true`, `autoDelete=false`, không exclusive. Nếu queue đã có message, **không purge tự động**; dùng tên mới hoặc chỉ thực hành sau khi xác nhận dữ liệu có thể loại bỏ.

### 8.3 Thêm binding

Tại trang exchange `lab.business.events`, khu vực **Bindings**, thêm bốn binding đến queue:

```text
To queue: lab.routing.fulfillment.q
Binding key: commerce.order.created

To queue: lab.routing.billing.q
Binding key: commerce.payment.*

To queue: lab.routing.audit.q
Binding key: commerce.#

To queue: lab.routing.tracking.q
Binding key: logistics.shipment.*
```

Kiểm tra không gõ nhầm `commerce.payment.#` thay cho `commerce.payment.*` nếu bạn muốn chỉ nhận event có **đúng ba đoạn**.

### 8.4 Publish và đối chiếu bảng route

Vào **Exchanges** → `lab.business.events` → **Publish message**. Với mỗi key:

1. Chọn exchange `lab.business.events`.
2. Nhập routing key.
3. Nhập một JSON payload có `eventType` bằng key, `eventId` khác nhau.
4. Chọn `contentType=application/json` và persistent message nếu giao diện hỗ trợ.
5. Publish đúng **một lần**.

Lặp theo thứ tự:

```text
commerce.order.created
commerce.order.cancelled
commerce.payment.completed
commerce.payment.failed
logistics.shipment.dispatched
support.ticket.opened
```

Trong lúc thử, **không chạy consumer**, không bật TTL/length policy trên queue test. Quan sát bốn queue và so sánh số Ready với ma trận ở mục 5.2.

**Kết quả quan trọng:** `support.ticket.opened` không tới queue nào trong topology này. Management UI có thể hiển thị gửi thành công về mặt thao tác, nhưng broker không giữ message ở exchange để chờ binding mới.

## 9. Lab B — Java RabbitMQ Client thực hành định tuyến

Bài Java sử dụng một topic exchange với các binding tương ứng; các chế độ `setup`, `publish`, `inspect` và `drain` giúp bạn nhìn thấy từng bước, không cần bốn ứng dụng consumer riêng.

**Điều kiện:** Java 17+, Maven 3.9+, RabbitMQ AMQP listener trên `127.0.0.1:5672` (hoặc host khác do bạn cấu hình), tài khoản có quyền configure/write/read trong vhost lab.

### 9.1 Cấu trúc dự án

```text
rabbitmq-business-routing/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── TopicRoutingLab.java
```

Nội dung `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-business-routing</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Đây là một dependency minh họa của RabbitMQ Java Client 5.x. Dự án thật nên dùng version đã được kiểm soát, cập nhật theo chính sách bảo mật và xác minh tương thích với broker.

### 9.2 Mã `TopicRoutingLab.java`

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public class TopicRoutingLab {
    private static final String EXCHANGE = "lab.business.events";

    private static final String FULFILLMENT =
            "lab.routing.fulfillment.q";
    private static final String BILLING =
            "lab.routing.billing.q";
    private static final String AUDIT =
            "lab.routing.audit.q";
    private static final String TRACKING =
            "lab.routing.tracking.q";

    private static final Set<String> QUEUES = Set.of(
            FULFILLMENT, BILLING, AUDIT, TRACKING
    );

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(
                Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            switch (args[0]) {
                case "setup" -> {
                    if (args.length != 1) {
                        usage();
                        return;
                    }
                    setup(channel);
                }

                case "publish" -> {
                    if (args.length != 2) {
                        usage();
                        return;
                    }
                    publish(channel, args[1]);
                }

                case "inspect" -> {
                    if (args.length != 1) {
                        usage();
                        return;
                    }
                    inspect(channel);
                }

                case "drain" -> {
                    if (args.length != 2
                            || !QUEUES.contains(args[1])) {
                        usage();
                        return;
                    }
                    drain(channel, args[1]);
                }

                default -> usage();
            }
        }
    }

    private static void usage() {
        System.out.println("Usage:");
        System.out.println("  TopicRoutingLab setup");
        System.out.println("  TopicRoutingLab publish <routing-key>");
        System.out.println("  TopicRoutingLab inspect");
        System.out.println("  TopicRoutingLab drain <lab-queue-name>");
    }

    private static void setup(Channel channel) throws Exception {
        channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.TOPIC, true);

        for (String name : QUEUES) {
            channel.queueDeclare(name, true, false, false, null);
        }

        channel.queueBind(
                FULFILLMENT, EXCHANGE, "commerce.order.created");
        channel.queueBind(
                BILLING, EXCHANGE, "commerce.payment.*");
        channel.queueBind(
                AUDIT, EXCHANGE, "commerce.#");
        channel.queueBind(
                TRACKING, EXCHANGE, "logistics.shipment.*");

        System.out.println("Topic topology created: " + EXCHANGE);
        System.out.println("Bindings: fulfillment, billing, audit, tracking");
    }

    private static void publish(Channel channel, String routingKey)
            throws Exception {

        // Giới hạn lab ở cấu trúc 3 đoạn dạng chữ thường.
        // Lỗi tên sự kiện trong production cần được contract validator
        // từ chối trước khi publish.
        if (!routingKey.matches(
                "[a-z0-9]+(\\.[a-z0-9]+){2}")) {
            throw new IllegalArgumentException(
                    "Expected domain.aggregate.event: " + routingKey);
        }

        String eventId = UUID.randomUUID().toString();
        String json = """
                {
                  "eventId": "%s",
                  "eventType": "%s",
                  "schemaVersion": 1,
                  "occurredAt": "%s",
                  "aggregateId": "demo-1001"
                }
                """.formatted(eventId, routingKey, Instant.now());

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .messageId(eventId)
                        .type(routingKey)
                        .build();

        // Một publish mỗi lần chạy để dễ quan sát return + confirm.
        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener(message -> {
            returned.set(true);
            System.out.println("BASIC.RETURN: "
                    + message.getReplyText()
                    + ", routingKey=" + message.getRoutingKey());
        });

        channel.confirmSelect();
        channel.basicPublish(
                EXCHANGE,
                routingKey,
                true, // mandatory: return nếu không có route.
                properties,
                json.getBytes(StandardCharsets.UTF_8));

        channel.waitForConfirmsOrDie(5000);

        if (returned.get()) {
            System.out.println(
                    "Publish processed, but event was UNROUTABLE");
        } else {
            System.out.println(
                    "Publish confirmed, route expected for "
                            + routingKey);
        }
        System.out.println("eventId=" + eventId);
    }

    private static void inspect(Channel channel) throws Exception {
        for (String queue : new String[] {
                FULFILLMENT, BILLING, AUDIT, TRACKING
        }) {
            // Passive declare trả message count (Ready) và consumer count.
            // Nó không cung cấp số Unacked; xem UI/CLI/API.
            AMQP.Queue.DeclareOk info =
                    channel.queueDeclarePassive(queue);

            System.out.printf(
                    "%s: Ready=%d, Consumers=%d%n",
                    queue,
                    info.getMessageCount(),
                    info.getConsumerCount());
        }
    }

    private static void drain(Channel channel, String queue)
            throws Exception {
        int acked = 0;

        // Chỉ dành cho queue LAB và tối đa 100 message/lần.
        // Production nên dùng basicConsume + callback và validation.
        for (int i = 0; i < 100; i++) {
            GetResponse response = channel.basicGet(queue, false);
            if (response == null) {
                break;
            }

            long tag = response.getEnvelope().getDeliveryTag();
            String body = new String(
                    response.getBody(), StandardCharsets.UTF_8);

            System.out.println("Queue: " + queue);
            System.out.println(
                    "Routing key: " +
                    response.getEnvelope().getRoutingKey());
            System.out.println("Payload: " + body);

            // Lab coi việc in message là hoàn tất;
            // ứng dụng thật phải validate, commit và xử lý idempotency.
            channel.basicAck(tag, false);
            acked++;
        }
        System.out.println("ACKed " + acked + " lab messages.");
    }
}
```

### 9.3 Tại sao mã này phản ánh contract nghiệp vụ?

- `setup` khai báo topic exchange và binding, **không** đặt routing key trong tên lớp hoặc tên queue producer.
- `publish` gửi một sự kiện với routing key được chỉ định, body chứa `eventType` cùng giá trị.
- `mandatory=true` cho phép nhận `basic.return` khi không có đích định tuyến (trong lab chưa cấu hình alternate exchange).
- `confirmSelect` và `waitForConfirmsOrDie` quan sát **publisher confirms**. Confirm là xác nhận phía broker, **không phải** consumer acknowledgement.
- `inspect` dùng passive queue declare để xem **Ready**, không nên diễn giải thành tổng số message xử lý lịch sử.
- `drain` nhận và gửi manual ACK; chỉ dùng sau khi đã quan sát số lượng vì nó sẽ làm Ready/Total giảm.

**Giới hạn demo:** code sử dụng một publish trên mỗi connection/channel và cờ `returned` duy nhất. Ứng dụng publish bất đồng bộ với throughput cao cần quản lý **publish sequence numbers, confirms/returns và tương quan từng message**, không dùng một biến boolean chung cho nhiều publish song song. Nếu broker không gửi confirm trong thời hạn, trạng thái publish có thể chưa biết; retry cần idempotency ở consumer.

### 9.4 Cấu hình môi trường

Với broker loopback mặc định, ví dụ dùng `guest/guest`. Nếu broker của bạn tạo tài khoản `lab-admin`:

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Tài khoản `guest` thường bị RabbitMQ giới hạn kết nối từ loopback. Trong production, cấp tài khoản riêng, quản lý secret và TLS cho kết nối từ xa; không hard-code mật khẩu vào source code.

### 9.5 Chạy bài lab và đối chiếu số liệu

Chạy lần lượt trên queue mới trống, **không chạy consumer khác**:

**Bước 1 – tạo topology:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args=setup
```

**Bước 2 – publish năm event được định tuyến:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish commerce.order.created"
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish commerce.order.cancelled"
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish commerce.payment.completed"
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish commerce.payment.failed"
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish logistics.shipment.dispatched"
```

**Bước 3 – thử một event không có binding:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish support.ticket.opened"
```

Kỳ vọng console có dòng `BASIC.RETURN`/`UNROUTABLE` cho event `support.ticket.opened`, nhưng không phải cho năm key hợp lệ. Không có queue matching không tự ngăn broker phát publisher confirm ACK.

**Bước 4 – inspect các queue:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args=inspect
```

Kết quả minh họa:

```text
lab.routing.fulfillment.q: Ready=1, Consumers=0
lab.routing.billing.q: Ready=2, Consumers=0
lab.routing.audit.q: Ready=4, Consumers=0
lab.routing.tracking.q: Ready=1, Consumers=0
```

**Bước 5 – lấy và ACK từ một queue cụ thể:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="drain lab.routing.billing.q"
```

Sau lệnh này Billing queue về Ready 0; Fulfillment, Audit và Tracking **không bị xóa message** chỉ vì Billing đã ACK.

Với PowerShell, đặt hai thuộc tính Maven trong dấu nháy kép:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.TopicRoutingLab" "-Dexec.args=setup"
mvn -q compile exec:java "-Dexec.mainClass=demo.TopicRoutingLab" "-Dexec.args=publish commerce.order.created"
mvn -q compile exec:java "-Dexec.mainClass=demo.TopicRoutingLab" "-Dexec.args=inspect"
```

Nếu bạn đã publish nhiều lần, **số Ready sẽ cộng dồn**, không còn đúng ma trận một lần. Đừng xóa dữ liệu ngoài phạm vi lab để “làm đúng” kết quả dự đoán.

## 10. Quan sát bằng CLI và Management HTTP API

### 10.1 RabbitMQ CLI trên node

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Nếu chạy RabbitMQ trong container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Khi chưa có consumer, `messages_ready` và `messages` của từng queue khớp bảng mục 5.2. Với consumer dùng manual ACK, message được giao có thể chuyển Ready → Unacked; khi ACK, Total giảm. Các số liệu này phản ánh **queue đích**, không phải “số message đang giữ trong exchange”.

### 10.2 HTTP API đọc queue

Vhost `/` phải được URL-encode thành `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.routing.billing.q"
```

Các trường cần đọc: `messages_ready`, `messages_unacknowledged`, `messages`, `consumers`. Nếu cần kiểm tra binding, xem trang **Exchanges → lab.business.events → Bindings** hoặc endpoint bindings/source của Management HTTP API theo tài liệu phiên bản đang dùng.

**Đừng coi UI là đồng hồ thời gian thực tuyệt đối:** thống kê có chu kỳ cập nhật. Khi publish/consume nhanh, kiểm tra thêm CLI/API và log publisher/consumer trước khi kết luận routing sai.

### 10.3 Khi thiếu message, kiểm tra thứ tự nào?

1. **Đúng vhost?** Cùng exchange name nhưng ở vhost khác là tài nguyên khác.
2. **Exchange đúng type?** Topic, không phải direct/fanout.
3. **Queue đã tồn tại và bind trước khi publish?**
4. **Key chính xác và cùng chữ thường?** `commerce.payment.completed` khác `Commerce.Payment.Completed`.
5. **Pattern đúng độ sâu?** `commerce.payment.*` không khớp `commerce.payment.completed.card`.
6. **Publisher có `mandatory`/return listener và confirms?** Nếu không có queue đích, kết quả publish có thể gây hiểu nhầm.
7. **Có consumer đang nhận và ACK nhanh?** Ready 0 không nhất thiết là routing thất bại.
8. **TTL, queue length limit, DLX hoặc chính sách khác có loại message?** Kiểm tra arguments/policies.
9. **Permissions?** Publisher phải có quyền publish tới exchange; topology và consumer cần quyền phù hợp với các tài nguyên liên quan.

## 11. Ví dụ Spring AMQP: routing theo event type

Spring AMQP cung cấp `TopicExchange`, `BindingBuilder`, `RabbitTemplate` và `@RabbitListener`. Những API này giúp giảm boilerplate nhưng **không tự thiết kế giúp bạn hợp đồng routing**.

### 11.1 Khai báo topic exchange và queue bindings

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BusinessRoutingTopology {

    @Bean
    public TopicExchange businessEventsExchange() {
        return new TopicExchange("lab.business.events", true, false);
    }

    @Bean("fulfillmentQueue")
    public Queue fulfillmentQueue() {
        return QueueBuilder.durable("lab.routing.fulfillment.q").build();
    }

    @Bean("billingQueue")
    public Queue billingQueue() {
        return QueueBuilder.durable("lab.routing.billing.q").build();
    }

    @Bean("auditQueue")
    public Queue auditQueue() {
        return QueueBuilder.durable("lab.routing.audit.q").build();
    }

    @Bean("trackingQueue")
    public Queue trackingQueue() {
        return QueueBuilder.durable("lab.routing.tracking.q").build();
    }

    @Bean
    public Binding fulfillmentBinding(
            @Qualifier("fulfillmentQueue") Queue queue,
            TopicExchange businessEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(businessEventsExchange)
                .with("commerce.order.created");
    }

    @Bean
    public Binding billingBinding(
            @Qualifier("billingQueue") Queue queue,
            TopicExchange businessEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(businessEventsExchange)
                .with("commerce.payment.*");
    }

    @Bean
    public Binding auditBinding(
            @Qualifier("auditQueue") Queue queue,
            TopicExchange businessEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(businessEventsExchange)
                .with("commerce.#");
    }

    @Bean
    public Binding trackingBinding(
            @Qualifier("trackingQueue") Queue queue,
            TopicExchange businessEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(businessEventsExchange)
                .with("logistics.shipment.*");
    }
}
```

Khi có `RabbitAdmin` được cấu hình, Spring có thể khai báo các bean topology này tại broker. Trong microservices nhiều team, cần xác định **ai sở hữu exchange, queue và binding**: ứng dụng, infrastructure-as-code hay một service bootstrap riêng. Tránh để nhiều service khai báo cùng tài nguyên với thuộc tính không đồng nhất.

### 11.2 Gửi JSON kèm routing key có contract

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// Đoạn mã trong một Spring service đã inject rabbitTemplate.
String eventType = "commerce.payment.completed";
String json = """
        {
          "eventId": "evt-20261128-001",
          "eventType": "commerce.payment.completed",
          "schemaVersion": 1,
          "paymentId": "pay-0204"
        }
        """;

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding("UTF-8");
props.setMessageId("evt-20261128-001");

rabbitTemplate.send(
        "lab.business.events",
        eventType,
        new Message(json.getBytes(StandardCharsets.UTF_8), props)
);
```

Với code production, tạo payload từ DTO contract, validate schema, dùng event ID ổn định và cấu hình publisher confirm/returns. **Không** suy ra `RabbitTemplate.send` trả về nghĩa là Billing hoặc Audit đã xử lý thành công.

### 11.3 Consumer chỉ nhận queue mình sở hữu

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class PaymentSubscribers {

    @RabbitListener(queues = "lab.routing.billing.q")
    public void onBillingEvent(Message message) {
        String routingKey =
                message.getMessageProperties().getReceivedRoutingKey();
        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);

        System.out.println("Billing event " + routingKey);
        System.out.println(body);

        // Thực tế: validate eventType/schema, phân loại loại payment,
        // xử lý idempotent, commit nghiệp vụ trước khi listener hoàn tất.
    }
}
```

`@RabbitListener` đọc **một queue**, không tự subscribe bằng routing key; subscription theo loại sự kiện đã được tạo qua binding giữa queue và exchange. Listener container ACK/NACK theo cấu hình `acknowledge-mode`, retry/error handler và trạng thái callback.

**Quan trọng:** với Spring AMQP hoặc client Java, đừng quyết định loại event chỉ từ tên class của payload hoặc type header Java. Dùng contract nghiệp vụ `eventType`/`schemaVersion` và routing key để kiểm tra dữ liệu đúng nhánh xử lý.

## 12. Khi routing key không khớp queue nào

Với AMQP 0-9-1, broker có thể xử lý thành công một lần publish mà **không** đưa message vào queue nào nếu không có binding khớp và không có alternate exchange phù hợp.

### 12.1 Mandatory return khác publisher confirm

| Tín hiệu | Ý nghĩa | Không bảo đảm |
|---|---|---|
| `basic.return` (khi `mandatory=true`) | Broker không định tuyến được publish đến queue theo cơ chế áp dụng. | Không nói consumer thất bại xử lý; message chưa tới consumer. |
| Publisher confirm ACK | Broker đã xử lý/chấp nhận trách nhiệm publish theo semantics của các queue/điều kiện. | Không chứng minh có queue nhận nếu publish unroutable, cũng không chứng minh consumer ACK. |
| Publisher confirm NACK | Broker không thể xử lý publish theo điều kiện tương ứng. | Không thể tự suy ra chính xác trạng thái nghiệp vụ; phải có chiến lược retry. |
| Consumer `basic.ack` | Consumer báo delivery đã xử lý xong ở phía queue đó. | Không xác nhận những queue subscriber khác. |

Thông thường với `mandatory=true`, broker gửi `basic.return` cho message không route được, rồi vẫn có thể gửi publisher confirm ACK. Vì vậy **confirm ACK không có nghĩa message đã được tất cả consumer xử lý**.

### 12.2 Alternate exchange

**Alternate exchange (AE)** cho phép exchange chính chuyển message không có binding phù hợp sang exchange khác để tiếp tục định tuyến, chẳng hạn đến queue theo dõi unroutable.

```mermaid
flowchart LR
    P["Publisher"] --> E{"Main topic exchange"}
    E -->|"Có binding khớp"| Q[("Business queue")]
    E -->|"Không khớp"| AE{"Alternate exchange"}
    AE -->|"Binding hợp lệ"| U[("Unroutable review queue")]
```

AE phải được **cấu hình** và có binding/queue đích phù hợp; không nên mặc định mọi RabbitMQ broker đã có AE. Khi dùng `mandatory`, hành vi return còn phụ thuộc khả năng định tuyến cuối cùng qua AE. Thêm AE có thể hữu ích trong migration và audit, nhưng queue unroutable cũng cần retention, monitoring và quy trình xử lý.

### 12.3 Topology phải có trước lần publish

Message phát trước khi queue được bind **không được phát lại tự động** khi bạn tạo binding sau. Với một event quan trọng, hãy thiết kế deployment:

1. Tạo exchange và các queue/binding cần thiết.
2. Xác nhận quyền vhost, queue availability, consumer health khi cần.
3. Mới bật publisher hoặc rollout event mới.
4. Quan sát returns/confirms và queue metrics trong quá trình chuyển đổi.

Đừng coi tạo queue trong production sau khi message bị unroutable là đủ để khôi phục message đã mất; cần outbox/replay hoặc nguồn dữ liệu nghiệp vụ khác khi có yêu cầu không mất sự kiện.

## 13. Versioning và thay đổi routing key không làm gãy consumer

Một routing key là **hợp đồng định tuyến**. Đổi nó có thể khiến hàng loạt queue ngừng nhận event ngay lập tức, dù JSON vẫn tương thích.

### 13.1 Thay đổi schema payload khác thay đổi routing key

**Trường hợp A – thêm field tùy chọn vào JSON:**

```json
{
  "eventType": "commerce.payment.completed",
  "schemaVersion": 1,
  "paymentId": "pay-0204",
  "paymentMethod": "card"
}
```

Nếu consumer cũ chấp nhận field tùy chọn mới, routing key **vẫn có thể giữ** `commerce.payment.completed`. Không cần thêm `v2` vào routing key chỉ vì đổi version thư viện Java hay thêm field tương thích.

**Trường hợp B – đổi hẳn ý nghĩa sự kiện:** chuyển từ “payment completed” sang “payment settled” (hoàn tất đối soát), có thể cần **event mới**:

```text
commerce.payment.completed
commerce.payment.settled
```

Consumer Billing và Audit có thể được cập nhật binding/handler riêng cho semantics mới. Đổi tên trực tiếp mà không rollout sẽ khiến các queue bind exact key cũ mất sự kiện mới.

### 13.2 Có nên thêm `v1`/`v2` vào routing key?

Hai chiến lược đều có thể đúng:

| Chiến lược | Ví dụ | Lợi ích | Cần quản lý |
|---|---|---|---|
| **Giữ key nghiệp vụ ổn định**, version ở JSON/header | `commerce.payment.completed` + `schemaVersion=2` | Binding subscriber ít thay đổi khi payload tiến hóa tương thích | Consumer phải biết parse version và duy trì backward compatibility. |
| **Version trong routing key** khi có thay đổi hợp đồng lớn | `commerce.payment.completed.v2` hoặc exchange mới | Cho phép subscribe tách biệt version | Tăng độ dài cấu trúc key; phải đổi pattern và khai báo/di trú binding có chủ đích. |

Nếu bạn đã chuẩn hóa ba đoạn, thêm `.v2` khiến key thành bốn đoạn; **binding `commerce.payment.*` sẽ không khớp**. Đây là breaking change ngay cả khi consumer đọc được JSON v2. Nếu tổ chức chủ đích version bằng key, hãy cập nhật quy ước và ma trận kiểm thử topic matching theo từng version.

### 13.3 Kế hoạch migration gợi ý

Ví dụ cần đổi `commerce.order.created` thành `sales.order.created`:

1. Công bố contract/routing map cũ và mới, danh sách subscriber chịu ảnh hưởng.
2. Chuẩn bị queue/binding mới **trước** khi publisher thay key; kiểm tra canary event không mang dữ liệu thật nếu phù hợp.
3. Nâng consumer để hiểu cả payload cũ và mới, hoặc cung cấp adapter chuyển tiếp được kiểm soát.
4. Thực hiện cutover publisher trong maintenance/deployment plan; giám sát publisher returns, confirms, queue depth và consumer errors.
5. Nếu cần **dual-publish** trong cửa sổ chuyển tiếp, giữ **cùng eventId** cho một sự kiện nghiệp vụ và đảm bảo consumer idempotent: một queue có thể nhận **cả hai biến thể** và xử lý trùng.
6. Chỉ gỡ binding cũ khi xác minh không còn producer cũ và message tồn đọng/DLQ cần replay với key cũ; có rollback plan.

**Không đổi routing key âm thầm bằng một lần refactor constant Java.** Việc đó có thể phá hệ thống dù các unit test nội bộ của producer vẫn xanh.

## 14. Thiết kế routing, quyền truy cập và giới hạn tải

### 14.1 Routing key không phải tường bảo mật

Người có quyền publish lên exchange có thể gửi một routing key khác với ý định nghiệp vụ nếu ứng dụng không validate. RabbitMQ có cơ chế phân quyền theo vhost/resource; với **topic exchange** có thể cấu hình thêm **topic permissions** cho các routing key được phép, tùy backend và cấu hình.

Nguyên tắc:

- Dùng tài khoản riêng cho producer/consumer; cấp quyền tối thiểu.
- Phân tách dữ liệu nhạy cảm bằng vhost/exchange/queue và quyền đọc/ghi phù hợp; không chỉ tin vào convention tên key.
- Không để mọi consumer bind `#` nếu họ không được phép nhận toàn bộ domain.
- Kiểm tra topic authorisation khi cần; quyền resource và topic permission là **hai lớp có thể cùng áp dụng**.
- Dùng TLS cho lưu lượng từ xa và bảo vệ Management UI/API.
- Không đưa PII/secrets vào routing key, header hoặc body nếu không cần thiết.

### 14.2 Cardinality và khuếch đại lưu lượng

Nếu một event được định tuyến đến \(N\) queue, broker phải phân phối và duy trì các bản sao tương ứng. Một key quá rộng hoặc quá nhiều binding có thể gây **khuếch đại lưu lượng**:

- Queue audit với `#` nhận mọi sự kiện dù không cần dữ liệu.
- Subscriber mới bind `commerce.#` kéo theo toàn bộ traffic Commerce.
- Một consumer chậm làm backlog, disk/memory tăng; có thể kích hoạt resource alarms, block publishers.
- Quorum queue tạo thêm chi phí replication theo cấu hình.

Giới hạn tác động bằng binding có mục đích, theo dõi publish rates, message ready/unacked, DLQ, consumer lag và dung lượng đĩa; điều chỉnh prefetch/concurrency và queue policies phù hợp.

**Routing key có ID riêng từng order** không nhất thiết tạo queue mới ngay, nhưng dễ khiến binding trở nên khó quản lý và yêu cầu số lượng pattern lớn. Tránh thiết kế khóa để tạo “một subscription cho một order” nếu bài toán chỉ cần phân loại sự kiện theo loại.

### 14.3 Routing không bảo đảm thứ tự xử lý end-to-end

- Một message định tuyến đến hai queue khác nhau có thể được xử lý theo **hai tốc độ khác nhau**.
- Nhiều consumer trên cùng queue, prefetch, redelivery và retry có thể thay đổi thứ tự xử lý hoàn tất.
- Publisher confirms và consumer ACK là hai xác nhận **khác tầng**.
- Muốn theo dõi thứ tự theo aggregate, cần cơ chế thiết kế bổ sung như sequence number, single-active consumer hoặc phân vùng phù hợp tùy queue type/workload; chỉ đặt `aggregateId` trong routing key không tự tạo ordering guarantee.

### 14.4 Retry và dead-letter routing keys

Khi consumer reject một message với `requeue=false` và queue có DLX, broker có thể republish message tới dead-letter exchange. Theo cấu hình, DLX có thể dùng **routing key gốc** hoặc `x-dead-letter-routing-key` đã được chỉ định.

Hãy thiết kế binding DLQ/Retry độc lập, tránh dùng pattern rộng làm message lỗi quay trở lại queue source liên tục. Một payload lỗi vĩnh viễn không nên được requeue vô hạn chỉ vì routing key hợp lệ.

## 15. Những lỗi thường gặp và cách điều tra

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Key `commerce.payment.completed` không tới Billing | Exchange không phải topic, binding thiếu, sai vhost hoặc typo. | Xem type exchange, binding `commerce.payment.*`, vhost và log publish. |
| Key `commerce.payment.completed.card` không tới Billing | `*` chỉ khớp **một từ**. | Nếu cần mọi độ sâu, cân nhắc `commerce.payment.#` và đánh giá phạm vi dữ liệu. |
| Key `Commerce.Payment.Completed` không tới queue | Topic key so khớp có phân biệt hoa/thường. | Chuẩn hóa lower-case trong producer và contract tests. |
| Queue Audit nhận quá nhiều loại message | Pattern `commerce.#` rộng. | Rà soát nhu cầu Audit, thông tin nhạy cảm, backlog và consumer parser. |
| Một queue có hai binding nhưng chỉ thấy một message | Một publish được route một lần đến mỗi queue, không nhân theo số binding trùng. | Nếu hai nhóm đều cần bản sao, tách queue theo nhóm. |
| Publisher có confirm ACK nhưng queue không nhận | Có thể publish unroutable hoặc consumer đã ACK rất nhanh. | Bật `mandatory`/return, xem binding, Ready/Unacked, consumer metrics. |
| Tạo binding sau publish vẫn không thấy message cũ | Exchange không tự lưu backlog để phát lại. | Xem outbox/replay; tạo topology trước khi bật producer. |
| Đổi `.v1` sang `.v2` rồi subscriber mất message | Binding exact hoặc `*` không còn khớp số đoạn. | Dựng ma trận versioned bindings, rollout có thứ tự. |
| Subscriber nhận message rồi báo schema lạ | Key hợp lệ nhưng payload `eventType`/version không khớp hợp đồng. | Validate schema, quarantine và xem producer mapping. |
| Message bị xử lý trùng | Publisher retry sau confirm timeout, hoặc consumer redelivery trước ACK. | Event ID ổn định, idempotency, theo dõi confirm/ACK và DLQ. |
| Nhiều queue tăng backlog đồng thời | Binding quá rộng, số event tăng hoặc consumer chậm. | Theo dõi publish/deliver/ack rates, Ready, Unacked, prefetch, node alarms. |
| Không bind được queue vào topic exchange | Thiếu resource permission hoặc topic permission theo backend. | Kiểm tra vhost, quyền queue/exchange và policy topic authorisation. |
| `PRECONDITION_FAILED` khi khai báo exchange | Exchange cùng tên đã có type/thuộc tính khác. | Không dùng channel đã đóng; sửa topology hoặc đặt exchange mới có migration. |

## 16. Checklist kiểm thử định tuyến và nghiệm thu

Trước khi triển khai một tập routing keys mới, cần có **contract test** hoặc ít nhất một bảng ánh xạ key → queue chạy được trong integration test. Không chỉ unit test tạo chuỗi key rồi cho rằng broker tự hiểu đúng.

| Kiểm tra | Tiêu chí đạt |
|---|---|
| Cấu trúc key | Key theo quy ước `domain.aggregate.event`, lower-case, không có segment rỗng. |
| Business semantics | Tên event phản ánh hành động nghiệp vụ, không phụ thuộc lớp Java/service instance. |
| Exchange | Đúng vhost, type `topic`, bền vững theo yêu cầu và owner rõ ràng. |
| Binding | Mỗi queue có pattern cần thiết, `*` và `#` được hiểu đúng. |
| Route matrix | Các key hợp lệ tới đúng queue, key không hợp lệ/unroutable được phát hiện. |
| Data contract | `eventType` trong JSON nhất quán với routing key; `schemaVersion` được hỗ trợ. |
| Publisher reliability | Theo dõi confirms/returns, retry có eventId ổn định nếu trạng thái chưa biết. |
| Consumer reliability | ACK sau xử lý, idempotency, retry/DLX và phân loại lỗi độc lập từng queue. |
| Migration | Tạo binding trước khi chuyển publisher; không làm rơi event và có rollback plan. |
| Permission/security | Không có PII trong key, quyền vhost/exchange/topic tối thiểu. |
| Capacity | Đo số bản sao queue, backlog, throughput, consumer scaling và alarms. |
| Observability | Correlation/event ID, logging routing key có giới hạn, audit thay đổi topology. |

### Mẫu biên bản lab

```text
Ngày thực hiện:
RabbitMQ node / vhost:
Exchange: lab.business.events (type=topic)
Publisher:
Queue Fulfillment:
  Binding: commerce.order.created
  Ready / Unacked / Total sau publish: ...
Queue Billing:
  Binding: commerce.payment.*
  Ready / Unacked / Total sau publish: ...
Queue Audit:
  Binding: commerce.#
  Ready / Unacked / Total sau publish: ...
Queue Tracking:
  Binding: logistics.shipment.*
  Ready / Unacked / Total sau publish: ...
Unroutable key:
Return callback nhận được:
Publisher confirm nhận được:
Payload eventType trùng routingKey?: Có / Không
Bằng chứng: Management UI / CLI / HTTP API
Kết luận: PASS / FAIL
```

**Tiêu chí hoàn tất:** dự đoán và chứng minh được ma trận ở mục 5.2; giải thích chính xác `commerce.payment.*` khác `commerce.payment.#`; phân biệt payload eventType và routing key; giải thích vì sao không có binding thì message có thể unroutable; nêu được cách nâng version/migrate key mà không mất sự kiện.

## 17. Câu hỏi tự kiểm tra

1. Routing key nằm trong phần nào của `basic.publish`? Nó có phải tên queue không?
2. Khi nào dùng topic exchange thay vì direct hoặc fanout?
3. Vì sao `commerce.payment.completed` tốt hơn `PaymentCompletedEvent.class`?
4. Binding `commerce.payment.*` có khớp `commerce.payment.completed.card` không? Vì sao?
5. Binding `commerce.#` có khớp `commerce.order.created` và `logistics.shipment.dispatched` không?
6. Vì sao một lần publish được route tới cả Billing và Audit mà chỉ một service ACK không thể xóa message của service kia?
7. Với sáu routing keys mẫu và bốn binding đã khai báo, tổng các queue lưu bao nhiêu bản sao nếu ban đầu trống và không có consumer?
8. Tại sao publish `support.ticket.opened` có thể được confirm ACK dù không có queue nhận?
9. Phải dùng cơ chế gì để phát hiện một publish unroutable nếu không có AE định tuyến thay?
10. Tại sao không nên đưa `orderId` hoặc email khách hàng vào routing key?
11. Thêm một field JSON tùy chọn có nhất thiết phải đổi routing key không?
12. Thay routing key `commerce.order.created` bằng `sales.order.created` có thể làm queue nào ngừng nhận?
13. Khi dual-publish hai key cũ/mới cho cùng sự kiện, nguy cơ gì xuất hiện?
14. `@RabbitListener` có trực tiếp subscribe trên topic pattern không, hay nhận từ queue?
15. Nếu Billing tăng thành ba worker trên cùng queue, số bản sao của mỗi event payment có tăng thành ba không?
16. Vì sao quyền topic exchange và validation routing key không thay thế cơ chế phân quyền/bảo vệ dữ liệu?
17. Nếu consumer lỗi trước ACK, xử lý redelivery cần dựa vào thông tin nào để không tạo tác dụng phụ hai lần?

**Gợi ý đáp án:** (1) Tham số routing key của publish, không phải queue name. (2) Khi cần nhóm subscription theo nhiều cấp ý nghĩa. (3) Ổn định, độc lập Java. (4) Không, `*` đúng một từ. (5) Có với Commerce, không với Logistics. (6) Hai queue độc lập. (7) Tám bản sao trong bốn queue từ năm event được route. (8) Confirm thuộc xử lý publish của broker, không phải xác nhận route/consume. (9) `mandatory=true` với `basic.return`, hoặc AE/monitoring thích hợp. (10) Cardinality, coupling và rò rỉ dữ liệu. (11) Không nếu hợp đồng còn tương thích. (12) Fulfillment exact binding, Audit `commerce.#` cũng không nhận key mới; phải cập nhật binding. (13) Consumer nhận trùng, cần eventId/idempotency. (14) Nhận từ queue, binding giải quyết pattern. (15) Không, worker cạnh tranh delivery. (16) Convention không phải chính sách truy cập. (17) `eventId` bền vững và transaction/idempotency.

## 18. Tài liệu tham khảo

- [RabbitMQ — Topic Exchange Tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java) — cấu trúc routing key, `*`, `#` và ví dụ subscribe theo pattern.
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — exchange, queue, binding và routing semantics.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges) — các exchange type, binding và alternate exchange.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — Java publish/consume, channel, basic.return và confirms.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — publisher confirm, consumer ACK và redelivery.
- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control) — resource permissions, topic authorisation và vhost.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — routing khi dead-letter, queue/source và DLX.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue depth, rates, node alarms, quan sát vận hành.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `TopicExchange`, `BindingBuilder`, `RabbitTemplate` và `@RabbitListener`.
- [RabbitMQ — Topic Exchange Tutorial (Spring AMQP)](https://www.rabbitmq.com/tutorials/tutorial-five-spring-amqp) — định tuyến chủ đề với Spring.

> **Ghi nhớ:** routing key là **một phần của hợp đồng nghiệp vụ và topology**, không chỉ là chuỗi kỹ thuật trong lệnh publish. Thiết kế key theo `domain.aggregate.event`, binding pattern có chủ đích và contract/schema rõ ràng giúp các dịch vụ Java, Spring AMQP hoặc ngôn ngữ khác subscribe đúng sự kiện, tiến hóa độc lập, xử lý tin cậy và quan sát được rủi ro vận hành.

