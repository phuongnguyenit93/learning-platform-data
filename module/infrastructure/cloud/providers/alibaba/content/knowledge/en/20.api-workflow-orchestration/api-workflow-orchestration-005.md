# EventBridge và thiết kế event bus trên Alibaba Cloud

> **Chương:** API và điều phối ứng dụng  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Xây dựng, kết nối và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud với ECS, ACK, SAE, Function Compute, API Gateway, OSS, RDS, Cloud Message Queue, VPC, RAM, CloudMonitor và Simple Log Service. Bài học tập trung vào **Alibaba Cloud EventBridge**, tư duy **event-driven architecture** và phương pháp thiết kế **event bus** có thể phát triển, quan sát, bảo mật và kiểm soát chi phí.

## 1. Bài toán: một sự kiện đơn hàng, nhiều hệ thống cần biết

Một trang thương mại điện tử có Spring Boot `order-service` ghi đơn hàng vào RDS. Khi đơn được thanh toán, ba hệ thống khác nhau cần phản ứng:

- `notification-service` gửi thông báo cho khách hàng.
- `analytics-service` cập nhật số liệu bán hàng vào pipeline dữ liệu.
- `loyalty-service` cộng điểm theo quy tắc nghiệp vụ.
- Ngoài ra, đội vận hành muốn thông báo riêng khi giao dịch có dấu hiệu rủi ro.

Nếu `order-service` gọi đồng bộ từng API downstream:

```text
Order API
  -> Notification API
  -> Analytics API
  -> Loyalty API
  -> Fraud API
```

thì một downstream chậm hoặc lỗi có thể làm kéo dài request tạo đơn. Mỗi dịch vụ mới lại yêu cầu chỉnh code của `order-service`; các đội bị ràng buộc vào endpoint, giao thức và lịch triển khai của nhau.

**Event bus** giúp dịch vụ nguồn phát một **integration event** biểu thị điều đã xảy ra, ví dụ `com.shop.order.paid.v1`. Những quy tắc định tuyến độc lập có thể chọn event phù hợp và chuyển đến các target. Dịch vụ nguồn không phải biết mọi subscriber là ai.

```mermaid
flowchart LR
    Order["Spring Boot\norder-service"] --> Publisher["Reliable event publisher\noutbox / adapter"]
    Publisher --> Bus["Alibaba Cloud EventBridge\ncustom event bus"]
    Bus --> R1["Rule: OrderPaid"]
    Bus --> R2["Rule: OrderPaid + high amount"]
    R1 --> FC["Function Compute\nnotifications"]
    R1 --> MQ["Message Queue\nloyalty workers"]
    R1 --> Data["Data pipeline / analytics\nsupported target path"]
    R2 --> Risk["Risk workflow\nsupported target"]
```

Sơ đồ là **kiến trúc tham chiếu**: những target thực tế, cách cấu hình và khả năng fan-out phải được đối chiếu với **EventBridge edition, Region, event bus type, source, target và connector** đang sử dụng. Các mũi tên không có nghĩa mọi target được hỗ trợ trực tiếp trong mọi Region.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **event bus**, event source, event rule, event pattern, target, publisher, consumer, event stream và message queue.
2. Thiết kế event contract theo **CloudEvents** hoặc envelope tương thích, sử dụng `id`, `source`, `type`, `time`, `subject`, `data` và schema version.
3. Chọn **custom event bus** hay **default/system event bus** khi phiên bản sản phẩm hỗ trợ.
4. Thiết kế **routing, filtering, fan-out, content transformation** và isolation theo tenant/bounded context.
5. Kết hợp EventBridge với **Spring Boot, RDS transactional outbox, Function Compute, RocketMQ/SMQ, Serverless Workflow hoặc API Gateway** khi khả năng tích hợp phù hợp.
6. Phân biệt **delivery acknowledgement** với **business processing success**, thiết kế retry, DLQ, replay, idempotency và thứ tự xử lý.
7. Bảo vệ event buses bằng RAM/roles, least privilege, private connectivity, xác thực target và bảo mật dữ liệu.
8. Định nghĩa SLO end-to-end, giám sát EventBridge source/rule/target và xây runbook sự cố.
9. Dự toán chi phí sự kiện, số lần match, số target deliveries, retries, downstream compute và logs.
10. Hoàn thành lab triển khai một event bus thử nghiệm, lọc sự kiện và xử lý failure an toàn.

**Ràng buộc sản phẩm:** Alibaba Cloud EventBridge có thể thay đổi tính năng theo **dịch vụ, phiên bản/edition, Region, thời điểm, loại event bus, source, target và quyền RAM**. Ví dụ pattern và payload trong bài là **mô hình minh họa hoặc pseudo-configuration** trừ khi được ghi rõ. Không giả định tên trường của giao diện EventBridge Console/API là cố định; trước khi triển khai, xác minh trên tài liệu chính thức và console/SDK của Region đang dùng.

## 2. Event-driven architecture giải quyết vấn đề gì?

Thay vì điều phối đồng bộ mọi side effect trong một request HTTP, dịch vụ nguồn **công bố một sự kiện đã commit**. Consumer phù hợp xử lý theo cách của mình.

| Khía cạnh | Đồng bộ gọi API nhiều nơi | Dùng event bus |
| --- | --- | --- |
| Coupling | Producer biết endpoint và contract của mỗi consumer | Producer biết event contract, rules chọn targets |
| Khả năng mở rộng subscribers | Thường phải sửa producer/gateway | Có thể thêm rule/target nếu governance cho phép |
| Failure handling | Timeout trực tiếp ảnh hưởng caller | Downstream retry bất đồng bộ, vẫn cần runbook |
| Trạng thái người dùng | Có thể trả kết quả ngay cho tác vụ đồng bộ | Thường eventual consistency, cần hiển thị progress |
| Điều phối nghiệp vụ | Dễ theo dõi ở luồng ngắn | Phải thiết kế saga/workflow cho nhiều bước |
| Debugging | Một HTTP trace thẳng | Cần correlation ID và event traces |
| Độ bền event | Phụ thuộc caller và API đích | Phụ thuộc broker/bus semantics, retention và publisher |
| Chi phí | Connections và service calls | Event ingestion, routing, deliveries, retries và targets |

**Không hiểu sai:** Event bus **không tự động** làm toàn bộ quy trình có tính giao dịch, có thứ tự, không trùng, không mất hoặc luôn rẻ hơn HTTP. Nó giúp **tách sự kiện và định tuyến**; đội ứng dụng vẫn phải giải quyết consistency, idempotency, authentication và observability.

## 3. Phân biệt event, command, request và notification

- **Domain event:** điều gì đã xảy ra trong một bounded context, ví dụ `OrderPaid`.
- **Integration event:** thông tin có contract ổn định để hệ thống khác tiêu thụ, ví dụ `com.shop.order.paid.v1`.
- **Command:** yêu cầu một dịch vụ làm việc cụ thể, ví dụ `ReserveInventory`; có một hệ thống chịu trách nhiệm xử lý.
- **Request/response:** bên gọi thường chờ kết quả, ví dụ tra tồn kho hiện tại.
- **Notification:** lời thông báo không nhất thiết buộc consumer phải thay đổi nghiệp vụ, ví dụ “tài liệu đã tải lên”.

### 3.1. Tên event nên thể hiện sự thật đã commit

```text
Tốt:  OrderCreated
      OrderPaid
      InventoryReservationRejected
      InvoiceGenerated

Không rõ nghĩa:
      ProcessOrder
      HandlePayment
      UpdateSomething
      SyncData
```

`OrderPaid` có ý nghĩa **đã xác nhận thanh toán** theo nguồn nghiệp vụ bền vững; không phát event này chỉ vì client vừa nhấn nút thanh toán hoặc provider chưa trả kết quả chắc chắn.

### 3.2. Event bus không phải saga coordinator

Khi có workflow nhiều bước như reserve inventory → collect payment → ship order, event bus có thể vận chuyển events và kích hoạt targets. Nhưng **logic quyết định bước tiếp theo, timeout, compensation và trạng thái workflow** phải thuộc ứng dụng hoặc dịch vụ điều phối phù hợp như Serverless Workflow nếu tính năng được hỗ trợ. Không cố nhồi toàn bộ business state machine vào nhiều rules khó kiểm tra.

## 4. EventBridge là gì và trách nhiệm của từng thành phần

Mô hình khái niệm:

```text
Event producer / source
        |
        v
Event bus
        |
        +-- Event rule 1: match pattern A --> Target X
        |
        +-- Event rule 2: match pattern B --> Target Y
        |
        +-- Event rule 3: match pattern C --> Target Z
```

| Thành phần | Trách nhiệm | Không bảo đảm |
| --- | --- | --- |
| **Event source** | Sinh/phát sự kiện từ ứng dụng hoặc dịch vụ | Sự kiện đã commit với DB nếu publisher thiết kế sai |
| **Event bus** | Tiếp nhận và tổ chức luồng event cho routing | Lưu giữ như event store vô hạn |
| **Event rule** | Lọc event theo pattern và gắn target | Business logic của consumer là đúng |
| **Event pattern** | Nêu điều kiện match thuộc tính sự kiện | Mọi expression đều được hỗ trợ |
| **Event target** | Hệ thống đích nhận event theo connector và permission | Xử lý DB side effects exactly once |
| **Transformation** | Đổi payload/fields trước khi gửi đích khi supported | Bảo toàn schema/PII tự động |
| **Retry/DLQ** | Cơ chế xử lý delivery fail khi product hỗ trợ | Message không thể mất dù retention hết |
| **Event schema** | Hợp đồng cấu trúc và ngữ nghĩa sự kiện | Tự xử lý mọi schema evolution |

Những tên cấu phần EventBridge có thể đi kèm **custom bus, default bus, system sources, custom sources, event stream** tùy cấu hình hiện hành.

## 5. Event bus và event stream là hai abstraction khác nhau

Alibaba Cloud EventBridge có thể thể hiện cả **event bus** và các mô hình **event stream** trong tài liệu sản phẩm.

- **Event bus:** xử lý các event để match rules và phân phối tới targets theo abstraction routing.
- **Event stream:** một luồng vận chuyển/synchronization từ source đến target theo connector và cơ chế processing tương ứng.
- **Message queue/streaming broker:** cung cấp storage/delivery/consumer group/offset/partition semantics tùy RocketMQ/Kafka/SMQ product.
- **Orchestrator:** điều phối trạng thái một quy trình nhiều bước, với timeout/retry/compensation mà bus rules không tự giải quyết.

| Câu hỏi thiết kế | Thành phần nên xem xét |
| --- | --- |
| Một event cần kích hoạt nhiều chức năng theo điều kiện | EventBridge event bus + rules |
| Cần worker xử lý nhiều jobs với consumer offset/backpressure | RocketMQ/Kafka/SMQ theo semantics phù hợp |
| Cần đưa một stream sự kiện từ một nguồn đến một sink có connector | EventBridge event stream hoặc công cụ truyền dữ liệu |
| Cần điều phối 7 bước có bù trừ và timeout nghiệp vụ | Workflow engine / saga coordinator |
| Cần xử lý request đồng bộ có kết quả ngay | REST/gRPC/API Gateway + service |
| Cần atomicity giữa RDS commit và event publish intent | Transactional outbox / transactional message theo thiết kế |

**Không coi EventBridge là thay thế mặc định cho RocketMQ** trong workload cần queue backlog được giữ lâu, ordering và consumer offset cụ thể. Trước khi chọn cần đọc semantics về **retention, retry, durability, throughput và quota** của đúng sản phẩm.

## 6. Default bus, custom bus và nguồn sự kiện

Trong hệ sinh thái event bus, có thể phân loại:

- **Default bus / service event source:** nhận các sự kiện được nhà cung cấp cloud tích hợp theo catalog hỗ trợ.
- **Custom bus:** do tổ chức tạo để nhận event từ ứng dụng hoặc integration được hỗ trợ.
- **Custom source:** nguồn ứng dụng hay hệ thống bên ngoài gửi event, cần authorization.
- **Event rules:** dùng pattern để chọn event và target.

### 6.1. Nên đặt custom bus thế nào?

Một nền tảng có các bounded contexts:

```text
Bus: commerce-business-prod
  sources: order-service, payment-service, inventory-service
  types: com.shop.order.created.v1, com.shop.order.paid.v1, ...

Bus: commerce-ops-prod
  sources: approved operations/security events

Bus: commerce-business-staging
  source: staging application identities
```

Đây là **ví dụ naming architecture**, không đảm bảo product cho phép nguyên dạng tên hoặc namespace. Kiểm tra naming quotas, bus types, account/Region scope và IAM thực tế.

### 6.2. Tách production và staging

Không publish test event vào production bus chỉ vì filter có `environment=staging`. Phân tách môi trường bằng **resource boundaries, credentials, account/Region khi cần, IAM**; field `environment` chỉ hỗ trợ filtering chứ không phải security boundary.

### 6.3. Hệ quả của shared bus

Dùng một bus chung nhiều team giúp giảm số tài nguyên, nhưng:

- Dễ tạo rule vô tình match events của team khác.
- Team A thay schema ảnh hưởng team B.
- Quota và cost ownership khó phân bổ.
- Sai RAM policy có thể lộ event payload.
- Blast radius khi cấu hình sai nhiều targets.

Cân nhắc bus theo domain, security classification, owner và môi trường; không nhất thiết một bus cho mỗi microservice hoặc một bus duy nhất cho toàn công ty.

## 7. CloudEvents: event envelope tiêu chuẩn

EventBridge trong một số tích hợp dùng thông điệp theo định dạng **CloudEvents**. Để thiết kế contract nhất quán, tham khảo các thuộc tính chuẩn:

