# Thiết kế topic, queue, consumer group và subscription trên Alibaba Cloud

## 1. Bài toán: một đơn hàng, nhiều dịch vụ cần phản ứng khác nhau

Ứng dụng Orders xây dựng trên Spring Boot, ECS/ACK, RDS/PolarDB và OSS cần xử lý những bước không nhất thiết phải thực hiện đồng bộ trong HTTP request: xác nhận thanh toán, giữ hàng, gửi email, cập nhật điểm thưởng, đồng bộ dữ liệu phân tích và phát thông báo vận chuyển. Nếu API checkout gọi trực tiếp từng service, một service gửi email chậm có thể kéo dài p95 latency, còn một lỗi tạm thời ở hệ thống báo cáo có thể làm ảnh hưởng đặt hàng.

**Message queue và event-driven messaging** tách thời điểm phát sinh nghiệp vụ khỏi thời điểm xử lý downstream. Producer gửi một message/event vào hạ tầng trung gian; consumers nhận và xử lý độc lập theo hợp đồng. Tuy nhiên **topic, queue, consumer group và subscription** không phải bốn tên gọi của cùng một thứ: chọn sai có thể gây mất sự kiện với một số consumers, xử lý trùng, sai thứ tự, backlog kéo dài, hoặc tăng chi phí.

Trong chương **Nhắn tin và xử lý sự kiện** của module **CLOUD_PROVIDERS_ALIBABA**, bài này dùng **ApsaraMQ for RocketMQ 5.x** làm trục chính để học consumer groups và subscriptions, sau đó so sánh với **Simple Message Queue (SMQ, formerly MNS)**, **ApsaraMQ for Kafka** và **EventBridge**. Các ví dụ liên hệ RDS/PolarDB (transaction/outbox), ACK/ECI/Function Compute (consumers), OSS (payload lớn), RAM/VPC, giám sát và FinOps. Không mặc định mọi chức năng của một sản phẩm có trong sản phẩm còn lại.

### 1.1. Mục tiêu học tập

Sau bài này, học viên có thể:

1. Giải thích đúng vai trò của **producer, topic, queue, partition, consumer, consumer group, subscription, message key, tag và message group**.
2. Thiết kế **work queue** để scale workers và **pub/sub** để fan-out sang nhiều nhóm nghiệp vụ độc lập.
3. Chọn giữa RocketMQ 5.x, SMQ/MNS, EventBridge và Kafka theo retention, ordering, replay, kết nối, vận hành và chi phí.
4. Định nghĩa **topic boundaries** dựa trên bounded context, message type, throughput, retention và ownership; không tạo topic cho từng đơn hàng.
5. Thiết kế **consumer groups** ổn định, tránh dùng chung group giữa email, inventory và analytics.
6. Cấu hình subscription **TAG/SQL92**, hiểu sự khác biệt giữa lọc ở broker, routing bằng EventBridge rules và subscription của SMQ.
7. Chọn **concurrent vs FIFO ordering** theo entity, xử lý message group hot và khả năng mở rộng.
8. Thiết kế ACK/commit, retry, visibility timeout, DLQ, idempotency và transactional outbox an toàn.
9. Đo backlog, consumer lag, oldest message age, throughput, end-to-end latency và xử lý re-drive có kiểm soát.
10. Xây bài lab với ít nhất hai consumer groups độc lập, kiểm tra fan-out, scale-out, filter consistency và fault injection.

**Nguyên tắc lõi:** *Một message có thể được giao nhiều lần, đến muộn hoặc bị xử lý lại sau lỗi.* Đúng nghiệp vụ đến từ **contract, consumer idempotency, transaction boundaries và quan sát**, không phải từ tên `queue` hoặc tuyên bố “exactly once” không có phạm vi.

## 2. Từ điển thực thể: phân biệt trước khi thiết kế

| Thực thể | Vai trò | Ví dụ Orders | Không nhầm với |
| --- | --- | --- | --- |
| **Producer** | Thành phần tạo và gửi message | `order-service` phát `OrderPaid` | Nơi lưu message |
| **Topic** | Phân loại/địa chỉ publish trong broker, có message type theo sản phẩm | `orders_domain_events_v1` | Một DB table hoặc một consumer |
| **Message** | Một event/command và metadata | `OrderPaid(orderId=1001)` | Transaction DB tự động |
| **Queue** | Đơn vị chứa/phân phối message hoặc hàng đợi công việc | Queue nội bộ của RocketMQ topic; SMQ queue độc lập | Một consumer group |
| **Partition** | Phân vùng log/ordering/concurrency trong Kafka | Kafka partition theo `orderId` | Một RocketMQ 5.x queue do user tự đặt |
| **Consumer** | Process/thread/client nhận và xử lý | Một Pod `email-worker` | Consumer group logic |
| **Consumer group** | Tập consumers chia nhau message và trạng thái tiến độ | `cg_email_notify_v1` có 3 Pods | Topic, tenant hoặc subscription riêng lẻ |
| **Subscription** | Topic + filter/route cho nhóm hoặc endpoint | `cg_inventory` subscribe `OrderPaid` | Producer publish |
| **Message key** | ID giúp tra cứu/dedup/partitioning tùy engine | `orderId=1001`, `eventId` | Unique key enforced bởi broker |
| **Message group / sharding key** | Đơn vị thứ tự FIFO theo business entity | `orderId=1001` | Consumer group |
| **Retry/DLQ** | Đường xử lý message thất bại | Thử lại email rồi chuyển DLQ | Transaction rollback của DB |
| **Offset/ack/receipt** | Tiến độ tiêu thụ theo protocol | Kafka committed offset, RocketMQ ack, SMQ ReceiptHandle | Message ID của nghiệp vụ |

**Tên `MessageGroup` trong RocketMQ FIFO không phải `ConsumerGroup`.** MessageGroup giữ thứ tự *theo một chuỗi sự kiện*; ConsumerGroup quyết định *dịch vụ nào được nhận và chia tải*. Nếu gán một MessageGroup cố định cho mọi đơn hàng, vô tình tạo nút cổ chai tuần tự.

### 2.1. Domain event khác command

**Event** mô tả điều đã xảy ra: `OrderPaid`, `ShipmentCreated`. Một event có thể được nhiều hệ thống dùng độc lập. **Command** yêu cầu một hành động: `GenerateInvoice`, `SendEmail`. Command thường có owner/consumer đích rõ, tránh nhiều group cùng thực hiện một side effect không mong muốn.

Ví dụ `OrderPaid` có thể dẫn tới inventory reservation, loyalty update, analytics và notification; mỗi domain có consumer group khác nhau. Ngược lại `ChargeCustomer` không nên broadcast cho năm consumers cùng gọi cổng thanh toán.

## 3. Hai mô hình chính: competing consumers và publish/subscribe

### 3.1. Work queue: nhiều workers chia một tập công việc

```mermaid
flowchart LR
    API["Image API"] --> Q["SMQ queue: image_resize_jobs"]
    Q --> C1["Worker A"]
    Q --> C2["Worker B"]
    Q --> C3["Worker C"]
    C1 --> OSS["Output in OSS"]
    C2 --> OSS
    C3 --> OSS
```

Trong queue model của **SMQ/MNS**, một message được một worker nhận để xử lý tại một thời điểm; message tạm **invisible** trong visibility timeout. Nếu worker xử lý xong phải **DeleteMessage theo ReceiptHandle**; nếu crash hoặc timeout trước delete, message có thể quay lại queue để worker khác nhận. **At-least-once** vẫn cho phép duplicate delivery, nên workers phải idempotent.

Work queue hợp với job nén ảnh, tạo PDF, chạy batch hoặc xử lý yêu cầu có một owner. Tăng số workers tăng capacity nếu queue/broker, OSS, RDS và downstream đủ sức; không đảm bảo mỗi worker có một message riêng 100% thời gian.

### 3.2. Publish/subscribe: mỗi nghiệp vụ nhận bản logic riêng

```mermaid
flowchart LR
    P["Order Service"] --> T["RocketMQ topic: orders_domain_events_v1"]
    T --> G1["Group: cg_inventory_v1"]
    T --> G2["Group: cg_email_v1"]
    T --> G3["Group: cg_loyalty_v1"]
    G1 --> A["Inventory workers A/B"]
    G2 --> B["Email workers A/B/C"]
    G3 --> C["Loyalty worker"]
```

Trong **RocketMQ CLUSTERING**, các consumers **trong cùng group** chia tập messages đã subscribe; các **group khác nhau** theo dõi tiến độ độc lập và đều có thể nhận cùng một event. Tăng từ một lên ba email Pods trong **cùng group** không gửi ba emails; nó chia tải. Tạo **ba group email khác nhau** có thể khiến cả ba nhóm đều gửi email nếu cùng logic, gây side effect trùng nghiệp vụ.

### 3.3. Chọn theo nhu cầu

| Câu hỏi | Nếu có | Thiết kế |
| --- | --- | --- |
| Một job chỉ cần một processor tại một thời điểm? | Có | SMQ queue hoặc một RocketMQ consumer group |
| Một event cần nhiều hệ thống xử lý độc lập? | Có | Topic + mỗi domain một group hoặc nhiều SMQ subscriptions |
| Cần routing theo pattern source/type/subject? | Có | EventBridge event bus/rules/targets |
| Cần lưu log events dài, replay offsets và Kafka ecosystem? | Có | ApsaraMQ for Kafka theo partition/retention |
| Cần thứ tự theo order ID? | Có | RocketMQ FIFO MessageGroup hoặc SMQ FIFO MessageGroupId |
| Cần một global order mọi events? | Hiếm | Đánh giá cost/throughput, serial bottleneck và failure blocking |

**Không chọn một topic cho mỗi user, mỗi order hay mỗi task** trừ khi chính sản phẩm/feature cho phép một mô hình lightweight phù hợp và đã có quota/cleanup. Với số lượng entity lớn, dùng key/message group để phân luồng trong topic chung.

## 4. Alibaba Cloud có nhiều loại topic và queue, không phải một API duy nhất

| Dịch vụ | Topic | Queue / đơn vị song song | Group/subscription | Hợp với |
| --- | --- | --- | --- | --- |
| **ApsaraMQ for RocketMQ 5.x** | Top-level message category, gắn message type | Các queues nội bộ do dịch vụ quản lý trong 5.x | Consumer group + topic/filter subscription | Microservice events, FIFO/order, delay, transaction |
| **Simple Message Queue (SMQ, formerly MNS)** | Topic model để fan-out | Queue model là tài nguyên riêng, pull+visibility | Topic subscriptions tới Queue/HTTP endpoint | Work queue đơn giản, fan-out service-to-service |
| **ApsaraMQ for Kafka** | Append log topic | **Partitions** cấu hình/sizing theo edition | Consumer groups với offsets per partition | Stream/log pipelines, replay và Kafka clients |
| **EventBridge** | Event bus, không dùng RocketMQ topic semantics | Routing qua event rules/targets/event streams | Rule pattern + targets | SaaS/cloud events, integration và event routing |

Một số tên Alibaba Cloud từng xuất hiện dưới tên **MNS**, **Simple Message Queue**, hoặc **Lightweight Message Queue** trong documentation/UI theo thời điểm. Dùng tên sản phẩm/Console cụ thể trong runbook, không suy ra chúng chia sẻ SDK, visibility hay retry policy.

### 4.1. Vì sao tập trung RocketMQ 5.x?

RocketMQ 5.x có khái niệm rõ về **Topic**, **MessageQueue**, **ConsumerGroup**, **Subscription**, **message type** và retry. Trong bản Alibaba Cloud 5.x, tạo topic bằng Console/API và **không bật auto-create topic**; đồng thời **số queues của một topic do dịch vụ tự phân bổ**, không tự cấu hình/thay đổi bằng thao tác Console như một số ví dụ RocketMQ OSS/4.x. Đừng copy tài liệu 4.x rồi cố chỉnh queue count trên bản 5.x.

### 4.2. Các hướng triển khai không thể tự hoán đổi

- **RocketMQ ConsumerGroup** có server-side consumption state, filters và retry policy theo group, không tương đương tên **SMQ queue**.
- **SMQ topic subscription** gửi đến queue/HTTP endpoint; một SMQ queue có nhiều competing consumers nhưng **không có API tương đương RocketMQ consumer group trên cùng queue**.
- **Kafka ConsumerGroup** quản lý offsets cho các partitions; tăng consumers quá số partitions thường không cải thiện song song.
- **EventBridge rule** match event pattern và chuyển tới target; rule không phải durable message topic để arbitrary consumer group replay từ offset bất kỳ.

## 5. Thiết kế topic từ bounded context, không từ tên class Java

