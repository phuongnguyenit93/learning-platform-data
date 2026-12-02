# Transactional message và mẫu transactional outbox trên Alibaba Cloud

> **Chương:** Nhắn tin và xử lý sự kiện  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Xây dựng và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud, dùng RDS cho dữ liệu giao dịch, Cloud Message Queue cho truyền sự kiện bất đồng bộ, OSS cho object, ECS/ACK/SAE để triển khai dịch vụ, RAM/VPC để bảo vệ kết nối và CloudMonitor/SLS/ARMS để giám sát. Bài học tập trung vào bài toán **ghi dữ liệu và công bố sự kiện nhất quán** khi hai hệ thống độc lập không chia sẻ một giao dịch ACID.

## 1. Bài toán mở đầu: đơn hàng đã ghi nhưng sự kiện biến mất

Một ứng dụng `order-service` có logic:

```java
// PSEUDOCODE: minh họa lỗi dual write, KHÔNG phải cách triển khai an toàn.
orderRepository.save(order);       // Ghi vào RDS
rocketMqProducer.send(orderEvent); // Gửi sang broker
```

Nếu RDS commit thành công nhưng process crash trước khi gửi message, hệ thống có **đơn hàng mới nhưng không có sự kiện**. Dịch vụ kho hàng, thanh toán và báo cáo có thể không bao giờ biết đến đơn này.

Đổi thứ tự cũng không tự sửa vấn đề:

```java
// PSEUDOCODE: đảo thứ tự tạo một failure window khác.
rocketMqProducer.send(orderEvent); // Broker xác nhận
orderRepository.save(order);       // RDS transaction có thể thất bại
```

Khi đó consumer có thể nhận **`OrderCreated` nhưng order chưa từng tồn tại**. Ngoài crash còn có timeout mạng, trả ACK bị mất, database deadlock, message retry và consumer xử lý lặp.

**Câu hỏi trọng tâm:** Làm sao đảm bảo một thay đổi nghiệp vụ đã commit sẽ **được công bố cuối cùng**, và consumer áp dụng tác động an toàn, khi RDS và broker là hai tài nguyên giao dịch riêng biệt?

Hai kỹ thuật quan trọng là:

1. **Transactional message** của broker khi dịch vụ/phiên bản hỗ trợ, tiêu biểu cơ chế **half message + local transaction + transaction check** của Alibaba Cloud Message Queue for Apache RocketMQ.
2. **Transactional outbox**: ghi business record **và outbox event trong cùng RDS transaction**, sau đó một relay/CDC publisher chuyển event tới message broker.

Hai kỹ thuật liên quan nhưng **không đồng nghĩa, không tự bảo đảm exactly-once end-to-end** và không được tráo đổi tùy tiện.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả lỗi **dual write**, failure window và hệ quả của việc chỉ gọi `@Transactional` ở Spring Boot.
2. Phân biệt **DB local transaction**, **broker transactional message**, **outbox**, **inbox**, **idempotent consumer**, **saga** và **distributed transaction/2PC**.
3. Giải thích vòng đời RocketMQ transactional/half message và cơ chế broker checkback theo trạng thái transaction.
4. Thiết kế callback/transaction checker dựa vào **bằng chứng bền vững**, không dựa một biến RAM của producer.
5. Xây schema outbox và ghi event cùng order trong một transaction MySQL/PostgreSQL.
6. Thiết kế relay có claim/lease, publish ACK, retry, recovery và duplicate-safe behavior.
7. Áp dụng consumer inbox/deduplication và bảo vệ side effects như inventory/payment.
8. Phân tích eventual consistency, ordering, fan-out, schema versioning, lag, DLQ và replay.
9. Đưa ra SLO, dashboard, alert, runbook và quy trình khôi phục trên Alibaba Cloud.
10. Thực hành các kịch bản crash, timeout, broker outage và duplicate delivery trong lab.

**Giới hạn phiên bản:** Alibaba Cloud có các sản phẩm Message Queue với semantics khác nhau, gồm **Cloud Message Queue for Apache RocketMQ**, dịch vụ tương thích Kafka, Simple Message Queue (SMQ/MNS) và EventBridge. Không mặc định mọi dịch vụ có “transactional message” cùng nghĩa. API RocketMQ 4.x/5.x, loại instance, Region, SDK, transaction checker, retry, topic type và các giới hạn quota có thể khác; những đoạn liên quan SDK phải được đối chiếu với tài liệu sản phẩm đúng phiên bản. Bài dùng **pseudocode** khi không muốn gán nhầm tên method cho SDK cụ thể.

## 3. Nền tảng: business transaction và integration event

**Business transaction:** thay đổi trạng thái có ý nghĩa trong RDS, ví dụ tạo order, trừ điểm loyalty, ghi payment ledger. Việc commit phải theo quy tắc ACID của engine cấu hình đúng.

**Integration event:** thông báo cho các hệ thống khác rằng một sự kiện nghiệp vụ đã xảy ra, ví dụ `OrderCreated`, `OrderPaid`, `InventoryReserved`. Event nên thể hiện điều đã xảy ra, không phải lời hứa rằng mọi downstream đã hoàn tất.

**Command:** yêu cầu một hệ thống làm việc gì, ví dụ `ReserveInventory`. Event và command có mô hình retry, ownership và idempotency khác nhau; không đặt tên bừa khiến consumer hiểu nhầm.

### 3.1. Các bất biến nghiệp vụ

Ví dụ người bán yêu cầu:

- `OrderCreated` chỉ được công bố nếu order thật sự commit.
- Mỗi order commit phải có đường công bố event cuối cùng.
- Không trừ tồn kho hai lần vì cùng một event bị giao lại.
- Không tạo hai yêu cầu thanh toán chỉ vì consumer timeout.
- Không xử lý bản cập nhật `version=4` rồi ghi đè bằng `version=3`.
- Không rò dữ liệu tenant khác qua routing key hoặc payload.

Đây là **invariants**, mạnh hơn “broker ACK thành công”.

### 3.2. “Exactly once” nghĩa là exactly once ở đâu?

Phải phân biệt:

| Phát biểu | Ý nghĩa chính xác cần làm rõ |
| --- | --- |
| Producer gửi đúng một request | Có thể thất bại trước/khi nhận ACK |
| Broker lưu đúng một message | Phụ thuộc dedup/transaction/SDK; không nói gì về consumer side effect |
| Consumer nhận đúng một lần | Retry/redelivery/rebalance thường làm trùng |
| Consumer ghi DB đúng một lần | Có thể đạt cho một business effect bằng DB transaction + idempotency |
| Toàn hệ thống xử lý exactly once | Cần chứng minh tất cả side effects và failure domains; không tự suy từ marketing claim |

Trong thực tế event-driven, **at-least-once delivery + idempotent consumers** thường là mô hình vận hành phù hợp. “Exactly-once business effect” có thể được xây **cục bộ trong một transaction DB** với unique key/inbox; không tự mở rộng sang email, SMS hay payment provider.

## 4. Mô hình kiến trúc trên Alibaba Cloud

```mermaid
flowchart LR
    Client["Client"] --> API["Spring Boot order-service\nECS/ACK/SAE"]
    API --> RDS[("RDS MySQL/PostgreSQL\norders + outbox")]
    RDS --> Relay["Relay / CDC publisher"]
    Relay --> MQ["Cloud Message Queue\nfor Apache RocketMQ"]
    MQ --> Inventory["Inventory consumer"]
    MQ --> Payment["Payment consumer"]
    MQ --> Analytics["Analytics consumer"]
    Inventory --> IRDS[("Inventory RDS\n+ inbox")]
    Payment --> PRDS[("Payment RDS\n+ inbox")]
    Analytics --> Lake["OSS / DataWorks / BI"]
    Ops["CloudMonitor / SLS / ARMS"] -. "Lag / errors / traces" .-> API
    Ops -. "Outbox / consumer metrics" .-> Relay
    Ops -. "Queue / DLQ alerts" .-> MQ
```

Trong nhánh outbox, **RDS là hệ thống lưu trữ nguồn** của order và outbox. Broker vận chuyển sự kiện; các consumer thực thi giao dịch trong database riêng. Đường event xử lý **bất đồng bộ**, không có một ACID transaction xuyên mọi dịch vụ.

### 4.1. Không mặc định broker chứa toàn bộ business truth

- `orders` và payment ledger ở RDS chịu trách nhiệm correctness.
- Outbox event thể hiện ý định công bố đã commit.
- Broker có retention, retry, DLQ và throughput giới hạn theo dịch vụ/gói.
- OSS/Data Lake giữ dữ liệu phân tích hoặc chứng từ theo retention riêng.
- Cache Redis/Tair có thể tăng tốc trạng thái, không thay hàng đợi bền vững hoặc giao dịch RDS.

## 5. Dual-write problem: ma trận lỗi

| Thứ tự | Điểm hỏng | Kết quả |
| --- | --- | --- |
| DB commit → publish | Crash sau DB commit trước send | Có order, thiếu event |
| DB commit → publish | Send thành công nhưng ACK mất | App không biết message đã được nhận, retry có thể trùng |
| Publish → DB commit | DB rollback sau broker ACK | Consumer nhận event “ma” |
| Publish → DB commit | Consumer chạy quá sớm | Consumer query order trước khi có row |
| DB + broker API trong một hàm Spring | `@Transactional` bao quanh hàm | DB transaction không tự bao cả broker |
| Consumer ghi DB rồi ACK | Crash trước broker ACK | DB đã ghi, message giao lại |
| Consumer ACK trước ghi DB | Crash trước DB commit | Broker tưởng xong, mất business effect |
| Retry không giới hạn | Outage kéo dài | Retry storm, tăng chi phí và phá dependency |

**Chốt:** bao một method Spring với `@Transactional` chỉ kiểm soát resource transaction manager được cấu hình. JDBC transaction manager không làm RocketMQ send là một phần của RDS commit.

## 6. Vì sao không mặc định dùng giao dịch phân tán 2PC?

Hai-phase commit (2PC/XA) cố gắng phối hợp nhiều resource qua prepare/commit, nhưng:

- Không phải mọi broker/API/RDS deployment hỗ trợ XA theo cùng đặc tả.
- Có thể tăng latency, giữ locks và tạo trạng thái in-doubt khi coordinator lỗi.
- Khó triển khai qua các microservices độc lập và side effects ngoài DB.
- Managed service thường hạn chế transaction coordinator hoặc command quyền cao.
- 2PC không phải giải pháp tự động cho HTTP payment, email hoặc inventory API bên ngoài.

**Transactional message** và **outbox** giải bài toán bằng cơ chế khác nhau. Chúng chọn một điểm bền vững để quyết định event được công bố, rồi chấp nhận eventual consistency và idempotency downstream.

## 7. Chọn đúng dịch vụ Messaging/Event của Alibaba Cloud

| Dịch vụ | Vai trò thường gặp | Lưu ý liên quan giao dịch |
| --- | --- | --- |
| **Cloud Message Queue for Apache RocketMQ** | Pub/sub sự kiện và thông điệp ứng dụng, consumer groups | Có khái niệm transactional message/transaction check ở các phiên bản/tính năng hỗ trợ |
| **Cloud Message Queue for Apache Kafka** | Event streaming/log, hệ sinh thái Kafka | Kafka transactions/idempotent producer có semantics riêng; không tự gắn với RDS ACID transaction |
| **Simple Message Queue (SMQ/MNS)** | Queue/topic managed đơn giản | Không giả định có RocketMQ half-message API |
| **EventBridge** | Event routing, filtering, service integrations | Không biến nhiều resource writes thành một transaction |
| **RDS** | Business transaction/source of truth | Không tự publish message khi commit nếu chưa có outbox/integration |
| **DTS / CDC** | Truyền/đồng bộ thay đổi dữ liệu | Connector/DDL/event format và ordering phụ thuộc engine/task |

**Khuyến nghị quyết định:** nếu mục tiêu là **atomicity giữa business row và “ý định phát event”**, outbox trên cùng RDS là lựa chọn dễ chứng minh vì dựa vào **một DB transaction**. Nếu đội ngũ đã dùng RocketMQ, hiểu transaction checker và có điều kiện vận hành phù hợp, **RocketMQ transactional message** có thể hữu ích. Không chọn dựa vào tên “transactional” mà bỏ qua producer crash windows.

## 8. RocketMQ transactional message: khái niệm half message

Trong mô hình RocketMQ hỗ trợ transactional messages, producer gửi một **half/prepare message** trước. Broker giữ message ở trạng thái **chưa hiển thị cho consumer** cho đến khi producer xác nhận kết quả local transaction:

- **COMMIT:** message có thể trở nên có thể tiêu thụ.
- **ROLLBACK:** message không được công bố như một event giao dịch thành công.
- **UNKNOWN / pending:** broker có thể yêu cầu kiểm tra lại trạng thái giao dịch theo cơ chế checkback.