| Thuộc tính | Mục đích | Ví dụ |
| --- | --- | --- |
| `specversion` | Phiên bản đặc tả CloudEvents | `1.0` |
| `id` | ID duy nhất trong phạm vi của source | UUID/ULID ổn định |
| `source` | Định danh ngữ cảnh phát event | `/commerce/order-service` |
| `type` | Loại event có version | `com.shop.order.paid.v1` |
| `subject` | Đối tượng sự kiện, nếu dùng | `orders/9001001` |
| `time` | Thời điểm event xảy ra theo nguồn | `2026-11-29T03:10:00Z` |
| `datacontenttype` | Media type của dữ liệu | `application/json` |
| `data` | Nội dung nghiệp vụ đã định schema | Object JSON |
| Extension attributes | Metadata bổ sung theo hợp đồng | `tenantid`, `correlationid` |

**Quan trọng:** CloudEvents yêu cầu `id`, `source`, `specversion`, `type` theo quy tắc đặc tả; các thuộc tính khác thường tùy chọn. JSON event gửi lên EventBridge có thể cần các trường bổ sung/format adapter riêng theo SDK/endpoint; không coi ví dụ raw CloudEvents là payload API `PutEvents` có thể gửi thẳng ở mọi version.

### 7.1. Ví dụ envelope cho OrderPaid

```json
{
  "specversion": "1.0",
  "id": "b352e3d3-e097-45bd-847e-d8e197f5486d",
  "source": "/commerce/order-service",
  "type": "com.shop.order.paid.v1",
  "subject": "orders/9001001",
  "time": "2026-11-29T03:10:00Z",
  "datacontenttype": "application/json",
  "tenantid": "tenant-demo",
  "correlationid": "trace-6fe24",
  "data": {
    "orderId": "9001001",
    "orderVersion": 4,
    "paymentId": "pay-1001",
    "status": "PAID",
    "totalAmount": "125000.00",
    "currency": "VND",
    "paidAtUtc": "2026-11-29T03:10:00Z"
  }
}
```

Đây là **mẫu contract CloudEvents JSON**; không đưa email, số thẻ, password hoặc địa chỉ khách hàng vào event nếu consumer không thực sự cần. Payload shape và naming convention là do đội ứng dụng định nghĩa.

### 7.2. `id` dùng cho dedup, không phải identity của request

- Event `id` phải ổn định qua retry cùng một nghiệp vụ.
- Event mới cho một state transition mới có ID mới, ngay cả khi cùng `subject`.
- HTTP idempotency key bảo vệ create order; nó không thay event ID.
- `correlationid` dùng tracing, có thể đại diện một request/workflow.
- `tenantid` là dữ liệu để routing/diagnostics, **không tự là bằng chứng quyền**.

## 8. Định nghĩa thời điểm và timezone

Có thể có nhiều timestamps:

```text
business_occurred_at_utc: when payment was confirmed by authoritative system
outbox_committed_at_utc: when event intent committed in RDS
bus_accepted_at_utc: when EventBridge API returned accepted
target_delivered_at_utc: when target delivery acknowledged
business_processed_at_utc: when consumer effect committed
```

Một EventBridge target nhận event trễ không làm `time` tự chuyển thành thời điểm nhận. SLO phải phân biệt event-time latency và publish/delivery latency.

### 8.1. Dùng UTC trong event envelope

Ví dụ Java:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant occurredAt = Instant.parse("2026-11-29T03:10:00Z");
ZonedDateTime vietnamTime =
        occurredAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
// Sự kiện ghi UTC, UI mới hiển thị theo múi giờ người dùng.
```

Không hardcode cộng 7 giờ cho mọi quốc gia. Dùng `Instant` cho thời điểm tuyệt đối, `ZoneId` khi quy đổi lịch nghiệp vụ và kiểm thử bằng timezone thực.

## 9. Event contract là giao diện công khai giữa các team

Schema tốt cần có:

1. **Owner và bounded context** phát event.
2. **Business semantics:** điều kiện event được phát, trạng thái đã commit, các trường có nghĩa gì.
3. **Schema version:** tương thích giữa producer/consumer.
4. **Identity và keys:** event ID, aggregate ID, aggregate version.
5. **Data classification:** PII, secrets, retention và data residency.
6. **Ordering contract:** có cần thứ tự theo order hay không.
7. **Delivery/replay assumptions:** duplicates, timeouts, late events, retention.
8. **Consumer expectations:** có thể bỏ qua unknown fields? Trường nào required?
9. **Test vectors:** JSON mẫu, missing/null, large payload, enum mở rộng.
10. **Deprecation policy:** thông báo các đội trước khi xóa field/type.

### 9.1. Metadata schema dạng YAML nội bộ

```yaml
# DATA CONTRACT MINH HỌA, KHÔNG PHẢI CONFIG EVENTBRIDGE API.
event_type: com.shop.order.paid.v1
owner: commerce-platform
source: /commerce/order-service
subject: orders/<order-id>
schema_version: 1
occurred_when: payment ledger state committed as PAID
required:
  - event_id
  - order_id
  - order_version
  - paid_at_utc
  - total_amount
  - currency
classification: internal-business
pii: none
idempotency:
  key: event_id
ordering:
  scope: order_id
retention: defined-per-broker-and-archive-policy
consumers:
  - billing-ledger-projection
  - loyalty-service
  - analytics
```

Không đặt contract YAML này vào EventBridge Console như thể đó là rule import hợp lệ. Nó là artifact review trong repo/tài liệu API của đội ứng dụng.

## 10. Quy hoạch event types và schema evolution

Một sơ đồ đặt tên nhất quán:

```text
com.shop.order.created.v1
com.shop.order.paid.v1
com.shop.order.cancelled.v1
com.shop.invoice.generated.v1
com.shop.inventory.reservation-rejected.v1
```

Version trong tên loại event giúp phân biệt thay đổi phá vỡ contract. Tuy vậy, có thể quản lý version qua schema registry/version field; quan trọng là **chính sách nhất quán**, không phải bắt buộc luôn nhúng `v1` vào `type`.

### 10.1. Thay đổi tương thích

- Thêm trường optional với default/fallback được review.
- Không đổi ý nghĩa của một trường đã có.
- Không chuyển số tiền từ minor units sang major units mà giữ tên/contract cũ.
- Không ép consumer cũ phải hiểu enum mới khi chưa có xử lý unknown.
- Giữ các event historical version có thể replay.
- Đổi field `orderId` sang `id` có thể phá rule filters/transformations ngay cả khi ứng dụng producer vẫn build.

### 10.2. Expand–contract cho event payload

```text
Phase A: Producer emits v1
Phase B: Consumers support v1 and v2
Phase C: Producer emits v2
Phase D: Metrics confirm v1 no longer required
Phase E: Retire v1 after replay/retention horizon
```

Không xóa type `v1` trước khi rà DLQ, archived events và hệ thống tiêu thụ còn chậm.

## 11. Rule và event pattern: cách suy nghĩ trước khi cấu hình

Một rule nhận event matching pattern và chuyển đến một hoặc nhiều target **theo chức năng product thực tế**.

Ví dụ điều kiện:

> Chỉ nhận event có `type=com.shop.order.paid.v1`, `source=/commerce/order-service`, `data.currency=VND` và tổng tiền vượt ngưỡng được phê duyệt.

Nên chia hai lớp:

- **Transport/routing filtering:** type, source, tenant class, event category, một số field được hỗ trợ.
- **Business validation:** trạng thái thanh toán thật, currency/amount hợp lệ, customer eligibility, quyền, chống trùng, fraud policy — do service owner quản lý.

### 11.1. Mẫu pattern pseudo-configuration

```json
{
  "_note": "Pseudo event pattern, not a guaranteed EventBridge API payload",
  "source": ["/commerce/order-service"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "currency": ["VND"]
  }
}
```

Dùng pattern trên **chỉ để thảo luận ý nghĩa**. Alibaba Cloud EventBridge có **event pattern syntax và operators** riêng cho các tình huống như exact match, prefix, suffix, numeric comparisons hoặc các trường có khả năng lọc khác; cần kiểm tra tài liệu product version trước khi tạo rule. Trường `_note` không phải field cấu hình rule thực.

### 11.2. Filter pattern không phải kiểm tra quyền

Nếu pattern có `tenantid=tenant-a`, publisher độc hại vẫn có thể gửi field đó nếu có quyền publish, trừ khi còn kiểm soát producer identity/source trust. IAM/bus ACL và consumer business authorization là bắt buộc. Không dùng field `tenantid` chưa xác thực để cấp quyền đọc dữ liệu tenant.

## 12. Rule matching: nguy cơ match quá rộng hoặc quá hẹp

| Lỗi | Hậu quả | Cách phòng |
| --- | --- | --- |
| Chỉ filter `type=OrderPaid`, thiếu source | Event cùng tên từ nguồn khác có thể được đưa đến target | Type namespace + source allowlist |
| Filter field sai path | Không match event nào | Test bằng event mẫu thực |
| Filter numeric như string | Chọn sai ngưỡng | Xác minh semantics operator và type |
| Filter thiếu null/missing policy | Bỏ sót event version cũ | Schema evolution tests |
| Rule match mọi event | Target bị flood, tăng bill | Explicit patterns + quotas |
| Nhiều rules trùng | Nhiều target deliveries | Inventory rules và cost ownership |
| Rule cập nhật không qua review | Định tuyến sai production | Git-based change control/audit |
| Event type đổi nhưng rule cũ | Message không đi tới consumer | Contract test và dual rule migration |
| Rule filter amount trực tiếp từ untrusted source | Fraud/permission bypass | Consumer xác minh authoritative state |

### 12.1. Rule match nên được kiểm thử như code

Lập bộ test:

```text
Event 1: OrderPaid VND -> notifications=true, loyalty=true
Event 2: OrderCreated VND -> notifications=false
Event 3: OrderPaid USD -> still notifications? business policy decision
Event 4: Malformed JSON -> reject/quarantine
Event 5: Old schema version -> route according to compatibility policy
Event 6: Untrusted source spoofed tenant -> denied by access/auth layer
```

Lưu expected matching decisions ở repo và test staging **trước** khi đổi rule production. Nếu API/EventBridge Console hỗ trợ test pattern, dùng công cụ thật; nếu không, test bằng publisher/target test có giới hạn.

## 13. Fan-out: một sự kiện, nhiều target

Một event `OrderPaid` có thể kích hoạt:

```mermaid
flowchart TD
    Bus["EventBridge event bus"] --> R1["Rule: order.paid"]
    R1 --> Notifications["Function Compute\nsend notification"]
    R1 --> Loyalty["Message Queue\nloyalty events"]
    R1 --> Analytics["Analytics ingest path\nsupported integration"]
    Bus --> R2["Rule: high risk"]
    R2 --> Fraud["Risk workflow\nhuman approval when needed"]
```

**Fan-out không đồng nghĩa một transaction chung.** Notification target thành công nhưng analytics target thất bại là trạng thái hợp lệ trong một thời gian; cần quan sát và retry độc lập theo cơ chế target.

### 13.1. Có cần một rule cho mỗi target?

Tùy EventBridge API khả năng mỗi rule gắn nhiều target và giới hạn. Dù product cho phép nhiều targets/rule, việc tách rule theo **owner, business policy, failure isolation và change cadence** có thể dễ review. Đặt tên rõ:

```text
order-paid-notification
order-paid-loyalty
order-paid-finance-analytics
order-paid-fraud-screening
```

Không tự tạo hàng nghìn rules cho mỗi tenant nếu có thể routing theo logic được kiểm soát và hạn mức cho phép.

### 13.2. Consumer mới không nên yêu cầu sửa producer

Nếu event contract ổn định, onboarding `loyalty-service` thường chỉ cần:

1. Phê duyệt quyền/nguồn event và purpose.
2. Tạo rule và target có giới hạn.
3. Kiểm tra event schema compatibility.
4. Test delivery/retry/idempotency.
5. Thiết lập alert, dashboard và owner.
6. Đặt ngân sách/quota phù hợp.
7. Cập nhật inventory/lineage.

Nhưng nếu event không chứa dữ liệu mà loyalty cần, phải review event contract hoặc API enrichment; **không được phát thêm PII toàn hệ thống** chỉ vì một subscriber mới.

## 14. Target integration: thiết kế đường đến đích

Targets có thể là dịch vụ serverless, messaging, HTTP/API hoặc các dịch vụ khác **khi phiên bản EventBridge hỗ trợ**. Mỗi target phải có contract riêng:

| Target type | Dùng cho | Cần thiết kế |
| --- | --- | --- |
| Function Compute | Xử lý event ngắn, chuyển đổi, gọi dịch vụ | Concurrency, timeout, retry, IAM, idempotency |
| RocketMQ/SMQ/Kafka (supported integration) | Worker queues và buffering | Retention, groups, ordering, lag, DLQ |
| Serverless Workflow / orchestration | Quy trình nhiều bước, approvals, timeouts | State, compensations, SLO |
| HTTP/API endpoint | Gửi event tới service bên ngoài | Auth/signature, timeout, retry, rate limit |
| Logging/analytics sink | Audit, telemetry, processing | PII, schema, retention, data volume |
| Custom adapter | Tích hợp hệ thống đặc thù | Ops ownership, error handling, isolation |

Không đảm bảo mọi hàng trong bảng là **direct target** được EventBridge hỗ trợ tại tất cả Region; có thể cần **Function Compute adapter hoặc queue trung gian**.

### 14.1. Đặt một target adapter khi phù hợp

Ví dụ analytics cần đưa dữ liệu vào OSS theo schema riêng, nhưng EventBridge không có direct connector mong muốn. Có thể định tuyến tới Function Compute để validate/transform và ghi OSS/queue được phép. Tuy nhiên:

- Adapter trở thành service cần HA/retry/observability.
- Phải hạn chế payload size/timeout và cost.
- Dùng IAM/role tối thiểu để ghi bucket/prefix.
- Không để object storage PUT thất bại mà vẫn ACK message như hoàn tất nghiệp vụ.

## 15. Content transformation: chọn đúng mức thay đổi

Một rule có thể chuyển event thành dạng target mong muốn khi có chức năng transformation:

```text
CloudEvents:
  type = com.shop.order.paid.v1
  data.orderId = 9001001
  data.totalAmount = 125000.00