Topic là hợp đồng lâu dài giữa producer và consumers. Nếu thay mỗi version DTO trong code bằng một topic mới, số topic/phí/phụ thuộc sẽ phình nhanh. Ngược lại, dồn mọi sự kiện toàn doanh nghiệp vào một topic với full access cho mọi consumer lại khó phân quyền, ownership và theo dõi.

### 5.1. Câu hỏi cần trả lời trước khi tạo topic

1. **Business owner** là team nào? Order, Payment, Inventory hay Shipping?
2. **Event hay command**? Có cần fan-out không hay một handler chịu trách nhiệm duy nhất?
3. **Message type**: normal, FIFO, delay hay transaction? RocketMQ 5.x **mỗi topic chỉ hỗ trợ một message type**.
4. **Tần suất và kích thước**: peak TPS, message bytes, burst, retention và replay requirement?
5. **Thứ tự theo entity** nào: orderId, shipmentId, merchantId? Có hot keys không?
6. **Consumer audiences** và chính sách chia quyền: team riêng, tenant isolation, PII classification?
7. **Contract**: schema/event type/version, correlation ID, immutable event ID và backward compatibility?
8. **Failure policy**: retry, poison message, DLQ/quarantine, ownership re-drive?
9. **Lifecycle**: dev/staging/prod isolation, dữ liệu cũ và deprecation của topics/groups?

### 5.2. Một bộ tài nguyên ví dụ cho Orders

| Resource đề xuất | Message type / mode | Producer | Consumer group hoặc subscription | Mục đích |
| --- | --- | --- | --- | --- |
| `orders_events_normal_v1` | RocketMQ NORMAL | order-service | `cg_analytics_v1`, `cg_email_v1` | Event thông báo độc lập, tải lớn |
| `orders_state_fifo_v1` | RocketMQ FIFO | order-service | `cg_order_projection_v1` ordered | Xử lý các transition theo orderId |
| `orders_followup_delay_v1` | RocketMQ DELAY | order-service | `cg_timeout_checker_v1` | Kiểm tra quá hạn thanh toán |
| `inventory_commands_v1` | RocketMQ NORMAL hoặc FIFO theo nghiệp vụ | order-service | `cg_inventory_executor_v1` | Owner thực hiện giữ hàng |
| `image_jobs_v1` | SMQ standard queue | upload API | Competing image workers | Resize ảnh, một công việc |
| `catalog_updates_v1` | EventBridge bus/rule | OSS/source adapter | FC target, SMQ queue | Routing theo event type/pattern |

Các tên là **ví dụ**, không phải tài nguyên đã tồn tại; cần kiểm tra quy tắc tên, số lượng topic/group và chi phí của từng instance. Nếu schema version v2 chỉ thêm trường optional, thường có thể giữ topic và cập nhật contract, không nhất thiết tạo topic mới.

### 5.3. Quy tắc đặt tên và versioning

```text
<domain>_<event-category>_<message-type>_v<major-version>

orders_events_normal_v1
orders_state_fifo_v1
inventory_commands_normal_v1
cg_email_notify_v1
cg_inventory_reserve_v1
```

Không đưa user email, customer phone, access token hoặc số thẻ vào tên topic/group hoặc message keys. Thường không đưa tenant ID vào tên **topic cho từng tenant** trừ khi có isolation requirement và quota/chi phí cho phép; tenant được kiểm tra theo app auth + message attributes, không chỉ bằng string prefix.

### 5.4. Topic granularity: quá rộng và quá hẹp

| Thiết kế | Hệ quả | Hướng cải thiện |
| --- | --- | --- |
| Một topic `all_events` chứa toàn công ty | Khó ACL, quota, filtering, schema ownership | Tách theo bounded context, sensitivity và message type |
| Một topic cho mỗi orderId | Topic explosion, vận hành/chi phí quá lớn | Một domain topic, đặt MessageGroup=orderId nếu FIFO |
| Một topic trộn NORMAL và FIFO | RocketMQ 5.x message type mismatch | Tách topic theo message type |
| Một topic cho email success/failure/marketing với chung group | Khó cô lập privacy/rate limit/SLAs | Tách nhóm nghiệp vụ, filters hoặc topic khi cần security boundary |
| Thay tên topic mỗi sprint | Khó deploy rolling, consumers lag/offset mất liên kết | Version schema và deprecation có kế hoạch |

## 6. Queue và partition: điều gì thật sự quyết định tính song song?

### 6.1. RocketMQ queue bên trong topic

Một **RocketMQ topic** lưu message trong một hoặc nhiều **MessageQueue** nội bộ. Queue là đơn vị lưu trữ và phân phối, nhưng **RocketMQ 5.x Alibaba Cloud phân bổ số queue tự động**; ở Console/API 5.x không được chọn queue count. Tài liệu OSS hoặc 4.x có hướng dẫn `readQueueNums/writeQueueNums` không áp nguyên trạng cho 5.x managed.

Khi dùng **FIFO**, producer gắn **MessageGroup** để giữ thứ tự nhóm message cùng aggregate; các groups khác nhau có thể chạy song song. SDK gRPC 5.x (một số version Java/C++) có tối ưu xử lý nhiều MessageGroups trong một MessageQueue, vì vậy không đơn giản dùng công thức `max consumers = queue count` cho mọi mode/SDK.

### 6.2. Kafka partition

**Kafka topic** có số partitions cấu hình theo quota/edition. Mỗi partition là log có offsets theo thứ tự; consumer group phân phối partitions cho các members, vì vậy trong một consumer group nếu có **4 partitions và 10 consumers**, ở trạng thái ổn định thường có nhiều consumers idle cho topic đó. Cách chia depends on assignment, multi-topic subscriptions và sticky rebalances.

```text
Kafka topic: orders-events, 4 partitions
Consumer group cg-analytics, 3 consumers:
  Consumer A -> partition 0, 1
  Consumer B -> partition 2
  Consumer C -> partition 3

Consumer group cg-email, 2 consumers:
  Consumer D -> partition 0, 2
  Consumer E -> partition 1, 3
```

Hai groups có **offsets riêng**, không chặn nhau; trong cùng group, mỗi partition tại một thời điểm có một owner consumer. Kafka ordering là **within partition**, không phải toàn topic. Đặt producer record key `orderId` để các events của cùng order cùng partition theo partitioner phù hợp, và kiểm tra tác động khi tăng partition count (mapping key có thể thay đổi).

### 6.3. SMQ queue

**SMQ queue** là tài nguyên độc lập cho competing workers, dùng `ReceiveMessage`, visibility timeout và `DeleteMessage`. Đây không phải Kafka partition log có offset để nhiều consumer groups đọc lại cùng queue. Nếu cần fan-out, dùng **SMQ topic + nhiều subscriptions tới các queues khác nhau**, rồi mỗi queue có bộ worker riêng.

### 6.4. Mở rộng đúng giới hạn

```text
Processing capacity ≈ min(
  producer/broker quota,
  broker queue or partition parallelism,
  active consumer concurrency,
  downstream RDS/OSS/API capacity,
  ordering/group constraints
)
```

Đây là mô hình tư duy, không phải công thức benchmark chính xác. Tăng 20 Pods không có ích nếu tất cả chờ một MessageGroup FIFO hoặc destination RDS chỉ chịu 100 transactions/s. **Hot entity key** cần chiến lược riêng, không chỉ tăng consumer replicas.

## 7. Thiết kế consumer group: mỗi nghiệp vụ một tiến độ độc lập

Trong **ApsaraMQ for RocketMQ 5.x**, **ConsumerGroup** là tài nguyên logic gồm nhiều consumers có chung subscription behavior và retry/delivery settings; group không phải một process. Group lưu tiến độ tiêu thụ theo subscription, giúp group khác xử lý độc lập và consumer restart tiếp tục theo chính sách broker.

### 7.1. Đúng và sai khi mở rộng consumers

```text
Topic: orders_events_normal_v1

Group cg_email_v1:
  Pod email-1
  Pod email-2
  Pod email-3
  -> chia công việc email, không phát 3 emails trên mỗi event

Group cg_analytics_v1:
  Pod analytics-1
  -> nhận luồng events riêng, không dùng chung tiến độ cg_email
```

**Anti-pattern:** hai dịch vụ `email-service` và `analytics-service` cùng cấu hình `cg_orders_v1`. Khi chúng join một group, broker coi chúng là các workers **thay thế nhau**. Event có thể đến analytics mà email không nhận, hoặc ngược lại. Muốn mỗi dịch vụ xử lý sự kiện, **tạo group khác nhau**.

### 7.2. Quy tắc đặt group

| Tiêu chí | Khuyến nghị | Vì sao |
| --- | --- | --- |
| Ranh giới chức năng | `cg_email_notify_v1`, `cg_inventory_projection_v1` | Mỗi domain độc lập backlog, retry, SLA |
| Một deployment nhiều replicas | Cùng Group ID và cùng subscriptions | Scale-out đúng semantics |
| Dev/staging/prod | Group riêng theo environment/instance | Không chia tiến độ và dữ liệu test |
| Multiple versions rolling deploy | Giữ logic subscription tương thích | Tránh 2 versions subscribe filter khác nhau |
| Failure policy | Group riêng cho workload có retry/ordering khác | Không ép email retry policy lên stock |
| Security boundary | Resource policy/credential riêng khi cần | Group ID tự nó không cô lập data tenants |

Group ID là **hợp đồng vận hành**: đổi Group ID có thể tạo tiến độ mới, ảnh hưởng vị trí bắt đầu consume của group mới. Không đổi group ID chỉ để sửa tên biến trong code.

### 7.3. Những thông số gắn với group trong RocketMQ 5.x

Tài liệu RocketMQ 5.x nêu **delivery order** (Concurrent hoặc Ordered), **consumption retry policy** (max count, backoff/interval) và **consumption pattern** được quản lý ở group level theo mode mới. Một số thiết lập **không thể sửa sau khi tạo group**, ví dụ delivery order; khi cần đổi semantics có thể phải tạo group mới và lập kế hoạch tiến độ/rollout.

**Tương thích SDK:** nếu dùng client Remoting 3.x/4.x hoặc SDK cũ với broker 5.x, retry/order settings có thể vẫn lấy từ **client side** chứ không phải group server-side. Kiểm tra protocol + SDK matrix trước khi kết luận Console policy đang được thực thi.

### 7.4. CLUSTERING và LITE_SELECTIVE

Mô hình thông thường **CLUSTERING** đòi **mọi consumer trong cùng group đăng ký giống hệt tập topics và filter expressions**. Một group có thể subscribe nhiều topics, nhưng tất cả members phải nhất quán.

RocketMQ 5.x còn có **Lite topic / LITE_SELECTIVE** cho lightweight topic model: members trong cùng group có thể subscribe các Lite topics khác nhau theo cơ chế riêng và yêu cầu **ordered delivery**. Đây là **ngoại lệ có phạm vi**, không phải lý do dùng subscriptions không nhất quán trên group CLUSTERING thông thường.

## 8. Subscription: topic nào, filter nào, ai được nhận?

**Subscription** là quan hệ giữa một consumer group và topic kèm filter để broker quyết định messages nào được gửi đến group; trong RocketMQ, subscription state cũng liên quan đến việc theo dõi tiến độ tiêu thụ của group. **Đừng nhầm subscription là tài khoản bảo mật**: broker-side filter không thay thế authorization và data access checks.

### 8.1. TAG filtering: đơn giản và chi phí thấp

Producer gắn một TAG như `ORDER_PAID`, `ORDER_CANCELLED`, `ORDER_CREATED`; consumer group subscribe tag cụ thể hoặc nhiều tags theo cú pháp được hỗ trợ. Tags được đánh giá trên broker để giảm traffic tới consumer không cần các message khác loại.

```text
Topic orders_events_normal_v1
  Event #1: Tag=ORDER_CREATED
  Event #2: Tag=ORDER_PAID
  Event #3: Tag=ORDER_CANCELLED

cg_email_v1 -> TAG ORDER_PAID
cg_refund_audit_v1 -> TAG ORDER_CANCELLED
cg_analytics_v1 -> TAG * (đọc tất cả business events hợp lệ)
```

**Không dùng TAG làm nguồn duy nhất cho business truth.** Payload cũng cần `eventType` và `schemaVersion` để consumer validate và hiểu hợp đồng; tags có thể bị cấu hình sai hoặc producer publish sai topic.

### 8.2. SQL92 filtering: kết hợp nhiều attributes

RocketMQ 5.x hỗ trợ **SQL92 filter** trên **user-defined message properties**, với điều kiện/mức hỗ trợ tùy SDK và instance:

```sql
-- Biểu thức filter minh họa, KHÔNG phải câu SELECT chạy trên RDS:
eventType = 'OrderPaid' AND region = 'vn-south'
```

Producer phải khai báo đúng message properties (string/numeric types và casing) trước khi publish. Nếu có `region` trong JSON body nhưng **không gắn vào properties**, broker không thể tự đọc JSON body để áp filter kiểu trên. Kiểm tra cú pháp `AND/OR/IN/IS NULL`, restrictions và hiệu năng của phiên bản đang dùng trước khi triển khai.

### 8.3. Lỗi subscription inconsistency cực kỳ nguy hiểm

```text
SAI: cùng cg_email_v1
  Pod email-A -> orders_events_normal_v1, TAG=ORDER_PAID
  Pod email-B -> orders_events_normal_v1, TAG=ORDER_CREATED

ĐÚNG: cùng cg_email_v1
  Pod email-A -> orders_events_normal_v1, TAG=ORDER_PAID
  Pod email-B -> orders_events_normal_v1, TAG=ORDER_PAID

Nếu muốn 2 filters khác nhau:
  cg_email_paid_v1 và cg_email_created_v1
```

Theo tài liệu Alibaba Cloud, subscriptions khác nhau trong **cùng CLUSTERING group** có thể gây tiêu thụ bất thường và bỏ lỡ messages. Khi rolling deployment, cả phiên bản cũ/mới phải có **cùng topic list và filter expressions** hoặc dùng migration group tách biệt. Kiểm tra **Group details → Subscriptions → View Distribution** khi nghi có mismatch.

### 8.4. Vì sao group A không nhận `OrderPaid` dù topic có message?

Các khả năng:

- Group chưa subscribe topic, filter tag sai kiểu chữ hoặc property không tồn tại.
- Group mới chưa có tiến độ/starting position mong muốn; không nhất thiết được replay mọi lịch sử từ lúc tạo topic.
- Message đã hết retention hoặc chưa xuất hiện trong Region/instance đó.
- Producer gửi sai message type/topic, lỗi send nhưng app không xử lý.
- Một số consumers cùng group đăng ký filters khác nhau, gây inconsistency.
- Group bị throttle, consumers offline, retry nhiều, message chưa được ack.

Hãy xác minh **trace theo MessageId/Keys**, producer send result, topic, group subscription, broker timestamps và lag, thay vì chỉ nhìn ứng dụng không có log rồi kết luận broker làm mất.

## 9. Subscription trong SMQ/MNS và EventBridge khác RocketMQ thế nào?

### 9.1. SMQ topic subscriptions: fan-out đến queues hoặc HTTP

SMQ **Topic Model** cho phép publish một message và tạo **mỗi subscription riêng** đến queue hoặc HTTP(S) endpoint, có **filtering tag** và retry policy cho việc push:

```mermaid
flowchart TD
    P["Orders producer"] --> T["SMQ topic: orders-business-events"]
    T --> S1["Subscription: inventory-queue"]
    T --> S2["Subscription: email-queue"]
    T --> S3["Subscription: audit-http"]
    S1 --> Q1["SMQ queue: inventory-jobs"]
    S2 --> Q2["SMQ queue: email-jobs"]
    S3 --> HTTP["Signed HTTP push endpoint"]
    Q1 --> C1["Inventory workers"]
    Q2 --> C2["Email workers"]
```

Mỗi target queue có **visibility timeout/retention** riêng và competing workers. Nếu push vào queue thành công rồi consumer của queue thất bại, lỗi thuộc **giai đoạn nhận/xử lý queue**, không phải topic subscription push nữa.

**SMQ subscription filter tag** có phạm vi đơn giản hơn RocketMQ SQL92 và EventBridge event pattern. HTTP subscription cần **xác thực signature của push requests**, bảo vệ HTTPS, timeout, retry và tránh endpoint công khai vô kiểm soát. Đừng tạo một HTTP endpoint rồi tin payload vì “nó đến từ cloud”.

### 9.2. EventBridge: event bus + rules + targets

EventBridge sử dụng **event bus**, **event rules** và **targets**. Mỗi rule match **event pattern** (source, type, subject, content fields theo mode hỗ trợ) và chuyển event đến những targets được cấu hình như Function Compute, message queue hoặc HTTP. Tài liệu năm 2026 nêu mỗi rule hỗ trợ tới **5 targets** cùng Region trong những trường hợp được mô tả; dùng nhiều rules khi cần topology phức tạp.

```json
{
  "source": "orders.application",
  "type": "OrderPaid",
  "subject": "orders/1001",
  "id": "evt-order-1001-paid-v2",
  "time": "2026-11-29T05:00:00Z",
  "data": {
    "orderId": "1001",
    "currency": "VND"
  }
}
```

Đây là **CloudEvents-style event envelope minh họa**, không phải cấu hình EventBridge rule/payload yêu cầu copy nguyên trạng. **EventBridge event filtering** khác RocketMQ TAG/SQL92; khi chuyển sản phẩm phải thiết kế lại rules và kiểm tra những trường dùng làm pattern.

### 9.3. Chọn fan-out qua broker hay event bus?

| Nhu cầu | RocketMQ topic + groups | SMQ topic + queues | EventBridge |
| --- | --- | --- | --- |
| Nhiều microservices tiêu thụ độc lập | Phù hợp | Phù hợp | Phù hợp cho routing |
| Consumer group offset/backlog | Có theo RocketMQ | Mỗi queue giữ own visible/invisible messages | Tùy target, không có group offset như Kafka |
| Ordered stream theo aggregate | FIFO MessageGroup | FIFO topic/queue MessageGroupId | Cần kiểm tra target/route, không mặc định strict order |
| Broker TAG/SQL92 | Có, theo group/mode | Tag cơ bản | Event pattern |
| HTTP destination trực tiếp | Thường qua app adapter/bridge | Có subscription HTTP push | Có targets theo rule |
| Sai target và retry | Group retry/DLQ | Subscription push retry + queue retry | Rule/stream retry và DLQ theo mode |
| Replay dữ liệu cũ | Theo retention, subscription tiến độ | Queue messages chưa xóa, topic retention riêng | Phụ thuộc event retention/archive/target, không là Kafka log |

## 10. Event contract: message key, headers, schema version và PII

Hãy coi một message là một **API bất đồng bộ**. Nó phải có rõ **ai tạo**, **nội dung đã xảy ra**, **ID nghiệp vụ**, **schema version**, **correlation ID** và **thời gian sự kiện**, thay vì chỉ gửi string `"PAID"`.

### 10.1. Envelope khuyến nghị

```json
{
  "eventId": "evt-order-1001-paid-v1",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "occurredAt": "2026-11-29T04:30:00Z",
  "producer": "orders-service",
  "correlationId": "corr-checkout-1001",
  "aggregateType": "Order",
  "aggregateId": "1001",
  "aggregateVersion": 7,
  "tenantId": "tenant-demo",
  "data": {
    "orderId": "1001",
    "currency": "VND",
    "paidAmount": "150000.00"
  }
}
```

Đây là **JSON application envelope**, không phải bắt buộc của RocketMQ/SMQ/Kafka. `eventId` nên duy nhất và **ổn định khi producer retry**, `aggregateVersion` giúp phát hiện out-of-order, `correlationId` nối traces xuyên services. Không log payload chứa email, phone, card data hoặc AccessKey; event có thể xuất hiện trong broker traces, DLQ và audit.

### 10.2. Message key, TAG, property và MessageGroup là các trường khác nhau

| Trường | Mục đích | Giá trị mẫu |
| --- | --- | --- |
| Broker message key / `Keys` | Truy tìm messages và join logs; không thay unique DB constraint | `evt-order-1001-paid-v1` |
| TAG | Phân loại để broker-side filter | `ORDER_PAID` |
| User properties | Filter SQL92 / routing attributes nếu hỗ trợ | `region=vn-south`, `schemaVersion=1` |
| `MessageGroup` (FIFO) | Giữ thứ tự trong aggregate | `order:1001` |
| Application `eventId` | Idempotency key | `evt-order-1001-paid-v1` |
| `correlationId` | Phân tích trace end-to-end | `corr-checkout-1001` |

Broker `MessageId` có thể khác sau mỗi lần producer send retry, nên **không dùng MessageId duy nhất của broker làm toàn bộ business idempotency key** nếu cùng một event có thể được publish lại.

### 10.3. Tương thích schema

- Thêm **optional field** có default hợp lý thường giữ được backward compatibility; consumers cũ bỏ qua unknown fields.
- Đổi `paidAmount` từ string decimal sang float hoặc đổi ý nghĩa gross → net là **breaking change** dù JSON parse vẫn thành công.
- Đổi event name `OrderPaid` thành `PaymentCaptured` cần mapping/version/deprecation và rollout consumer hợp lý.
- Cần chuẩn hóa `UTC` event time và timezone khi báo cáo theo địa phương.
- Bỏ PII/token không cần thiết, ưu tiên IDs hoặc OSS object URI với quyền truy cập giới hạn khi payload lớn.

## 11. FIFO ordering và cách chọn MessageGroup hợp lý

Thứ tự **toàn bộ topic** và thứ tự **trên từng order** là hai yêu cầu rất khác nhau. Trong RocketMQ FIFO 5.x, producer gửi message đến topic loại **FIFO** với `MessageGroup`, consumer group cấu hình **Ordered Delivery**. Những messages **trong cùng MessageGroup** được xử lý theo thứ tự, trong khi các groups khác nhau có thể song song.

```text
MessageGroup "order:1001": Created -> Paid -> Shipped
MessageGroup "order:1002": Created -> Cancelled

Cần giữ:
  Created(1001) trước Paid(1001) trước Shipped(1001)
Không bắt buộc:
  mọi event(1001) phải chạy trước mọi event(1002)
```

### 11.1. Kiểu message RocketMQ 5.x phải khớp topic

| Topic type | Khi dùng | Điều cần lưu ý |
| --- | --- | --- |
| **NORMAL** | Events/commands không yêu cầu strict order | Ưu tiên throughput, concurrent consumption |
| **FIFO** | State transitions theo aggregate key | Producer bắt buộc message group, group ordered delivery |
| **DELAY** | Kiểm tra timeout, scheduled action | Không coi delay là timer chính xác tuyệt đối hoặc long-term scheduler |
| **TRANSACTION** | Cần phối hợp local transaction và message publication theo RocketMQ protocol | Phải implement local transaction status check, không giống DB distributed 2PC tự động |
| **LITE** | Lightweight topic model theo phiên bản hỗ trợ | Khác subscription CLUSTERING thường, có giới hạn riêng |

**Không gửi FIFO hoặc DELAY message vào NORMAL topic** và kỳ vọng tính năng đặc biệt vẫn hoạt động. Tài liệu Alibaba Cloud nhấn mạnh mỗi topic chỉ hỗ trợ đúng message type; mismatch có thể gây lỗi hoặc mất semantics khi broker thay node/migration.

### 11.2. Hot MessageGroup tạo head-of-line blocking

Nếu mọi inventory updates dùng `MessageGroup=inventory`, toàn bộ SKU bị dồn vào một chuỗi. Nếu một message thất bại và retry kéo dài, các messages sau trong cùng group có thể bị chặn theo ordering guarantee.

Chọn `MessageGroup=orderId` cho order state machine, `shipmentId` cho shipping transitions hoặc `skuId` cho SKU inventory stream **nếu thứ tự trong SKU là bắt buộc**. Nếu một SKU flash sale quá hot, cần cải tiến business (serialize qua queue, allocate stock buckets, idempotency) thay vì tùy ý tách key và phá thứ tự.

### 11.3. Thứ tự producer gửi và trạng thái thật

Trong một nhóm, FIFO đảm bảo thứ tự theo **thứ tự broker nhận messages trong cùng group**, không tự sửa nếu hai producer đồng thời gửi `OrderCancelled` và `OrderPaid` sai business sequence. Producer/outbox phải có **aggregateVersion** hoặc nguồn trình tự xác thực, consumer kiểm tra transition `CREATED → PAID → SHIPPED`.

Không dựa hoàn toàn vào broker FIFO để cưỡng chế các business invariants như “không giao hàng sau khi hủy”. State machine ở RDS/PolarDB vẫn phải reject illegal transitions.

### 11.4. SMQ FIFO cũng dùng MessageGroupId nhưng khác protocol

SMQ có **FIFO queues/topics** khi phiên bản và Region hỗ trợ. Producer cần gắn `MessageGroupId`, sau khi một message trong group được nhận nhưng chưa confirm/delete, những messages tiếp theo cùng group bị chặn; các groups khác nhau được phục vụ song song. Không nhầm **SMQ `MessageGroupId`** với **RocketMQ `MessageGroup`** rồi reuse SDK parameters nguyên dạng.