Mô hình logic:

```mermaid
sequenceDiagram
    participant P as Spring Boot producer
    participant B as RocketMQ broker
    participant DB as RDS
    participant C as Consumer
    P->>B: Send half / prepared message
    B-->>P: Half message accepted
    P->>DB: Execute local business transaction
    alt DB transaction commits
        DB-->>P: COMMITTED
        P->>B: COMMIT message transaction
        B->>C: Deliver visible message
    else DB transaction rolls back
        DB-->>P: ROLLED BACK
        P->>B: ROLLBACK message transaction
    else Result uncertain / producer crash
        B->>P: Transaction status checkback
        P->>DB: Query durable business result
        DB-->>P: COMMITTED / ABSENT / UNKNOWN
        P-->>B: COMMIT / ROLLBACK / UNKNOWN
    end
```

**Đây là mô hình nghiệp vụ**, không phải xác nhận thứ tự callback/method của mọi SDK RocketMQ Alibaba Cloud. Phiên bản 4.x và 5.x có producer APIs, client lifecycle và giới hạn transaction khác nhau.

### 8.1. Điểm mạnh

- Message được chuẩn bị ở broker trước khi local business transaction chạy theo cơ chế được hỗ trợ.
- Nếu local transaction không thành công, có thể quyết định rollback message.
- Nếu producer mất kết nối sau local transaction, broker có đường kiểm tra trạng thái.
- Có thể tránh tình huống “DB commit rồi mới bắt đầu send” trong những luồng được thiết kế đúng.

### 8.2. Giới hạn

- Không có nghĩa consumer chỉ nhận đúng một lần.
- Không bảo đảm giao dịch RDS + toàn bộ consumer cùng commit nguyên tử.
- Cần **transaction checker hoạt động và tra được trạng thái bền vững**.
- Broker có giới hạn thời gian check, retry, retention, topic, quota, eligibility theo phiên bản/instance.
- UNKNOWN mãi mãi không phải chiến lược: cần theo dõi và xử lý trạng thái không thể xác định.
- Giao dịch RDS có thể rollback nhưng một side effect bên ngoài đã xảy ra; không thể tự rollback email/API.
- Nếu business transaction commit nhưng checker query nhầm replica đang lag và quyết định ROLLBACK, có thể mất event hợp lệ.

## 9. Transaction checker phải dùng trạng thái bền vững

**Sai:**

```java
// PSEUDOCODE SAI: trạng thái producer RAM không tồn tại sau restart.
boolean committed = localMap.get(eventId);
return committed ? COMMIT : ROLLBACK;
```

Khi process crash, `localMap` mất; broker hỏi instance mới nhưng không tìm thấy state. Nếu trả ROLLBACK, message của giao dịch đã commit có thể bị loại.

**Đúng về nguyên lý:**

1. Gán `event_id` hoặc `business_transaction_id` duy nhất và ổn định.
2. Local transaction ghi business row **và trạng thái giao dịch bền vững** trong RDS khi phù hợp.
3. Checker query dữ liệu này qua **nguồn có semantics đủ mạnh**, thường primary/authoritative DB, không dùng read replica lag để kết luận “không tồn tại”.
4. Nếu có bằng chứng COMMITTED, trả COMMIT theo API hỗ trợ.
5. Nếu có bằng chứng rõ rollback/không thể commit theo quy trình xác định, trả ROLLBACK.
6. Nếu query timeout, read bị lỗi, hoặc không đủ căn cứ, trả UNKNOWN/retry theo hợp đồng SDK, không suy “DB unreachable” thành rollback.
7. Có giới hạn đối với trạng thái unknown theo tài liệu; giám sát số lần check/age và có hướng reconcile trước khi broker hết cửa sổ.

### 9.1. Race “không thấy row” chưa chắc là rollback

Nếu DB transaction đang chạy/không commit, checker query có thể chưa thấy row. Trả ROLLBACK ngay dựa vào một `SELECT` cho kết quả rỗng có thể sai nếu local transaction sau đó commit. Cần **state machine và timing contract**:

```text
PREPARING -> COMMITTED
          -> ABORTED

UNKNOWN/IN_PROGRESS: not enough evidence, retry/check within allowed window
COMMITTED: authoritative DB evidence
ABORTED: explicit durable cancellation or a proven non-commit condition
```

Nếu thiết kế không ghi được trạng thái aborted bền vững, cần thận trọng hơn khi phân biệt “chưa có row vì chưa xong” với “giao dịch đã rollback chắc chắn”.

### 9.2. Không dùng eventual read cho quyết định không thể đảo ngược

Đọc một read-only replica của RDS có lag để kiểm tra local commit là nguy hiểm. Replica có thể chưa thấy row và checker quyết định rollback message đã commit ở primary. Khi transaction check là một bước điều khiển tính đúng đắn, cần policy đọc phù hợp và test failover/replica lag.

## 10. Pseudocode RocketMQ transactional flow

Các SDK RocketMQ có API không giống nhau giữa phiên bản. Vì vậy đoạn sau là **pseudocode với tên hàm do bài học định nghĩa**, không phải Java SDK có thể biên dịch:

```java
// PSEUDOCODE, không phải SDK RocketMQ API.
eventId = newStableEventId();
prepared = rocketMq.prepareTransactionalMessage(
    topic = "commerce.order.events",
    key = eventId,
    body = serialize(OrderCreated(eventId, orderId, schemaVersion))
);

if (!prepared.confirmed()) {
    // Chưa có bằng chứng half message đã được chấp nhận.
    // Không bắt đầu business transaction theo workflow này.
    return failure;
}

try {
    businessTx.commitOrderAndTransactionEvidence(orderId, eventId);
    rocketMq.commitPreparedTransaction(prepared.transactionId());
} catch (KnownBusinessRollback e) {
    rocketMq.rollbackPreparedTransaction(prepared.transactionId());
} catch (UncertainOutcome e) {
    // Không đoán commit/rollback nếu kết quả RDS hoặc broker không rõ.
    rocketMq.deferToTransactionCheck(prepared.transactionId());
}
```

**Hạn chế quan trọng:** cú pháp Java này minh họa control flow và cố ý không compile; các method `prepareTransactionalMessage`/`commitPreparedTransaction`/`deferToTransactionCheck` không được tuyên bố tồn tại trên SDK. Để hiện thực, đọc chính xác Alibaba Cloud RocketMQ 4.x/5.x SDK docs, đăng ký transaction checker và kiểm tra producer lifecycle theo bản dùng.

### 10.1. Cái gì xảy ra nếu commit broker báo timeout?

Nếu local RDS commit thành công nhưng response của `COMMIT` từ broker mất, producer không biết chắc message đã công bố chưa. Không tự gửi một event mới với ID khác. Để checker/reconciliation dùng cùng `event_id` và consumer dedup. Nếu phải republish, vẫn dùng stable event ID, không tạo business duplicate.

## 11. Failure matrix của RocketMQ transactional message

| Điểm lỗi | Quan sát | Cách an toàn |
| --- | --- | --- |
| Half send chưa xác nhận | Producer không chắc broker có giữ half không | Không bắt đầu local tx theo flow yêu cầu xác nhận; điều tra uncertain send |
| Local tx rollback | Không có business state committed | Trả rollback message |
| Local tx commit, COMMIT reply mất | DB có state, broker visibility chưa rõ | Checkback/reconcile trên authoritative DB |
| Producer crash sau DB commit | Broker chưa nhận final decision | Checker ở process được phục hồi quyết định COMMIT |
| Checker không tới được RDS | Không biết giao dịch có commit | UNKNOWN nếu API hỗ trợ, bounded retries/incident |
| Checker dùng replica lag | Không thấy row mới | Không kết luận rollback dựa vào replica stale |
| Broker hết cửa sổ check | Có nguy cơ xử lý trạng thái unresolved theo policy sản phẩm | Giám sát và kế hoạch reconcile/outbox bổ sung nếu cần |
| Broker quyết định commit, consumer lỗi | Message retry/DLQ | Consumer idempotency |
| Topic/quota/config sai | Half message không được broker chấp nhận | Không commit business transaction theo workflow chưa chuẩn bị được |

**Không khẳng định exact policy broker cho trạng thái unresolved** khi chưa kiểm tra docs/instance version: giới hạn số lần check, khoảng thời gian, final disposition và alert behavior thay đổi.

## 12. Nên dùng transactional message hay transactional outbox?

| Tiêu chí | RocketMQ transactional message | Transactional outbox |
| --- | --- | --- |
| Điểm bền vững chính | Half message ở broker + trạng thái local DB để check | Business row + outbox row trong một DB transaction |
| Broker cần sẵn sàng lúc tạo transaction? | Thường cần prepare/half send thành công trước local tx | Không; API có thể commit RDS dù broker tạm ngưng |
| Phụ thuộc SDK/broker-specific feature | Có | Không ở business transaction; relay cần broker adapter |
| Phức tạp lớn | Checker và UNKNOWN state, window check, flow chính xác | Relay/CDC, lease, outbox growth, duplicate |
| Đổi broker | Cần thiết kế lại flow transaction | Giữ outbox table, đổi relay/publisher |
| Khả năng phục hồi dài hạn | Theo cơ chế broker và checker/time limits | Outbox tồn tại cho đến khi được publish/retained theo policy |
| Consuming exactly once | Không tự có | Không tự có; cần inbox/idempotency |
| Độ trễ giao hàng | Sau local transaction/commit decision | Phụ thuộc poll interval/CDC và backlog |
| Khi broker outage kéo dài | Có thể không tạo giao dịch mới theo flow | Có thể chấp nhận ghi RDS và xếp hàng outbox, tùy capacity/policy |
| Rủi ro lớn | Checker trả sai, message chưa được quyết định | Relay lỗi, outbox retention/lag quá lớn |

Hai mô hình có thể kết hợp trong hệ thống phức tạp, nhưng **không dùng kết hợp để tự giả định tạo thành atomic cross-service exactly-once**. Cần xác định một business source of truth, một execution owner và cách reconciliation.

## 13. Transactional outbox: ghi business row và event cùng một transaction

**Ý tưởng:** mỗi khi order được tạo, cùng RDS transaction sẽ:

1. Ghi vào bảng `orders`.
2. Ghi một record `outbox_events` với `event_id`, aggregate, type, payload/version.
3. Commit cả hai hoặc rollback cả hai.

Một relay/publisher riêng đọc các event chưa publish và gửi tới broker. Khi broker gặp lỗi, dữ liệu order **vẫn commit** và event chờ trong outbox. Khi broker phục hồi, relay tiếp tục gửi.

```mermaid
sequenceDiagram
    participant API as Spring Boot order-service
    participant DB as RDS
    participant Relay as Outbox relay
    participant MQ as RocketMQ
    participant C as Consumer
    API->>DB: BEGIN
    API->>DB: INSERT orders
    API->>DB: INSERT outbox_events
    API->>DB: COMMIT
    DB-->>API: Business transaction committed
    Relay->>DB: Claim unpublished outbox rows
    DB-->>Relay: Event with event_id
    Relay->>MQ: Publish integration event
    MQ-->>Relay: ACK (when received)
    Relay->>DB: Mark published / preserve audit
    MQ->>C: Deliver event (can retry)
    C->>C: Idempotent business processing
```

**Bảo đảm nội bộ:** nếu cả order và outbox nằm trong **cùng database và cùng transaction manager/connection**, commit của RDS là điểm nguyên tử bảo đảm *không có order commit mà thiếu outbox row do logic transaction*. Nhưng **broker publish không nằm trong transaction đó**.

### 13.1. “Eventual publication” có điều kiện

Outbox giúp **không mất ý định gửi** khi app crash, nhưng chỉ đạt eventual delivery nếu:

- Database còn hoạt động và outbox row không bị xóa trước giờ.
- Relay/CDC chạy lại được, theo dõi backlog và retry.
- Quyền broker/topic/kết nối hợp lệ.
- Không có lỗi payload schema vĩnh viễn bị nuốt/log rồi bỏ.
- Có quy trình xử lý poison event và orphan records.
- Broker retention và consumer processing được quản lý.

Không hứa “100% cuối cùng sẽ phát” khi hệ thống có thể bị tắt mãi mãi, thiếu quyền, event bị xóa do lifecycle hoặc lỗi không có xử lý.

## 14. Thiết kế schema MySQL cho order và outbox

Ví dụ **MySQL 8.x lab**; đổi phù hợp với RDS version/charset và nhu cầu nghiệp vụ.

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL,
    currency CHAR(3) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    created_at_utc DATETIME(6) NOT NULL,
    updated_at_utc DATETIME(6) NOT NULL
) ENGINE=InnoDB
  DEFAULT CHARACTER SET utf8mb4;