Target payload (pseudo):
  taskType = SEND_PAID_NOTIFICATION
  orderReference = 9001001
  template = ORDER_PAID
```

**Lợi ích:** consumer có thể nhận payload ít field và không phải hiểu toàn bộ event envelope.

**Rủi ro:**

- Rule transformation có thể phá contract nếu đổi mapping không qua versioning.
- Field thiếu/null hoặc number/string mismatch làm target lỗi.
- Lộ field nhạy cảm qua logs khi transform sai.
- Business logic phức tạp không nên nằm trong mapping không có tests.
- Mapping theo schema v1 có thể hỏng khi producer chuyển v2.
- Không nên đưa password/API key vào target template.

### 15.1. Chọn EventBridge transformation hay Function Compute?

- Đổi tên/trích field đơn giản, bảo toàn contract: cân nhắc built-in transformation **nếu supported**.
- Cần network calls, business verification, cryptographic validation, lookup từ RDS, enrichment có side effects: dùng service/Function Compute có code, tests, auth và SLO rõ.
- Một transformation nhiều nhánh nghiệp vụ tốt hơn đưa thành code có version/audit thay vì tạo hàng loạt rules khó giải thích.

## 16. Spring Boot producer: ranh giới transaction và event publication

Ví dụ sai:

```java
@Transactional
public void payOrder(...) {
    orderRepository.markPaid(...);
    eventBridgePublisher.publish(...);  // Không thuộc cùng JDBC transaction.
}
```

`@Transactional` của Spring **không làm remote EventBridge API trở thành một phần của RDS transaction**. Nếu publish thành công nhưng DB rollback, downstream nhận event “ma”. Nếu DB commit nhưng publish timeout/crash, event có thể thiếu.

**Giải pháp trọng tâm:** **Transactional outbox** ghi trạng thái nghiệp vụ và event envelope trong cùng transaction RDS, relay publish tới EventBridge sau commit.

## 17. Transactional outbox với EventBridge

```mermaid
sequenceDiagram
    participant API as Spring Boot Order API
    participant DB as RDS MySQL
    participant Relay as Outbox Publisher
    participant EB as EventBridge
    participant Target as Target Consumer
    API->>DB: BEGIN
    API->>DB: UPDATE orders status = PAID
    API->>DB: INSERT outbox(event_id, payload)
    API->>DB: COMMIT
    DB-->>API: Durable business result
    Relay->>DB: Read/claim NEW event
    Relay->>EB: Publish event with same event_id
    EB-->>Relay: API result/accepted
    Relay->>DB: Mark published after confirmed acceptance
    EB->>Target: Route based on rules
    Target->>Target: Idempotent processing