## 12. Publisher reliability: gửi message không được làm rơi transaction

### 12.1. Dual-write problem

Xét API thanh toán:

```text
1. UPDATE orders SET status='PAID' trong RDS.
2. COMMIT thành công.
3. Producer gửi OrderPaid tới RocketMQ.
```

Nếu service crash giữa bước 2 và 3, DB đã lưu `PAID` nhưng không hề có event. Đổi thứ tự (gửi trước DB commit) lại tạo nguy cơ email/loyalty nhận sự kiện về một order cuối cùng bị rollback. **Broker gửi thành công và database commit thành công là hai hệ thống giao dịch khác nhau**, không thể đồng nhất bằng một `try/catch`.

### 12.2. Transactional outbox: lựa chọn phổ biến với RDS/PolarDB

```mermaid
flowchart LR
    API["Checkout API"] --> TX["Single RDS transaction"]
    TX --> ORD["orders: status=PAID"]
    TX --> OUT["outbox: OrderPaid event"]
    OUT --> PUB["Outbox dispatcher + retry"]
    PUB --> RMQ["RocketMQ topic"]
    RMQ --> CG["Consumer groups"]
    CG --> INBOX["Consumer inbox/dedup ledger"]
```

Trong **một transaction RDS**, ứng dụng vừa đổi trạng thái order, vừa ghi hàng `outbox_events`. Một dispatcher sau commit đọc outbox, publish tới broker, ghi nhận send result và retry khi lỗi. Cách này bảo đảm một business transaction thành công có **bản ghi event bền vững** để phát lại; nhưng dispatcher có thể publish trùng nếu crash sau broker ACK, trước khi đánh dấu outbox SENT. Vì vậy consumer **vẫn cần idempotency**.

```sql
-- MySQL mẫu, chỉ chạy trong lab có quyền.
CREATE TABLE outbox_events (
  event_id VARCHAR(80) PRIMARY KEY,
  aggregate_id VARCHAR(80) NOT NULL,
  event_type VARCHAR(50) NOT NULL,
  schema_version INT NOT NULL,
  payload_json JSON NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
  created_at DATETIME(6) NOT NULL,
  sent_at DATETIME(6) NULL,
  KEY idx_status_created (status, created_at)
) ENGINE=InnoDB;

START TRANSACTION;
UPDATE orders
SET status='PAID'
WHERE order_id=1001 AND status='CREATED';

-- Chỉ nếu affected_rows=1 và nguồn payment đã xác nhận.
INSERT INTO outbox_events
 (event_id,aggregate_id,event_type,schema_version,payload_json,created_at)
VALUES
 ('evt-1001-paid-v1','1001','OrderPaid',1,
  JSON_OBJECT('orderId','1001','status','PAID'),NOW(6));
COMMIT;
```

**Cảnh báo:** lệnh minh họa trên chưa kiểm tra `ROW_COUNT` trong SQL block hoặc xử lý request ID idempotency. Trong code thật, chỉ tạo outbox event khi business transition hợp lệ, với unique `event_id` ổn định. Nếu statement INSERT thất bại, transaction phải rollback chứ không commit thay đổi order riêng.

### 12.3. Outbox worker, concurrency và ownership

```text
DB txn commits order+outbox
 -> dispatcher claim pending rows with lease/row lock
 -> publish event with stable eventId to broker
 -> receive send ACK
 -> mark outbox SENT using conditional owner/version
 -> timeout/unknown outcome: retry same eventId, not create new event
```

Với nhiều dispatchers, cần cách **atomic claim / lease / fencing** để tránh tranh chấp. Có thể dùng polling theo batch hoặc CDC/outbox connector theo phương án được duyệt; tuyệt đối không dùng một `SELECT status='PENDING'` rồi nhiều workers đồng thời tự đánh dấu không transaction. Retention/outbox cleanup chỉ sau khi event đã publish và có chính sách re-drive/audit.

### 12.4. RocketMQ transactional messages: khác outbox như thế nào?

RocketMQ 5.x hỗ trợ **TRANSACTION topic** với half messages, local transaction execution và transaction status checks theo protocol. Nó cho phép phối hợp trạng thái local transaction với quyết định commit/rollback message, nhưng **vẫn phải implement transaction checker, xử lý kết quả unknown, idempotency và monitoring**.

| Phương án | Điểm mạnh | Đòi hỏi |
| --- | --- | --- |
| Transactional outbox trong DB | Event record sống trong cùng DB transaction, dễ audit/rebuild | Dispatcher/CDC, cleanup, duplicate-safe consumers |
| RocketMQ transactional message | Protocol broker hỗ trợ check local transaction status | Topic TRANSACTION, SDK đúng, transaction checker, test failover/unknown |
| Gửi message sau DB commit không outbox | Đơn giản nhưng có lỗ hổng crash | Không nên dùng cho event quan trọng |
| Gửi message trước DB commit | Có thể phát event cho transaction sau đó rollback | Không dùng cho OrderPaid/InventoryReserved quan trọng |

Không tuyên bố một trong hai cho “exactly-once end-to-end” nếu downstream gọi payment gateway hoặc gửi email mà không có idempotency riêng.

## 13. Consumer: nhận, xử lý, ack và retry như thế nào?

### 13.1. RocketMQ PushConsumer so với SimpleConsumer

| Kiểu | Cách nhận | Xác nhận thành công | Cần lưu ý |
| --- | --- | --- | --- |
| **PushConsumer** (gRPC SDK) | SDK quản lý delivery và gọi message listener | Listener return success theo SDK semantics | Retry policy group, concurrency, exception handling |
| **SimpleConsumer** | Ứng dụng chủ động nhận message/poll | Explicit ACK theo SDK sau khi xử lý | **Invisible duration** và đổi thời gian invisible khi cần |
| **SMQ queue consumer** | `ReceiveMessage`/long polling | `DeleteMessage(ReceiptHandle)` | Visibility timeout, receipt handle thay đổi sau redelivery |
| **Kafka consumer** | Poll partitions | Commit offset theo policy | Commit sau processing, rebalance, partition ownership |

Trong RocketMQ 5.x gRPC, retry behavior/counters gắn group và loại consumer, nhưng **không lấy default của PushConsumer áp nguyên cho SimpleConsumer**. Với SDK cũ dùng Remoting protocol, client-side settings có thể chi phối, vì vậy luôn ghi rõ protocol/version trong runbook.

### 13.2. SMQ visibility timeout là lease tạm thời, không phải xử lý đúng một lần

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as SMQ Queue
    participant C as Consumer A
    participant B as Consumer B
    P->>Q: SendMessage
    C->>Q: ReceiveMessage
    Q-->>C: Body + ReceiptHandle, temporarily invisible
    Note over C: Business processing
    alt Successful before visibility expiry
        C->>Q: DeleteMessage with ReceiptHandle
    else Consumer crashes or timeout
        Note over Q: Visibility expires, message returns active
        B->>Q: ReceiveMessage
        Q-->>B: Redelivery + new receipt context
    end
```

Theo tài liệu SMQ 2026, queue visibility timeout cho phép khoảng **1–43.200 giây** (tối đa 12 giờ), mặc định phổ biến **30 giây**; long polling tối đa **30 giây**. Đặt visibility lớn hơn thời gian xử lý p99 có margin, và dùng **ChangeMessageVisibility** khi job lâu hơn dự kiến. Nhưng tăng timeout lên 12 giờ khiến message mắc kẹt lâu khi worker crash; cân bằng retry/recovery SLA.

**ReceiptHandle không giống MessageId.** Sau mỗi receive/redelivery, dùng ReceiptHandle hiện tại để delete; đừng lưu một handle cũ trong DB rồi nghĩ sẽ luôn hợp lệ.

### 13.3. Quy tắc commit/ack

```text
on message:
  validate event/schema/identity
  claim idempotency key
  execute business transaction or reconcile existing effect
  persist success and result
  THEN ACK message
```

**ACK trước business commit**: worker crash sau ack → event bị coi hoàn thành nhưng side effect chưa có. **Business commit trước ACK**: crash giữa hai bước → broker có thể redeliver; dedup/inbox giúp trả kết quả cũ. Trường hợp thứ hai an toàn hơn với thiết kế idempotent.

### 13.4. Retryable vs permanent errors

| Loại | Ví dụ | Chiến lược |
| --- | --- | --- |
| **Transient** | RDS deadlock, OSS 503, downstream 429 tạm thời | Retry có giới hạn, backoff+jitter |
| **Permanent input** | Không có `orderId`, schema version không hỗ trợ | Quarantine/DLQ, thông báo owner; không retry storm |
| **Business conflict** | Order đã CANCELLED, không được SHIPPED | Ghi business rejection và audit, không retry vô ích |
| **Unknown outcome** | Timeout sau gọi payment/email | Query theo idempotency key, reconcile trước retry |
| **Systemic outage** | Toàn DB down, toàn service bị throttle | Pause/poll chậm, circuit breaker và bảo vệ nguồn |

**Retry không phải rate limiter.** Với downstream overload, trả failure và để hàng triệu messages retry ngay có thể gây retry storm. Chủ động giảm concurrency/nhận messages, đặt backpressure và delay phù hợp theo broker semantics.

## 14. Retry, dead-letter topic và kiểm soát poison messages

### 14.1. RocketMQ 5.x group retry policy

Trong RocketMQ 5.x, consumer group gRPC thường có **Maximum Retry Count** (mặc định được tài liệu nêu **16**), retry interval/backoff và tùy chọn **Retain Dead-letter Messages**. Theo tài liệu cập nhật giữa 2026, chức năng giữ DLQ **có thể mặc định tắt**, nghĩa là message vượt giới hạn có nguy cơ bị discard nếu không cấu hình đúng.

Đối với consumer group:

1. Phân loại lỗi transient/permanent/ambiguous, xác định max attempts và tổng retry duration.
2. Bật **retain dead-letter** theo policy trước khi Production.
3. **Tạo dead-letter topic rõ ràng** theo yêu cầu RocketMQ 5.x managed, không giả định hệ thống auto-create. Chọn topic type được phép (NORMAL hoặc FIFO theo tài liệu).
4. Gắn owner/quyền đọc DLQ và alert số message vào DLQ.
5. Đặt re-drive/replay qua **một quy trình kiểm soát**, không làm vòng topic→DLQ→topic vô hạn.

**Không dùng topic ban đầu làm dead-letter topic của chính nó.** Tài liệu RocketMQ mô tả việc trùng này có thể bị từ chối hoặc khiến message bị discard để tránh vòng retry.

### 14.2. EventBridge retry/DLQ không phải RocketMQ group retry

EventBridge **event streams** có retry delivery tới target theo **Backoff** hoặc **Exponential Decay** với fault tolerance policy. Theo tài liệu 03/2026, Backoff default tối đa **3 retries** cách nhau 10–20 giây; Exponential Decay có thể kéo dài tới **176 retries/1 ngày**. Khi hết retry, tùy policy có thể chuyển DLQ, chặn stream hoặc discard.

Đây là **retry của EventBridge chuyển event tới target**. Nếu target là RocketMQ/SMQ queue và một app sau đó xử lý thất bại, đó là **retry của consumer downstream**, không phải EventBridge tự xử lý business operation.

### 14.3. SMQ queue DLQ và subscription delivery retry

SMQ queue có dead-letter policy theo loại queue, số lần receive và retention; queue consumers phải delete sau xử lý thành công. SMQ topic subscription tới HTTP/queue có **retry policy riêng khi push tới endpoint**. Một message có thể:

```text
SMQ Topic published
  -> Subscription push to SMQ Queue [delivery retry if push fails]
  -> Queue receives message
  -> Worker ReceiveMessage/visibility [processing retry if consumer fails]
  -> DeleteMessage OR queue DLQ policy