CREATE TABLE outbox_events (
    event_id CHAR(36) PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(128) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    schema_version INT NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    payload JSON NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'NEW',
    attempts INT NOT NULL DEFAULT 0,
    created_at_utc DATETIME(6) NOT NULL,
    available_at_utc DATETIME(6) NOT NULL,
    claimed_by VARCHAR(128) NULL,
    claim_until_utc DATETIME(6) NULL,
    published_at_utc DATETIME(6) NULL,
    last_error_code VARCHAR(80) NULL,
    INDEX idx_outbox_pending (status, available_at_utc, created_at_utc),
    INDEX idx_outbox_aggregate (aggregate_type, aggregate_id, aggregate_version)
) ENGINE=InnoDB
  DEFAULT CHARACTER SET utf8mb4;
```

**Không xem đây là DDL production tối ưu sẵn:** `JSON`, `CHAR(36)` UUID, indexes, status enum, partitioning, storage/collation và timestamps cần chọn theo workload/engine. Có thể dùng `BINARY(16)` cho UUID sau khi đánh giá thao tác encode/decode; schema minh họa ưu tiên dễ học.

### 14.1. Điều kiện bắt buộc

- `orders` và `outbox_events` cùng một transactional DB resource.
- Có `event_id` duy nhất, được tạo ổn định trước khi ghi.
- Payload là **sự kiện nghiệp vụ** hợp lệ tại thời điểm commit, không chứa secrets.
- `aggregate_version` cho phép phát hiện thứ tự cập nhật trên cùng aggregate.
- Event retention/replay policy được định nghĩa.
- Có indexes phục vụ pending scans, nhưng không tạo quá nhiều indexes gây write amplification.
- Có audit trail lưu trạng thái thử gửi/khôi phục phù hợp.

### 14.2. Không lưu toàn bộ object JPA vào payload

Một entity có lazy relations, PII và trường bí mật không phải integration contract. Dùng DTO event tối thiểu, explicit fields và `schema_version`, ví dụ:

```json
{
  "eventId": "4ac7128d-0891-4e98-b65f-0f3dd4d46e32",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "9001001",
  "aggregateVersion": 1,
  "tenantId": "tenant-demo",
  "occurredAtUtc": "2026-11-29T02:00:00Z",
  "data": {
    "orderId": "9001001",
    "status": "CREATED",
    "totalAmount": "125000.00",
    "currency": "VND"
  }
}
```

JSON là schema minh họa, không phải format bắt buộc của Alibaba Cloud RocketMQ. Không đưa địa chỉ giao hàng, email, access tokens hoặc chi tiết thẻ thanh toán vào mọi consumer khi không cần.

## 15. Spring Boot: viết order và outbox trong cùng transaction

Ví dụ thực tế ở tầng **JDBC** cho MySQL với `NamedParameterJdbcTemplate`, thể hiện nguyên lý transaction.

```java
import java.time.Instant;
import java.util.Map;
import java.util.UUID;