```

**Điểm nguyên tử:** `UPDATE orders` và `INSERT outbox` nằm trong **một DB transaction**. EventBridge publish nằm ngoài transaction này và có thể lặp, trễ, thất bại; relay phải retry và consumer phải idempotent.

### 17.1. Sample schema MySQL

```sql
-- Ví dụ lab MySQL tương thích RDS engine/version thích hợp.
CREATE TABLE event_outbox (
    event_id CHAR(36) NOT NULL PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(160) NOT NULL,
    schema_version INT NOT NULL,
    payload JSON NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'NEW',
    attempts INT NOT NULL DEFAULT 0,
    next_attempt_at_utc DATETIME(6) NOT NULL,
    created_at_utc DATETIME(6) NOT NULL,
    lease_owner VARCHAR(120) NULL,
    lease_until_utc DATETIME(6) NULL,
    accepted_at_utc DATETIME(6) NULL,
    INDEX idx_outbox_pending (state, next_attempt_at_utc, created_at_utc),
    INDEX idx_outbox_aggregate
      (aggregate_type, aggregate_id, aggregate_version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

Không mặc định bảng trên áp dụng nguyên xi cho PostgreSQL: `JSON`/`DATETIME`/index/timezone syntax khác nhau. Phân loại payload PII, dùng encryption/retention và không giữ tất cả outbox rows trên RDS vô thời hạn.

### 17.2. Bất biến của outbox

1. Business row và outbox event cùng DataSource/transaction manager.
2. Event ID tạo một lần, không thay sau retry.
3. Cập nhật outbox state **chỉ sau khi hiểu rõ publish result**.
4. API có thể commit trong lúc EventBridge unavailable, nhưng phải giám sát disk/backlog.
5. Không xóa `NEW/RETRY/CLAIMED` khi thiếu không gian; cần backpressure.
6. Event schema và business state phải tương thích tại thời điểm commit.
7. Nếu user yêu cầu write synchronous completion across downstream, outbox là eventual consistency, không đáp ứng ngay yêu cầu đó.

## 18. Ví dụ Java/Spring Boot ghi outbox

Dưới đây là **cốt lõi có thể kiểm tra transaction**, nhưng `OrderEventEncoder` là interface do dự án tự triển khai, chưa phải một project build hoàn chỉnh.

```java
import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;

import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PayOrderService {
    private final NamedParameterJdbcTemplate jdbc;
    private final OrderEventEncoder encoder;

    public PayOrderService(
            NamedParameterJdbcTemplate jdbc, OrderEventEncoder encoder) {
        this.jdbc = jdbc;
        this.encoder = encoder;
    }

    @Transactional
    public String markPaid(
            long orderId, String trustedTenantId, BigDecimal paidAmount) {
        // Business state transition phải có guards/idempotency riêng.
        int changed = jdbc.update("""
            UPDATE orders
               SET status = 'PAID',
                   aggregate_version = aggregate_version + 1,
                   updated_at_utc = UTC_TIMESTAMP(6)
             WHERE id = :id AND tenant_id = :tenant
               AND status = 'PAYMENT_PENDING'
            """, Map.of("id", orderId, "tenant", trustedTenantId));

        if (changed != 1) {
            throw new IllegalStateException(
                "Order missing or invalid transition");
        }

        String eventId = UUID.randomUUID().toString();
        String eventJson = encoder.orderPaid(
                eventId, orderId, trustedTenantId, paidAmount);

        // Ví dụ simplification: aggregate_version phải lấy chính xác từ
        // transaction vừa commit; ở production nên query/version-return
        // theo SQL engine, không gán số 1 cho mọi lần thanh toán.
        Long version = jdbc.queryForObject("""
            SELECT aggregate_version FROM orders
             WHERE id = :id AND tenant_id = :tenant
            """, Map.of("id", orderId, "tenant", trustedTenantId),
            Long.class);

        jdbc.update("""
            INSERT INTO event_outbox
              (event_id, aggregate_type, aggregate_id, aggregate_version,
               event_type, schema_version, payload, state,
               next_attempt_at_utc, created_at_utc)
            VALUES
              (:eid, 'Order', :aid, :v,
               'com.shop.order.paid.v1', 1, :body, 'NEW',
               UTC_TIMESTAMP(6), UTC_TIMESTAMP(6))
            """, Map.of(
                "eid", eventId,
                "aid", Long.toString(orderId),
                "v", version,
                "body", eventJson));

        return eventId;
    }
}
```

**Giả định:** `orders` có cột `aggregate_version`, `tenant_id`, `status`, `updated_at_utc` và transaction manager đúng; `OrderEventEncoder` serialize JSON có validate schema. Khi update outbox fail, transaction phải rollback thay đổi order. Nếu người dùng gọi lại API sau timeout, cần **HTTP/payment idempotency key riêng**, không coi `UUID.randomUUID()` của mỗi lần gọi là chống duplicate business transactions.

### 18.1. Không phát event trước khi RDS commit

Nếu gọi EventBridge trong transaction khi DB còn pending:

- Target có thể xử lý trước khi DB commit.
- DB có thể rollback sau khi EventBridge đã accept.
- Network timeout làm transaction giữ DB row locks lâu.
- App lặp request có thể tạo event trùng.

Vì vậy sử dụng outbox relay hoặc một mô hình transactional messaging được hỗ trợ và chứng minh rõ failure semantics.

## 19. Relay publisher tới EventBridge

Vì không thể khẳng định SDK EventBridge endpoint/method/class cố định giữa các version, nên định nghĩa adapter:

```java
public interface EventBusPublisher {
    // Adapter dùng Alibaba Cloud EventBridge SDK đúng version thực tế.
    // Chỉ trả thành công khi API contract chứng minh event accepted.
    PublishResult publish(PublishableEvent event);
}

public record PublishableEvent(
        String eventId,
        String source,
        String type,
        String subject,
        String jsonBody) { }

public record PublishResult(
        boolean accepted,
        String providerRequestId,
        String errorCode) { }
```

Phần implement phải:

1. Dùng endpoint Region và bus name được phê duyệt.
2. Sử dụng credential chain/temporary credentials theo Alibaba Cloud SDK và RAM role khi phù hợp.
3. Serialize request đúng SDK/OpenAPI (không chỉ gửi nguyên JSON ví dụ CloudEvents nếu API yêu cầu object khác).
4. Giới hạn batch size, payload bytes, rate, timeout và retry.
5. Phân biệt **accepted events** với **partial failures** nếu API batch có per-entry results.
6. Lưu provider request ID và event ID cho audit/tracing.
7. Dùng cùng event ID trên retry; consumer có inbox/dedup.
8. Không tự đổi sang EventBridge Region khác khi lỗi nếu data residency và DR chưa được thiết kế.

### 19.1. At-least-once và cửa sổ trùng

```text
T0: DB event E state=NEW
T1: Relay sends E to EventBridge
T2: EventBridge accepts E
T3: Relay times out before receiving/committing acceptance record
T4: Relay retries same E
T5: Downstream receives duplicates of E
```

Trường hợp ngược — mark `PUBLISHED` trước EventBridge ACK — còn nguy hiểm hơn: nếu publish thật sự fail, không còn sự kiện chờ retry. Dùng **acknowledgement boundary đúng** và chấp nhận duplicate có kiểm soát.

### 19.2. Claim/lease khi nhiều relay instances

Một relay có thể claim một batch outbox bằng transaction DB ngắn, commit lease, **rồi mới gọi EventBridge**. Nếu worker crash, lease hết hạn và worker khác tiếp tục. Với MySQL/PostgreSQL phù hợp, `FOR UPDATE SKIP LOCKED` có thể hỗ trợ claim mà không chặn worker khác. Kiểm tra engine version/permissions/isolation và cơ chế ownership/fencing; không giữ DB transaction trong lúc gọi EventBridge.

## 20. Retry, DLQ và failure handling

**Hai tầng retry riêng biệt**:

- **Publisher retry:** từ outbox → EventBridge khi EventBridge chưa xác nhận event accepted.
- **EventBridge/target delivery retry:** từ event bus/rule → target khi target không trả kết quả chấp nhận theo định nghĩa connector.
- **Consumer/business retry:** bên trong target khi business side effect/DB/API downstream lỗi.

Mỗi tầng có thể tạo thêm lần gọi và chi phí; không đặt cả ba thành retry vô hạn rồi gây bão.

| Failure | Ví dụ | Hành động |
| --- | --- | --- |
| RDS commit failed | Deadlock/constraint | Rollback business+outbox; retry API bằng idempotency |
| EventBridge publish timeout | ACK uncertain | Retry stable event ID, có thể duplicate |
| Rule không match | Pattern sai | Test routing/reconcile, không chỉ retry publisher |
| Target auth denied | RAM/role/signature sai | Cảnh báo, sửa quyền đúng scope |
| Target throttling | Function Compute concurrency/quota | Backoff/jitter, queue buffering |
| Target permanent validation error | Schema mismatch | Quarantine/DLQ nếu supported, sửa contract |
| Consumer DB unavailable | RDS failover | Consumer retry/idempotency |
| DLQ retention sắp hết | Chưa xử lý poison event | Escalation và archive/reconcile |
| Outbox backlog tăng nhanh | Bus outage hoặc quota | Capacity/backpressure, không xóa unsent |
| Misconfigured loop | Event route quay lại bus liên tục | Disable rule gây vòng lặp và điều tra |

**Tính năng retry/DLQ của EventBridge** và hành vi HTTP success/error phải kiểm tra theo loại target và product docs. Không hứa EventBridge sẽ retry một event mãi mãi, hoặc có DLQ tự động cho mọi target.

## 21. Tính đúng đắn ở target: idempotent consumer

Ngay cả khi event bus chỉ gửi một event, target có thể xử lý lại vì:

- ACK bị mất.
- EventBridge delivery retry.
- Function Compute cold start/error/restart.
- Operator replay.
- App nhận event hai lần sau relay republish.
- Consumer đã commit DB nhưng response tới EventBridge bị timeout.

Nếu target cập nhật RDS, nên dùng **consumer inbox** cùng local transaction.

```sql
CREATE TABLE event_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at_utc DATETIME(6) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

Flow:

```text
BEGIN
  INSERT event_inbox(consumer, event_id) (unique)
  IF duplicate:
     no-op; COMMIT; return success
  ELSE:
     validate business invariants
     UPDATE business state
     COMMIT
return successful delivery acknowledgment
```

### 21.1. ACK phải sau business commit

Nếu target báo thành công trước khi DB commit, EventBridge có thể không gửi lại trong khi DB effect chưa tồn tại. Nếu commit DB xong nhưng ACK mất, event sẽ được giao lại; inbox ngăn double effect. **Đây là at-least-once delivery + exactly-once local business effect theo unique constraint**, không phải exactly-once toàn hệ thống.

### 21.2. Event ID chưa đủ cho mọi use case

Hai event IDs khác nhau có thể cùng yêu cầu charge một order do producer retry sai. Inbox theo event ID chỉ chống **redelivery cùng ID**. Payment/inventory cần thêm **business operation ID**, unique constraints, external provider idempotency và reconciliation.

## 22. Event ordering: bus routing không bảo đảm toàn cục

Các events của một order:

```text
OrderCreated(orderId=9001001, aggregateVersion=1)
OrderPaid(orderId=9001001, aggregateVersion=2)
OrderCancelled(orderId=9001001, aggregateVersion=3)
```

Nếu events có nhiều producers/rules/targets/retries, một target có thể nhận version 3 trước version 2, tùy semantics transport.

### 22.1. Những câu hỏi cần trả lời

- Có yêu cầu **per-aggregate ordering** hay chỉ xử lý event snapshots theo version?
- Event có là **delta** (cộng trừ) hay **full current state**?
- Một event đến muộn có thể đảo ngược business state không?
- Target có durable `last_version` hoặc event inbox không?
- Replay cũ từ DLQ sẽ được xử lý thế nào?
- Nếu strict ordering cần thiết, có phải chuyển đích sang queue/topic ordered với routing key theo aggregate?

**Không mặc định EventBridge cung cấp ordering toàn cục hoặc FIFO giữa tất cả targets.** Nếu cần thứ tự mạnh, xem đúng capabilities của RocketMQ ordered messages hoặc thiết kế serial processing/inbox/version check.

### 22.2. Optimistic compare-and-set

```sql
-- SQL khung MySQL; placeholders bind qua JDBC.
UPDATE order_projection
SET status = :new_status,
    last_version = :incoming_version
WHERE order_id = :order_id
  AND last_version = :previous_version;
```

Nếu cập nhật 0 rows, consumer cần phân biệt duplicate/stale, missing prerequisite, gap hay concurrent transaction. Không cứ retry liên tục khi thiếu version trung gian do route rule sai.

## 23. Event loop và routing recursion

Một sai lầm nguy hiểm:

```text
Bus A rule 1 -> Function F
Function F -> Publish same event to Bus A
Bus A rule 1 -> Function F
...
```

Hệ quả: runaway event volume, tăng cost, throttling, vô tình DDoS service của chính mình.

### 23.1. Phòng ngừa

1. Quy định events mới phải có `type/source` khác hoặc causal marker rõ.
2. Rule pattern hạn chế source/type, không match mọi event.
3. Có **hop count / max propagation depth** trong contract nơi có vòng routing.
4. Service adapters không republish nguyên envelope khi không có lý do.
5. Test topology bằng graph và synthetic events.
6. Alert surge event ingress/target invocations/retries.
7. Có runbook **disable rule hoặc target** đúng quyền khi xuất hiện loop.
8. Nếu dùng dead letter/replay, không tự replay về nguồn đang gây loop.

`hopcount` là field do ứng dụng định nghĩa; EventBridge không tự enforce hop count nếu không có feature tương ứng.

## 24. Multi-tenant và bounded context isolation

Một bus có thể chứa events của nhiều tenants, nhưng:

- `tenantid` trong payload không phải cơ chế authorization.
- Rules nhiều tenants cần guardrail tránh cross-tenant data leakage.
- Consumer phải validate tenant/source và quyền theo domain.
- Nếu payload chứa PII, tenant-level routing không thay encryption/access control.
- Trường `source` cần được gắn với trust/credentials/role thực tế, không tin string do bất kỳ caller tự ghi.
- Một tenant noisy có thể tiêu thụ quota/throughput của tenants khác nếu shared bus.
- Cross-account publish cần phê duyệt và resource-based/RAM authorization theo tính năng được hỗ trợ.

### 24.1. Phương án phân vùng

| Cách tách | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Một bus cho tất cả tenants | Ít tài nguyên/quản trị | Blast radius, quyền và quota phức tạp |
| Một bus theo bounded context | Ownership và contracts rõ | Cross-domain rules/permissions |
| Một bus theo classification | Tách dữ liệu restricted/public | Cần pipeline mapping chính xác |
| Một bus mỗi môi trường | Giảm rủi ro test→prod | Thêm resource và IaC quản lý |
| Một bus mỗi tenant quan trọng | Isolation mạnh hơn nếu platform hỗ trợ | Số buses/rules/quota/cost tăng |

Lựa chọn dựa trên số tenants, mức nhạy cảm, Region, quota, ownership và mô hình IAM chứ không chỉ số lượng microservices.

## 25. API Gateway, Function Compute và Serverless Workflow

EventBridge phù hợp để **route events**; các thành phần khác đảm nhiệm nhiệm vụ chuyên biệt:

- **API Gateway:** bảo vệ/làm cổng HTTP API; nếu HTTP endpoint phát event, cần auth, validation, rate limits và idempotency.
- **Function Compute:** xử lý event ngắn/transform/call downstream; cần timeout, concurrency, retry và billing guardrails.
- **Serverless Workflow / orchestration:** chạy workflow có trạng thái, nhiều bước, errors/compensation khi phù hợp.
- **SAE/ACK/ECS Spring Boot services:** business logic, DB transactions, status endpoints, consumers lâu dài.
- **RocketMQ/SMQ:** buffer và consumer-group processing theo semantics tương ứng.

### 25.1. Một case cụ thể

Sự kiện `InvoiceRequested` sau RDS commit:

```mermaid
flowchart LR
    Order["Order service"] --> EB["EventBridge bus"]
    EB --> Rule["InvoiceRequested rule"]
    Rule --> FC["Function Compute\nvalidate/enqueue"]
    FC --> WF["Workflow\ncreate PDF, store OSS, notify"]
    WF --> OSS["OSS invoice object"]
    WF --> API["Invoice status service"]
```

Sơ đồ là **lựa chọn kiến trúc khi connector hỗ trợ**, không khẳng định direct EventBridge → mọi dịch vụ. Nếu Function Compute tạo invoice là side effect quan trọng, dùng idempotency `invoice_id` và durable state; retry từ EventBridge không được tạo nhiều hóa đơn hợp lệ cùng ID.

## 26. Schema validation ở biên EventBridge

Thực hành tốt:

1. Producer encode JSON theo schema đã version.
2. Validate required fields, types, size và business constraints trước publish.
3. Bus rules chỉ filter fields được hiểu theo contract.
4. Target adapter validate lại envelope/schema trước xử lý.
5. Consumer xử lý unknown fields, missing optional fields và unsupported schema versions có policy.
6. Không log nguyên raw payload khi chứa PII.
7. Nếu schema không hợp lệ, ghi reason code và đưa vào quarantine/DLQ nếu infrastructure hỗ trợ.
8. Không bỏ event quan trọng chỉ vì dữ liệu xấu mà không có reconciliation path.

### 26.1. Trường decimal và currency

Không dùng `double`/`float` để biểu diễn số tiền trong event. Dùng decimal string hoặc minor units cùng currency/scale contract. Ví dụ:

```json
{
  "totalAmount": "125000.00",
  "currency": "VND"
}
```

Consumer cần biết `125000.00` là đơn vị nào, thuế/refund đã tính chưa và phép round nào áp dụng. JSON field đúng type **chưa đủ** chứng minh business correctness.

## 27. Chọn granularity: event quá nhỏ hay quá lớn?

| Thiết kế | Ví dụ | Rủi ro |
| --- | --- | --- |
| Quá nhỏ | `OrderAmountFieldChanged` cho từng cột | Lượng events lớn, khó consumer semantics |
| Vừa đủ | `OrderPaid`, `InventoryReserved` | Thể hiện business state transition rõ |
| Quá lớn | `EntireOrderGraphUpdated` chứa mọi record/PII | Payload/size/privacy/coupling |
| Batch event | `DailyOrdersReady` với manifest reference | Latency theo batch, cần external storage |
| Reference event | `InvoiceObjectCreated` với OSS object reference | Consumer phải được cấp quyền đọc đúng object/version |

### 27.1. Event carrying state hay event notification?

- **Event-carried state transfer:** chứa đủ fields để consumer cập nhật projection mà không gọi source.
- **Notification event:** chỉ chứa ID/type/version và yêu cầu consumer fetch dữ liệu mới nếu cần.

Event-carried state giảm phụ thuộc runtime nhưng tăng coupling, PII và payload size; notification giảm dữ liệu được phát nhưng có thể gây thác lũ GET tới source hoặc đọc state đã đổi. Quyết định theo SLA, quyền, mô hình consistency và số consumers.

## 28. Event bus topology: hub-and-spoke hay domain buses

Hai cách:

```mermaid
flowchart TB
    subgraph Hub["Shared central bus"]
      Central["central-events"]
    end
    S1["order service"] --> Central
    S2["payment service"] --> Central
    Central --> T1["analytics"]
    Central --> T2["notifications"]
    Central --> T3["loyalty"]
```

```mermaid
flowchart LR
    O["order-service"] --> B1["commerce bus"]
    P["payment-service"] --> B1
    B1 --> X["Approved bridge/adapter\ncross-domain"]
    X --> B2["analytics bus"]
    B2 --> A["analytics consumers"]
```

**Central bus** đơn giản lúc đầu nhưng có blast radius và governance/cost ownership khó. **Domain buses** tách ownership và classification, nhưng cross-domain bridging thêm complexity, duplicate deliveries và IAM links. Không định tuyến vòng vô ý giữa buses.

### 28.1. Bridge giữa buses có bảo đảm gì?

Nếu cần chuyển một event từ bus A sang bus B, không mặc định direct bus-to-bus target supported. Có thể dùng adapter/Function Compute hoặc connector được hỗ trợ. Mỗi hop thêm failure/ACK boundary, latency và chi phí; phải giữ stable event ID, correlation ID và idempotency.

### 28.2. Data residency và Region

Đừng route dữ liệu có PII sang Region khác chỉ để tiện analytics. Kiểm tra policy dữ liệu, khả năng cross-Region connector, phí network và encryption. EventBridge Region A khác EventBridge Region B về nguồn, quyền, target và durability contract; không giả định replication tự động.
## 29. Quy trình triển khai một custom event bus

Quy trình thực tế phải thực hiện trên **Alibaba Cloud EventBridge Console/OpenAPI/SDK đúng Region và edition**; các bước dưới đây là checklist, không phải tên nút giao diện cố định.

1. **Preflight:** chọn account, Region, environment, owner, classification và budget.
2. **Xác nhận tính năng:** custom bus, custom source, rule type, target connector, retries/DLQ được hỗ trợ chưa?
3. **Tạo bus:** đặt tên đủ phân biệt domain/prod/staging; ghi description, tags nếu supported.
4. **Đăng ký nguồn:** gắn publisher identity/authorized source và bus scope theo product capability.
5. **Cấp quyền:** RAM role/policy cho publisher chỉ publish đúng phạm vi; role gọi target chỉ đủ quyền đích.
6. **Tạo rule:** định nghĩa pattern rõ `source` + `type` và field lọc thích hợp.
7. **Gắn target:** Function Compute/message queue/HTTP hoặc connector được hỗ trợ; kiểm tra endpoint, role, timeout, transformation.
8. **Cấu hình failure:** retries, dead-letter handling/fallback và retention khi có.
9. **Bật observability:** metric, delivery logs/traces, audit changes và cảnh báo.
10. **Test synthetic event:** gồm match, non-match, duplicate, target unavailable và permission denied.
11. **Kiểm tra downstream:** consumer idempotency, business result, log/tracing và latency.
12. **Ghi version/config:** source, rule, target, IAM, event schema và owner cùng change ticket.
13. **Cutover:** chuyển producer traffic từng phần theo khả năng ứng dụng; không đồng thời đổi tất cả rules/targets.
14. **Cleanup:** xóa test resources và kiểm tra không còn billable endpoint/compute/log giữ dài hạn.

### 29.1. Không dùng wildcard roles chỉ để lab chạy được

Nếu khi gắn Function Compute target bị lỗi `AccessDenied`, kiểm tra service role/trust policy, Region, resource scope, policy action, source bus/rule và function alias; không cấp quyền `*` toàn account hoặc mở public endpoint như một shortcut.

### 29.2. Phân biệt resource creation và business validation

Bus/rule/target hiển thị “enabled” chỉ chứng minh control plane cấu hình được. Cần **end-to-end test** từ producer được phép → rule match → target được gọi → business effect commit; ghi event ID, request ID, target execution status và retry behavior.

## 30. Infrastructure as Code và quản lý thay đổi rule

Có thể quản lý event buses, rules, IAM và targets bằng **Terraform/Alibaba Cloud Resource Orchestration Service (ROS)** hoặc phương thức IaC mà tổ chức và product version hỗ trợ. Không giả định mọi setting của EventBridge có sẵn trong mọi provider version.

### 30.1. Mẫu manifest nội bộ

```yaml
# KIẾN TRÚC MONG MUỐN, KHÔNG PHẢI TERRAFORM/ROS CONFIG HỢP LỆ.
environment: staging
region: <approved-region>
bus:
  name: commerce-business-staging
  owner: commerce-platform
  classification: internal
sources:
  - /commerce/order-service
rules:
  - name: order-paid-notifications
    event_type: com.shop.order.paid.v1
    allowed_sources:
      - /commerce/order-service
    target:
      kind: function-compute
      identity: <approved-invoke-role>
      function: order-notifier-staging
    retry_policy: <supported-staging-policy>
    dead_letter: <supported-dlq-destination>
operations:
  alert_on_delivery_failures: true
  audit_changes: true
  budget_owner: commerce-platform
```

Đây là **thiết kế kiểm soát**, không thể copy thẳng vào Alibaba Cloud API. Khi hiện thực, dùng schema provider, validate qua staging và xác minh diff của IAM/targets trước apply.

### 30.2. Quy trình review một rule

- Ai yêu cầu? Vì business requirement nào?
- Source/type nào match? Có thể vô tình match mọi event không?
- Target identity có quyền quá rộng không?
- Field transformation có chứa PII/secret không?
- Có ảnh hưởng tới billing volume và quota không?
- Có vòng routing ngược trở lại bus không?
- Có test samples positive/negative không?
- Nếu rule bị lỗi có nút disable/rollback và owner chịu trách nhiệm không?
- Có thay đổi contract producer/consumer cùng lúc không?
- Sự cố target có làm nghẽn các target khác không, theo semantics product?

Một thay đổi pattern nhỏ có thể tăng số events match lên hàng nghìn lần. Coi rule như code production cần peer review.

## 31. Java/Spring Boot: publisher adapter và tính tương thích SDK

Một cách tổ chức source code:

```text
order-service
  ├── domain
  │   ├── OrderAggregate
  │   └── OrderPaidDomainEvent
  ├── application
  │   └── PayOrderService
  ├── infrastructure
  │   ├── RdsOrderRepository
  │   ├── RdsOutboxRepository
  │   ├── EventBridgePublisherAdapter
  │   └── OutboxRelayScheduler
  └── contracts
      ├── OrderPaidV1
      └── EventEnvelopeV1
```

Trong đó `EventBridgePublisherAdapter` là lớp duy nhất biết **Alibaba Cloud SDK**, Region, credential chain, endpoint và request/response structure. Business code không phụ thuộc SDK-specific classes.

### 31.1. Java envelope DTO (mô hình nội bộ)

```java
import java.time.Instant;
import java.util.Map;

public record IntegrationEvent(
        String specversion,
        String id,
        String source,
        String type,
        String subject,
        Instant time,
        String datacontenttype,
        Map<String, Object> data) {

    public IntegrationEvent {
        if (!"1.0".equals(specversion)) {
            throw new IllegalArgumentException("Unsupported CloudEvents spec");
        }
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing event id");
        }
        if (source == null || source.isBlank()) {
            throw new IllegalArgumentException("Missing event source");
        }
        if (type == null || type.isBlank()) {
            throw new IllegalArgumentException("Missing event type");
        }
    }
}
```

Ví dụ là DTO cho chương trình Java, không đại diện toàn bộ validation của CloudEvents spec: `source` có định dạng URI-reference, `time` phải định dạng RFC 3339 khi serialize, `type` và extension attributes có quy tắc riêng. Trong production dùng CloudEvents SDK hoặc validation library đã được kiểm thử nếu phù hợp, và không serialize `Map<String,Object>` tùy tiện từ user input.

### 31.2. Adapter responsibilities

```java
public interface DomainEventPublisher {
    PublishReceipt publish(IntegrationEvent event);
}

public record PublishReceipt(
        boolean accepted,
        String providerRequestId,
        String failureReason) {}
```

Lớp thực thi EventBridge cần:

- Credential policy dựa RAM role/temporary credentials và SDK credential chain.
- Bus/Region/endpoint cấu hình qua environment/secret manager, không hardcode prod.
- Đúng serialization cho `PutEvents` hoặc API được product hỗ trợ.
- Timeout, retries/backoff có giới hạn và biết partial batch acceptance.
- Stable `event.id` qua retries.
- Metrics/logs đủ correlation, tránh lộ payload.
- Distinguish transient vs permanent validation/auth/quota errors.
- Không đánh dấu outbox `PUBLISHED` khi `accepted=false` hoặc outcome không biết.

**Không dùng một code sample SDK version cũ không rõ nguồn để tạo Java class/method chưa được xác minh.** Với dự án thật, pin version trong Maven/Gradle, đọc official SDK docs và triển khai adapter có integration tests.

## 32. Relay scheduler: polling, lease và backpressure

Một relay đơn giản dùng Spring scheduler:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxRelayJob {
    private final OutboxClaimService claimService;
    private final OutboxPublishService publisher;

    public OutboxRelayJob(
            OutboxClaimService claimService,
            OutboxPublishService publisher) {
        this.claimService = claimService;
        this.publisher = publisher;
    }

    @Scheduled(fixedDelayString = "${outbox.poll-delay-ms:1000}")
    public void poll() {
        var events = claimService.claimEligibleBatch(100);
        for (var event : events) {
            publisher.publishAndRecordOutcome(event);
        }
    }
}
```

**Các type** `OutboxClaimService`, `OutboxPublishService` và DTO được đội ứng dụng triển khai; ví dụ chưa build độc lập. `@EnableScheduling`/Spring Boot setup cần đúng. Nếu có nhiều instances, `@Scheduled` chạy trên nhiều replicas: **claim/lease phải an toàn tại DB**, không dựa vào assumption chỉ có một pod.

### 32.1. Đừng giữ DB transaction trong lúc network publish

```text
Transaction 1:
  SELECT ... FOR UPDATE SKIP LOCKED
  Claim batch with lease
  COMMIT

Outside DB transaction:
  Publish event through EventBridge SDK

Transaction 2:
  On accepted response: mark PUBLISHED
  Else: schedule RETRY or BLOCKED
  COMMIT
```

Nếu relay crash sau EventBridge accepted nhưng trước transaction 2, event sẽ retry và có thể duplicate. Đây là behavior dự kiến; consumer inbox giải quyết business idempotency.

### 32.2. Tránh retry storm

Giới hạn số events/giây và số attempts đồng thời theo EventBridge API quota, target capacity và RDS write IOPS. Sử dụng exponential backoff + jitter, kiểm soát oldest event age và max backlog. Nếu database gần full disk do pending events, **giảm tốc nghiệp vụ hoặc mở capacity theo runbook**, không xóa event chưa publish.

### 32.3. Một relay mỗi bus hay mỗi domain?

Một publisher adapter có thể chia sẻ hạ tầng nhưng nên giữ isolation theo owner/tenant/resource limits. Nếu một domain phát message 1000x nhiều hơn domain khác, shared relay queue có thể starve events quan trọng. Cân nhắc sharding outbox, topic/bus ownership, weighted scheduling hoặc priority queues có kiểm chứng.

## 33. Content validation và target dedup trong Function Compute

Với Function Compute làm target, handler nên:

1. Xác thực request context/origin theo **EventBridge → Function Compute integration security** được hỗ trợ.
2. Parse envelope/version một cách an toàn.
3. Validate event `source`/`type` và business fields.
4. Bắt đầu transaction của target DB nếu có side effect.
5. Insert inbox unique `(consumer_name,event_id)` trong cùng transaction.
6. Apply effect, commit.
7. Chỉ trả success/ACK sau commit theo connector contract.
8. Nếu duplicate, no-op và trả success.
9. Nếu schema vĩnh viễn sai, đi vào failure/quarantine workflow, không tạo vòng retry vô hạn.
10. Log outcome với event ID, không dump PII.

### 33.1. Ví dụ handler logic (pseudocode)

```java
// PSEUDOCODE: không phải Function Compute Java handler signature.
void handle(EventEnvelope event) {
    validateSupportedVersionAndSource(event);
    tx.execute(() -> {
        boolean first = inbox.tryInsertUnique(
            "loyalty-consumer", event.id());
        if (!first) return;
        loyalty.applyPointsWithBusinessOperationKey(
            event.data().orderId(), event.data().paymentId());
    });
    // ACK theo adapter/connector contract khi transaction đã commit.
}
```

Điều này ngăn cùng event ID cộng điểm hai lần trong DB transaction; nếu `loyalty.applyPoints...` gọi external service, cần idempotency ở external boundary nữa.

### 33.2. Không đánh đồng HTTP 200 với effect đúng

Nếu HTTP target nhận event, trả 200 trước khi ghi DB và sau đó crash, bus có thể coi delivery thành công trong khi dữ liệu mất. Nếu trả 500 sau khi DB commit, bus retry dẫn tới duplicate. Cần inbox và acknowledgement **sau durable commit**, cộng với contract target HTTP/gateway được xác minh.

## 34. Security: ba đường quyền riêng biệt

Trong EventBridge, có thể có ba quyền khác nhau:

1. **Publisher → EventBridge bus:** ai có quyền phát event nào.
2. **EventBridge → target:** role/credential để invoke Function Compute/HTTP/queue hay dịch vụ khác.
3. **Target → business resource:** function/service có quyền đọc/ghi RDS/OSS/queue nào.

```mermaid
flowchart TD
    Producer["Order service identity"] -->|Publish permission| EB["EventBridge bus"]
    EB -->|Invoke role / target auth| F["Function Compute"]
    F -->|Least privilege| DB["RDS / OSS / other API"]
    IAM["RAM policies / resource scope"] -. "Grant only needed access" .-> Producer
    IAM -. "Assume role / grant" .-> EB
    IAM -. "Function identity" .-> F
```

### 34.1. Least privilege checklist

- App identity không có `AdministratorAccess`/quyền mọi bus.
- Event bus không nhận event từ nguồn không được cho phép.
- Rule/target invoke role không cho phép invoke bất kỳ function trong account.
- Function có quyền đọc chính xác secret/OSS prefix/DB schema cần thiết.
- Credentials không nằm trong event payload, Git, Docker image hoặc SLS logs.
- Cross-account publish/target invocation cần trust/resource permissions rõ.
- Credential rotation có runbook và metrics auth failures.
- IAM và event rules changes có audit; operator không thể vừa sửa policy vừa xóa audit theo ý muốn.
- Test **deny** action từ identity không được phép, không chỉ test allow.

### 34.2. EventBridge không phải firewall cho target

Nếu target là HTTP endpoint công khai, người khác có thể gửi request trực tiếp, bypass bus rules, trừ khi target có signature/token validation, gateway/allowlist và authorization hợp lệ. Không chỉ tin `source` JSON hoặc header tự khai báo. Thiết kế chống replay và kiểm tra thời gian/nonce/chữ ký nếu phù hợp giao thức.

## 35. Data privacy và quản trị nội dung event

Một event thường được nhân tới nhiều consumers. Một payload chứa PII có thể trở thành **bản sao dữ liệu nhạy cảm ở nhiều hệ thống**.

### 35.1. Data minimization

| Trường | Nên nằm trong event? | Lý do |
| --- | --- | --- |
| `eventId` | Có | Dedup/reconcile |
| `orderId` | Có nếu cần | Business correlation |
| `orderVersion` | Thường nên có | Ordering/state transitions |
| `tenantId` | Theo scope và policy | Multi-tenant routing |
| `totalAmount` | Chỉ cho consumer có lý do | Business-sensitive |
| Email/phone | Thường hạn chế | PII không cần phát toàn bus |
| Card/PAN/CVV | Không | Cực kỳ nhạy cảm/PCI controls |
| Access token/secret | Không | Không được lan truyền |
| OSS private object URL | Cân nhắc object reference | Tránh public signed URLs lưu dài hạn |
| `traceId` | Có điều kiện | Diagnostics, không phải auth |

### 35.2. Enrichment theo quyền

Thay vì đưa toàn bộ customer profile vào `OrderPaid`, event chứa `orderId` và consumer notification được cấp quyền gọi một API riêng để lấy contact fields cần thiết. Điều này giảm PII trên bus nhưng tăng dependency và đọc state có thể mới hơn event; dùng version/as-of semantics hoặc snapshot field phù hợp nghiệp vụ.

### 35.3. Quyền xóa và retention

Xóa order từ RDS không tự xóa lịch sử event trong EventBridge, DLQ, target queues, OSS archives hoặc logs. Tổ chức phải có retention/deletion policy theo pháp lý; business audit ledger có thể cần lưu theo thời hạn bắt buộc. Không thực hiện blanket-delete khi chưa đối chiếu nghĩa vụ lưu trữ.

## 36. Availability, reliability và giới hạn durability

**Định nghĩa chính xác ranh giới ACK**:

- Spring Boot API trả 200/201 sau RDS commit.
- Outbox row lưu bền vững trong RDS.
- EventBridge publish API trả accepted.
- EventBridge rule attempt target delivery thành công/thất bại theo connector.
- Consumer ghi state thành công trong DB.
- Business workflow được hoàn thành.

Một ACK ở bước trước không tự chứng minh bước sau đã xảy ra.

### 36.1. Failure matrix

| Sự cố | Trạng thái có thể xảy ra | Biện pháp |
| --- | --- | --- |
| API crash trước RDS commit | Order không commit | HTTP idempotency và retry |
| API crash sau RDS commit trước EventBridge publish | Order/outbox còn | Relay publish sau restart |
| Relay crash sau EventBridge ACK | Duplicate event khi retry | Stable event ID, inbox |
| Rule không match | Event accepted nhưng consumer không nhận | Contract/rule tests, route monitor |
| Target disabled hoặc permission denied | Delivery lỗi | Alert, restore role/target, retry/reconcile |
| Function Compute code lỗi | Retry/DLQ theo policy | Fix/deploy + replay có kiểm soát |
| Consumer DB commit rồi ACK mất | Duplicate delivery | Inbox local transaction |
| Target backlog quá lớn | Event latency tăng, retention nguy cơ hết | Capacity/queue/backpressure |
| Misconfigured recursive routing | Event storm và chi phí | Disable rule, loop protection |
| Region outage | Bus/target/DB cùng gián đoạn | DR + reconcile theo logical cutoff |

### 36.2. Retention không đồng nghĩa backup nghiệp vụ

EventBridge event bus không nên bị coi là event store vô hạn. Nếu cần replay lịch sử hàng tháng, giữ **business source of truth trong RDS** và **outbox/archive/event log có retention rõ** ở một nơi phù hợp (ví dụ OSS hoặc dedicated broker theo thiết kế). Tạo replay tool phải khôi phục đúng event contract và xử lý duplicates, không chỉ gửi lại mọi JSON một cách mù quáng.

### 36.3. At-least-once và eventual consistency

Nếu EventBridge hoặc một target có khả năng retry, duplicate delivery là tình huống phải chuẩn bị. **Không mặc định exactly-once end-to-end**, kể cả khi EventBridge có dedup hoặc broker phía sau có cơ chế delivery đặc biệt theo một mode nào đó.

## 37. Observability: ba tầng đo và event tracing

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant DB as RDS Outbox
    participant EB as EventBridge
    participant T as Target
    participant D as Target DB
    App->>DB: Commit event E at T0
    DB->>EB: Relay publishes E at T1
    EB-->>DB: Acceptance result
    EB->>T: Deliver E at T2
    T->>D: Commit side effect at T3
    Note over App,D: End-to-end SLI: T3 - T0
```

### 37.1. Producer/outbox metrics

| Metric | Ý nghĩa |
| --- | --- |
| `outbox_pending_count` | Số events còn chờ |
| `outbox_oldest_age_seconds` | Tuổi event chờ lâu nhất |
| `outbox_publish_attempts_total` | Số attempts, gồm retries |
| `outbox_publish_errors_total` | Lỗi theo nhóm, không dùng error string làm label |
| `outbox_accepted_total` | Số events producer nhận accepted |
| `outbox_blocked_count` | Events lỗi vĩnh viễn chờ xử lý |
| `outbox_commit_to_accept_seconds` | Latency tới điểm EventBridge accepted |
| `outbox_storage_bytes` | RDS size tăng vì events |

### 37.2. EventBridge/rule/target signals

Khi dịch vụ công bố:

- Events received/accepted.
- Matched vs unmatched rules.
- Rule invocation count/target attempts.
- Target delivery success/failure/throttling.
- Retry volume và DLQ/quarantine count.
- Latency từ source/bus đến target khi metric có.
- API errors/quota/auth failures.
- Rule configuration changes và audit events.

**Tên metric ở trên là nhóm tín hiệu cần tìm**, không cam kết Alibaba Cloud CloudMonitor/EventBridge cung cấp đúng từng tên hay từng chiều đo. Nếu thiếu, phát custom metrics từ relay/target và dùng audit/log/SDK requests.

### 37.3. Consumer business metrics

- Inbox duplicate no-op rate.
- Business processing p95/p99 latency.
- RDS transaction errors.
- Payment/inventory reconciliation failures.
- Target idempotency violation count.
- Event schema version unsupported.
- Per-aggregate version gap count.
- Last successfully processed event time/source cutoff.

**Một target invocation thành công chưa chắc customer workflow đã hoàn thành**. Đo business state ở consumer DB.

## 38. SLO của hệ thống xử lý sự kiện

Đặt SLO có mẫu số rõ.

Ví dụ:

1. 99,9% business events **đã commit outbox** được EventBridge chấp nhận trong 2 phút.
2. 99% `OrderPaid` được `loyalty-service` xử lý/chấp nhận hợp lệ trong 60 giây.
3. Không có event `BLOCKED` quá 15 phút mà không cảnh báo.
4. Không có business operation bị áp hai lần dù cùng event được deliver lại.
5. Độ trễ báo cáo analytics có contract riêng, không đồng nhất với loyalty latency.

**Đây là SLO minh họa nội bộ**, không phải SLA của Alibaba Cloud.

### 38.1. Mẫu số không nên bắt đầu từ event đã vào bus

Nếu outbox relay ngừng hoạt động, EventBridge không nhận event. Một dashboard chỉ đo “% target delivery success among events received by bus” có thể vẫn 100% nhưng nghiệp vụ mất toàn bộ event mới. Do đó business delivery SLO phải lấy mẫu số từ **RDS committed outbox events** hoặc một log nguồn tin cậy.

### 38.2. Latency breakdown

```text
t0 = RDS business+outbox committed
t1 = EventBridge accepted
t2 = target delivery attempt accepted
t3 = consumer DB effect committed

publish_lag = t1 - t0
route_lag   = t2 - t1
apply_lag   = t3 - t2
end_to_end  = t3 - t0
```

Không cộng p95 của các stage rồi gọi p95 end-to-end; percentile cần đo theo correlation event ID/transaction với timestamps thống nhất. NTP clock skew và delayed source time cũng phải được xét.

## 39. Dashboard cho on-call và platform owner

| Khu vực | Widget | Quyết định |
| --- | --- | --- |
| EventBridge API | Accepted/error/throttling rate | Bus/publisher có hoạt động không |
| Routing | Matched rule count theo source/type | Rule có match sai hay quá rộng |
| Delivery | Target success/failure/retries | Target nào đang lỗi |
| Outbox | Pending/oldest event, blocked count | Có events chưa từng tới bus không |
| Consumer | Processed/error/duplicate/version gap | Side effects có đúng không |
| Business | Order → loyalty/notification latency | Người dùng bị ảnh hưởng thế nào |
| Security | Failed auth, IAM/rule changes | Có misconfiguration hoặc abuse |
| Capacity | Publish QPS, target concurrency, DB IOPS | Cần rate limit/scale |
| Cost | Event count, match fan-out, retry ratio, downstream compute | Bill tăng vì đâu |
| DR | Last restored checkpoint, replay gap | Có thể khôi phục sau lỗi Region không |

### 39.1. Tags và dimensions

Nên có `environment`, `domain`, `bus`, `rule`, `target`, `event_type`, `error_class` ở mức cardinality có giới hạn. Không gắn `event_id`, `order_id` hoặc `email` vào metric labels của time series; lưu chi tiết đó trong logs/audit/traces có retention và permissions.

## 40. Logging, tracing và audit

Một log structure tối thiểu:

```json
{
  "timestampUtc": "2026-11-29T03:10:05Z",
  "service": "eventbridge-publisher",
  "environment": "production",
  "eventId": "b352e3d3-e097-45bd-847e-d8e197f5486d",
  "eventType": "com.shop.order.paid.v1",
  "source": "/commerce/order-service",
  "bus": "commerce-business-prod",
  "operation": "publish",
  "outcome": "accepted",
  "attempt": 2,
  "providerRequestId": "redacted-example-request-id",
  "correlationId": "trace-6fe24"
}
```

Đây là **log JSON do ứng dụng tự thiết kế**, không phải output mặc định EventBridge. Không log raw payment payload, AccessKeys, secrets hoặc PII.

### 40.1. Audit IAM và rule mutations

Theo tính năng Alibaba Cloud ActionTrail, DMS hoặc log dịch vụ hỗ trợ, kiểm tra thay đổi:

- Create/update/delete event bus.
- Create/update/enable/disable rule.
- Add/remove target.
- IAM role/policy/grant changes.
- Credential rotation và failed access.
- DLQ/replay/manual redrive activities.
- Region/endpoint or environment changes.

**Không mặc định ActionTrail lưu mọi event payload và mọi target invocation.** Event payload/log data plane có thể được thu bằng cơ chế khác, chịu giới hạn riêng và chi phí.

## 41. Runbook: publisher không gửi được EventBridge

### 41.1. Nhận diện

1. Lấy thời điểm UTC, bus/Region/instance, producer app version, RDS/outbox state.
2. Kiểm tra publish errors: `AccessDenied`, invalid event schema, quota/throttling, network/DNS/TLS, server unavailable.
3. Xác định tỷ lệ events từ RDS commit chưa được bus accept.
4. Xem pending count/oldest age/disk usage.
5. Kiểm tra mọi thay đổi IAM/endpoint/rule gần đây.
6. Phân biệt EventBridge API không nhận với EventBridge nhận nhưng rule/target không deliver.

### 41.2. Ổn định

- Với auth lỗi: khôi phục đúng role/credential, không cấp quyền root.
- Với quota: bounded retry/backoff và thảo luận tăng quota/capacity.
- Với invalid payload: chặn poison event và giữ audit/reprocess.
- Với outage: bảo vệ RDS khỏi backlog tăng không kiểm soát; áp admission control theo business SLA.
- Không sửa event ID khi retry và không phát event mới với business effect khác.
- Không cho outbox publisher bypass review rồi gửi tới public HTTP URL không được phê duyệt.

### 41.3. Khôi phục

1. Xác minh connection/rights trên **test event source** được phép.
2. Giảm retries/traffic để tránh thêm tải đột biến.
3. Drain backlog theo tốc độ phù hợp target.
4. Kiểm tra matching rules và consumer effects.
5. Tính end-to-end lag và kiểm tra không có missing committed event.
6. Lưu incident timeline, nguyên nhân, chi phí và corrective action.

## 42. Runbook: rule match sai hoặc không có target invocation

### 42.1. Case rule không match

1. Ghi event envelope thực (redact payload nhạy cảm).
2. So `type`/`source`/`subject` và các fields với rule pattern.
3. Kiểm tra schema version, numeric/string, missing/null và case sensitivity theo syntax.
4. Kiểm tra rule enabled, đúng bus và Region.
5. Dùng event synthetic positive/negative để xác định match.
6. Nếu thay rule, có review và rollback plan; không đổi mọi pattern sang wildcard trên production.

### 42.2. Case match nhưng target không chạy

1. Kiểm tra target connector identity/role và endpoint.
2. Check function/queue/HTTP target logs, errors và throttling.
3. Check retry/DLQ/backoff/retention theo product.
4. Kiểm tra content transformation, payload size và schema.
5. Có thể disable target sai cấu hình để tránh loop/overload, nhưng phải giữ đường phục hồi event nếu business quan trọng.
6. Replay có kiểm soát từ outbox/backup khi source có evidence, tránh duplicate side effects.

### 42.3. Event được accepted nhưng “mất tích”

Không kết luận dữ liệu đã biến mất chỉ vì target log không có. Có thể:

- Không match rule theo thiết kế.
- Rule disabled/được đổi sau thời điểm publish.
- Transformation lỗi.
- Target throttling và retry đang chờ.
- Target đã xử lý nhưng logs chưa đồng bộ.
- Consumer event ID dedup no-op.
- Retention/expiry theo service policy.

Cần điều tra **route decision, target result và business DB** theo cùng event ID.

## 43. Runbook: target retries, DLQ và poison events

1. Xác định target, rule, event type/schema version và failure code.
2. Phân biệt transient (timeout, 429, RDS failover) với permanent (unsupported schema, bad signature).
3. Kiểm tra retry count, next retry window, DLQ/failed delivery destination nếu supported.
4. Đánh giá payload có nhạy cảm không trước khi trích xuất để debug.
5. Tạo sửa lỗi trong staging với payload synthetic cùng schema.
6. Đưa target release/permission fix qua change control.
7. Redrive replay nhóm nhỏ, có dedup và đo business effect.
8. Với event cũ, kiểm tra last aggregate version/inbox retention.
9. Không replay tự động cả DLQ khi có side effects như payment/refund.
10. Ghi tổng số events restored, duplicates no-op, unresolved và remediation.

**DLQ không phải giải pháp lưu trữ vô hạn.** Nếu retention kết thúc, việc khôi phục dựa vào durable source (RDS outbox, event archive) mới có thể bảo vệ nghiệp vụ.

## 44. Runbook: event storm và vòng lặp routing

### 44.1. Dấu hiệu

- EventBridge inbound volume tăng bất thường so với committed business events.
- Rule match/target invocations tăng theo cấp số nhân.
- Một source/type lặp với cùng correlation ID/hop count.
- Function Compute concurrency và request billing tăng nhanh.
- RDS/queue bị overload dù traffic user không tăng.
- Thêm rules gần đây hoặc adapter republish same event.

### 44.2. Cách xử lý

1. Xác định bus/rule/target vòng lặp bằng logs/traces/config graph.
2. Tạm **disable rule/target liên quan** theo quyền change/incident đã duyệt.
3. Giới hạn producer rate và invocation concurrency, không dùng tài khoản root.
4. Kiểm tra những events chưa đến consumer và business effects đã thực hiện.
5. Sửa source/type/hopcount guard và test staging.
6. Bật lại từng phần với quota/alerts, không replay tràn ngập.
7. Đánh giá cost impact, billing anomalies và security blast radius.
8. Viết postmortem, thêm loop detection trong IaC review.

## 45. HA, RPO/RTO và Disaster Recovery

### 45.1. Những gì cần phục hồi

- RDS business rows và outbox events.
- EventBridge buses/rules/targets/schema configs.
- RAM roles, trust policies và secrets.
- Function Compute/SAE/ACK consumer code và runtime configs.
- Target databases/inbox/dedup state.
- Broker queues/DLQ/retention và archived event payload nếu có.
- Network routes, VPC endpoints và DNS.
- Dashboards, alerts và audit retention.

Nếu chỉ phục hồi EventBridge bus mà thiếu RDS/outbox, không có bằng chứng events nào đã commit. Nếu chỉ phục hồi RDS nhưng rule/target khác môi trường, có thể gửi nhầm sự kiện sang production/staging.

### 45.2. Cross-Region consistency

Một Region A có order committed và EventBridge accepted, trong khi DR Region B chỉ có RDS snapshot cũ. Sau failover, target B nhận event cho order chưa có trong RDS B, hoặc ngược lại RDS B có order mà EventBridge B không có event. Thiết kế logical cutoff, event IDs, outbox reconciliation và idempotent replay là bắt buộc.

**Multi-zone availability không tự bằng cross-Region zero-data-loss.** Không hứa RPO=0 nếu chưa có durability/replication architecture và test failure modes.

### 45.3. DR drill

1. Clone synthetic RDS/outbox state ở Region/staging lab khác được phép.
2. Tạo bus/rules/targets từ IaC đã review.
3. Khôi phục credential/trust policy/KMS phù hợp.
4. Publish từ checkpoint đã chọn, giữ event IDs ổn định.
5. Consumer inbox dedup.
6. So sánh business state và số events với source manifest.
7. Đo recovery time và data gap.
8. Cleanup lab resources và ghi chi phí thực.

## 46. Chi phí: một event có thể tạo nhiều lần tính phí

Ví dụ 1.000 `OrderPaid` events:

```text
1,000 source events accepted
 × 3 matching rules/targets
 = 3,000 potential target delivery operations

If 10% of deliveries are retried once:
  3,000 + 300 retry deliveries
  = 3,300 target attempts

Add:
  RDS outbox writes and polling
  Function Compute invocations/duration
  HTTP calls / queue messages
  SLS/ARMS logs and traces
  OSS archive bytes/requests
  cross-Zone/Region network if applicable
```

Đây là **mô hình khối lượng**, không phải hóa đơn EventBridge: cách tính billable event, matching, target invocation, retry, region/edition và free quotas phải đọc bảng giá hiện hành. EventBridge và Function Compute có thể có pricing model khác nhau.

### 46.1. Mẫu cost estimate

```text
Total event-driven platform cost ≈
  EventBridge event ingestion/routing charges (if billed)
+ EventBridge delivery/target charges (if billed)
+ Function Compute execution and requests
+ MQ/SMQ storage/message charges
+ RDS outbox/inbox storage + read/write IO
+ networking (where billable)
+ SLS/CloudMonitor/ARMS metrics and logs
+ archive/backup/DR resources
+ incident and operational overhead
```

### 46.2. Các nguyên nhân bill shock

- Một rule mới match **mọi** event.
- Một event bị fan-out 20 targets không cần thiết.
- Content transformation lỗi khiến delivery retry hàng loạt.
- Recursive routing loop.
- DLQ/replay không có rate limit.
- Function Compute target timeout/retry làm duration tăng.
- SLS logs chứa mọi payload, retention dài.
- Cross-region fan-out không được tính vào budget.
- Tạo bus per tenant quá nhiều so với quota/chi phí quản lý.

### 46.3. Guardrails

- Budget owner, quota/rate limit, alarms theo event volume và target errors.
- Labels low-cardinality để phân bổ chi phí theo domain/owner.
- Concurrency caps tại target, bulkhead/circuit breaker.
- Giới hạn retries và backfill/replay được phê duyệt.
- Event schema tối thiểu, payload limit, không gửi object lớn trực tiếp.
- Có runbook dừng rule gây loop.
- Kiểm tra giá và quota của **mọi dịch vụ downstream**, không chỉ EventBridge.

## 47. Capacity sizing: fan-out và downstream bottleneck

Giả sử:

```text
OrderPaid ingress:         500 events/second
Matching targets:         3 per event
Target invocations:       ~1,500 per second
Notification capacity:    700 per second
Loyalty capacity:         300 per second
Analytics capacity:       2,000 per second
```

Ở lưu lượng này, **loyalty** không theo kịp (`300 < 500`) nếu mỗi event cần một effect; backlog/retries/throttling tăng tùy integration. Dù EventBridge có thể route 500 events/s, business SLO loyalty vẫn không đạt.

### 47.1. Nâng capacity ở đâu?

- Nếu publisher/outbox chậm: scale relay hoặc tối ưu DB index/poll, kiểm tra EventBridge quota.
- Nếu rule/target throttled: kiểm tra connector limits, target concurrency và retry policy.
- Nếu consumer DB nghẽn: tối ưu transactions, indexes, sharding hoặc admission control.
- Nếu Function Compute cold starts làm latency tăng: đánh giá runtime/instance/concurrency options theo product support.
- Nếu hot aggregate cần ordering: thêm replicas có thể không tăng throughput vì phải xử lý serial theo key.
- Nếu payload lớn: dùng OSS object reference có quyền hạn/TTL và kiểm chứng integrity, không gửi hàng MB event body vô điều kiện.

### 47.2. Đặt bulkhead theo target

Analytics xử lý chậm không nên làm notification hoặc inventory bị kẹt nếu routing/integration hỗ trợ isolation. Tách consumer groups/queues/targets/resource quotas khi phù hợp, không gom mọi business action vào một function đơn nhiệm với một lỗi làm chết cả fan-out.

## 48. Lab 1 — Tạo custom event bus và rule lọc OrderPaid

**Phạm vi:** chỉ staging/lab, tài khoản Alibaba Cloud có quyền EventBridge và target được cấp phép. Không dùng production bus, customer data thật hoặc credentials chia sẻ trong code.

### 48.1. Kịch bản

1. Chọn Region/edition có custom bus, custom source và target được hỗ trợ.
2. Tạo bus `commerce-business-lab` và source `/commerce/order-service-lab` theo naming rules sản phẩm.
3. Tạo Function Compute handler lab hoặc target giả có cơ chế log được phê duyệt.
4. Tạo rule chỉ nhận `com.shop.order.paid.v1` từ nguồn lab.
5. Test `OrderCreated` và `OrderPaid` synthetic.
6. Xác minh chỉ event match đúng đi tới target.
7. Kiểm tra IAM: identity không có quyền publish phải bị từ chối.
8. Ghi event ID, source/type, bus/rule/target, thời điểm và kết quả delivery.
9. Kiểm tra negative test với source không hợp lệ.
10. Dọn rule/target/bus test và Function Compute/logs theo chính sách.

### 48.2. Mẫu dữ liệu

```json
{
  "specversion": "1.0",
  "id": "d3ed818c-3572-4404-bba8-2e27c599e97f",
  "source": "/commerce/order-service-lab",
  "type": "com.shop.order.paid.v1",
  "subject": "orders/test-001",
  "time": "2026-11-29T03:15:00Z",
  "datacontenttype": "application/json",
  "data": {
    "orderId": "test-001",
    "totalAmount": "100000.00",
    "currency": "VND"
  }
}
```

Đây là CloudEvents JSON sample. Để gửi bằng EventBridge, **chuyển theo đúng request format/SDK chính thức** và nguồn được đăng ký. Không gửi JSON này tới URL tùy ý với giả định EventBridge API tự nhận.

### 48.3. Bằng chứng nộp

- Sơ đồ bus/source/rule/target.
- Pattern thực đã xác minh trên EventBridge edition.
- Event mẫu match và không match.
- Delivery log/metric có source/target rõ ràng.
- Positive và negative IAM authorization tests.
- Không còn tài nguyên lab tính phí sau cleanup.

## 49. Lab 2 — Fan-out đến hai targets độc lập

**Mục tiêu:** kiểm chứng một event có thể kích hoạt hai chức năng, đồng thời một target lỗi không làm tự động rollback business transaction.

1. Dùng bus đã tạo hoặc bus lab riêng được phép.
2. Cấu hình rule/targets theo khả năng EventBridge: target A log/order notification, target B aggregate metrics.
3. Gửi `OrderPaid` synthetic có stable event ID.
4. Kiểm tra cả A và B nhận đúng contract.
5. Mô phỏng target A tạm unavailable trong lab.
6. Quan sát EventBridge delivery/retry theo product policy, target B vẫn có thể thành công nếu routing hỗ trợ tách biệt.
7. Khôi phục A và kiểm tra duplicate delivery/inbox.
8. Thay schema thêm field optional, kiểm chứng không làm rule B mất match.
9. Đo target invocations/attempts và tính khối lượng fan-out.
10. Dọn test resources.

**Nếu EventBridge edition chỉ cho phép một target trên mỗi rule**, tạo hai rules độc lập theo capabilities thực thay vì giả định target array luôn được hỗ trợ.

## 50. Lab 3 — Transactional outbox với RDS và Spring Boot

**Mục tiêu:** chứng minh DB commit và event intent atomically persisted, dù EventBridge unavailable.

### 50.1. Setup

- RDS MySQL lab, schema `orders` và `event_outbox`.
- Spring Boot với một DataSource/transaction manager.
- Một `DomainEventPublisher` fake hoặc EventBridge lab adapter.
- Synthetic events, không chứa PII.

### 50.2. Test cases

| Case | Kỳ vọng |
| --- | --- |
| Business row commit + outbox insert | Cả hai tồn tại |
| Outbox insert fail | Business row rollback |
| App crash sau DB commit | Outbox `NEW` còn |
| EventBridge unavailable | API policy có thể vẫn commit; outbox backlog tăng |
| EventBridge accepted nhưng relay crash | Retry stable ID, có thể duplicate |
| Relay mark published trước accepted | Không được phép |
| Target consumer receive duplicate | Inbox local transaction no-op |
| DDL/schema mismatch trong payload | `BLOCKED` + alert/reconciliation |
| Outbox disk gần đầy | Backpressure/capacity plan, không xóa event chưa publish |

### 50.3. DDL kiểm tra

```sql
SELECT state, COUNT(*) AS event_count
FROM event_outbox
GROUP BY state;

SELECT event_id, event_type, attempts, created_at_utc
FROM event_outbox
WHERE state IN ('NEW', 'RETRY')
ORDER BY created_at_utc
LIMIT 100;
```

Các rows `RETRY` cần một worker scheduler thật sự chọn lại theo `next_attempt_at_utc`. Đừng có code chuyển `state='RETRY'` nhưng query relay chỉ đọc `state='NEW'`: event sẽ bị bỏ quên dù chưa hết retention.

## 51. Lab 4 — Retry/DLQ và idempotency của target

**Môi trường lab chỉ dùng test data.**

1. Tạo event `InvoiceRequested` synthetic với `eventId` ổn định.
2. Function Compute/consumer đọc event và ghi `event_inbox` + business row trong một RDS transaction.
3. Gửi cùng event hai lần; kiểm tra business effect chỉ commit một lần.
4. Giả lập consumer crash sau DB commit trước ACK; bus/adapter có thể retry.
5. Kiểm tra duplicate no-op và success response.
6. Gửi payload sai schema/unsupported version; ghi error code.
7. Nếu target integration hỗ trợ DLQ, thử chuyển message tới dead-letter path theo policy được cấp.
8. Sửa adapter và replay event có idempotency.
9. Kiểm tra inbox retention đủ cho replay horizon.
10. Không tạo duplicate invoice/order dù event giao lại.

### 51.1. Kết quả cần quan sát

```text
event_id             d3ed...e97f
delivery_attempts    >= 2
inbox_rows           1
invoice_rows         1
business_effect      once
final_status         accepted/processed
```

Không coi một log “duplicate skipped” đủ bằng chứng; đối chiếu DB state và unique constraints sau integration test.

## 52. Lab 5 — Quan sát SLO và tính chi phí giả định

### 52.1. Dataset giả

```text
Committed outbox events:          10,000
EventBridge accepted within 2m:    9,970
Consumer processed within 1m:      9,900
Average matching targets:          3
Retry rate per target attempt:      8% (simplified)
```

Yêu cầu:

1. Tính publish SLI = 9.970/10.000 = **99,7%**.
2. Tính consumer SLI = 9.900/10.000 = **99%**, với giả định mỗi event cần consumer này và cùng cutoff.
3. Với trung bình 3 targets, có khoảng **30.000 baseline deliveries**.
4. Nếu 8% baseline target attempts được retry đúng một lần, **2.400 extra attempts**, tổng **32.400**.
5. Nếu có recursive rule tăng 10 lần, tính lại volume và nhận diện nguy cơ bill shock.
6. Tạo dashboard biểu diễn outbox lag, match rate, retries, target errors và business processing latency.
7. Đề xuất alert trước khi outbox oldest age vượt 2 phút.
8. Viết plan capacity/backpressure khi một target chỉ xử lý 70% inbound events.
9. Phân biệt số phép tính giả định với bảng giá Alibaba Cloud thực.
10. Kết luận SLO nào đạt/chưa đạt dựa ngưỡng tự chọn được business owner chấp thuận.

### 52.2. Không lấy accepted count làm đầy đủ dữ liệu

Nếu 30 events đã commit outbox không được bus accept, dashboard EventBridge có thể không nhìn thấy 30 events đó. Phải lấy denominator từ nguồn RDS/outbox, không chỉ logs đã accept của bus.

## 53. Lab 6 — Cross-service workflow và event loop protection

Một workflow giả:

```text
OrderPaid -> EventBridge
  -> Invoice Function -> InvoiceGenerated
  -> Loyalty Function -> LoyaltyPointsAwarded
  -> Analytics Function -> DailyMetricsUpdated
```

Bài tập:

1. Xác định event types và sources khác nhau cho từng step.
2. Thiết kế rules chỉ match exact source/type, tránh self-trigger.
3. Vẽ graph và xác định nơi nào có thể xảy ra cycle.
4. Thêm hop count/causation ID do app enforce.
5. Mô phỏng Function phát nhầm `OrderPaid` lần nữa.
6. Dùng quota/rate limit và rule disable để chặn loop trong lab.
7. Test duplicates/out-of-order cùng aggregate.
8. Thiết kế compensation nếu tạo invoice thành công nhưng loyalty fail.
9. Đo time-to-recover và cost của retries.
10. Viết runbook và cleanup resources.

Đối với bước cần workflow state/timeout/human approvals, cân nhắc orchestrator thực thụ thay vì cố lập trình tất cả bằng event rules.

## 54. Ma trận nghiệm thu hệ thống event bus

| Hạng mục | Bằng chứng |
| --- | --- |
| Kiến trúc | Source/bus/rules/targets có owner và phạm vi rõ |
| Contract | CloudEvents/envelope + schema version + business semantics |
| Publisher correctness | RDS+outbox commit atomically nếu dùng mô hình này |
| Routing | Positive/negative tests cho type/source/fields |
| Fan-out | Targets nhận event độc lập theo thiết kế |
| IAM | Publisher/target roles least privilege, negative access tests |
| Idempotency | Stable IDs + target inbox + business key |
| Ordering | Có policy theo aggregate, out-of-order test |
| Retry/DLQ | Sửa lỗi transient/permanent và replay có kiểm soát |
| Availability | Outbox backlog/oldest age được giám sát |
| Business SLO | Denominator từ committed events, đo consumer effect |
| Schema evolution | Producer/consumers/rules compatibility tests |
| Security | No secrets/PII leak, source trust và auth |
| Multi-tenant | Không rò sự kiện giữa tenants |
| Observability | Correlation ID, provider request IDs, logs/traces |
| Cost | Fan-out, retries, compute, networking, logs và archive |
| DR | Restore bus/IAM/RDS/outbox/target inbox, replay/reconcile |
| Change control | Rule/target/IAM diffs có review và rollback |
| Cleanup | Xóa đúng tài nguyên lab sau thử |

## 55. Production checklist

- [ ] Xác nhận Alibaba Cloud EventBridge edition/Region và capabilities thực tế.
- [ ] Phân biệt event bus, event stream, message queue và workflow engine.
- [ ] Mỗi bus có owner, environment, classification và budget.
- [ ] Custom source/publisher identity được giới hạn quyền.
- [ ] Default/system event bus không bị dùng như custom business bus nếu không đúng capability.
- [ ] Bus/rule/target/IAM được version hóa và review theo IaC hoặc change control.
- [ ] Rules có filter rõ source/type, test positive/negative.
- [ ] Không dùng pattern `all events` khi không thật sự cần.
- [ ] Content transformation có schema/version tests và PII review.
- [ ] Có guard chống loop/recursive routing.
- [ ] Event IDs ổn định, không đổi sau retry.
- [ ] Contract gồm event type, source, subject, occurred_at_utc, schema version, payload tối thiểu.
- [ ] Có compatibility/deprecation policy cho schema và replay cũ.
- [ ] RDS write/event publish dual-write problem đã được giải quyết hoặc chấp nhận rủi ro rõ.
- [ ] Nếu dùng outbox: business state + event row cùng một local DB transaction.
- [ ] Relay mark published chỉ sau API acceptance được xác nhận.
- [ ] Relay xử lý partial batch failures/ambiguous timeouts, retries và lease expiry.
- [ ] Target consumer có inbox hoặc idempotency phù hợp side effects.
- [ ] Payment/inventory có business operation key và reconciliation ngoài event ID.
- [ ] Không giả định global event ordering/FIFO.
- [ ] Có chính sách xử lý out-of-order/version gaps.
- [ ] ACK target sau durable effect theo connector contract.
- [ ] Kiểm tra retry/DLQ/retention theo target type/edition thực.
- [ ] Có quarantine và manual replay workflow cho poison events.
- [ ] HTTP target có authentication/signature và authorization.
- [ ] RAM publisher, invoke role, target runtime role tách quyền và least privilege.
- [ ] VPC/private connectivity/TLS/KMS được xem xét theo supported options.
- [ ] Không phát secrets, card details hoặc PII không cần thiết.
- [ ] Tenant boundaries được kiểm tra ở consumer, không tin tenant field đơn độc.
- [ ] EventBridge accepted events được đối chiếu với RDS committed outbox count.
- [ ] Metrics matched/unmatched, target failures, retries, oldest age, SLO và cost được theo dõi.
- [ ] Metrics không gắn high-cardinality event IDs hoặc email làm labels.
- [ ] Có alerts auth/quota/loop/DLQ/broker outage/backlog.
- [ ] Bus/rules/targets/credentials/consumer state có backup/DR runbook.
- [ ] Business RPO/RTO không bị suy từ cloud provider HA mặc định.
- [ ] Cost model tính fan-out và downstream, không chỉ số events gốc.
- [ ] Có guardrails chống event storm và replay không giới hạn.
- [ ] Đã test staging source→rule→target→durable business effect.
- [ ] Đã test producer crash, relay crash, target retry và idempotent no-op.
- [ ] Đã test misconfigured rule, schema mismatch và target permission denied.
- [ ] Có on-call owner, change ticket và postmortem process.
- [ ] Lab resources không dùng đến đã được cleanup.

## 56. Câu hỏi ôn tập

1. Event bus giải quyết coupling giữa các microservices như thế nào?
2. Event khác command và request/response ở điểm nào?
3. Vì sao không nên phát `OrderPaid` trước khi payment commit?
4. Vai trò khác nhau của EventBridge, RocketMQ, Function Compute, Serverless Workflow và RDS?
5. Event bus và event stream có cùng semantics về retention/offset không?
6. Vì sao một custom bus không nên gộp tất cả dữ liệu PII của mọi team?
7. CloudEvents yêu cầu những context attributes nào?
8. `id` khác `subject` và `correlationid` thế nào?
9. `time` là business event time hay delivery time?
10. Tại sao nên dùng UTC và `ZoneId`?
11. Event contract cần owner, schema version và semantics gì?
12. Vì sao event schema evolution có thể làm rule không match nữa?
13. Rule pattern khác business authorization thế nào?
14. Khi nào numeric filter có thể match sai?
15. Fan-out có biến các target thành một distributed transaction không?
16. Vì sao một target HTTP trả 200 không chứng minh side effect đã commit?
17. Khi nào dùng content transformation thay Function Compute adapter?
18. Vì sao `@Transactional` không bao trùm EventBridge API?
19. Outbox bảo đảm atomicity ở ranh giới nào?
20. Relay crash sau EventBridge accepted có thể dẫn đến điều gì?
21. Vì sao event ID phải ổn định qua retry?
22. Consumer inbox cần transaction nào?
23. Inbox đủ bảo vệ payment external API chưa?
24. Vì sao event bus không mặc định bảo đảm global ordering?
25. Aggregate version giải quyết vấn đề nào và không giải quyết vấn đề nào?
26. Event routing loop có dấu hiệu và hậu quả chi phí gì?
27. Tại sao `tenantid` trong event không phải là authorization proof?
28. Cần những quyền RAM nào trên ba đường publisher/bus/target?
29. Vì sao HTTP target có thể bị gọi bypass EventBridge?
30. Khi nào nên dùng OSS object reference thay vì phát full object?
31. Tại sao metrics ở event bus có thể vẫn bình thường khi outbox relay bị dừng và sự kiện mới chưa tới bus?
32. Delivery ACK và business processing success khác nhau như thế nào?
33. Làm sao đo business SLO nếu 30 events chưa từng vào bus?
34. Quota/throttling của Function Compute làm fan-out bị ảnh hưởng ra sao?
35. Vì sao cần DLQ/replay có operator approval với payment events?
36. Outbox/inbox/target queue retention phải liên quan nhau như thế nào?
37. Nếu Region outage, bus được dựng lại nhưng RDS snapshot cũ thì phải làm gì?
38. Tại sao cost tăng hơn ba lần khi ba targets và retry rate cao?
39. Khi nào tách buses theo domain và khi nào dùng shared bus?
40. Tiêu chí nào đủ để kết luận EventBridge architecture sẵn sàng production?

## 57. Đồ án tổng hợp: event bus cho nền tảng bán hàng

**Bối cảnh:** `order-service` (Spring Boot trên SAE/ACK/ECS) ghi RDS MySQL. Sau khi order đã PAID, cần kích hoạt thông báo, loyalty, hóa đơn và analytics. Hệ thống dùng Alibaba Cloud EventBridge custom event bus, Function Compute và message queue/Serverless Workflow **khi phiên bản/Region hỗ trợ**. Dữ liệu phân tích cuối cùng có thể về OSS, tích hợp các lớp data governance theo module.

### 57.1. Yêu cầu đầu ra

1. Vẽ kiến trúc nguồn → outbox → relay → bus → rules/targets.
2. Giải thích lý do chọn EventBridge thay direct synchronous API calls.
3. So sánh bus với RocketMQ/SMQ và workflow coordinator.
4. Định nghĩa JSON CloudEvents `OrderPaid` và schema version.
5. Xây contract gồm owner, source, business semantics, PII classification.
6. Đề xuất bus naming theo môi trường/domain và account.
7. Tạo rule chỉ match order paid từ source hợp lệ.
8. Thiết kế fan-out tới notification, loyalty và analytics; xác minh supported targets.
9. Dùng Spring Boot RDS transaction + outbox có event ID ổn định.
10. Viết publisher adapter outline qua SDK chính thức, có retry/partial failure.
11. Thiết kế target consumer inbox và external payment idempotency.
12. Mô tả cách ngăn order version cũ ghi đè order mới.
13. Thiết kế event schema evolution v1 → v2 an toàn.
14. Viết IAM matrix cho producer, EventBridge invoke role và targets.
15. Thiết kế HTTP callback auth nếu có external endpoint.
16. Xác định logging/trace fields và dashboard SLO end-to-end.
17. Dự toán event volume, fan-out attempts, retries, Function Compute duration và RDS costs.
18. Thử một misconfigured rule có thể gây loop và nêu remediation.
19. Xây retry/DLQ/replay runbook với không trừ loyalty hai lần.
20. Thiết kế DR/reconciliation nếu EventBridge Region và RDS bị hỏng.
21. Có staging integration tests positive/negative/race/crash.
22. Cung cấp production checklist và change approval evidence.

### 57.2. Tiêu chí đánh giá

| Năng lực | Đạt khi |
| --- | --- |
| Decoupling | Producer không hardcode danh sách downstream endpoints |
| Contract | Envelope/schema version rõ, business semantics chính xác |
| Reliability | Không thiếu ý định phát event sau RDS commit do crash |
| Routing | Rules match đúng và không phát nhầm type/source |
| Idempotency | Duplicate delivery không tạo duplicate business effect |
| Security | RAM/target credentials hạn chế; no PII leak |
| Observability | End-to-end SLI đo từ RDS commit tới consumer DB |
| Cost | Có fan-out, retry và downstream compute estimate |
| Operations | Có runbook/alerts, owner và DR recovery plan |
| Verification | Có test failure/rollback và readback metadata/resource state |

**Chứng minh quan trọng:** nếu producer crash sau RDS commit trước EventBridge API call, outbox row còn và relay có thể phát lại. Nếu relay crash sau acceptance, event có thể xuất hiện hai lần; consumer inbox và business key ngăn effect trùng.

## 58. Tài liệu chính thức cần đối chiếu

Trước khi triển khai thật trên Alibaba Cloud, đọc tài liệu đúng **product, edition, Region, API/SDK version và pricing model**:

- **Alibaba Cloud EventBridge — Overview / Event Buses:** mô hình event bus, custom/default buses, event sources, supported features và hạn mức.
- **Alibaba Cloud EventBridge — Event Rules / Event Patterns:** cú pháp match, supported operators, filtering semantics, rule/target limits và examples.
- **Alibaba Cloud EventBridge — Event Targets / Content Transformation:** target connectors được hỗ trợ, quyền invoke, payload mappings, retries, dead-letter/failure handling, quotas.
- **Alibaba Cloud EventBridge — Event Streams:** phân biệt event streams và event buses, connector versions, data delivery semantics.
- **Alibaba Cloud EventBridge — OpenAPI / SDK:** tạo bus/source/rule/target, phát events, request/response formats, partial errors và auth.
- **Alibaba Cloud EventBridge — Monitoring / Tracing / Billing:** metrics, quotas, logs, audit, usage units và bảng giá theo Region.
- **Alibaba Cloud Function Compute / Serverless Workflow / API Gateway:** invocation/auth/concurrency/retry/timeouts/billing và workflow orchestration semantics.
- **Alibaba Cloud Cloud Message Queue for Apache RocketMQ / SMQ / Kafka:** delivery/ordering/consumer groups, retry/DLQ, retention và endpoint limitations.
- **Alibaba Cloud ApsaraDB RDS for MySQL/PostgreSQL:** transactions, outbox schema, read replica lag, backups/PITR và locks.
- **Alibaba Cloud RAM/VPC/KMS/ActionTrail/CloudMonitor/SLS/ARMS:** least privilege, encryption, audit, metrics, alerts và tracing.
- **CloudEvents Specification 1.0:** required context attributes, JSON event format, extensions và semantic rules.
- **Spring Framework / Spring Boot / JDBC:** `@Transactional` boundaries, proxy behavior, DataSource/transaction managers, scheduling, idempotent DB effects.
- **Microservices patterns — Transactional Outbox / Idempotent Consumer / Saga:** consistency, duplicate delivery, replay và compensating actions.

**Nguyên tắc cuối cùng:** **EventBridge giúp định tuyến sự kiện theo source, type, rules và targets — nó không tự bảo đảm giao dịch xuyên RDS và downstream, không tự bảo đảm exactly-once, ordering hoặc giữ sự kiện vĩnh viễn.** Hãy bắt đầu từ một event contract rõ, bus ownership và permissions; dùng outbox khi cần bảo vệ sự kiện sau DB commit, idempotent consumers cho duplicate delivery, quan sát từ nguồn tới business effect, thử các failure windows và kiểm soát fan-out/retry costs trước khi phục vụ production.