```

Không gộp `subscription push retry` và `queue consumer redelivery` thành một counter chung. Khi debug, cần biết event thất bại **ở tầng nào**.

### 14.4. Poison-message runbook

1. Bắt eventId, topic, group, tag, schemaVersion, firstFailureAt và retry count.
2. Phân loại lỗi do message data, consumer code, credentials hay downstream.
3. Với lỗi permanent, **không cho retry vô hạn**; đưa tới DLQ/quarantine kèm sanitized error code.
4. Nếu message đã gây side effect một phần, reconcile business ledger trước khi re-drive.
5. Fix schema/code/permissions trong Staging; canary 1–5 messages trước.
6. Re-drive theo rate limit và owner approval; giữ nguyên event ID để dedup khi cùng business effect.
7. Audit bản gốc, quyết định của operator, outcome và số attempts; không xóa DLQ trước khi xác nhận.

## 15. Idempotent consumer: một kết quả nghiệp vụ dù broker giao lặp

### 15.1. Vì sao idempotency là yêu cầu bắt buộc?

Consumer xử lý `OrderPaid`, ghi loyalty points thành công nhưng timeout trước ACK. Broker redeliver và consumer chạy lại. Nếu mỗi lần cộng thêm 100 điểm, người dùng được **200 điểm** từ một thanh toán.

**MessageId do broker cấp không đủ** để deduplicate cùng một business event có thể được producer publish lại. Dùng **eventId cố định**, hoặc business key `(aggregateId, aggregateVersion, effectType)` khi rõ semantics.

### 15.2. Durable inbox pattern

```sql
-- MySQL schema minh họa, chỉ chạy trên DB lab.
CREATE TABLE processed_events (
  consumer_name VARCHAR(80) NOT NULL,
  event_id VARCHAR(80) NOT NULL,
  payload_hash CHAR(64) NOT NULL,
  processed_at DATETIME(6) NOT NULL,
  result_code VARCHAR(32) NOT NULL,
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
```

Trong một transaction RDS:

```text
BEGIN
  INSERT INTO processed_events(consumer_name, event_id, payload_hash,...)
    with UNIQUE composite PK
  Apply business side effect (e.g., add points) in SAME DB transaction
COMMIT
ACK broker

On duplicate PK:
  Verify payload hash / saved status,
  Do not apply points again,
  ACK the already-applied event
```

**Không thực hiện `SELECT EXISTS` rồi `INSERT` không khóa**: hai consumer threads có thể cùng thấy chưa có và cùng cộng điểm. Để an toàn, dùng unique constraint + atomic transaction hoặc conditional writes. Với side effect **ngoài DB** như payment API/email, cần downstream idempotency key, transactional outbox/compensation hoặc reconciliation; local DB transaction không kéo theo external service.

### 15.3. Idempotency khác ordering

Idempotency ngăn **xử lý trùng cùng event**. Ordering giải quyết **OrderPaid trước ShipmentCreated**. Cả hai đều cần; một consumer dedup tốt vẫn có thể áp `Shipped` trước `Paid` nếu message đến sai thứ tự. Dùng `aggregateVersion`, state machine và reconciliation để loại event cũ hoặc dừng xử lý khi thiếu bước.

### 15.4. TTL cho inbox

Retention của `processed_events` phải dài hơn **max broker retention + retry window + manual DLQ re-drive window** theo policy. Nếu xóa inbox sau 1 ngày nhưng DLQ được replay sau 2 tuần, cùng event có thể tạo lại side effect. Đặt retention đủ dài cho nghĩa vụ kiểm toán/tiền bạc, nhưng bảo vệ PII và costs; có thể giữ digest/tombstone lâu hơn payload raw.

## 16. Replay, retention và offset: không phải broker nào cũng như Kafka

### 16.1. Kafka consumer offsets

Trong Kafka, mỗi consumer group có **committed offset theo partition**. Khi consumer restart, resume từ offset; nếu group mới chưa có offset, vị trí bắt đầu phụ thuộc `auto.offset.reset` (`earliest`/`latest`) và chính sách/console cụ thể. Tài liệu ApsaraMQ for Kafka năm 2026 lưu ý có trường hợp mặc định **latest**: tạo group sau khi publish không có nghĩa nó sẽ nhận toàn bộ messages trước đó.

**Offset commit sau khi xử lý thành công** để giảm mất business effects; commit trước xử lý có nguy cơ bỏ qua messages khi worker crash. Khi rebalancing, bảo vệ in-flight processing, partition ownership và state transfers. Reset offsets trên Production cần approval vì có thể **đọc trùng hoặc bỏ qua toàn bộ một khoảng lịch sử**.

### 16.2. RocketMQ subscription progress

RocketMQ group giữ tiến độ tiêu thụ theo subscription ở broker và hỗ trợ query/management phù hợp. **Không giả định group mới sẽ luôn bắt đầu từ earliest event còn retention**; phải kiểm tra semantics của group/client/config khi tạo, online status và message trace. Với các tính năng message query/resend/reset consumption progress, kiểm tra giới hạn instance/Region/SDK và tác động tới toàn group.

### 16.3. SMQ queue không có offset replay như Kafka

SMQ queue lưu messages tới khi bị delete hoặc hết retention/DLQ policy. Sau `DeleteMessage`, không có thao tác “reset consumer offset để nhận lại message” giống Kafka. Muốn re-drive dài hạn, cần lưu **business event ledger/OSS audit/outbox** để tái phát event nếu cần.

Theo **SMQ limits** tháng 05/2026, message retention của queue model có giới hạn được nêu **7 ngày**, còn topic model **1 ngày** trong cấu hình được mô tả; kích thước message tối đa thường **64 KB**. Đừng dựa vào các số này cho mọi loại FIFO/edition mà không kiểm tra console/limits hiện tại. Với data lớn, dùng **claim-check pattern**: message mang OSS object pointer, checksum, key ID và TTL/reference policy.

### 16.4. Retention khác recovery

```text
Broker retention = thời gian message tồn tại trong broker.
DLQ retention = thời gian lỗi được giữ để triage.
Inbox/outbox retention = thời gian business dedup/replay metadata được giữ.
OSS audit/event store = nguồn durable riêng cho forensic/rebuild (nếu thiết kế).
```

Nếu cần replay lịch sử nhiều tháng, đừng bắt queue ngắn hạn hoạt động như data lake. Lưu event journal hợp lệ trong OSS/MaxCompute hoặc Kafka log với retention được chấp thuận và chính sách kiểm soát PII.

## 17. Tích hợp với Spring Boot, ACK và Function Compute

### 17.1. Kiến trúc tham chiếu Orders

```mermaid
flowchart TB
    USER["Client / API Gateway / ALB"] --> ORD["Orders Service trên ACK"]
    ORD --> DB[("RDS/PolarDB: orders + outbox")]
    DB --> DISP["Outbox Dispatcher Deployment"]
    DISP --> BROKER["ApsaraMQ RocketMQ 5.x"]
    BROKER --> GINV["cg_inventory_v1"]
    BROKER --> GMAIL["cg_email_v1"]
    BROKER --> GANA["cg_analytics_v1"]
    GINV --> INV["Inventory worker -> DB"]
    GMAIL --> MAIL["Notification worker -> provider"]
    GANA --> ANALYTIC["Analytics consumer -> OSS/MaxCompute"]
    BROKER --> DLQ["Dead-letter topic + triage"]
```

Đây là **fan-out thông qua nhiều consumer groups**, không phải ba workers dùng chung một group. Trong thiết kế cuối, có thể dùng một topic NORMAL cho events độc lập, một topic FIFO riêng cho projections cần strict per-order ordering, và một command topic riêng cho inventory. Không cố định toàn bộ công ty vào một topic duy nhất.

### 17.2. Producer Java 5.x gRPC SDK minh họa

Ví dụ sau dựa trên hình thức **RocketMQ 5.x gRPC client Java** và cần dependency/version, endpoint và credentials đúng instance thực tế. Đây là **mẫu code có chủ đích rút gọn**, chưa thay thế module Spring Boot Production, tracing, batching hay outbox dispatcher:

```java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;
import org.apache.rocketmq.client.apis.message.Message;
import java.nio.charset.StandardCharsets;

public final class OrderEventPublisher {
    public static void main(String[] args) throws Exception {
        String endpoint = System.getenv("ROCKETMQ_ENDPOINT");
        String topic = System.getenv("ROCKETMQ_TOPIC"); // NORMAL topic
        ClientServiceProvider provider = ClientServiceProvider.load();
        ClientConfiguration config = ClientConfiguration.newBuilder()
                .setEndpoints(endpoint)
                // Attach credentials provider if required by this instance/network.
                .build();

        // Reuse producer across requests; initialize on application startup.
        try (Producer producer = provider.newProducerBuilder()
                .setClientConfiguration(config)
                .setTopics(topic)
                .build()) {
            String eventId = "evt-order-1001-paid-v1"; // durable outbox event ID
            String payload = "{\"eventId\":\"evt-order-1001-paid-v1\","
                    + "\"eventType\":\"OrderPaid\",\"orderId\":\"1001\"}";
            Message msg = provider.newMessageBuilder()
                    .setTopic(topic)
                    .setKeys(eventId)
                    .setTag("ORDER_PAID")
                    .addProperty("region", "vn-south")
                    .setBody(payload.getBytes(StandardCharsets.UTF_8))
                    .build();
            SendReceipt receipt = producer.send(msg);
            System.out.println("Accepted message ID: " + receipt.getMessageId());
        }
    }
}
```

**Ghi chú an toàn/khả năng chạy:** 

- Chỉ tạo topic NORMAL này trước trên Console/API; **RocketMQ 5.x managed không hỗ trợ automatic topic creation**.
- Tham chiếu version chính xác của `rocketmq-client-java` và yêu cầu credentials/TLS/VPC; tránh hardcode secret.
- Trong Production, producer là **singleton/lifecycle-managed bean** và publisher đọc outbox events từ DB. Không tạo producer mới mỗi HTTP request.
- `SendReceipt` chứng minh broker nhận message, **không** chứng minh cả ba consumer groups đã xử lý xong.
- Log message ID và event ID; không log đầy đủ payment/PII trong body.
- Nếu cần FIFO, dùng topic FIFO riêng và gắn `setMessageGroup("order:1001")` theo SDK hỗ trợ; không gửi ordered message vào NORMAL topic.

### 17.3. Consumer side: pseudocode với durable inbox

```java
// Pseudocode: adapter RocketMQ PushConsumer -> business handler.
ConsumeResult onMessage(MessageView message) {
    Envelope event = parseValidate(message.getBody());

    // Một transaction DB (unique constraint trên consumerName,eventId):
    Result result = inbox.executeOnce("cg_email_v1", event.eventId(), () -> {
        // Chuẩn hóa input, tạo notification request theo business key.
        // External email provider cũng cần idempotency/reconciliation policy.
        return notificationService.enqueueOnce(event.eventId(), event.data());
    });

    if (result.isCommittedOrAlreadyProcessed()) {
        return ConsumeResult.SUCCESS; // ACK thông qua SDK listener semantics
    }
    if (result.isTransientFailure()) {
        return ConsumeResult.FAILURE; // retry theo group policy
    }
    // Permanent input error: quarantine + audit trước khi ACK/handling policy.
    return handlePermanentFailure(event, result);
}
```

Đây **không phải code biên dịch độc lập**: các types `Envelope`, `inbox` và `notificationService` do ứng dụng xây dựng. Trong SDK thực, cần đăng ký topic filter và listener theo API phiên bản 5.x, khai báo group trước trong Console, quản lý lifecycle/close và quan sát listener errors.

### 17.4. Spring Boot configuration skeleton

```yaml
# application.yaml - config mẫu cho ứng dụng, KHÔNG phải YAML của Alibaba API.
app:
  messaging:
    provider: rocketmq-5x
    endpoint: ${ROCKETMQ_VPC_ENDPOINT}
    topic: orders_events_normal_v1
    consumer-group: cg_email_notify_v1
    subscription-tag: ORDER_PAID
    max-inflight: 32
    max-processing-duration: 20s
    retryable-errors:
      - TEMPORARY_DB_UNAVAILABLE
      - EXTERNAL_503
    dead-letter-policy: retain-and-triage
```

`max-inflight` và `dead-letter-policy` trong ví dụ là **cấu hình ứng dụng tự định nghĩa**, không tự biến thành tham số RocketMQ broker. Group retry, delivery order và DLQ retention phải cấu hình trên Alibaba Console/OpenAPI theo mode/SDK. Nếu chạy trên ACK, HPA/CPU scaling chỉ là một đầu vào; scale theo consumer lag/oldest age cần metrics adapter được phê duyệt.

### 17.5. Function Compute và ECI có nên làm consumer?

Function Compute phù hợp xử lý bất đồng bộ sau khi một event rule/trigger được dịch vụ hỗ trợ gọi. ECI hoặc ACK phù hợp long-running consumers có polling/batch, connection reuse và concurrency ổn định. **Không cho mọi request FC mở một vòng consumer vô hạn** nếu runtime có giới hạn invocation; hãy dùng connector/trigger chính thức hoặc consumer service trên ACK/ECS.

## 18. Bảo mật và tách quyền: topic là tài nguyên, không phải boundary tenant tự động

### 18.1. Network và endpoint

```text
VPC orders-prod
  -> ACK/ECS producer and consumer Pods
  -> ApsaraMQ RocketMQ private endpoint (Region matched)
  -> RDS/PolarDB private database endpoint

Only approved ingress:
  API Gateway/ALB -> Orders API
  Not: browser/client -> raw broker credentials
```

Ưu tiên kết nối **VPC/internal endpoint** từ ECS/ACK khi được hỗ trợ. Khi dùng public endpoint hoặc cross-Region phải có lý do kinh doanh, bật authentication/TLS và kiểm tra bandwidth/egress. Trong direct SMQ HTTP push, endpoint là **HTTP(S) public-addressable** theo yêu cầu sản phẩm được mô tả; không nhận push từ Internet mà thiếu signature verification và WAF/rate limit.

### 18.2. Tách quyền theo chủ thể

| Chủ thể | Quyền cần | Không cấp |
| --- | --- | --- |
| Orders producer | Publish vào `orders_events_normal_v1` | Create/Delete mọi topics hoặc consume PII topics |
| Email consumer | Subscribe/consume group `cg_email` + relevant topic | Publish `OrderPaid` giả hoặc đọc inventory private topic |
| Inventory consumer | Consume inventory command và DB transaction role | Toàn quyền RDS admin |
| Analytics consumer | Consume normalized event có PII tối thiểu | Raw payment credential và unrestricted OSS bucket |
| Operator | View message trace/lag/DLQ, re-drive theo approval | Xóa/overwrite arbitrary production topics không audit |
| Platform admin | Topic/group lifecycle, VPC/RAM/quotas | Dùng quyền admin để chạy business worker |

**RAM/API control plane** quyết định ai tạo/sửa instance, topic và group; **broker-level access/authentication** quyết định ai publish/subscribe, tùy sản phẩm/instance. Một Group ID được đặt tên `secure_payment` **không** tự chặn producer khác đọc/gửi. Phải gắn permission policies, security roles và subscription filter đúng mức.

### 18.3. Cẩn thận khi đổi nhóm/subscription

- Thay TAG filter trong một Pod nhưng không ở các Pods khác cùng group có thể làm mất event theo cơ chế consumption bất thường.
- Thêm một consumer mới với tên group khác cần xem **starting progress** để tránh bỏ qua events có trước.
- Không cho operator tùy ý sửa max retry count/delivery order mà không có change record; ordered delivery có thể là bất biến của group.
- Nếu event payload chứa PII, broker trace/DLQ/logs/backups cũng có nguy cơ chứa PII, phải có chính sách retention và quyền xem riêng.

### 18.4. Secrets và audit

Đặt credentials trong Alibaba Cloud Secrets Manager/RAM Role hoặc Kubernetes Secret được mã hóa với RBAC (theo phương án authentication thực tế). Rotate định kỳ, kiểm tra clients reconnect không lỗi. Cần audit topic/group creation, permission changes, policy DLQ, offset reset, retry rule, change of endpoints và cleanup.

## 19. Quan sát message flow: producer accepted chưa phải business completed

### 19.1. Chuỗi timestamp nên theo dõi

```text
businessCommittedAt
 -> outboxCreatedAt
 -> messagePublishedAt
 -> brokerAcceptedAt
 -> consumerReceivedAt
 -> businessEffectCommittedAt
 -> messageAckedAt
```

Theo đó:

```text
publish_delay = brokerAcceptedAt - businessCommittedAt
delivery_lag = consumerReceivedAt - brokerAcceptedAt
processing_latency = businessEffectCommittedAt - consumerReceivedAt
end_to_end_latency = businessEffectCommittedAt - businessCommittedAt
```

Đây là phép đo **application-observed timestamps**; cần đồng bộ clocks, UTC và xử lý trace sampling. Trong môi trường phân tán, chỉ lấy một timestamp từ broker để suy ra end-to-end SLA sẽ sai nếu outbox dispatcher đã chậm 10 phút.

### 19.2. Metrics cho RocketMQ 5.x

| Metrics | Tầng | Hành động khi bất thường |
| --- | --- | --- |
| `SendMessageCountPerTopic` | Producer/topic | So source event rate; có publish drop không? |
| `ThrottledSendRequestsPerTopic` | Broker/quota | Rà instance capacity, request bursts, message size |
| `ReceiveMessageCountPerGidTopic` | Consumer group/topic | Group có online/subscribed và xử lý đều không? |
| `ThrottledReceiveRequestsPerGidTopic` | Broker/quota | Backpressure, class/spec, consumer polling |
| `ConsumerLagPerGidTopic` | Group/topic | Backlog tăng, consumers offline/slow? |
| `ConsumerLagLatencyPerGidTopic` | Group/topic | **Tuổi backlog** tăng, nguy cơ vượt retention |
| `SendDLQMessageCountPerGid` | Retry/DLQ | Poison messages hoặc lỗi downstream |
| Message trace status | Per-message | Send, delivery, retry, timeout, dead-letter path |
| Business effect count | Application DB | Số order/event được xử lý đúng và duy nhất |

Alibaba Cloud có CloudMonitor/ARMS dashboards/alerts theo instance, topic, group, và message traces theo cấu hình. Trong RocketMQ 5.x, các số liệu TPS/bandwidth có thể **chuẩn hóa theo message 4 KB NORMAL** và tính hệ số với size/type; không quy đổi message count trực tiếp thành billable operations.

### 19.3. Lag theo count và lag theo thời gian

```text
Kafka-style pending count ≈ log end offset - committed group offset
RocketMQ group backlog: dùng metric do sản phẩm cung cấp cho topic/group
SMQ queue depth: số available/invisible/delayed messages theo queue metrics

Oldest message age = now - timestamp của message chưa được xử lý lâu nhất
```

Chỉ số `pending=100` có thể nhẹ nếu mỗi message xử lý 1 ms, hoặc nghiêm trọng nếu mỗi message cần 30 phút. Vì vậy đặt alert theo **count + oldest age + processing errors + business freshness**. Với FIFO, **một poison message** có thể chặn messages phía sau cùng MessageGroup dù tổng backlog chưa lớn.

### 19.4. Distributed tracing và correlation

Trong logs/traces, ghi **eventId**, business aggregateId (đã xử lý privacy), topic, group, messageKey, broker MessageId, attempt, partition/group nếu có, correlationId và downstream operation result. Không ghi full body của event nhạy cảm. Ví dụ:

```json
{
  "service": "email-worker",
  "eventId": "evt-order-1001-paid-v1",
  "topic": "orders_events_normal_v1",
  "group": "cg_email_notify_v1",
  "messageId": "broker-msg-id-example",
  "attempt": 2,
  "latencyMs": 142,
  "businessStatus": "ALREADY_PROCESSED",
  "errorCode": null
}
```

**`ALREADY_PROCESSED` không phải lỗi** nếu lần retry trùng event đã xử lý xong; hệ thống nên ACK và tăng metric duplicate suppressed. Trong khi đó `payload_hash conflict` với cùng eventId là sự cố contract nghiêm trọng, không được im lặng ACK rồi bỏ qua.

## 20. Capacity planning và FinOps: mỗi group cũng tiêu thụ tài nguyên

### 20.1. Traffic nhân theo số groups và kích thước message

Một topic nhận **10.000 messages/phút**, mỗi message kích thước **2 KiB**. Có ba groups độc lập, cả ba đều subscribe toàn bộ. Về logic:

```text
Publish logical message count:       10,000 / minute
Expected delivered group messages:   30,000 / minute
Data payload delivered (rough):      30,000 × 2 KiB ≈ 58.6 MiB / minute
```

Con số tính payload thô, **không phải hóa đơn**; broker protocol, compression, retries, message types, fan-out implementation, discounts và các lớp service khác ảnh hưởng metering. Nếu một group dùng filter chỉ chọn 5% messages, group đó có ít deliveries hơn nhưng topic vẫn lưu/publish input gốc theo semantics sản phẩm.

### 20.2. Nhóm phí cần quan sát

| Hạng mục | Phát sinh từ | Kiểm soát |
| --- | --- | --- |
| RocketMQ instance/spec | Broker capacity, send/receive quota, instance hours | Sizing theo peak TPS, p99 latency và retry headroom |
| RocketMQ topics/groups | Resource usage/fees theo edition và billing model | Tránh topic/group explosion, dọn unused resources |
| Message size/type | Payload, NORMAL/FIFO/DELAY/TRANSACTION factors | Giữ payload nhỏ; không trộn toàn file vào message |
| Retry/DLQ | Nhiều attempts, giữ data lâu, re-drive | Giới hạn retry, owner DLQ và cleanup theo retention |
| SMQ | API requests, stored messages, deliveries/long polling | Batch, long polling, TTL và visibility phù hợp |
| Kafka | Partitions, broker throughput, storage/retention, egress | Không tạo partitions thừa, chọn retention đúng |
| EventBridge | Matched/delivered events, rules/targets, DLQ | Lọc sớm, tránh loop và trùng targets |
| ECS/ACK/FC/ECI | Worker CPU, memory, invocation/duration, network | Autoscale theo backlog *có giới hạn* |
| RDS/OSS/downstream | Transactions, reads/writes, storage, data transfer | Idempotency và batch, giới hạn connection pool |
| Observability | Logs/traces/CloudMonitor/SLS/ARMS | Sampling/redaction/retention, không log full payload |

Không lấy một đơn giá USD chung cho tất cả Regions/editions. Tra **Alibaba Cloud Pricing Calculator** và billing rules của instance thật, bao gồm normalization của **message size và message type**, subscription/queue push requests, network/egress và phí downstream.

### 20.3. Backlog drain estimate

Nếu producer tạo 5.000 messages/s, consumer group xử lý 4.000/s, backlog tăng **1.000/s**. Sau 10 phút backlog tăng khoảng **600.000 messages**. Khi mở rộng để group xử lý 8.000/s mà producer vẫn 5.000/s:

```text
Net catch-up rate = 8,000 - 5,000 = 3,000 messages/s
Estimated drain = 600,000 / 3,000 = 200 s
```

Đây là ước lượng minh họa, chỉ đúng khi throughput ổn định và không có retries/poison head-of-line blocking. Nếu processing RDS chậm, tăng consumer Pods có thể làm target DB nghẽn và **drain thực tế chậm hơn**. Đặt max concurrency, HPA bounds và autoscale với guardrails thay vì luôn scale vô hạn.

### 20.4. Claim-check pattern cho payload lớn

```text
Producer uploads large document to private OSS bucket
  -> computes checksum/version/expiry
  -> publishes message {objectKey, versionId, checksum, eventId}
  -> worker validates access, fetches object, processes and commits
  -> OSS object retained for retry/DLQ/re-drive window
```

Không nhét video/PDF/ảnh nhiều MB vào SMQ 64-KB queue payload. Dùng OSS pointer nhưng phải bảo đảm object còn tồn tại trong suốt retention/re-drive, tránh signed URL hết hạn, chặn cross-tenant path traversal và cấp quyền OSS least privilege.

## 21. Troubleshooting: group không nhận message, backlog tăng hoặc gửi trùng

### 21.1. Cây chẩn đoán tổng quát

```mermaid
flowchart TD
    FAIL["Consumer báo không nhận hoặc xử lý chậm"] --> SEND{"Producer send accepted?"}
    SEND -->|Không| PROD["Kiểm tra endpoint/auth/topic type/quota/error"]
    SEND -->|Có| SUB{"Topic + group subscription đúng?"}
    SUB -->|Không| FIXSUB["Kiểm tra TAG, SQL92, group mismatch, version"]
    SUB -->|Có| ON{"Consumer online và kết nối?"}
    ON -->|Không| CON["VPC, credentials, SDK, health/restart"]
    ON -->|Có| LAG{"Lag/backlog tăng?"}
    LAG -->|Có| PERF["Group capacity, FIFO hot group, DB/OSS bottleneck"]
    LAG -->|Không| TRACE["Message trace, starting offset, retention, ack"]
    PERF --> RETRY{"Retry/DLQ tăng?"}
    RETRY -->|Có| POISON["Classify poison, fix, controlled re-drive"]
    RETRY -->|Không| SCALE["Tune concurrency/quotas, test"]
```

### 21.2. Bảng sự cố và cách phản ứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Producer `TopicNotFound` | Topic chưa tạo trên 5.x hoặc sai instance | Tạo topic đúng Region/instance, không dựa auto-create |
| Producer gửi FIFO không thành công | Topic type NORMAL, thiếu MessageGroup | Tạo FIFO topic và set message group |
| Email chỉ nhận một phần events | Email và analytics chung consumer group | Mỗi business owner một group |
| Pods cùng group nhận event không đều/mất event | Subscription TAG/topic list khác giữa Pods | So `Group details → Subscriptions` cho từng client |
| No messages dù topic có data | Group mới/offline, filter mismatch, retention/offset | Query trace, group progress, tag/property cases |
| `CROSSSLOT` | Redis issue, không phải RocketMQ | Kiểm tra đúng sản phẩm, tránh trộn incident categories |
| Lag count tăng dù consumers Running | Slow handler, retry, downstream DB/OSS throttling | Measure processing latency, inflight, target IO |
| FIFO group stuck | Một message fail/retry chặn group | Tìm poison message, xem DLQ, sửa data/code |
| Đã gửi một event nhưng có hai emails | Producer retry hoặc ACK ambiguous, thiếu inbox/provider key | Dedup `eventId` + downstream idempotency |
| Nhiều messages vào DLQ | Permanent schema errors hoặc outage retry quá giới hạn | Quarantine, fix, canary re-drive |
| Không có message trong DLQ dù retry hết | DLQ retention toggle disabled/missing topic | Kiểm tra group policy và dead-letter topic |
| SMQ queue job được chạy hai lần | Visibility timeout hết trước DeleteMessage | Tăng/extend timeout hợp lý, idempotency |
| SMQ queue job biến mất sau vài ngày | Message retention/TTL expired, DLQ policy | Durable journal/outbox và alert oldest age |
| HTTP push từ SMQ bị lỗi | Endpoint không public reachable, signature/TLS/timeout | Fix endpoint và auth, xem push retry |
| Kafka group không đọc events cũ | Offset mới `latest` hoặc retention hết | Review offset/reset policy, backup và business approval |
| Hóa đơn tăng sau thêm groups | Mỗi group nhận logical copy, retries và size factor | So billable deliveries/size, nhóm không cần thiết |

### 21.3. Runbook khi backlog gia tăng

1. Ghi **Region, instance ID, topic, group ID, event type, thời gian bắt đầu, consumer versions/SDK protocol**.
2. Lấy metrics publish rate, consume success rate, pending count/age, retries, DLQ, client concurrency và downstream DB latencies.
3. Nếu **producer rate > consumer rate**, xác định limit thực tế: broker quota, group ordering/hot MessageGroup, app CPU hoặc RDS connections.
4. Nếu source/broker khỏe nhưng consumer đang lỗi schema, **không tăng replicas để retry hàng triệu messages cùng lỗi**. Freeze/điều tiết receive, dùng DLQ/quarantine rồi sửa.
5. Nếu downstream bị 429/503, áp rate limit và backoff, có thể tạm pause consumer; theo dõi retention window để không mất khả năng khôi phục.
6. Thử fix ở Staging/canary với messages được phép, kiểm tra business idempotency trước re-drive.
7. Sau khi scale/fix, đo net drain rate, oldest message age, latency, DLQ ingress và business results.
8. Ghi event IDs, query/trace IDs, version, việc đã làm, lỗi còn tồn và corrective action.

### 21.4. Khi nào không nên replay?

Nếu business effect đã thành công nhưng broker ACK mất, **không replay một lệnh charge/payment như mới**. Nếu event đã cũ và aggregate có version cao hơn, consumer nên reject/skip an toàn hoặc reconcile nguồn đúng. Nếu DLQ chứa payload PII đã hết retention policy, cần xử lý theo chính sách chứ không tự hồi sinh dữ liệu bị yêu cầu xóa.

## 22. Bài thực hành: topic, consumer groups, subscription, FIFO và DLQ

### 22.1. Điều kiện môi trường

Tạo trong **account lab hoặc sandbox** có ngân sách/quota và quyền được cấp:

```text
Region:                        Region do lab cấp
RocketMQ instance:             5.x, gRPC SDK supported
Topic NORMAL:                  orders_events_normal_lab
Topic FIFO:                    orders_state_fifo_lab
Consumer groups:
  cg_email_lab                 concurrent
  cg_analytics_lab             concurrent
  cg_order_projection_lab      ordered
Dead-letter topic:             orders_dlq_lab (NORMAL/FIFO theo policy hỗ trợ)
Producer:                      Java CLI/Spring Boot test app
Consumers:                     2 email Pods, 1 analytics Pod, 1 projection Pod
Database:                      RDS/PolarDB lab hoặc in-memory mock có ghi rõ giới hạn
Alternative lab:               SMQ topic + 2 subscriptions tới 2 queues
```

Không dùng tên/account/Region thật của Production nếu thiếu approval. Kiểm tra **topic message type**, quota, network và phí trước khi bật. Nếu không đủ quyền, làm thiết kế + simulation/expected results, **không ghi là đã triển khai thực tế**.

### 22.2. Phần A — Tạo RocketMQ NORMAL topic và nhóm

1. Vào **ApsaraMQ for RocketMQ Console → Instances**, chọn instance RocketMQ 5.x lab.
2. Vào **Topics → Create Topic**, tạo `orders_events_normal_lab`, chọn **NORMAL**, mô tả owner và schema.
3. Vào **Groups → Create Group**, tạo `cg_email_lab` (Concurrent) và `cg_analytics_lab` (Concurrent), bật retry policy và giữ DLQ theo tùy chọn/billing thực tế.
4. Cấu hình **subscription** cho email = tag `ORDER_PAID`, analytics = `*` hoặc filter phù hợp.
5. Khởi động **hai email consumers cùng group** và một analytics consumer ở group khác. Đảm bảo tất cả email Pods có **chính xác cùng topic/filter**.
6. Publish ba events: `OrderCreated(1001)`, `OrderPaid(1001)`, `OrderPaid(1002)`. Sử dụng eventId duy nhất, payload không chứa PII.
7. **Kỳ vọng:** email group xử lý hai `OrderPaid` events (chia giữa hai Pods, không nhân hai), analytics group xử lý cả ba. Ghi broker message IDs và application event IDs.

### 22.3. Phần B — Thử thêm replicas và group thứ ba

1. Tăng email Pods từ 2 lên 4; publish 100 events với rate limit thấp.
2. Đo total deliveries của **group**, không cộng mỗi Pod rồi hiểu thành fan-out.
3. Tạo group `cg_loyalty_lab` mới, subscribe `ORDER_PAID`; đánh giá **starting progress** và chỉ kỳ vọng nhận events mới theo cấu hình đã xác nhận.
4. Ghi rõ vì sao không tạo `cg_email2_lab`, `cg_email3_lab` để “scale email”: chúng sẽ thành **những luồng độc lập**, tạo email trùng nếu cùng side effect.

### 22.4. Phần C — Thử subscription consistency

Trong **môi trường lab có thể dễ dàng khôi phục**, thay filter chỉ một email consumer sang `ORDER_CREATED` khi consumer khác giữ `ORDER_PAID`. Quan sát **group subscription details** và message consumption anomalies. **Dừng thí nghiệm ngay** sau khi có bằng chứng, khôi phục cả hai cùng filter.

Nếu môi trường không cho thử cấu hình nguy cơ bỏ messages, trình bày **mẫu sai và expected diagnostic** qua `View Distribution`; không gây mất event thật để minh họa.

### 22.5. Phần D — FIFO theo orderId

1. Tạo topic `orders_state_fifo_lab` loại FIFO và group `cg_order_projection_lab` đặt **Ordered Delivery** theo console.
2. Publish sequence `Created(1001) → Paid(1001) → Shipped(1001)` cùng `MessageGroup=order:1001`.
3. Cùng lúc publish `Created(1002) → Cancelled(1002)` với `MessageGroup=order:1002`.
4. Quan sát thứ tự trong **từng group**, không áp thứ tự toàn cục giữa hai orders.
5. Tạo một lỗi transient trong projection của order 1001 (chỉ lab), kiểm tra retry/head-of-line blocking, xem order 1002 còn được tiến hành theo khả năng SDK/instance không.
6. Trả lại handler khỏe; so aggregate versions/states ở bảng projection.

**Kỳ vọng:** thứ tự đối với cùng OrderID được giữ trong mode/SDK phù hợp, trong khi giữa hai orders có thể xen kẽ. Hãy chứng minh bằng timestamps/aggregateVersion, không khẳng định chỉ vì log console ngẫu nhiên có thứ tự đúng một lần.

### 22.6. Phần E — Retry/DLQ và idempotency

1. Bật **Retain Dead-letter Messages** cho một group lab và tạo dead-letter topic đúng message type/policy.
2. Tạo event `OrderPaid` có schemaVersion không hỗ trợ để consumer trả lỗi đúng kiểu (hoặc quarantine, tùy policy thí nghiệm).
3. Giới hạn retry count nhỏ cho lab **nếu được phép** để tránh tốn thời gian/chi phí, xác nhận message vào DLQ khi hết attempts.
4. Sửa consumer/schema validation, **canary re-drive một message** với owner approval.
5. Gây lỗi **sau database commit nhưng trước broker ACK** bằng mô phỏng có kiểm soát; xác nhận inbox `(consumerName,eventId)` giữ một business effect duy nhất dù broker redeliver.
6. Kiểm tra Group DLQ metrics, message trace và audit record. Không re-drive tự động toàn bộ DLQ.

### 22.7. Phần F — SMQ topic fan-out và competing consumers

Nếu được cấp SMQ:

1. Tạo hai **SMQ standard queues** `email_jobs_lab` và `analytics_jobs_lab`.
2. Tạo **SMQ topic** `orders_topic_lab`; lập hai **queue subscriptions**, mỗi subscription trỏ vào một queue riêng.
3. Publish một event với filtering tag hợp lệ, xem nó xuất hiện ở cả hai queue theo subscription policy.
4. Chạy hai workers cùng **email queue**; một worker `ReceiveMessage` và dùng **ReceiptHandle** để `DeleteMessage` sau business success.
5. Trong lab, nhận một message rồi không delete cho đến hết visibility timeout; chứng minh nó có thể được giao lại.
6. Bật idempotent processing theo eventId để không gửi email hai lần.
7. Giải thích **SMQ topic subscription push** và **queue worker receive/delete** là hai stages; không gộp retry metrics.

### 22.8. Phần G — EventBridge rule (tùy chọn)

Tạo một event bus/rule trong lab: match `source=orders.application`, `type=OrderPaid`, target là queue/Function Compute được hỗ trợ. Đặt event schema và retry/DLQ policy, gửi event có ID duy nhất và xác nhận target nhận một lần về business effect (duplicate delivery vẫn phải được consumer xử lý).

Không tạo event rule vòng `EventBridge → queue → EventBridge` nếu không có điều kiện dừng; loop có thể tạo phí và backlog không giới hạn.

### 22.9. Ma trận nghiệm thu

| Mã | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| T01 | Topic NORMAL | Topic đúng type/Region, producer có send ACK |
| T02 | Same-group scale-out | Hai email Pods chia tải, không nhân event |
| T03 | Cross-group fan-out | Email và analytics độc lập cùng nhận events phù hợp |
| T04 | TAG filtering | Email chỉ nhận `ORDER_PAID`, analytics nhận phạm vi đã đăng ký |
| T05 | Subscription consistency | Cùng group luôn cùng topic/filter; biết chẩn đoán mismatch |
| T06 | New group | Hiểu starting progress và retention, không hứa replay toàn lịch sử |
| T07 | FIFO setup | Topic FIFO, group ordered, producer có MessageGroup |
| T08 | Per-order ordering | AggregateVersion tăng đúng trong từng order |
| T09 | Parallel groups | Order 1002 không bị bắt buộc chờ toàn bộ 1001 |
| T10 | Retry | Lỗi transient được retry có giới hạn/backoff |
| T11 | DLQ | Poison event được retain trong dead-letter topic khi policy bật |
| T12 | Idempotency | Duplicate delivery không tạo thêm business side effect |
| T13 | Outbox | Commit RDS và event record cùng transaction |
| T14 | Message trace | Tra theo eventId/MessageId/topic/group/attempt |
| T15 | Lag monitoring | Có group backlog count/age và processing latency |
| T16 | SMQ queue | Receive/visibility/DeleteMessage đúng ReceiptHandle |
| T17 | SMQ pub/sub | Hai queue subscriptions nhận các bản logic độc lập |
| T18 | SMQ redelivery | Không delete → message có thể quay lại; consumer dedup |
| T19 | Security | Private connection, roles/secrets, không PII trong logs |
| T20 | FinOps | Ước lượng deliveries theo số groups và retry/size |
| T21 | Cleanup | Delete resources theo approval, không còn jobs/queues tính phí |

### 22.10. Báo cáo cần nộp

```text
Alibaba Cloud Region / instance / edition / SDK protocol:
Topics and message types:
ConsumerGroup list, delivery order and retry/DLQ policy:
Topic -> group -> filters -> deployed workers map:
Event schema, eventId and MessageGroup design:
Producer send count/ACK IDs:
Per-group received/processed/duplicate-suppressed counts:
FIFO per-order transition log with aggregateVersion:
Retry count / DLQ messages / manual re-drive results:
SMQ visibility/ReceiptHandle test (if applicable):
Consumer lag count/age, p95 latency and downstream capacity:
Security check, rough cost categories and cleanup status:
Unresolved risks / next actions:
```

Các kết quả **kỳ vọng** trong bài không được trình bày như kết quả đã chạy thực tế. Nếu lab dùng RDS/OSS/FC có phí, xóa đúng tài nguyên sau khi xác nhận không còn business data hoặc retention phụ thuộc.

## 23. Anti-pattern, quyết định thiết kế và checklist Production

### 23.1. Những anti-pattern thường gặp

| Anti-pattern | Vì sao gây lỗi | Phương án thay thế |
| --- | --- | --- |
| Cả email, inventory và analytics dùng **cùng consumer group** | Các dịch vụ chia nhau message, không phải fan-out | Một group riêng cho mỗi business owner |
| Mỗi Pod email một consumer group mới | Mỗi group xử lý toàn bộ event, gửi trùng email | Các replicas dùng cùng group và dedup/inbox |
| Cùng group nhưng Pods có TAG khác nhau | Subscription inconsistency, bỏ lỡ messages | Đồng nhất topic/filter trên mọi member |
| Tạo topic per order/user | Resource explosion, quota và chi phí | Domain topic + MessageGroup/key theo aggregate |
| RocketMQ 5.x topic NORMAL nhận FIFO message | Type mismatch, mất ordering semantics | Topic FIFO và group ordered chuyên biệt |
| Cố chỉnh queue count như RocketMQ OSS/4.x | 5.x managed không cho chọn queue count | Scale consumer/downstream và dùng MessageGroup granularity |
| `MessageGroup=all-orders` | Toàn bộ stream tuần tự, một poison message chặn nhóm | MessageGroup=orderId nếu phù hợp |
| Coi ordering=exactly-once | FIFO vẫn có retry/duplicate | Idempotent consumer + aggregateVersion |
| Producer gửi trước/sau commit DB mà không outbox | Crash tạo event giả hoặc mất event thật | Transactional outbox hoặc RocketMQ transaction protocol đúng |
| ACK broker trước business commit | Crash làm mất side effect | Commit/reconcile rồi mới ACK |
| Retry `INCR`, payment, email vô điều kiện sau timeout | Ambiguous outcome gây double effect | Business idempotency + provider idempotency |
| Rely on broker MessageId để dedup business event | Producer retry có thể tạo MessageId khác | Stable eventId trong payload/metadata |
| Quên bật DLQ/retain policy | Poison message bị discard sau max retries | Group DLQ topic + alert + triage owner |
| DLQ trả thẳng về original topic không rate limit | Loop retry làm tăng phí và backlog | Manual/canary re-drive có approval |
| Xem `ConsumerLag=0` là business success | Message có thể đã ACK sai hoặc downstream lỗi | Business outcome và completeness reconciliation |
| Đặt SMQ visibility timeout dưới thời gian xử lý p99 | Message redeliver khi worker còn đang chạy | Điều chỉnh timeout/extension và idempotency |
| Dùng SMQ queue như Kafka log dài hạn | Delete/retention không cho replay từ offset | Durable journal/outbox/OSS nếu cần lịch sử |
| Gửi payload nhiều MB vào queue | Vượt hạn mức, tốn phí/truyền | OSS claim-check pointer + version/checksum |
| Một event chứa PII rồi cho mọi group đọc | Rò rỉ dữ liệu theo fan-out | Topic/security partition, masked payload, ACL |
| Thêm consumer Pods vô hạn khi RDS overload | Tăng DB connections, hệ nguồn sập | Backpressure, bounded concurrency, rate limit |
| Đổi group ID ngay trong rolling deploy | Starting progress và duplicate/missed work khó kiểm soát | Plan group migration và verify offsets/subscriptions |

### 23.2. Cây quyết định nhanh

```mermaid
flowchart TD
    START["Một công việc / sự kiện bất đồng bộ"] --> FAN{"Nhiều domain phải nhận độc lập?"}
    FAN -->|Không| WORK{"Chỉ một processor, đơn giản?"}
    WORK -->|Có| SMQ["SMQ Queue / một RocketMQ group"]
    WORK -->|Không| RMQ["RocketMQ topic + domain group"]
    FAN -->|Có| EVENT{"Chủ yếu routing cloud/SaaS theo event pattern?"}
    EVENT -->|Có| EB["EventBridge bus + rules + targets"]
    EVENT -->|Không| REPLAY{"Cần Kafka ecosystem/long log replay?"}
    REPLAY -->|Có| KF["ApsaraMQ for Kafka"]
    REPLAY -->|Không| PUB["RocketMQ groups / SMQ topic subscriptions"]
    PUB --> ORD{"Cần thứ tự per-entity?"}
    ORD -->|Có| FIFO["FIFO topic + MessageGroup phù hợp"]
    ORD -->|Không| NORMAL["NORMAL topic + concurrent group"]
```

Cây quyết định chỉ là **bước định hướng**, không thay đánh giá Region support, quota, security/data residency, SDK compatibility, cost hoặc SLO. Các lựa chọn có thể kết hợp: EventBridge route tới RocketMQ/SMQ, rồi consumers xử lý theo broker semantics; mỗi stage có retry, DLQ và observability riêng.

### 23.3. Checklist trước khi đưa lên Production

- [ ] Chọn rõ **work queue** hay **pub/sub** và số nhóm nghiệp vụ cần nhận từng event.
- [ ] Có kiến trúc producer → topic/queue → group/subscription → handler → DB/OSS.
- [ ] Đã chọn đúng RocketMQ 5.x, SMQ, EventBridge hay Kafka; không trộn SDK/semantics.
- [ ] Mỗi topic có owner, message type, retention, schema contract, quota, versioning và lifecycle.
- [ ] Không tạo topic cho từng order/user; không trộn NORMAL/FIFO/DELAY/TRANSACTION trên cùng topic.
- [ ] Mỗi nghiệp vụ có group độc lập; nhiều replicas của **cùng** nghiệp vụ có chung group.
- [ ] Mọi members trong RocketMQ CLUSTERING group đăng ký **cùng tập topics/filters**.
- [ ] Có kiểm thử TAG/SQL92 filtering, properties, casing và schema change rolling deployment.
- [ ] Nếu FIFO, topic và group ordered đúng, MessageGroup granularity ổn định và không hot.
- [ ] Có business eventId, schemaVersion, aggregateVersion, occurredAt và correlationId.
- [ ] Đã ngăn dual-write bằng transactional outbox hoặc RocketMQ transactional protocol phù hợp.
- [ ] Consumer ACK **sau** commit/reconcile và có durable inbox/unique constraint.
- [ ] External side effects (payment/email/stock) có idempotency và xử lý ambiguous outcomes.
- [ ] Retry max count/backoff/total deadline được đo; poison messages có DLQ/quarantine.
- [ ] RocketMQ 5.x DLQ topic được tạo phù hợp, **Retain Dead-letter Messages** bật nếu bắt buộc.
- [ ] SMQ visibility timeout/long polling phù hợp thời gian xử lý; delete bằng ReceiptHandle.
- [ ] Kafka offset reset/commit/partition sizing được review nếu dùng Kafka.
- [ ] EventBridge rule retry/DLQ được phân biệt khỏi retry của consumer ở queue/target.
- [ ] Có runbook controlled replay, retention và cleanup của inbox/outbox/DLQ.
- [ ] Private VPC connectivity, IAM/broker ACL, TLS/credentials, least privilege và secret rotation đầy đủ.
- [ ] Event payload không chứa PII/token không cần thiết; có audit và masking trong logs/traces.
- [ ] Có producer/consumer metrics, consumer lag **count + age**, retry/DLQ và business end-to-end SLA.
- [ ] Bounded consumer concurrency/HPA scale; downstream DB/OSS limits không bị vượt.
- [ ] Đã load test skewed MessageGroups, broker throttling, consumer crash và DLQ re-drive trong Staging.
- [ ] Đã dự toán broker, số groups, message-size factors, retries, network, downstream và observability.
- [ ] Có ownership cho topic/group deprecation và cleanup; không xóa tài nguyên khi còn consumers phụ thuộc.

## 24. Tài liệu Alibaba Cloud chính thức tham khảo

Những trang sau thuộc tài liệu chính thức, đối chiếu các quy tắc sản phẩm được công bố trong **năm 2026**. Luôn kiểm tra **Region, instance edition, RocketMQ broker/SDK protocol, tài khoản/quota và phiên bản Console** trước khi áp dụng vào Production:

### 24.1. ApsaraMQ for RocketMQ 5.x

- [Topics — định nghĩa và message type](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/topic) — Topic/MessageQueue, NORMAL/FIFO/DELAY/TRANSACTION/LITE.
- [Manage topics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-topics) — tạo topic, kiểm soát message type, 5.x không cho cấu hình queue count qua Console/API (07/2026).
- [Consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups) — CLUSTERING, group delivery order, retries và consistency (03/2026).
- [Subscriptions](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/subscriptions) — group → topic/filter, multiple topics/groups, LITE_SELECTIVE.
- [Message filtering](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-filtering) — TAG và SQL92, filter mismatch.
- [Consumers](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumers) — PushConsumer/SimpleConsumer, SDK compatibility.
- [Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) — FIFO topic, MessageGroup và group delivery (03/2026).
- [Normal messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages) — decoupled delivery với concurrent consumption.
- [Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — group retry policy, Push/Simple differences.
- [Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — retention toggle và DLQ topics (06/2026).
- [Diagnose inconsistent subscriptions](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/troubleshooting-of-inconsistent-subscription-relationships-in-rocketmq) — View Distribution và client filters.
- [CloudMonitor metrics and alerts](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/monitoring-and-alerting) — producer/consumer lag, throttling và DLQ (03/2026).
- [RocketMQ dashboards](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards) — metrics chuẩn hóa message size/type.
- [Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces) — trace theo message ID, group, retry và DLQ (06/2026).

### 24.2. Simple Message Queue (SMQ, formerly MNS)

- [SMQ queue model](https://www.alibabacloud.com/help/en/mns/developer-reference/queue-queue) — queue, long polling, at-least-once và visibility (06/2026).
- [SMQ queue getting started](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-queues) — create/send/receive/delete.
- [SMQ topic getting started](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-topics) — topic fan-out và queue subscription (06/2026).
- [SMQ subscriptions](https://www.alibabacloud.com/help/en/mns/create-a-subscription) — queue/HTTP push, tag filters, retry (08/2026).
- [SMQ queue visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/visible-messages) — visible/invisible lifecycle và timeout (03/2026).
- [ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility) — extend/adjust receive lease (03/2026).
- [SMQ FIFO ordering](https://www.alibabacloud.com/help/en/mns/developer-reference/sequential-message) — FIFO queue/topic và MessageGroupId.
- [SMQ product limits](https://www.alibabacloud.com/help/en/mns/product-overview/limits) — queue/topic retention, 64-KB payload và quotas (05/2026).
- [SMQ HTTP push](https://www.alibabacloud.com/help/en/mns/user-guide/push-messages-to-an-http-server) — endpoint signature verification và delivery retry.

### 24.3. EventBridge và Kafka

- [EventBridge event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules) — event pattern, targets và routing (03/2026).
- [EventBridge retry/DLQ](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter) — backoff, fault tolerance và DLQ của event streams (03/2026).
- [ApsaraMQ for Kafka terms](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/terms) — partitions, consumer offsets và accumulated messages.
- [ApsaraMQ for Kafka FAQs](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/other-questions) — starting offsets của group mới và hành vi `latest` (09/2026).
- [ApsaraMQ for Kafka topic/group/partition quotas](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/topic-group-and-partition-quotas-of-an-instance-purchased-by-topic) — quota gắn edition và pricing model lịch sử (03/2026).

**Kết luận:** Thiết kế nhắn tin tốt bắt đầu từ *ai cần nhận một sự kiện, có cần thứ tự không, một message có thể được chạy lại thế nào và business effect được xác nhận ở đâu*. Topic tổ chức dòng dữ liệu; queue/partition tổ chức lưu trữ và song song; consumer group tách tiến độ của từng nghiệp vụ; subscription quyết định phạm vi nhận. Kết hợp **event contract, transactional outbox, idempotent consumers, retry/DLQ, quan sát lag và bảo mật** mới tạo được hệ thống đáng tin cậy trên Alibaba Cloud.