import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CreateOrderService {
    private final NamedParameterJdbcTemplate jdbc;
    private final EventJsonSerializer events;

    public CreateOrderService(
            NamedParameterJdbcTemplate jdbc,
            EventJsonSerializer events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void createOrder(long id, String trustedTenantId, String currency,
                            String amount) {
        String eventId = UUID.randomUUID().toString();
        // SQL DATETIME(6) được dùng theo UTC convention đã kiểm chứng
        // trong JDBC/session; giờ lấy theo Clock/Instant ở domain layer.
        Instant occurredAt = Instant.now();

        jdbc.update("""
            INSERT INTO orders
              (id, tenant_id, status, total_amount, currency,
               aggregate_version, created_at_utc, updated_at_utc)
            VALUES
              (:id, :tenant, 'CREATED', :amount, :currency, 1,
               UTC_TIMESTAMP(6), UTC_TIMESTAMP(6))
            """, Map.of(
                "id", id,
                "tenant", trustedTenantId,
                "amount", amount,
                "currency", currency));

        String eventJson = events.orderCreated(
            eventId, id, trustedTenantId, amount, currency, occurredAt);

        jdbc.update("""
            INSERT INTO outbox_events
              (event_id, aggregate_type, aggregate_id, aggregate_version,
               event_type, schema_version, tenant_id, payload, status,
               created_at_utc, available_at_utc)
            VALUES
              (:eid, 'Order', :agg, 1,
               'OrderCreated', 1, :tenant, :payload, 'NEW',
               UTC_TIMESTAMP(6), UTC_TIMESTAMP(6))
            """, Map.of(
                "eid", eventId,
                "agg", Long.toString(id),
                "tenant", trustedTenantId,
                "payload", eventJson));
    }
}
```

**Giả định và giới hạn:**

- `EventJsonSerializer` là interface do dự án định nghĩa; đây là ví dụ cấu trúc, chưa phải project build hoàn chỉnh.
- `amount` dùng string để tránh double floating point trong payload; production cần parse/validate bằng `BigDecimal` và enforce đúng precision/currency.
- Cả hai `jdbc.update` phải dùng **cùng DataSource và transaction manager**; không được vô tình ghi bảng outbox qua một RDS instance/connection transaction khác.
- `@Transactional` phải được Spring proxy áp dụng; self-invocation hoặc method không đi qua proxy có thể làm annotation không có hiệu lực như mong muốn.
- Với PostgreSQL, dùng dialect SQL/timestamp/JSON phù hợp và cấu hình JDBC tương ứng, không copy `UTC_TIMESTAMP(6)` từ MySQL.
- Ghi outbox là một phần của request business, không có network call tới broker trong transaction này.
- Nếu insert outbox fail, transaction phải rollback order; không catch rồi nuốt lỗi để commit business row.

### 15.1. Thử tính nguyên tử

Tạo lỗi cố ý trong lab khi insert outbox, ví dụ duplicate `event_id` hoặc kích hoạt exception trước commit. Kỳ vọng:

```text
orders row committed?       NO
outbox event committed?     NO
business result?            Failure; client retry by idempotency policy
```

Nếu order vẫn tồn tại nhưng outbox thiếu, kiểm tra transaction manager/DataSource, propagation, exception swallowing, autocommit, async task hoặc hai database resources.

## 16. @Transactional có những ranh giới cần nhớ

### 16.1. Không tự áp cho code ngoài proxy

Ví dụ `this.createOrder()` gọi trong cùng object có thể bỏ qua proxy AOP. Người dùng cần hiểu Spring transaction semantics và test bằng integration tests với DB thật, không chỉ unit mock repository.

### 16.2. Checked exceptions và rollback rules

Spring `@Transactional` mặc định rollback với unchecked exceptions theo quy tắc framework thông dụng; checked exceptions có thể cần cấu hình rollback. Nếu code catch exception khi ghi outbox rồi trả về “success”, transaction có thể commit order thiếu outbox. Viết test cho failure branch, không chỉ happy path.

### 16.3. Không gửi broker message trước khi transaction commit trong outbox path

Làm như sau là sai:

```java
@Transactional
public void createOrder() {
    orderRepository.save(order);
    rocketMq.send(event);  // Consumer có thể thấy event trước DB commit.
    outboxRepository.save(event);
}
```

Thêm outbox nhưng vẫn send đồng bộ bên trong transaction chưa giải quyết dual-write. Nếu muốn fast path publish, chỉ thực hiện sau commit và vẫn giữ relay durable như đường phục hồi; phải chấp nhận duplicate và dùng cùng event ID.

### 16.4. Không dùng RDS read replica để xác nhận commit mới nhất

Publisher/consumer cần đọc authoritative state khi quyết định correctness; replica có thể lag. Với một số read-only use case replica được dùng, nhưng **không** dùng sự vắng mặt trên replica để kết luận business transaction rollback.

## 17. Relay/outbox publisher: nhiệm vụ và state machine

Relay chịu trách nhiệm:

1. Tìm event eligible `NEW` hoặc retry khi `available_at_utc` đến hạn.
2. Claim event để nhiều worker không cố tình gửi cùng lúc.
3. Publish tới topic/queue đã chọn, đặt stable event ID/key.
4. Khi nhận broker ACK, cập nhật trạng thái publish trong RDS.
5. Nếu lỗi, retry có giới hạn, backoff, ghi error code/attempt.
6. Nếu worker crash, cho phép reclaim lease sau expiry.
7. Với poison event, tách `BLOCKED`/manual intervention thay vì bỏ hoặc retry vô hạn.
8. Theo dõi outbox backlog oldest age, throughput, error và disk growth.

Mô hình trạng thái:

```mermaid
flowchart LR
    New["NEW"] --> Claimed["CLAIMED\nwith lease"]
    Claimed --> Published["PUBLISHED\nbroker ACK observed"]
    Claimed --> Retry["RETRY\nnext eligible time"]
    Retry --> Claimed
    Claimed --> Blocked["BLOCKED\noperator review"]
    Claimed -. "Lease expires\nworker crash" .-> Retry
    Blocked --> Retry
```

**Điểm quan trọng:** lease chỉ giới hạn sự chồng chéo giữa relays, không ngăn duplicate hoàn toàn khi relay bị timeout, lease hết giữa lúc broker vẫn xử lý send hoặc ACK mất. Consumer vẫn phải idempotent.

### 17.1. Không biến outbox thành hàng đợi vô hạn không giới hạn

Với broker outage kéo dài, backlog có thể tăng tới mức chiếm disk RDS và gây nguy hiểm cho OLTP. Cần capacity planning, alerts, circuit breaker và chính sách business khi ngừng chấp nhận giao dịch mới. Không tự xóa unsent events để giải phóng dung lượng vì có thể làm mất nghiệp vụ.

## 18. Claim batch với MySQL 8.x và SKIP LOCKED

Dùng một transaction ngắn để claim một batch:

```sql
-- MySQL 8.x lab; syntax/lock support kiểm tra trên RDS version thật.
START TRANSACTION;

SELECT event_id
FROM outbox_events
WHERE status IN ('NEW', 'RETRY')
  AND available_at_utc <= UTC_TIMESTAMP(6)
ORDER BY created_at_utc, event_id
LIMIT 100
FOR UPDATE SKIP LOCKED;

-- Ứng dụng nhận danh sách event IDs và update chính các IDs đó:
-- UPDATE outbox_events
-- SET status = 'CLAIMED',
--     claimed_by = :worker,
--     claim_until_utc = DATE_ADD(UTC_TIMESTAMP(6), INTERVAL 60 SECOND),
--     attempts = attempts + 1
-- WHERE event_id IN (... IDs vừa khóa ...);

COMMIT;
```

**Đây là SQL workflow minh họa**, chưa phải một stored procedure. `... IDs vừa khóa ...` không phải cú pháp có thể chạy nguyên văn; ứng dụng dùng bind parameters. Không giữ transaction mở trong lúc gọi broker vì sẽ giữ row locks và gây contention.

### 18.1. Vì sao cần SKIP LOCKED?

Nhiều relay workers có thể chọn các rows khác nhau mà không đợi locks của batch đang claim. Nhưng:

- `SKIP LOCKED` không hỗ trợ trên mọi version; MySQL 5.7 cần chiến lược khác.
- Query có thể trả snapshot không nhất quán theo nghĩa query báo cáo; nó phù hợp cho queue-like work claiming, không dùng cho truy vấn audit.
- Có thể xảy ra starvation của một số rows nếu liên tục bị lock hoặc retries.
- ORDER BY không đủ để bảo đảm thứ tự publish qua các workers.
- Phải có index phù hợp và test isolation-level behavior.

### 18.2. Reclaim lease hết hạn

Một job riêng phát hiện:

```sql
-- MySQL example; chạy theo lô trong lab.
SELECT event_id
FROM outbox_events
WHERE status = 'CLAIMED'
  AND claim_until_utc < UTC_TIMESTAMP(6);
```

Không reset tất cả ngay khi lease hết nếu worker vẫn đang gửi và broker network chậm; dùng owner/token/fencing, lease renewals hoặc timeout cấu hình nhất quán. Reclaim có thể gây duplicate, nên consumers vẫn cần inbox.

### 18.3. Alternative: PostgreSQL

PostgreSQL cũng hỗ trợ `FOR UPDATE SKIP LOCKED` trên các version hiện đại, nhưng khác nhau ở cú pháp timestamps, conflict handling, isolation và JSON type. Không chuyển DDL MySQL `JSON`/`DATETIME`/`UTC_TIMESTAMP` nguyên văn sang PostgreSQL.

## 19. Relay crash windows: tại sao publish có thể lặp

```text
T0  Outbox event E ở trạng thái NEW
T1  Relay A claim E
T2  Relay A send E tới RocketMQ
T3  Broker ACK publish E
T4  Relay A crash trước khi UPDATE outbox status=PUBLISHED
T5  Lease hết hạn; Relay B claim E và send lại
T6  Consumer nhận E ít nhất một lần, có thể hai lần
```

Đây là tính chất cơ bản: **Không có atomic transaction chung giữa broker ACK và RDS mark-published.** Nếu update RDS trước broker ACK sẽ tạo trường hợp ngược còn nguy hiểm hơn: outbox ghi PUBLISHED nhưng message chưa được gửi.

### 19.1. Nên mark published khi nào?

Chỉ sau khi publisher có kết quả send xác nhận hợp lệ theo SDK/broker contract. Nếu response timeout/uncertain, không tự mark published. Retry dùng **cùng event_id**; chấp nhận duplicate rồi dedup tại consumer.

### 19.2. Định nghĩa trạng thái “đã gửi”

- `PUBLISHED`: publisher thấy broker ACK theo API.
- Không có nghĩa mọi consumer đã xử lý.
- Không có nghĩa báo cáo BI đã cập nhật.
- Không có nghĩa message không thể bị broker xóa theo retention.
- Không đảm bảo downstream exactly once.

Nếu cần theo dõi downstream, consumer ghi **processing state riêng** và business SLI trên quy trình cuối.

## 20. Relay polling hay CDC từ outbox?

| Tiêu chí | DB polling | CDC/binlog/WAL |
| --- | --- | --- |
| Nguồn event | Quét bảng outbox | Theo dõi commit log database |
| Độ trễ | Theo poll interval/backlog | Có thể thấp nếu connector ổn |
| RDS load | SQL queries/index scans/updates | Log read + downstream sink |
| Phức tạp | Worker, claim/lease, retry | Connector, offset/checkpoint, schema, DLQ |
| Ordering | Cần thiết kế theo aggregate | Theo source log/partition nhưng end-to-end còn nhiều điều kiện |
| Failure mode | Worker crash/lease/DB busy | Binlog retention, task lag, resnapshot, duplicate |
| Broker independence | Publisher tùy adapter | Connector/sink tích hợp cần kiểm chứng |
| Audit | Outbox status table | Offset/log pipeline + outbox table |
| Scaling | Parallel workers có limits | Partition/connector capacity |

Trên Alibaba Cloud, có thể cân nhắc **DTS/CDC hoặc công cụ tích hợp phù hợp** khi product/engine/sink/Region hỗ trợ. Không mặc định DTS tự biến bảng outbox thành RocketMQ topic với event envelope mong muốn; việc map payload, routing key, dedup và failure/replay cần thiết kế.

### 20.1. CDC cần kiểm tra retention

Nếu connector dừng lâu hơn thời gian giữ binlog/WAL và offset không còn, nó có thể không tiếp tục được từ vị trí cũ. Cần backup/snapshot/reconciliation, không tự nhảy tới offset mới nhất rồi tuyên bố không mất event.

### 20.2. Polling không mặc nhiên thua CDC

Với throughput vừa và yêu cầu dễ kiểm soát, indexed polling với batch/lease có thể dễ vận hành. CDC phù hợp volume lớn hoặc latency thấp nhưng tạo thêm dependency, chi phí và quy trình khôi phục. Chọn theo **đo lường thực tế**: p95 event lag, database load, cost, failure recovery và team expertise.

## 21. Giữ thứ tự event theo aggregate

Một order có thể phát:

```text
OrderCreated(order=42, version=1)
OrderPaid(order=42, version=2)
OrderCancelled(order=42, version=3)
```

Không bảo đảm global ordering qua nhiều partitions/workers. Relay claim song song có thể gửi version=2 trước version=1 nếu mỗi event ở worker khác nhau.

### 21.1. Nguyên tắc ordering

- Có `aggregate_id` và `aggregate_version` tăng theo transaction.
- Routing key có thể dùng aggregate ID để gom về partition/message group khi broker/topic hỗ trợ, nhưng cần xác minh behavior của Alibaba Cloud RocketMQ edition/version.
- Tách per-aggregate serial publish nếu business cần causal ordering; tránh lock toàn hệ thống.
- Consumer có `last_processed_version` bền vững và xử lý duplicate/out-of-order.
- Không xử lý version 3 như version tiếp theo nếu version 2 còn chưa có, trừ khi event là full snapshot với rule khác.
- Replay từ DLQ có thể đưa event cũ trở lại; version checks vẫn phải áp dụng.

### 21.2. Consumer xử lý out-of-order thế nào?

| Tình huống | Gợi ý |
| --- | --- |
| Nhận lại version đã xử lý | No-op theo event_id/version |
| Nhận version hiện tại+1 | Áp dụng transaction và cập nhật version |
| Nhận version tương lai bỏ qua khoảng | Defer/retry/reconcile, không tự lấp khoảng |
| Event là state snapshot | Có thể upsert nếu version lớn hơn, theo contract |
| Event là delta `+5` | Cần đảm bảo thứ tự và không áp hai lần |

Một số sự kiện độc lập không cần ordering giữa aggregates; tránh thiết kế single-thread toàn hệ thống không cần thiết.

## 22. Consumer inbox: ranh giới của idempotent processing

Consumer có thể nhận cùng `event_id` nhiều lần do:

- Broker redelivery khi ACK bị mất.
- Relay republish sau crash.
- Consumer group rebalance.
- Operator replay DLQ.
- Manual retry khi outcome không chắc.
- Network partition hoặc visibility timeout (theo broker).

Để không áp cùng business effect hai lần, tạo **inbox table** với unique key theo **consumer identity và event ID**.

```sql
-- MySQL lab:
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id CHAR(36) NOT NULL,
    processed_at_utc DATETIME(6) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB
  DEFAULT CHARACTER SET utf8mb4;
```

Unique key chỉ bảo vệ những event được đánh dấu. **Mark processed phải nằm trong cùng local transaction** với business DB update để tránh inbox đã đánh dấu nhưng side effect chưa commit.

### 22.1. Consumer transaction

```mermaid
sequenceDiagram
    participant MQ as RocketMQ
    participant C as Inventory consumer
    participant DB as Inventory RDS
    MQ->>C: Deliver event E
    C->>DB: BEGIN
    C->>DB: Insert unique inbox (consumer, E)
    alt Event not processed
        C->>DB: Apply inventory business effect
        C->>DB: COMMIT
        C-->>MQ: ACK
    else Event already processed
        C->>DB: No-op / finish transaction
        C-->>MQ: ACK
    else DB failure
        C->>DB: ROLLBACK
        C-->>MQ: NACK / retry according to SDK
    end
```

Ở đây, **một message có thể được nhận nhiều lần nhưng một local DB effect có thể chỉ commit một lần** nếu unique key, transaction boundaries và code đúng. Broker ack vẫn có thể mất, tạo redelivery được coi no-op.

## 23. MySQL idempotent consumer: ví dụ thực hành

Ví dụ Spring JDBC minh họa logic **chỉ bên trong một MySQL database**. Interface event/parser do dự án định nghĩa; mã chưa tích hợp SDK RocketMQ cụ thể.

```java
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReserveInventoryHandler {
    private final NamedParameterJdbcTemplate jdbc;
    public ReserveInventoryHandler(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean handle(ReserveInventoryEvent event) {
        // MySQL-only lab: bảng inbox chỉ có một unique key gồm consumer/event.
        int inserted = jdbc.update("""
            INSERT IGNORE INTO consumer_inbox
              (consumer_name, event_id, processed_at_utc)
            VALUES (:consumer, :event, UTC_TIMESTAMP(6))
            """, Map.of(
                "consumer", "inventory-reserver-v1",
                "event", event.eventId()));

        if (inserted == 0) {
            // Đã xử lý (hoặc bị IGNORE vì nguyên nhân khác: cần review warnings).
            return false;
        }

        int updated = jdbc.update("""
            UPDATE inventory
               SET available = available - :units
             WHERE tenant_id = :tenant
               AND sku = :sku
               AND available >= :units
            """, Map.of(
                "units", event.units(),
                "tenant", event.tenantId(),
                "sku", event.sku()));

        if (updated != 1) {
            throw new IllegalStateException("Inventory not reservable");
            // Transaction rollback cả inbox insert.
        }
        return true;
    }
}
```

**Cảnh báo thiết kế:**

- `ReserveInventoryEvent` và bảng `inventory` chưa được định nghĩa ở đây; code minh họa semantics, không phải dự án build hoàn chỉnh.
- `INSERT IGNORE` là cú pháp **MySQL** và có thể chuyển một số lỗi dữ liệu thành warning; production nên kiểm soát warning/constraints, chọn SQL upsert/dedup chính xác và không coi mọi `inserted == 0` đều là duplicate.
- Ví dụ dùng `NamedParameterJdbcTemplate` để bind tham số; ở production cần cấu hình transaction manager và rollback rules đúng với DataSource.
- Cả inbox và inventory phải nằm trong cùng DataSource/transaction manager; nếu inventory ở DB khác, cần thiết kế saga/compensation khác.
- Khi `available` không đủ, không retry vô hạn một event mãi mãi nếu đó là kết quả nghiệp vụ; cần ghi `InventoryReservationRejected` hoặc trạng thái failure bền vững theo domain workflow.
- `eventId` phải ổn định, không để producer tạo ID mới cho mỗi lần retry; phải xác thực tenant và schema.
- Consumer SDK ACK **sau khi transaction kết thúc thành công**; không ACK ở giữa.
- Với event khác nhau nhưng cùng order business action, cần **business idempotency key** (ví dụ `order_id`) ngoài event ID, nếu producer có thể phát hai event IDs cho cùng ý định.

### 23.1. Cập nhật version cũng cần khóa/condition

Nếu consumer cần xử lý các phiên bản order event theo thứ tự, đọc và cập nhật `last_seen_version` trong cùng transaction với business state, dùng row locks/optimistic compare-and-set tùy engine. Inbox chống redelivery của **cùng ID**, nhưng không tự chống hai IDs khác nhau có cùng nội dung hoặc event đến sai thứ tự.

## 24. Idempotency không dừng ở inbox: HTTP/payment/email

Một consumer nhận `OrderPaid` rồi gọi cổng thanh toán, gửi email hoặc tạo shipment:

```text
T0  Consumer gọi payment provider
T1  Provider thực hiện charge
T2  Response về client bị timeout
T3  Consumer retry charge
T4  Khách hàng có thể bị charge hai lần
```

Inbox trong RDS **không** làm external provider tham gia cùng transaction. Cần:

- Dùng **idempotency key** mà provider hỗ trợ và giữ ổn định theo business operation.
- Kiểm tra provider state trước khi retry uncertain outcome.
- Ghi state machine trong DB: `REQUESTED` → `SUCCEEDED`/`FAILED`/`UNKNOWN`.
- Reconcile với payment provider thay vì tạo request mới vô điều kiện.
- Với email/SMS, chấp nhận/tránh duplicate theo policy, có durable notification log.
- Xem saga và compensation nếu nhiều services có tác động riêng.

### 24.1. Business key quan trọng hơn event ID trong một số nghiệp vụ

Nếu client gửi request tạo order hai lần với hai HTTP request IDs, producer có thể tạo hai `OrderCreated` events hợp lệ về mặt kỹ thuật. Inbox theo event ID sẽ xử lý cả hai. Muốn không tạo hai order/charge phải có business idempotency key, unique constraint và domain rule **trước khi phát event**.

## 25. Event schema, compatibility và versioning

Một integration event là **hợp đồng liên dịch vụ**. Không thay payload tùy ý mà không kiểm tra consumers.

### 25.1. Envelope nên có

- `event_id` ổn định và duy nhất.
- `event_type` và `schema_version`.
- `aggregate_type`, `aggregate_id`, `aggregate_version`.
- `tenant_id` từ trusted context.
- `occurred_at_utc` (business event time) và `published_at` nếu cần.
- `trace_id/correlation_id` ở dạng cho phép, không chứa PII.
- `data` tối thiểu theo contract.
- Optional `causation_id` để nối chuỗi command/event.
- Retention/classification và metadata routing nếu yêu cầu.

### 25.2. Thay schema theo expand-contract

Ví dụ version 1:

```json
{"eventType":"OrderCreated","schemaVersion":1,"data":{"orderId":"42"}}
```

Version 2 thêm field nullable:

```json
{"eventType":"OrderCreated","schemaVersion":2,"data":{"orderId":"42","currency":"VND"}}
```

Consumer phải xử lý đúng version được hỗ trợ hoặc reject/defer có kiểm soát; không tự assume field `currency` luôn tồn tại trong event lịch sử. Không thay ý nghĩa `orderId` hoặc money precision mà chỉ tăng version rồi xem là tương thích.

### 25.3. Đừng nhầm event schema với database schema

Một RDS column rename không bắt buộc đổi integration field nếu event contract ổn định. Ngược lại, chuyển event schema có thể yêu cầu consumer deploy dù DB schema không đổi. Giữ các version và compatibility tests độc lập.

## 26. Routing key, topic và consumer groups

Trên broker event, **topic** là kênh trao đổi logic; **consumer group** và **subscription** quyết định ai nhận hoặc cùng chia sẻ công việc theo semantics dịch vụ.

Một đề xuất cho commerce:

```text
Topic: commerce.order.events
  Message key: event_id hoặc aggregate_id theo mục đích
  Event types:
    OrderCreated
    OrderPaid
    OrderCancelled

Consumer groups:
  inventory-reservation
  payment-orchestration
  analytics-projection
  notification-dispatch
```

Không đặt mỗi email hoặc số điện thoại vào message key; metadata routing thường xuất hiện ở logs/console. Topic cần version/retention/permission/throughput hợp lý.

### 26.1. Fan-out không có nghĩa nhiều subscriber dùng một group

Trong nhiều message queue systems, nhiều consumers thuộc **cùng một consumer group** chia sẻ xử lý một message, còn những group độc lập nhận bản sao logic để thực hiện chức năng khác. Nhưng semantics cụ thể của RocketMQ subscription/model và topic/instance type phải được xác minh.

Nếu `inventory` và `analytics` cùng group do cấu hình nhầm, có thể không phải mỗi hệ thống đều nhận mọi order event. Thiết kế **mỗi bounded context có group riêng**, scale instances trong group theo throughput.

### 26.2. Message key và ordering key khác nhau

- `event_id` phục vụ deduplication/tracing.
- `aggregate_id` phục vụ grouping/ordering theo một entity khi feature hỗ trợ.
- `tenant_id` phục vụ routing/authorization theo domain; không dùng tenant as a high-cardinality topic mặc định.
- `trace_id` phục vụ observability, không phải business identity.

Một key không tự thay thế mọi chức năng. Duy trì envelope rõ ràng và kiểm tra giới hạn header/properties do sản phẩm hỗ trợ.

## 27. Retry, backoff và Dead Letter Queue

Không phải lỗi nào cũng retry giống nhau:

| Lỗi | Phân loại | Phản ứng |
| --- | --- | --- |
| Broker tạm unavailable | Transient | Retry bounded + exponential backoff/jitter |
| DB deadlock/connection timeout | Có thể transient | Retry theo transaction boundary an toàn |
| Payload không đúng schema | Permanent cho version hiện tại | Quarantine/DLQ và sửa mapping |
| Consumer thiếu quyền topic/DB | Configuration/security | Alert; khắc phục quyền đúng scope |
| Inventory không đủ | Business decision | Ghi trạng thái rejection, không retry vô hạn |
| Duplicate event đã xử lý | Expected redelivery | No-op và ACK |
| Event đến trước dependency | Temporal/ordering | Defer/retry có giới hạn, reconcile nếu lâu |
| Payment provider timeout | Ambiguous external outcome | Kiểm tra idempotency key/provider state |
| Outbox row publish chậm vì backlog | Capacity | Scale/throttle, không xóa event chưa gửi |

### 27.1. Exponential backoff

Công thức minh họa:

```text
delay_attempt_n = min(max_delay, base_delay * 2^(n-1)) + random_jitter

base_delay = 1s
max_delay  = 60s
jitter     = 0..500ms
```

Đây là chính sách ứng dụng/relay minh họa, không phải cấu hình mặc định RocketMQ. Trên broker có retry policy và DLQ semantics theo version/consumer mode; không phát triển vòng retry riêng gây vòng lặp với broker retries mà chưa hiểu cơ chế đó.

### 27.2. DLQ không phải nơi bỏ dữ liệu để quên

Dead Letter Queue lưu những message vượt số lần xử lý cho phép hoặc bị tách theo cơ chế broker khi hỗ trợ. Cần:

- Có alert theo `DLQ growth` và oldest age.
- Ghi reason code, event ID, payload schema version và owner.
- Thiết kế replay tool có xác thực quyền, dry-run, idempotency và audit.
- Kiểm tra business ordering khi replay event cũ.
- Không log PII/raw payload công khai.
- Biết retention của DLQ có hạn; backup/reconciliation cho sự kiện quan trọng nếu yêu cầu.

Một outbox event bị lỗi serialization vĩnh viễn **không nên** bị xóa sau 10 lần retry; đánh dấu `BLOCKED`, tạo incident và sửa/reprocess có kiểm chứng.

## 28. Replay, TTL, retention và poison messages

Sự kiện có nhiều mốc retention khác nhau:

- Outbox row nằm trong RDS đến khi publisher xác nhận, rồi theo policy giữ audit.
- Broker message có retention theo gói/loại topic.
- Consumer inbox cần retention **ít nhất theo replay horizon mong muốn** hoặc cần idempotency bền vững thay thế.
- DLQ cũng có retention riêng.
- BI/OSS archive có thể giữ lâu hơn broker nhưng không tự là replay source tương thích.

### 28.1. Một lỗi phổ biến: xóa inbox sớm

Giả sử inbox chỉ giữ 7 ngày, nhưng operator replay sự kiện 30 ngày tuổi. Consumer quên `event_id`, coi là mới và có thể trừ kho lần nữa. Cần quyết định:

1. Retention inbox phù hợp replay/backfill horizon.
2. Durable business operation key/unique constraint tồn tại lâu dài.
3. Replay lọc/so sánh trạng thái nghiệp vụ trước side effect.
4. Với hành động không thể đảo ngược, cần reconciliation và approval trước replay.

Không đặt retention dựa trên “broker giữ 3 ngày” nếu vẫn có sự kiện được replay từ kho lâu dài.

### 28.2. Event payload có schema cũ

Replay phải hỗ trợ version đã từng phát. Nếu code mới chỉ deserialize version 3 nhưng archive chứa version 1, cần migration adapter/upcaster/compatibility route hoặc quá trình chuyển đổi theo review. Không tự xóa những event “quá cũ” nếu cần audit pháp lý.

## 29. Eventual consistency và UX

Sau khi API tạo đơn hàng, hệ thống có thể ở trạng thái:

```text
T0: order committed RDS; outbox NEW
T1: API returns 201 with orderId, status=PENDING_RESERVATION
T2: relay sends OrderCreated
T3: inventory consumer reserves stock
T4: inventory publishes InventoryReserved
T5: order-service updates order status
T6: client GET order sees RESERVED
```

**Không hứa T1 đã hoàn tất tồn kho/thanh toán**. UI/API nên công bố workflow state rõ và có timeout/reconciliation:

- `CREATED`: RDS commit.
- `PENDING_INVENTORY`: đang chờ.
- `RESERVED`: kho xác nhận.
- `REJECTED`: không đủ hàng.
- `PAYMENT_PENDING`: đang điều phối thanh toán.
- `COMPLETED`: nghiệp vụ hoàn tất theo định nghĩa.
- `FAILED_COMPENSATION_REQUIRED`: cần xử lý/đền bù.

Nếu tính năng bắt buộc synchronous consistency ở thời điểm client nhận response, có thể chọn synchronous call hoặc mô hình khác phù hợp; nhưng phải phân tích failure/timeout/transaction boundaries.

### 29.1. Read-your-writes và nguồn trạng thái

API nhận request tạo order có thể trả order ID từ RDS ngay; consumer projection/analytics chưa cập nhật. Nếu client query read model ngay lập tức, có thể thấy `404` tạm. Cần retry nhẹ, load từ RDS authoritative state khi đúng chính sách, hoặc trả `202 Accepted` cùng job/status resource.

Không tự coi eventual consistency là lỗi; nó là trade-off phải được giải thích và giới hạn bằng SLO.

## 30. Saga và compensation cho business workflow nhiều dịch vụ

Outbox bảo đảm ý định phát event sau local commit; nó không điều phối toàn bộ chuỗi nhiều local transactions. Với đơn hàng:

```mermaid
flowchart TD
    Create["Order CREATED"] --> Event["OrderCreated event"]
    Event --> Reserve["Inventory reserve"]
    Reserve --> Stock{"Stock available?"}
    Stock -->|No| Reject["InventoryRejected"]
    Stock -->|Yes| Pay["Payment request"]
    Pay --> Paid{"Payment confirmed?"}
    Paid -->|Yes| Confirm["Order CONFIRMED"]
    Paid -->|No| Release["Release inventory"]
    Reject --> Cancel["Order CANCELLED"]
    Release --> Cancel
```

Đây là một **Saga-style state machine**. Mỗi local step có transaction, event/outbox và idempotency riêng. Khi một bước fail sau khi bước trước đã commit, cần **compensating action** (ví dụ release reservation) chứ không có một `ROLLBACK` xuyên RDS, RocketMQ và payment provider.

### 30.1. Compensation không phải đảo ngược thời gian

Refund tiền không đồng nghĩa một payment chưa từng xảy ra. Audit ledger phải ghi cả charge và refund. Tương tự, hủy shipment sau khi đã gửi có thể không khả thi. Thiết kế compensation theo nghiệp vụ và có trạng thái xử lý thủ công khi không thể tự động.

### 30.2. Saga orchestration và choreography

- **Choreography:** services phản ứng events, ít coordinator trung tâm nhưng lineage/debug khó hơn.
- **Orchestration:** một coordinator giữ state và gửi commands, dễ nhìn toàn workflow nhưng là dependency cần HA/recovery.

Không dùng một event handler “bí mật” điều phối mọi bước nhưng không lưu state; sẽ khó restart đúng sau crash.

## 31. Bảo vệ API khỏi client retry và hai order khác nhau

Transactional outbox chỉ bảo đảm atomicity giữa order row và outbox row trong một transaction. Nếu client retry HTTP `POST /orders` sau timeout, có thể tạo **hai orders khác nhau**, mỗi order có event hợp lệ.

### 31.1. HTTP idempotency key

Thiết kế API:

```text
POST /orders
Idempotency-Key: checkout-5ca3b...

Body: {...}

Same key + same payload -> same business result
Same key + conflicting payload -> conflict
```

Lưu mapping key → order/result bằng **unique constraint** trong RDS cùng transaction tạo order/outbox. Thời gian giữ key cần phù hợp retries của client và business risk. Không chỉ đặt key trong Redis có TTL mà không có RDS truth nếu duplicate charge có hậu quả lớn.

### 31.2. Mọi tầng có idempotency khác nhau

| Tầng | Key | Rủi ro bảo vệ |
| --- | --- | --- |
| HTTP API | Client idempotency key | Duplicate business creation |
| Outbox | Event ID | Double publish/retry |
| Consumer inbox | Consumer group + event ID | Duplicate DB effect |
| Business aggregate | Order/operation ID, version | Hai events khác ID cho cùng một action |
| External payment | Provider idempotency key | Double charge |
| Reporting | Business ID + event version | Double counting |

Một bộ key không thay thế các key còn lại.

## 32. Bảo đảm thứ tự với optimistic concurrency

Giả sử consumer nhận `InventoryReserved(order=42, version=2)` rồi sau đó nhận lại `OrderCreated(version=1)`:

- Nếu event là **delta**, không được apply version 1 muộn để “quay lùi” state.
- Nếu event là **snapshot đầy đủ**, có thể bỏ snapshot có version thấp hơn current.
- Nếu event phải áp tuần tự, version 2 có thể phải đợi version 1 được xử lý.
- Nếu version gap quá lâu, cần reconcile từ source hoặc DLQ/manual intervention.

Một mẫu SQL **MySQL lab**:

```sql
UPDATE order_projection
SET status = :new_status,
    last_version = :incoming_version
WHERE order_id = :order_id
  AND last_version = :expected_previous_version;
```

Nếu updated rows = 0, không có nghĩa đơn hàng lỗi; có thể là duplicate, version gap, missing aggregate hoặc concurrent update. Consumer phải phân biệt theo query bền vững và policy. SQL placeholders do JDBC bind, không gửi nguyên văn vào CLI.

### 32.1. Ordering trong outbox relay

Claim nhiều outbox events của **cùng aggregate** ở nhiều workers có thể đảo thứ tự publish. Nếu strict per-order ordering là invariant, cần một trong:

- Partition/queue strategy theo aggregate ID với producer order được bảo đảm.
- Serial claim per aggregate hoặc per-shard worker mapping.
- Causal version check/defer tại consumer.
- Thiết kế event là snapshot có version để skip stale.

**Chỉ đặt `aggregate_version` trong payload không tự bảo đảm broker gửi đúng thứ tự.** Nó cho phép consumer phát hiện/tránh một số sai lệch.

## 33. RocketMQ transactional message trong Spring Boot: cấu trúc tích hợp

Đội kỹ thuật cần xác định SDK/version trước khi viết code production. Một cấu trúc hợp lý:

```text
OrderApplicationService
  -> RocketMqTransactionalPublisher (adapter, version-specific)
      -> transaction lifecycle (half/commit/rollback)
      -> OrderLocalTransactionService
      -> OrderTransactionChecker
          -> authoritative RDS state
          -> retry/UNKNOWN when uncertain
  -> Metrics / audit / tracing
```

### 33.1. Tránh chạy local transaction trong checker

Checker **đọc trạng thái đã được commit** để quyết định, không tạo lại order hoặc thực hiện payment. Nếu một instance mới nhận checkback, nó phải có thể kiểm chứng bằng durable event/business transaction ID.

### 33.2. Trạng thái UNKNOWN có vòng đời

Ghi metrics:

```text
rocketmq_transaction_half_accepted_total
rocketmq_transaction_local_commit_total
rocketmq_transaction_local_rollback_total
rocketmq_transaction_check_total
rocketmq_transaction_check_unknown_total
rocketmq_transaction_unresolved_age_seconds
```

Đây là **tên metric minh họa của ứng dụng**, không phải metrics mặc định từ Alibaba Cloud. Số lần check/timeout/reconciliation phải được đánh giá theo khả năng broker cụ thể.

### 33.3. Producer instance restart và checker recovery

Test trong lab:

1. Gửi half message.
2. Commit local DB.
3. Ngắt/kết thúc producer trước khi final decision được gửi.
4. Khởi động producer/transaction checker qua đường SDK được hỗ trợ.
5. Xác minh checker tra RDS authoritative DB và quyết định commit.
6. Consumer nhận event và xử lý idempotent.
7. Thử tình huống DB không thể đọc: checker không trả rollback sai.
8. Quan sát timeout/recheck limit và trạng thái cuối thực tế.

Không mô phỏng bằng cách kill production instance hoặc tự can thiệp broker internal state.

## 34. Khi broker outage: chính sách kinh doanh khác nhau

Transactional message và outbox có trade-off về đường write.

### 34.1. Transactional message

Trong mô hình cần xác nhận half message trước local transaction, nếu broker unavailable, ứng dụng có thể phải **từ chối/tạm dừng giao dịch mới**. Điều này có thể phù hợp khi nghiệp vụ không chấp nhận tồn tại order mà không có cơ chế event đã chuẩn bị. Tuy nhiên nó làm availability của business write phụ thuộc broker.

### 34.2. Transactional outbox

Nếu RDS khỏe nhưng RocketMQ unavailable:

- API tạo order vẫn có thể commit cùng outbox.
- Relay tích lũy backlog và retry.
- Downstream chậm; inventory/payment chưa hoàn tất.
- Outbox table/disk có thể tăng mạnh.
- Cần chính sách tạm dừng traffic hoặc giảm tốc khi backlog vượt giới hạn.

### 34.3. Backpressure

```text
Incoming orders per second = 300
Outbox events per order    = 2
New events per second      = 600

Broker outage duration     = 2 hours
Approx. queued events      = 600 × 7200
                            = 4,320,000 events

If avg event row footprint ~ 1 KiB (simplifying):
Raw payload alone ~ 4.1 GiB
Actual RDS disk usage > payload
(indexes, logs, fragmentation, metadata, backups)
```

Tính toán minh họa, không tính load của retries, side effects hoặc schema compression. Nếu broker outage 24 giờ, backlog tăng xấp xỉ 12 lần; đừng không giới hạn outbox rồi tin “RDS auto-expand” sẽ cứu mọi SLO và ngân sách.

## 35. Observability end-to-end: từ order commit tới consumer DB effect

Một trace/metric hữu ích nối:

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as RDS
    participant Relay as Outbox relay
    participant MQ as RocketMQ
    participant Consumer as Inventory
    API->>DB: Commit order + outbox E
    Note over API,DB: committed_at_utc
    Relay->>DB: Fetch/claim E
    Relay->>MQ: Publish E
    Note over Relay,MQ: published_at_utc
    MQ->>Consumer: Deliver E
    Consumer->>Consumer: Inbox + inventory DB commit
    Note over MQ,Consumer: processed_at_utc
```

### 35.1. Nhóm signals

| Nhóm | SLI/metric đề xuất | Điều báo động |
| --- | --- | --- |
| Outbox | Pending count, oldest age, retries, blocked count | Event backlog tăng |
| Relay | Publish success/error, p95 publish latency | Broker/network hoặc quota gặp vấn đề |
| Broker | Queue lag, message backlog, retry/DLQ count | Consumers không theo kịp |
| Consumer | Process p95, failure rate, duplicate no-op | DB dependency hoặc poison event |
| Business | Commit-to-processed latency theo event | Workflow không đạt SLO |
| RDS | CPU/IOPS/storage, deadlocks, lock waits | Outbox/consumer DB ảnh hưởng OLTP |
| Security | Auth failures, unexpected topic access | RAM/ACL/network drift |
| Durability | Outbox pending older than retention/replay horizon | Nguy cơ mất sự kiện |
| Costs | Messages/s, storage, retries, cross-Zone | Bill hoặc overprovision bất thường |

### 35.2. Tính latency đúng

```text
publish_lag = published_at_utc - committed_at_utc
consume_lag = processed_at_utc - published_at_utc
end_to_end_lag = processed_at_utc - committed_at_utc
```

Mốc giờ giữa các máy có thể có clock skew; ưu tiên timestamp nguồn chuẩn/DB hoặc instrumentation có logic phù hợp. Không cộng p95 publish và p95 consume rồi gọi là p95 end-to-end; đo qua từng event ID hoặc phân phối end-to-end.

### 35.3. Correlation ID không phải business ID

Trace ID kết nối request/chains, còn event ID hỗ trợ dedup/replay. Khi consumer xử lý lại sau nhiều giờ, nó có thể tạo trace span mới nhưng vẫn giữ event ID cũ và causation context. Không đưa full user email/thẻ thanh toán vào tracing tags.

## 36. SLA, SLO và chỉ số dữ liệu

Ví dụ SLO nội bộ:

- 99% `OrderCreated` committed events được consumer inventory **xử lý hoặc từ chối hợp lệ** trong 60 giây.
- 99,9% outbox events được relay publish trong 5 phút.
- Không có outbox events ở `BLOCKED` quá 15 phút mà không alert.
- Mọi payment state transitions có reconciliation với provider/ledger.
- Duplicate events không làm trừ inventory hay charge thêm.

**Các số này chỉ là ví dụ**, không phải SLA mặc định Alibaba Cloud RocketMQ hoặc RDS.

### 36.1. Phân biệt processing success

- `ACK_SUCCESS`: broker được consumer xác nhận theo API.
- `DB_COMMITTED`: consumer đã lưu business effect.
- `BUSINESS_REJECTED`: consumer xác định hết hàng, nhưng event đã xử lý hợp lệ.
- `RETRY_PENDING`: chưa có quyết định.
- `DLQ/BLOCKED`: cần can thiệp.

Một event từ `OrderCreated` được xử lý để trả `InventoryRejected` có thể là **processing success về mặt kỹ thuật**, dù đơn hàng không thể hoàn tất. Dashboard phải tách hai khái niệm.

### 36.2. SLO phải có mẫu số rõ

Không chỉ đếm messages đã đến consumer; nếu outbox relay chết, messages **chưa từng vào broker** và mẫu số broker sẽ bỏ sót. Mẫu số của business event delivery cần bắt đầu từ **RDS committed outbox events** trong cửa sổ.

## 37. Throughput và capacity planning

Giả định:

```text
Peak API writes:         500 orders/s
Average emitted events:  2.5/order
Outbox input rate:       1,250 events/s

Average payload bytes:   1,000 B
Payload ingestion:       ~1.25 MB/s (decimal)

Relay sustainable send:  1,800 events/s
Consumer effective cap:  1,000 events/s
```

Mặc dù relay publish đủ nhanh (1.800 ≥ 1.250), consumer không theo kịp (1.000 < 1.250). Broker backlog tăng khoảng **250 events/s**, chưa tính retries và partition skew. Không kết luận pipeline khỏe chỉ từ outbox queue trống.

### 37.1. Sizing có nhiều giới hạn

- Relay poll/index scan, batch size và số connections RDS.
- Broker throughput/quotas/topic types, network bandwidth.
- Số partitions/queues, ordering constraints, hot aggregate keys.
- CPU/memory và connection pool của consumers trên ECS/ACK/SAE.
- Database write IOPS/locks, indexes và inbox growth.
- Payload serialization/compression cost.
- DLQ/retry traffic và backfill/replay bursts.
- Cross-Zone/Region latency, VPC endpoints.
- SLO latency không chỉ thông lượng trung bình.

### 37.2. Tune bằng đo lường, không nhồi workers

Thêm 10 relay workers khi RDS query bottleneck có thể làm tệ hơn. Thêm consumer replicas khi một hot aggregate buộc single-queue processing cũng không giúp. Đo stage latency và concurrency trước, đặt backpressure/rate limit để không đẩy overload sang RDS.

## 38. Chi phí trên Alibaba Cloud

| Thành phần | Nguyên nhân tiêu thụ tài nguyên |
| --- | --- |
| RDS outbox | Inserts, indexes, polling, deletes/archive, binlog/backup |
| RDS consumer inbox | Unique checks, updates, retention/storage |
| RocketMQ | Message traffic, instances, queues, storage/retention theo pricing model |
| ECS/ACK/SAE | Relay pods/instances, consumer compute và autoscaling |
| Network | VPC/cross-Zone/cross-Region/egress khi áp dụng |
| DTS/CDC | Synchronization tasks, retention/throughput khi dùng |
| SLS/ARMS/CloudMonitor | Logs, metrics, traces, alerting/billing |
| OSS archive | Historical event payload, backup, retention |
| Retry/DLQ | Republish, extra processing, storage |
| Operations | On-call, incident recovery, reconciliation |

Đơn giá thực phụ thuộc sản phẩm/edition/Region/billing method và thay đổi theo thời gian. Không coi `RocketMQ transactional message` miễn phí hoặc đắt hơn outbox nếu chưa tính total cost (RDS, relay, team, retry, monitoring).

### 38.1. Bài toán retention

Nếu một ngày có 1 triệu events, mỗi outbox row trung bình chiếm 1 KiB payload, **chỉ payload** đã gần 0,95 GiB/ngày (dùng GiB), chưa tính index, row metadata, binlog/backup. Giữ 90 ngày `PUBLISHED` trên RDS có thể không phù hợp; cân nhắc archive/partition retention theo policy. Tuyệt đối không xóa `NEW`/`CLAIMED` chưa có phương án phục hồi.

### 38.2. Billing guardrails

- Tag resource theo team/service/env nếu sản phẩm hỗ trợ.
- Theo dõi cost per 1M processed business events, bao gồm retries.
- Đặt quota/concurrency, retention và giới hạn payload.
- Dùng OSS archive khi phù hợp thay vì RDS giữ audit payload vô thời hạn.
- Đo auto-scaling actual utilization, không mở max replicas vô điều kiện.
- Cân nhắc chi phí egress/cross-region cho disaster recovery.

## 39. Bảo mật, tenant isolation và dữ liệu nhạy cảm

Một hệ thống event-driven phân phối dữ liệu sang nhiều consumers, khiến quyền truy cập cần được thiết kế cẩn thận.

### 39.1. Layers cần bảo vệ

- **VPC/private connectivity:** RDS, RocketMQ endpoint và workloads trong network được quản lý; kiểm soát security groups/allowlists/VPC routes theo khả năng.
- **RAM và credential:** producer/consumer dùng identity/ACL được hỗ trợ; least privilege theo topic/group, không dùng root/account-wide AccessKey.
- **TLS:** nếu endpoint hỗ trợ/đòi hỏi, bật encryption in transit và certificate validation.
- **At-rest encryption:** RDS backup/storage, message persistence và archive theo khả năng edition/KMS.
- **Payload minimization:** không phát PII, secrets, payment credentials cho mọi subscriber.
- **Tenant authorization:** nhận tenant ID từ trusted context và kiểm tra ownership khi consumer gọi DB, không tin payload từ nguồn chưa xác thực.
- **Schema validation:** reject malformed/malicious inputs, giới hạn payload size.
- **Audit:** producer/consumer identity, schema version, event ID, status và change history.
- **Retention/data deletion:** cần tính tới broker/DLQ/outbox/OSS/archive khi xử lý yêu cầu xóa theo quy định.

### 39.2. Không để event là cổng vượt kiểm soát nghiệp vụ

Consumer không nên nhận `InventoryReserved` từ bất kỳ publisher có quyền gửi topic và lập tức xác nhận shipping nếu nó cần đối chiếu order state. Có thể dùng signature/authorization/trusted source/routing rules tùy kiến trúc, nhưng cốt lõi là **validate event origin và business invariants**.

### 39.3. Thay credentials khi worker đang gửi

Credential rotation có thể gây publish failure/retry. Lên kế hoạch rotation, verify new credentials, alert auth failures và bounded backoff. Không khắc phục bằng cách mở public broker hoặc cấp wildcard permissions.

## 40. HA/DR đa Zone và đa Region

Hãy xem riêng các failure domains:

| Failure | Hệ quả có thể có | Phục hồi |
| --- | --- | --- |
| Spring Boot API process crash | Request outcome không rõ | HTTP idempotency key + RDS authoritative check |
| RDS primary failover | Transactions có thể bị abort, connections reset | Retry DB transactions đúng boundary, verify commit |
| Relay crash | Lease timeout, duplicate publish | Reclaim + consumer inbox |
| Broker unavailable | Outbox backlog hoặc transactional prepare fail | Backpressure/restore broker connectivity |
| Consumer crash | Message redelivery | Inbox + local transaction |
| Read replica lag | Stale checker/business read | Authoritative reads for correctness |
| OSS/BI outage | Analytics chậm | Replay/rebuild theo event archive |
| Zone outage | Nhiều components bị ảnh hưởng | HA topology/data replication theo edition |
| Region outage | App/RDS/broker/identity/network cùng ảnh hưởng | Cross-region DR plan với consistency/RPO |
| Operator xóa outbox chưa publish | Mất ý định event | Restore/reconcile từ business truth |

**Multi-AZ HA không tương đương RPO=0 đa Region.** Nếu RDS phục hồi về thời điểm cũ trong DR Region, outbox và broker có thể chứa tập events khác; cần reconciliation, version và idempotency. Không chỉ chuyển DNS rồi coi hệ thống nhất quán.

### 40.1. DR cần replay/reconcile từ business truth

Kịch bản Region A RDS đã commit `OrderCreated` nhưng Region B chưa có row, trong khi broker B nhận event qua replication riêng: consumer có thể xử lý order không tồn tại ở database B. Hoặc ngược lại, RDS B có order nhưng broker B thiếu event. Phải thiết kế phương án restore **đồng bộ logical cutoff**, event replay và idempotent reconciliation.

## 41. Runbook: outbox backlog tăng

### 41.1. Nhận diện

1. Ghi thời điểm UTC, Region, RDS instance, broker instance, topic, app/relay versions.
2. Kiểm tra `NEW`, `RETRY`, `CLAIMED` quá hạn, `BLOCKED`, oldest age.
3. Xem relay heartbeat, producer connection/auth/quota errors.
4. Đo RDS CPU/IO/locks/storage và slow queries.
5. Đo broker queue health và consumer backlog.
6. Xác định first bad event/schema version và mọi change tickets gần đây.

### 41.2. Ổn định

- Nếu producer credentials hết hạn, khôi phục đúng quyền, không dùng account root.
- Nếu broker outage, giảm retry storm bằng backoff/jitter và policy xử lý traffic.
- Nếu RDS quá tải, giảm poll batch/concurrency, ưu tiên business writes.
- Nếu poison payload, chuyển event `BLOCKED` và tạo incident, giữ audit.
- Nếu reclaim lease không làm việc, sửa state/timeout logic theo review, không xóa hết hàng tồn.
- Nếu backlog gần full storage, thực hiện capacity/flow-control plan, không xóa unsent events.

### 41.3. Khôi phục

1. Đặt tốc độ drain backlog tối đa không vượt broker/consumer capacity.
2. Kiểm tra event IDs ổn định, duplicates được dedup.
3. Đo end-to-end lag qua consumer DB effect.
4. Xác minh không còn gaps theo aggregate IDs/versions.
5. Ghi số events xử lý, thời gian, chi phí, event blocked còn lại.
6. Sau sự cố, kiểm tra SLO/RPO và root cause.

## 42. Runbook: consumer xử lý trùng hoặc sai thứ tự

### 42.1. Duplicate side effect

1. Xác định đó là **duplicate delivery cùng event ID** hay hai event IDs khác nhau cho cùng business operation.
2. Kiểm tra inbox unique key và transaction boundary.
3. Xem consumer ACK timing; có ACK trước DB commit không?
4. Kiểm tra external API idempotency key có ổn định không.
5. Với payment/inventory, làm reconciliation từ ledger/DB truth.
6. Không chỉ xóa duplicate broker messages rồi tuyên bố sự cố đã giải quyết.

### 42.2. Out-of-order

1. Đọc aggregate IDs/versions và event IDs.
2. Kiểm tra routing/partition/queue/producer concurrency.
3. Đánh giá consumer state last-version và gaps.
4. Nếu event cũ, no-op nếu contract cho phép.
5. Nếu thiếu event trung gian, defer + replay/reconcile từ outbox/source.
6. Không upsert version thấp hơn lên state mới chỉ để “hết lỗi”.

## 43. Runbook: RocketMQ transaction check UNKNOWN kéo dài

1. Ghi half/transaction ID, event ID, producer group/instance/version và broker state theo API được hỗ trợ.
2. Kiểm tra local RDS transaction evidence trên authoritative endpoint.
3. Xem checker exceptions/timeouts và broker checkback counters.
4. Phân biệt **COMMITTED**, **ABORTED** và **IN_PROGRESS/UNCERTAIN** có bằng chứng.
5. Không kết luận rollback chỉ vì read replica không thấy row.
6. Kiểm tra checker registration/lifecycle khi producer process thay đổi.
7. Đối chiếu check timeout/retry limits với tài liệu RocketMQ edition/version.
8. Nếu giao dịch đã commit mà message không còn khả năng commit vì hết cơ chế, xây reconciliation/re-publish an toàn với **stable event ID**, consumer idempotency.
9. Nếu không thể xác định, báo incident và quyết định theo data owner, không đoán.
10. Lưu postmortem và bổ sung monitoring/DR.

Không giả định operator có thể sửa trạng thái half message tùy ý bằng Redis/RocketMQ shell; dùng API/control plane được nhà cung cấp hỗ trợ và quyền phê duyệt.

## 44. Runbook: DLQ, replay và khôi phục sau retention

1. Xác định topic, group, message IDs, retry counts, DLQ retention.
2. Phân loại lỗi theo schema/permissions/business/permanent/transient.
3. Xây bản sửa consumer/adapter, test với synthetic message cùng schema.
4. Chọn scope replay có giới hạn (event IDs và range), có approval.
5. Xác minh consumer inbox/business idempotency còn đủ retention.
6. Kiểm tra ordering/aggregate_version khi đưa event cũ vào stream mới.
7. Dry-run hoặc replay một nhóm rất nhỏ trên lab.
8. Giám sát DB writes, duplicates no-op, p95, outbox/DLQ lag.
9. Nếu broker retention đã hết, tìm authoritative RDS/outbox/archive có thể tái tạo event đúng contract.
10. Lưu replay run ID, operator, before/after counts và reconciliation outcome.

**Không bao giờ giả định có thể khôi phục message sau khi retention hết nếu không lưu nguồn sự kiện khác.** Outbox retention policy và event archives cần gắn với recovery objectives.

## 45. Lab 1 — Atomic order + outbox trong RDS

**Môi trường:** MySQL 8.x lab hoặc RDS test được cấp quyền, ứng dụng Spring Boot, dữ liệu giả. Không dùng production orders/payment. Nếu không có quyền dùng RocketMQ, phần này vẫn thực hiện được bằng RDS local transaction.

### 45.1. Chuẩn bị

1. Tạo `orders` và `outbox_events` theo DDL mục 14 trong schema lab.
2. Thêm unique key/business idempotency policy cho order request khi phù hợp.
3. Chạy `createOrder` với 1 đơn synthetic.
4. Kiểm tra có đúng một order và một outbox event tương ứng.
5. Tạo lỗi khi insert outbox trong cùng transaction, thử lại.
6. Xác minh rollback cả order và outbox.
7. Ngắt application process ngay sau DB commit; kiểm tra event vẫn còn `NEW`.

### 45.2. Truy vấn kiểm tra

```sql
SELECT o.id, o.status, e.event_id, e.event_type, e.status
FROM orders o
JOIN outbox_events e
  ON e.aggregate_type = 'Order'
 AND e.aggregate_id = CAST(o.id AS CHAR)
WHERE o.tenant_id = 'tenant-demo';

SELECT status, COUNT(*) AS event_count
FROM outbox_events
GROUP BY status;
```

Kết quả nên có `NEW` sau commit nhưng trước publisher chạy. Nếu order commit mà outbox không có, lab phải báo fail.

### 45.3. Bằng chứng nộp

- SQL schema, transaction code.
- One-to-one logical mapping order/version/event ID.
- Before/after rollback output và exception type.
- Không có broker call trong business transaction.
- Giải thích tại sao event có thể được publish muộn nhưng không mất ý định do app crash.

## 46. Lab 2 — Relay crash, retry và duplicate publish

**Môi trường:** broker test RocketMQ instance hoặc fake publisher có thể mô phỏng ACK; không gây lỗi trên broker production.

### 46.1. Kịch bản

1. Ghi 20 outbox events `NEW` vào RDS lab.
2. Relay claim batch bằng transaction ngắn; commit lease.
3. Publish events với stable `event_id`.
4. Cố ý cho relay crash **sau broker ACK nhưng trước mark PUBLISHED**.
5. Quan sát row còn `CLAIMED` hoặc được reclaim thành retry.
6. Sau lease expiry, chạy relay khác để publish lại.
7. Xác nhận cùng `event_id` được giữ nguyên.
8. Consumer inbox thấy duplicate và chỉ thực hiện DB effect một lần.
9. Quan sát `attempt_count`, backlog oldest age, broker publish count.
10. Cleanup all test rows sau khi giữ audit kết quả.

### 46.2. Kết quả mong đợi

**Không có event bị bỏ quên vĩnh viễn**, nhưng số lần broker nhận event có thể lớn hơn 1. Việc consumer effect chỉ một lần phải được chứng minh bằng DB queries/inbox, không chỉ bằng log “duplicate skipped”.

## 47. Lab 3 — Idempotent consumer với event trùng

Dùng RDS lab tạo bảng `consumer_inbox` và `inventory`.

### 47.1. Test cases

| Test | Kết quả kỳ vọng |
| --- | --- |
| Event E mới, kho đủ | Trừ số lượng đúng 1 lần và ghi inbox |
| Gửi E cùng event ID lại | ACK/no-op, inventory không đổi |
| DB exception trước commit | Cả inbox và inventory rollback |
| Consumer crash sau DB commit trước ACK | Redelivery, inbox no-op |
| Event E' khác ID nhưng cùng order | Business key/operation constraint phải ngăn duplicate khi cần |
| Stock không đủ | Durable business rejection, không retry vô hạn |
| Event out-of-order | Version policy phát hiện gap/stale |
| Read replica lag | Không coi absence là dữ liệu gốc không tồn tại |
| Nhiều consumer instances | Unique constraint chống race dưới concurrent handling |

### 47.2. Không lấy unit test mock làm kết luận

Unique constraints, transaction commit/rollback và lock behavior chỉ được kiểm chứng đủ bằng integration tests chạy trên engine tương thích. Một `Mockito.verify(repository).save()` không chứng minh DB effect exactly once.

## 48. Lab 4 — RocketMQ transactional message và checkback

**Điều kiện:** tổ chức cấp RocketMQ instance lab **hỗ trợ transactional messages**, producer SDK/version được phê duyệt và docs tương ứng. Nếu không có feature/permission, mô tả test cases dưới dạng sơ đồ thay vì chạy lệnh bất hợp lệ.

### 48.1. Checklist

1. Xác minh topic type/producer group/instance edition và capability.
2. Định nghĩa event ID, business transaction evidence và transaction checker.
3. Half message được broker chấp nhận theo SDK flow.
4. Simulate local DB commit → quyết định COMMIT, consumer nhận event.
5. Simulate local DB rollback → quyết định ROLLBACK, consumer không nhận event như committed.
6. Simulate producer crash sau local commit trước final decision → checker đọc RDS và phục hồi.
7. Simulate RDS checker timeout → UNKNOWN, không rollback sai.
8. Simulate stale replica → xác minh policy authoritative read.
9. Đo số checks, elapsed time, unresolved states và broker limits.
10. Sau test, xác minh không có duplicate business effect, record result.

**Không tự mô phỏng bằng cách xóa metadata broker hoặc kill instance cloud thật.** Dùng SDK transaction callback/fault injection hợp lệ trong môi trường test riêng.

## 49. Lab 5 — Broker outage, backpressure và DLQ

### 49.1. Broker outage

1. Tạo load synthetic 100 events/s trong lab.
2. Chặn kết nối publisher qua test adapter/proxy có kiểm soát; không phá shared broker.
3. Quan sát API vẫn có thể commit RDS+outbox theo policy.
4. Đo tốc độ tăng backlog và disk/storage headroom.
5. Bật lại broker, drain bằng tốc độ giới hạn.
6. Đo p95 `commit-to-publish` và `commit-to-process`.
7. Kiểm tra không có message bị mất và duplicated effects được no-op.

### 49.2. Poison event và DLQ

1. Gửi payload không đúng schema vào topic test theo cơ chế được phép.
2. Consumer reject có reason code.
3. Theo retry policy/version, sự kiện có thể đến DLQ.
4. Alert DLQ growth và xác định owner.
5. Sửa schema adapter/consumer trên lab.
6. Replay đúng event ID, xác minh inbox/business state.
7. Không tăng retry vô hạn hoặc xóa message trước khi reconcile.

### 49.3. Đo chi phí giả định

Ghi số events, số attempts, số message deliveries, CPU relay/consumer, RDS operations, broker resource usage, logs. Dùng billing/quota thật nếu có, không tự gán đơn giá Alibaba Cloud.

## 50. Production checklist

- [ ] Rõ source of truth cho business transaction và event.
- [ ] Đã đánh giá dual-write failure windows.
- [ ] Nếu dùng RocketMQ transactional message: xác minh instance/topic/SDK hỗ trợ.
- [ ] Transaction checker truy vấn durable authoritative state, không dựa RAM.
- [ ] Checker phân biệt COMMITTED, ABORTED và UNKNOWN, không rollback mù.
- [ ] Biết timeout/recheck limits, alert unresolved transactions.
- [ ] Nếu dùng outbox: business row và event row trong **cùng RDS local transaction**.
- [ ] Không có broker send trực tiếp trước commit trong outbox business method.
- [ ] Stable `event_id`, `aggregate_id`, `aggregate_version` và `schema_version`.
- [ ] HTTP/API idempotency key cho client retries khi business cần.
- [ ] Outbox schema có indexes, status, attempt, lease, timestamps và error codes phù hợp.
- [ ] Relay có một execution owner và không giữ DB transaction khi gọi broker.
- [ ] Relay mark published chỉ sau broker ACK, không trước.
- [ ] Relay xử lý uncertain ACK, crash, lease expiry và duplicate.
- [ ] Có strategy cho poison outbox events và backlog disk growth.
- [ ] Có consumer inbox/business idempotency trong cùng local DB transaction.
- [ ] Consumer ACK sau DB commit; DB failure phải retry theo SDK contract.
- [ ] Không coi inbox đủ bảo vệ HTTP/payment/email side effects ngoài DB.
- [ ] Với money, có provider idempotency key, ledger/reconciliation.
- [ ] Với inventory, có unique reservation/business key và stock invariant.
- [ ] Routing/consumer group/fan-out được test với broker edition thật.
- [ ] Per-aggregate ordering/version gaps/out-of-order có policy.
- [ ] Event schema versioning/compatibility/PII minimization được review.
- [ ] Topic/broker/inbox/outbox/DLQ retention khớp replay horizon.
- [ ] Retry bounded, backoff/jitter, không có retry storm.
- [ ] DLQ có owner, alert, playbook và replay authorization.
- [ ] Outbox pending count/oldest age được đo, không bỏ các events chưa publish.
- [ ] End-to-end business SLI đo từ RDS commit tới consumer effect.
- [ ] Có correlation ID, metrics và traces không lộ PII.
- [ ] Tài nguyên RDS/broker/relay/consumer có capacity headroom và guardrails.
- [ ] VPC/private endpoint, RAM/ACL, TLS/secrets theo least privilege.
- [ ] Backup/restore/DR plan bao gồm DB/outbox/broker/consumer state.
- [ ] Đã test crash ở mọi điểm trước/sau DB commit, broker ACK và consumer ACK.
- [ ] Đã test broker outage và RDS failover trên staging.
- [ ] Có chi phí dự toán messaging, DB storage/indexes, retries, logs, DR.
- [ ] Không khẳng định exactly-once end-to-end khi chỉ có broker ACK hoặc producer transaction.
- [ ] Có runbook replay/reconcile và ownership khi mất/nhân đôi events.

## 51. Câu hỏi ôn tập

1. Vì sao `@Transactional` trên Spring method không biến RDS + broker thành một transaction?
2. Hai cách sắp xếp DB commit và broker send gây failure windows gì?
3. Integration event khác business command như thế nào?
4. Khi nào một event được coi là “đã xảy ra”?
5. RocketMQ half message là gì và khi nào consumer có thể nhìn thấy?
6. COMMIT/ROLLBACK/UNKNOWN trong transaction message khác nhau ra sao?
7. Vì sao checker không được dựa vào Java Map nằm trong RAM?
8. Vì sao checker query read replica lag có thể trả quyết định sai?
9. Nếu producer crash sau RDS commit trước broker final decision, làm sao phục hồi?
10. Những giới hạn của RocketMQ transaction message cần đọc theo SDK/edition nào?
11. Transactional outbox bảo đảm atomicity tại ranh giới nào?
12. Vì sao outbox không bảo đảm broker chỉ nhận một lần?
13. Tại sao relay mark published trước ACK có thể làm mất event?
14. Tại sao relay mark published sau ACK vẫn có duplicate?
15. `FOR UPDATE SKIP LOCKED` giúp gì và giới hạn gì?
16. Lease expiry có thể làm hai relay gửi cùng event không?
17. Polling outbox và CDC/binlog khác nhau thế nào?
18. Khi nào cần business idempotency ngoài event ID?
19. Consumer inbox cần nằm trong transaction nào?
20. Vì sao ACK message trước DB commit tạo nguy cơ mất business effect?
21. Nếu payment provider timeout sau charge, retry thế nào?
22. Vì sao retry `INCR`/reserve stock mù có thể gây double effect?
23. Outbox retention và inbox retention liên quan replay horizon ra sao?
24. DLQ khác broker retry như thế nào?
25. Vì sao một message được replay sau 30 ngày có thể nguy hiểm?
26. Vì sao aggregate_version không tự đảm bảo broker ordering?
27. Consumer xử lý version gap thế nào khi event là delta?
28. Khi nào dùng saga/compensation thay DB rollback?
29. Outbox có cho phép API tiếp tục hoạt động khi broker outage không?
30. Broker outage kéo dài có thể làm RDS gặp vấn đề gì?
31. SLI end-to-end cần mẫu số bắt đầu từ đâu?
32. Tại sao publish lag và processing lag khác nhau?
33. Multi-AZ có đồng nghĩa zero-data-loss multi-Region không?
34. Khi RDS DR restore về thời điểm cũ, event stream phải reconcile ra sao?
35. Vì sao không log PII trong event key/trace?
36. Có thể chuyển outbox sang Kafka hoặc EventBridge không, cần thay gì?
37. Vì sao chạy hai consumers cùng group có thể không tạo fan-out theo kỳ vọng?
38. Một poison event cần được xử lý thế nào để không làm mất dữ liệu?
39. Phân biệt duplicate delivery và duplicate business operation.
40. Chứng cứ nào đủ để nói inventory chỉ bị trừ đúng một lần?

## 52. Đồ án tổng hợp: order-service với transactional outbox và RocketMQ

**Bối cảnh:** Spring Boot `order-service` chạy trên Alibaba Cloud SAE/ACK/ECS, ghi RDS MySQL. Hệ thống có `inventory-service`, `payment-service` và `analytics-service`. Event được phát qua **Cloud Message Queue for Apache RocketMQ**; báo cáo downstream có thể đi tới OSS/DataWorks. Người dùng cần tạo đơn có thể khôi phục sau broker failure và không trừ kho/charge hai lần.

### 52.1. Yêu cầu thiết kế

1. Vẽ sơ đồ API → RDS orders/outbox → publisher → RocketMQ → 3 consumer groups.
2. Định nghĩa invariants của order, inventory, payment và analytics.
3. So sánh lựa chọn RocketMQ transactional message với outbox theo failure windows.
4. Nếu dùng transactional message, thiết kế durable transaction state và checker.
5. Nếu dùng outbox, viết DDL `orders`/`outbox_events`, transaction insert và các indexes.
6. Thiết kế stable event ID, aggregate ID/version và versioned JSON schema.
7. Viết relay claim/lease/publish ACK/retry/reclaim, nói rõ duplicate windows.
8. Viết consumer inbox với unique key và local DB transaction.
9. Thêm HTTP idempotency key cho tạo order.
10. Thiết kế inventory reservation unique business key và xử lý out-of-stock.
11. Thiết kế payment provider idempotency, durable state machine và reconciliation.
12. Thêm event ordering/version strategy cho `OrderCreated/OrderPaid/OrderCancelled`.
13. Viết retry policy, DLQ alert, poison event workflow và replay runbook.
14. Định nghĩa timeouts/backpressure cho broker outage kéo dài.
15. Tạo metrics/outbox oldest age, broker lag, consumer p95, end-to-end SLO.
16. Thiết kế IAM/ACL/VPC/TLS, data classification và key/credential rotation.
17. Đánh giá RDS/Message Queue/compute/observability chi phí và capacity.
18. Viết DR runbook cho RDS failover, broker outage và Region outage.
19. Thiết kế tests crash **trước/sau mỗi commit và ACK boundary**.
20. Chứng minh không có missing business events do app crash trong outbox model và không có duplicate DB effect khi replay.

### 52.2. Ma trận nghiệm thu

| Kịch bản | Kỳ vọng |
| --- | --- |
| Outbox insert fail | Order rollback |
| RDS commit thành công, app crash | Outbox còn để relay publish |
| Broker unavailable 15 phút | Backlog có kiểm soát; API policy rõ |
| Broker ACK mất | Relay có thể gửi trùng; consumer no-op |
| Relay crash sau send | Reclaim lease; stable event ID |
| Consumer crash trước DB commit | Rollback inbox/effect, redelivery an toàn |
| Consumer crash sau DB commit trước ACK | Redelivery, effect không nhân đôi |
| Hai order requests cùng idempotency key | Một business order/result |
| Event v3 trước v2 | Không áp version sai và ghi đè state |
| Payment provider timeout | Provider key + reconcile, không charge mù |
| DLQ event replay | Đúng schema và không tạo duplicate effect |
| RDS failover/read replica lag | Checker không rollback sai |
| Backlog quá capacity | Backpressure/alert, không xóa unsent |
| Region recovery | Reconcile RDS/outbox/broker/consumer states |

**Tiêu chí đạt:** Dữ liệu và event được thiết kế với một điểm commit rõ; có đường phục hồi khi process/broker lỗi, consumers xử lý duplicate an toàn, external side effects có idempotency/reconciliation và không đánh đồng “transactional message” với toàn hệ thống exactly-once.

## 53. Tài liệu chính thức cần đối chiếu

Trước khi dùng trên Alibaba Cloud production, cần đối chiếu tài liệu đúng **dịch vụ, version/edition, Region và client SDK**:

- **Alibaba Cloud Cloud Message Queue for Apache RocketMQ — Transactional Messages:** half messages, producer flow, local transactions, transaction checker, timeout/checkback limits, retries và topic/instance restrictions.
- **Alibaba Cloud Message Queue for Apache RocketMQ — SDK 4.x/5.x and client guides:** producer/consumer lifecycle, transaction checker callback syntax, message keys, groups, ordered messages, ACK/retry/DLQ behavior và metrics.
- **Alibaba Cloud RocketMQ — Instance/Topic/Consumer Group Management:** quotas, throughput, subscriptions, topology, retention và pricing.
- **Alibaba Cloud ApsaraDB RDS for MySQL/PostgreSQL:** transaction semantics, isolation/locking, `SKIP LOCKED` support, replication/read replicas, PITR/backup và failover.
- **Alibaba Cloud Data Transmission Service (DTS):** CDC, data synchronization, source checkpoint/binlog retention, supported sinks và replay limitations khi dùng CDC outbox.
- **Alibaba Cloud Simple Message Queue / EventBridge / Kafka guides:** chọn đúng abstraction, không áp RocketMQ transactions lên mọi product.
- **Alibaba Cloud RAM/VPC/KMS:** least privilege, secure network access, credentials và encryption.
- **Alibaba Cloud CloudMonitor/SLS/ARMS/ActionTrail:** queue lag, alarms, traces, audit và usage/cost.
- **Spring Framework Transaction Management:** `@Transactional` propagation, rollback rules, proxy mechanics, DataSource/transaction managers.
- **Spring JDBC/JPA / Spring Data:** local transactions, idempotent consumers, JDBC prepared queries và transaction tests.
- **MySQL Reference Manual / PostgreSQL docs:** row locking, `FOR UPDATE SKIP LOCKED`, unique constraints, transaction isolation và deadlocks.
- **Microservices patterns — Transactional Outbox / Idempotent Consumer / Saga:** sự khác nhau giữa commit, publish, duplicate handling và compensation theo mô hình kiến trúc.

**Nguyên tắc cuối cùng:** **“Đã commit database” không tự có nghĩa “đã phát event”; “broker đã nhận event” không tự có nghĩa “consumer chỉ xử lý một lần”.** RocketMQ transactional message giải quyết bằng half message và kiểm tra local transaction; transactional outbox bảo vệ ý định gửi bằng một local RDS transaction. Cả hai vẫn yêu cầu idempotency, giới hạn retry, observability, security và reconciliation để bảo vệ nghiệp vụ khi mọi thứ có thể hỏng đúng vào ranh giới ACK/commit.

