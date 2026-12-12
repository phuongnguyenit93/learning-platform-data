# Kiểm chứng Saga và các bước bù khi một thành phần thất bại

## 1. Vì sao workflow phân tán không thể chỉ rollback một transaction?

Một quy trình đặt hàng thường đi qua nhiều thành phần độc lập:

1. Order API tạo đơn trong PostgreSQL.
2. Inventory service giữ chỗ số lượng hàng.
3. Payment service ủy quyền khoản thanh toán.
4. Shipping service tạo vận đơn.
5. Notification service gửi thông báo cho khách hàng.

Mỗi service có database, transaction và thời gian xử lý riêng. Không có một transaction PostgreSQL duy nhất bao trùm tất cả hệ thống. Khi Shipping service lỗi sau khi hàng đã được giữ và thanh toán đã được ủy quyền, rollback row orders trong database của Order service **không tự giải phóng hàng**, không void authorization tại Payment provider và không xóa vận đơn đã tạo ở Shipping provider.

Đây là bài toán **nhất quán phân tán**. Một cách giải quyết phổ biến là Saga: chia workflow thành các **local transactions** có thể commit độc lập, lưu tiến độ, rồi thực hiện **compensating actions** để khôi phục trạng thái nghiệp vụ chấp nhận được nếu một bước sau thất bại.

Trong chương **Nhất quán phân tán** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học kiểm thử tích hợp tương tác thật giữa **API, service, database, messaging và dependency ngoài** bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu. Bài này tập trung tạo bằng chứng rằng:

- Mỗi bước Saga có trạng thái bền vững và có thể tiếp tục sau restart.
- Lỗi được phân loại đúng: retry, chuyển nhánh, bắt đầu bù hay cần can thiệp thủ công.
- Các bước bù thực sự gọi dependency cần thiết và đưa hệ thống về trạng thái nghiệp vụ hợp lệ.
- Duplicate event, timeout, process crash, reorder và rebalance không tạo side effect trùng hoặc làm mất tiến độ.
- Test quan sát database, broker và provider stub thay vì chỉ kiểm tra một method trả về.

**Điểm cốt lõi:** Saga không biến nhiều database thành một transaction ACID toàn cục. Nó điều phối nhiều transaction cục bộ và những hành động bù có ý nghĩa nghiệp vụ.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Saga với distributed transaction/2-phase commit và rollback trong một database.
2. Mô hình hóa workflow bằng orchestration hoặc choreography.
3. Xác định local transaction, event/command, trạng thái Saga và completion boundary.
4. Thiết kế compensating action theo ý nghĩa nghiệp vụ, bao gồm tính không thuận nghịch.
5. Bảo vệ mỗi bước bằng idempotency key, inbox/deduplication, outbox và optimistic locking.
6. Phân biệt lỗi tạm thời, lỗi vĩnh viễn, timeout không rõ kết quả và compensation failure.
7. Kiểm tra retry, compensation theo thứ tự ngược, duplicate/out-of-order events, crash và manual intervention.
8. Dùng JUnit, Spring Boot, PostgreSQL/Kafka Testcontainers và HTTP fake server để xác minh workflow thực.
9. Thu thập bằng chứng qua Saga state, DB rows, outbox, broker và provider request journal trong CI.

## 2. Saga là chuỗi local transactions và compensations

Giả sử luồng tạo đơn có ba bước:

| Thứ tự | Forward action | Kết quả thành công |
|---|---|---|
| 1 | ReserveInventory | Hàng được giữ chỗ |
| 2 | AuthorizePayment | Khoản thanh toán được ủy quyền |
| 3 | CreateShipment | Vận đơn được tạo |

Nếu bước 3 thất bại vĩnh viễn, Saga có thể thực hiện bù theo thứ tự ngược:

| Thứ tự bù | Compensating action | Mục tiêu |
|---|---|---|
| 1 | VoidPaymentAuthorization | Hủy ủy quyền thanh toán |
| 2 | ReleaseInventory | Giải phóng số lượng hàng đã giữ |

Sau khi các bước bù hoàn tất, đơn có thể chuyển sang CANCELLED hoặc FAILED_COMPENSATED tùy domain model.

```mermaid
sequenceDiagram
    participant O as Order/Saga Orchestrator
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    O->>I: ReserveInventory(sagaId)
    I-->>O: InventoryReserved
    O->>P: AuthorizePayment(sagaId)
    P-->>O: PaymentAuthorized
    O->>S: CreateShipment(sagaId)
    S-->>O: ShipmentFailed (permanent)
    O->>P: VoidPaymentAuthorization(sagaId)
    P-->>O: PaymentVoided
    O->>I: ReleaseInventory(sagaId)
    I-->>O: InventoryReleased
    O->>O: Mark saga compensated
```

Mỗi service có transaction riêng. Saga coordinator chỉ biết **tiến độ được xác nhận** qua response/event và phát command tiếp theo.

### 2.1. Forward action không bị xóa khỏi lịch sử

Khi ReserveInventory thành công rồi sau đó bị bù, sự kiện InventoryReserved vẫn từng xảy ra. ReleaseInventory là một hành động mới, có audit và thời điểm riêng. Không xóa dấu vết bước đầu để giả vờ nó chưa từng xảy ra.

### 2.2. Bù không phải inverse toán học hoàn hảo

- Void authorization có thể khác refund một khoản đã capture.
- Hủy shipment có thể phát sinh phí hủy.
- Email đã gửi không thể thu hồi khỏi hộp thư người nhận.
- Booking đã hết hạn có thể không còn chỗ để đặt lại.
- Inventory đã được release có thể đã được khách khác mua trước khi Saga thử reserve lại.

Compensating action là **nghiệp vụ khắc phục**, không phải khôi phục bit-for-bit trạng thái cũ. Thiết kế phải nêu rõ trạng thái cuối chấp nhận được, phí phát sinh, thông báo khách hàng và đường manual review.

## 3. Saga khác rollback và 2-phase commit ở điểm nào?

| Cơ chế | Cách phối hợp | Failure behavior | Chi phí/giới hạn |
|---|---|---|---|
| Local DB transaction | Một transaction manager trên một resource | Commit hoặc rollback nguyên tử trong resource | Không tự bao trùm service khác |
| Saga | Nhiều local transactions + compensations | Có thể đã commit một phần; chạy retry/bù để hội tụ | Eventual consistency, cần idempotency và state machine |
| 2-phase commit (2PC) | Coordinator prepare rồi commit/rollback các resource tham gia | Resource có thể giữ lock trong thời gian chờ quyết định | Cần resource/driver hỗ trợ, coupling và availability tradeoffs |
| Best-effort rollback bằng cách xóa row | Tự xóa dữ liệu ở một nơi | Các side effects bên ngoài vẫn còn | Dễ tạo trạng thái không nhất quán và mất audit |

Saga phù hợp khi các service sở hữu dữ liệu riêng và không muốn giữ một distributed transaction dài. 2PC có thể phù hợp trong một số hệ thống với transaction managers/resource hỗ trợ; không nên khẳng định 2PC luôn không dùng được hoặc Saga luôn tốt hơn. Chọn dựa trên latency, consistency, lock duration, khả năng hỗ trợ và vận hành.

### Eventual consistency cần được công khai

Trong lúc Saga đang bù, trạng thái có thể là:

- Order đã tạo nhưng PENDING.
- Inventory đã giữ.
- Payment đã authorize.
- Shipment chưa tạo được.
- Compensation đang chạy.

Read model có thể tạm thấy những trạng thái này. UI/API cần phân biệt PENDING, COMPENSATING, CANCELLED, MANUAL_REVIEW; không hiển thị “đã hoàn tất” trước completion boundary đã thống nhất.

## 4. Orchestration và choreography

### 4.1. Orchestration: một coordinator điều khiển tiến trình

Orchestrator lưu state Saga và phát command cho từng service. Khi nhận result event, nó quyết định bước tiếp theo hoặc bước bù.

```mermaid
flowchart TD
    A["Start order Saga"] --> B["Reserve inventory"]
    B --> C{"Reserved?"}
    C -->|"No"| X["Fail order"]
    C -->|"Yes"| D["Authorize payment"]
    D --> E{"Authorized?"}
    E -->|"No"| R["Release inventory"]
    E -->|"Yes"| F["Create shipment"]
    F --> G{"Created?"}
    G -->|"Yes"| H["Confirm order"]
    G -->|"No"| I["Void payment authorization"]
    I --> J["Release inventory"]
    J --> K["Mark compensated"]
```

Ưu điểm:

- Luồng và trạng thái tổng thể dễ quan sát tại một nơi.
- Quy tắc thứ tự bù có thể biểu diễn rõ.
- Dễ xác định step nào đang pending, retry hoặc manual review.

Tradeoff:

- Orchestrator là thành phần quan trọng, cần HA, persistence và versioning.
- Nếu mọi service phụ thuộc logic trung tâm, coupling tăng.
- Coordinator không được giữ một DB transaction mở trong lúc gọi HTTP/Kafka lâu.

### 4.2. Choreography: service phản ứng với events

Mỗi service phát event sau local transaction; service tiếp theo subscribe và hành động dựa trên event.

```mermaid
flowchart LR
    O["OrderCreated"] --> I["Inventory Service"]
    I -->|"InventoryReserved"| P["Payment Service"]
    I -->|"InventoryRejected"| C["Order cancellation handler"]
    P -->|"PaymentAuthorized"| S["Shipping Service"]
    P -->|"PaymentRejected"| R["Release inventory"]
    S -->|"ShipmentCreated"| F["Order completed"]
    S -->|"ShipmentFailed"| V["Void payment"]
    V -->|"PaymentVoided"| R
    R -->|"InventoryReleased"| X["Order compensated"]
```

Ưu điểm: mỗi service sở hữu logic riêng, không cần một coordinator gọi mọi bước. Tradeoff: workflow tổng thể khó quan sát hơn, event dependencies có thể tạo vòng lặp, và thứ tự bù/định nghĩa completion phải được thiết kế rõ.

### 4.3. Khi nào chọn cách nào?

| Tiêu chí | Orchestration | Choreography |
|---|---|---|
| Workflow nhiều nhánh, nhiều bước bù | Thường dễ đọc hơn | Có thể phân tán qua nhiều handlers |
| Sở hữu logic | Coordinator hiểu workflow | Mỗi service hiểu phản ứng của mình |
| Quan sát tiến độ | Saga state tập trung | Cần correlation/trace qua events |
| Thay đổi quy trình | Có thể sửa coordinator và contracts | Cần phối hợp event contracts giữa participants |
| Failure/replay | Coordinator quản lý transitions | Mỗi participant phải xử lý duplicate/loops |
| Test end-to-end | Có thể assert state machine | Cần quan sát nhiều event handlers |

Không có lựa chọn mặc định cho mọi hệ thống. Dù chọn cách nào, vẫn cần local transactions, durable event publishing, idempotency và compensating actions.

## 5. Định nghĩa state machine trước khi viết code

Không nên biểu diễn toàn bộ Saga bằng một boolean success. Một state machine tối thiểu:

```mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> RESERVING_INVENTORY
    RESERVING_INVENTORY --> AUTHORIZING_PAYMENT: InventoryReserved
    RESERVING_INVENTORY --> FAILED: InventoryRejected
    AUTHORIZING_PAYMENT --> CREATING_SHIPMENT: PaymentAuthorized
    AUTHORIZING_PAYMENT --> COMPENSATING_INVENTORY: PaymentRejected
    CREATING_SHIPMENT --> COMPLETED: ShipmentCreated
    CREATING_SHIPMENT --> COMPENSATING_PAYMENT: ShipmentFailed
    COMPENSATING_PAYMENT --> COMPENSATING_INVENTORY: PaymentVoided
    COMPENSATING_INVENTORY --> COMPENSATED: InventoryReleased
    COMPENSATING_PAYMENT --> MANUAL_REVIEW: VoidFailed permanently
    COMPENSATING_INVENTORY --> MANUAL_REVIEW: ReleaseFailed permanently
```

Tên trạng thái có thể khác, nhưng cần phân biệt ít nhất:

| State | Ý nghĩa |
|---|---|
| STARTED | Saga được tạo bền vững |
| RESERVING_INVENTORY | Đang chờ kết quả giữ hàng |
| AUTHORIZING_PAYMENT | Đang chờ authorization |
| CREATING_SHIPMENT | Đang chờ shipment |
| COMPLETED | Các điều kiện thành công đã được xác nhận |
| COMPENSATING_* | Một hoặc nhiều hành động bù đang chạy |
| COMPENSATED | Tất cả compensations bắt buộc đã hoàn tất |
| FAILED | Thất bại trước khi có side effect cần bù hoặc policy cho phép kết thúc |
| MANUAL_REVIEW | Không thể tự hội tụ an toàn; cần con người xử lý |
| CANCELLED | Business cancellation theo định nghĩa domain |

**Không đánh đồng FAILED với COMPENSATED.** Saga có thể thất bại nhưng chưa bù xong; đây là trạng thái cần retry hoặc can thiệp.

### 5.1. Step status cũng cần lưu

Một bảng step hoặc payload trạng thái có thể ghi:

- step_name
- status: PENDING, IN_PROGRESS, SUCCEEDED, RETRY_WAIT, COMPENSATING, COMPENSATED, FAILED
- attempt
- command_id
- idempotency_key
- started_at, completed_at
- last_error_code
- next_retry_at

Không chỉ lưu current_step nếu workflow cần audit, replay, retry từng bước và điều tra lịch sử.

### 5.2. Transition phải có điều kiện

Một event đến muộn không được phép làm Saga quay từ COMPENSATING_INVENTORY về COMPLETED. Mỗi transition nên kiểm tra:

- sagaId khớp.
- eventId chưa xử lý.
- step và correlationId đúng.
- State hiện tại chấp nhận event.
- Version/sequence không cũ hơn trạng thái đã áp dụng.
- Result thuộc đúng attempt hoặc idempotency key.

## 6. Compensating action: thiết kế như một use case riêng

Compensation phải có contract rõ, không chỉ là một method undo.

| Forward step | Compensation | Điều kiện và giới hạn |
|---|---|---|
| Reserve inventory | Release reservation | Chỉ release reservation do Saga này sở hữu |
| Authorize payment | Void authorization | Authorization chưa capture/settle |
| Capture payment | Refund payment | Có thể chậm, có phí, không đồng bộ |
| Create shipment | Cancel shipment | Có thể bị từ chối nếu đã dispatch |
| Create booking | Cancel booking | Có thể phát sinh cancellation fee |
| Send email | Không thể thu hồi | Có thể gửi email điều chỉnh/đính chính |
| Grant access | Revoke access | Cần kiểm tra access chưa bị chuyển nhượng/đổi policy |

### 6.1. Compensation phải có idempotency

Nếu ReleaseInventory bị timeout, Saga không biết service đã release thành công hay chưa. Khi retry, lệnh bù phải có thể chạy lại an toàn:

`idempotencyKey = sagaId + ":" + stepName + ":compensate"`

Service nhận cùng key phải trả kết quả đã ghi nhận hoặc xác minh trạng thái hiện tại; không release hai lần làm tồn kho tăng gấp đôi.

### 6.2. Bù theo thứ tự ngược khi phụ thuộc yêu cầu

Nếu CreateShipment thất bại, chưa có shipment để cancel. Nhưng payment authorization và inventory reservation đã tồn tại. Bù VoidPaymentAuthorization trước, sau đó ReleaseInventory là thứ tự hợp lý nếu domain yêu cầu.

Thứ tự không phải lúc nào cũng đơn giản là đảo danh sách. Có thể có bước độc lập chạy song song; compensation có dependency riêng. Hãy mô hình hóa **đồ thị phụ thuộc bù** thay vì dùng reverse loop máy móc.

### 6.3. Compensation không được giả vờ thành công

Nếu provider trả 503 hoặc timeout, trạng thái nên là COMPENSATION_RETRY_PENDING, không phải COMPENSATED. Nếu provider không thể xác định kết quả, cần reconciliation/query trạng thái trước khi phát lệnh bù lặp lại có side effect.

## 7. Retry, bù hay manual review: phân loại lỗi

| Lỗi | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| Transient technical | Connection timeout, HTTP 503, broker tạm unavailable | Retry bounded với backoff/jitter |
| Business rejection | Không đủ tồn kho, payment declined | Chuyển nhánh nghiệp vụ hoặc bù các bước đã thành công |
| Permanent validation | SKU sai, event schema không hỗ trợ | Dừng forward flow, không retry vô hạn; bù nếu có side effects |
| Unknown outcome | HTTP timeout sau khi provider có thể đã tạo shipment | Query/reconcile bằng idempotency key trước khi retry/bù |
| Compensation transient failure | Release inventory tạm unavailable | Retry compensation; Saga vẫn COMPENSATING |
| Compensation permanent/ambiguous | Không thể void payment hoặc cancel shipment | MANUAL_REVIEW, cảnh báo và lưu evidence |

### 7.1. Retry forward step khác retry compensation

Forward retry cố hoàn thành quy trình. Compensation retry cố đưa hệ thống về trạng thái an toàn. Hai loại có thể có:

- Backoff và giới hạn attempt khác nhau.
- Deadline/SLO khác nhau.
- Alerting và owner khác nhau.
- Idempotency key riêng cho từng action.
- Chính sách manual escalation riêng.

Không dùng một retry interceptor chung mà không phân biệt loại lệnh. Retry vô hạn có thể tạo chi phí hoặc giữ reservation quá lâu.

### 7.2. Timeout không nói rằng provider không làm gì

Ví dụ CreateShipment gửi POST, provider tạo vận đơn nhưng response bị mất. Client nhận timeout. Nếu Saga lập tức gửi POST lần nữa với key mới, có thể tạo hai vận đơn.

Cách an toàn:

1. Gửi idempotency key ổn định theo sagaId + step.
2. Khi timeout, đánh dấu OUTCOME_UNKNOWN.
3. Query provider theo key/reference nếu API hỗ trợ.
4. Nếu đã tạo, ghi nhận success; nếu chắc chắn chưa tạo, retry cùng key.
5. Nếu không xác minh được, giữ trạng thái chờ/reconciliation thay vì bù mù.

### 7.3. Deadline và reservation expiry

Một Saga có thể giữ hàng trong 15 phút. Retry payment kéo dài quá thời gian giữ hàng làm reservation hết hạn. Phải phối hợp step timeout, lease expiry, renewal và compensation; dùng clock/test profile ngắn để kiểm tra expiry mà không ngủ nhiều phút.

## 8. Mỗi local transaction cần lưu state và intent bền vững

Không gọi HTTP/Kafka bên ngoài trong khi giữ một DB transaction dài. Thay vào đó, trong một local transaction:

1. Cập nhật state Saga.
2. Ghi command/event vào outbox.
3. Commit DB.
4. Relay publish outbox ra broker.
5. Participant thực hiện local transaction của nó và phát result event qua outbox riêng.

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant D as Orchestrator DB
    participant R as Outbox Relay
    participant K as Kafka
    participant I as Inventory Service
    O->>D: BEGIN
    O->>D: Update saga state
    O->>D: Insert ReserveInventory command to outbox
    O->>D: COMMIT
    R->>D: Read unpublished outbox
    R->>K: Publish command
    K-->>R: Broker ACK
    I->>K: Consume command
    I->>D: Local transaction: reserve + inbox + result outbox
    I->>D: COMMIT
    R->>K: Publish InventoryReserved
```

### 8.1. Vì sao outbox cần thiết?

Nếu code commit DB rồi gọi Kafka trực tiếp:

- DB commit thành công nhưng publish fail → Saga state đã tiến mà command không đến participant.
- Publish thành công nhưng DB rollback/fail → participant thực hiện command không có state tương ứng.

Transactional outbox ghi **business state và ý định publish** trong cùng database transaction. Relay có thể publish lặp; consumer inbox/idempotency xử lý duplicate. Outbox không tự làm publish exactly-once; nó loại bỏ dual-write gap giữa DB state và durable publish intent.

### 8.2. Participant cũng cần inbox

Consumer xử lý command/event theo pattern:

```text
BEGIN local DB transaction
  INSERT inbox(event_id) ON CONFLICT DO NOTHING
  IF duplicate:
      return prior result / do not repeat effect
  APPLY participant business mutation
  INSERT result event into outbox
COMMIT
ACK/commit broker offset after DB transaction succeeds
```

Inbox marker, mutation và result outbox nên nằm trong **cùng local transaction**. Nếu marker commit trước mutation rồi mutation fail, replay sẽ bị bỏ qua sai. Nếu broker offset commit trước transaction, crash có thể làm mất effect.

## 9. Mô hình dữ liệu Saga có thể quan sát và khôi phục

Một schema minh họa:

```sql
CREATE TABLE saga_instance (
    saga_id UUID PRIMARY KEY,
    business_id UUID NOT NULL,
    saga_type VARCHAR(100) NOT NULL,
    state VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    current_step VARCHAR(100),
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deadline_at TIMESTAMPTZ,
    last_error_code VARCHAR(100)
);

CREATE TABLE saga_step (
    saga_id UUID NOT NULL REFERENCES saga_instance(saga_id),
    step_name VARCHAR(100) NOT NULL,
    status VARCHAR(40) NOT NULL,
    attempt INTEGER NOT NULL DEFAULT 0,
    idempotency_key VARCHAR(200) NOT NULL,
    external_reference VARCHAR(200),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    last_error_code VARCHAR(100),
    PRIMARY KEY (saga_id, step_name)
);

CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);

CREATE TABLE inbox_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Schema này là **mẫu học tập**, không phải migration đã có trong repository. Cần thêm foreign keys/indexes, retention, encryption policy và partitioning theo workload thực tế.

### 9.1. Version và optimistic locking

Nhiều events có thể đến đồng thời: ShipmentFailed và callback ShipmentCreated muộn. Dùng optimistic version hoặc compare-and-set để không cho hai handlers cùng chuyển Saga từ một state cũ.

Với JPA:

```java
@Entity
class SagaInstance {
    @Id
    private UUID sagaId;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private SagaState state;

    // State transition methods.
}
```

Nếu optimistic lock conflict, transaction cần reload và đánh giá event theo state mới; không tự retry nguyên handler vô hạn. Test concurrency phải xác minh chỉ một transition thắng và không phát hai command mâu thuẫn.

## 10. Ví dụ orchestrator: điều phối forward flow và compensation

Đoạn code sau minh họa **ý tưởng state transition**, không phải một thư viện Saga hoàn chỉnh. SagaRepository, OutboxRepository và command records được giả định là Spring beans/records trong ứng dụng.

### 10.1. Khi inventory được giữ thành công

```java
@Service
public class OrderSagaCoordinator {

    private final SagaRepository sagas;
    private final OutboxRepository outbox;

    public OrderSagaCoordinator(
            SagaRepository sagas,
            OutboxRepository outbox) {
        this.sagas = sagas;
        this.outbox = outbox;
    }

    @Transactional
    public void onInventoryReserved(InventoryReserved event) {
        SagaInstance saga = sagas.findByIdForUpdate(event.sagaId())
            .orElseThrow();

        if (saga.isDuplicateOrStale(event.eventId(), event.step())) {
            return;
        }

        saga.markStepSucceeded("reserve-inventory", event.eventId());
        saga.transitionTo(SagaState.AUTHORIZING_PAYMENT);

        outbox.save(OutboxEvent.of(
            UUID.randomUUID(),
            saga.getSagaId(),
            "AuthorizePayment",
            new AuthorizePayment(
                saga.getSagaId(),
                saga.getBusinessId(),
                saga.idempotencyKey("authorize-payment")
            )
        ));
    }
}
```

Việc chuyển state và ghi command outbox cùng một transaction giúp tránh state AUTHORIZING_PAYMENT nhưng không có command intent bền vững. Relay publish sau commit.

### 10.2. Khi tạo shipment thất bại vĩnh viễn

```java
@Transactional
public void onShipmentFailed(ShipmentFailed event) {
    SagaInstance saga = sagas.findByIdForUpdate(event.sagaId())
        .orElseThrow();

    if (saga.isDuplicateOrStale(event.eventId(), event.step())) {
        return;
    }

    if (saga.getState() != SagaState.CREATING_SHIPMENT) {
        saga.recordIgnoredLateEvent(event.eventId());
        return;
    }

    saga.markStepFailed("create-shipment", event.errorCode());
    saga.transitionTo(SagaState.COMPENSATING_PAYMENT);

    outbox.save(OutboxEvent.of(
        UUID.randomUUID(),
        saga.getSagaId(),
        "VoidPaymentAuthorization",
        new VoidPaymentAuthorization(
            saga.getSagaId(),
            saga.idempotencyKey("void-payment")
        )
    ));
}
```

Sau khi nhận PaymentVoided, coordinator có thể enqueue ReleaseInventory; sau InventoryReleased mới chuyển COMPENSATED. Nếu void thất bại, retry hoặc MANUAL_REVIEW theo failure classification.

**Lưu ý:** không gửi request Payment provider ngay bên trong method đang giữ DB transaction. Method chỉ cập nhật state và outbox. Participant/adapter thực hiện network call ở worker/consumer riêng.

### 10.3. Đến trạng thái bù cuối cùng

```java
@Transactional
public void onInventoryReleased(InventoryReleased event) {
    SagaInstance saga = sagas.findByIdForUpdate(event.sagaId())
        .orElseThrow();

    if (saga.isDuplicateOrStale(event.eventId(), event.step())) {
        return;
    }

    saga.markStepCompensated("reserve-inventory", event.eventId());
    saga.transitionTo(SagaState.COMPENSATED);

    outbox.save(OutboxEvent.of(
        UUID.randomUUID(),
        saga.getSagaId(),
        "OrderCompensated",
        new OrderCompensated(
            saga.getSagaId(), saga.getBusinessId()
        )
    ));
}
```

State COMPENSATED chỉ được ghi khi **mọi compensation bắt buộc** đã được xác nhận. Nếu Payment void đã xong nhưng Inventory release còn retry, Saga vẫn COMPENSATING_INVENTORY.

## 11. Thiết kế idempotency cho forward và compensation

Một Saga có thể gửi lại cùng command do outbox relay retry hoặc consumer restart. Idempotency key phải phân biệt **từng action**, không chỉ dùng một key chung cho toàn Saga.

Ví dụ:

```text
sagaId = 9e...

forward:
  reserve-inventory:  sagaId:reserve-inventory
  authorize-payment:  sagaId:authorize-payment
  create-shipment:    sagaId:create-shipment

compensation:
  void-payment:       sagaId:void-payment:compensate
  release-inventory:  sagaId:release-inventory:compensate
```

### Quy tắc xử lý command lặp

- Cùng key, cùng payload: trả kết quả đã ghi nhận hoặc trạng thái đang xử lý.
- Cùng key, payload khác: từ chối như idempotency conflict.
- Key mới cho một retry nghiệp vụ có chủ đích: chỉ tạo khi contract cho phép action mới.
- Compensation đến sau khi forward action chưa từng thành công: trả trạng thái no-op/known outcome, không làm tăng tồn kho hoặc refund nhầm.
- Compensation duplicate sau khi đã bù: trả kết quả trước đó, không bù lần hai.

### Tại sao sagaId đơn lẻ chưa đủ?

Một Saga có nhiều forward/compensation steps. Nếu Inventory service dùng cùng sagaId làm unique key cho tất cả action, ReserveInventory có thể khiến ReleaseInventory bị coi là duplicate và không chạy. Key cần bao gồm **step/action identity** hoặc idempotency scope tương đương.

## 12. Out-of-order và late events: tránh đảo ngược state

Một callback provider có thể tới muộn:

1. Shipping request timeout.
2. Orchestrator bắt đầu compensation.
3. Payment authorization đã được void.
4. Shipping provider gửi ShipmentCreated do request ban đầu thực tế đã thành công.

Không thể chỉ bỏ qua event muộn mà không kiểm tra business risk: có thể đã có vận đơn đang tồn tại. Hệ thống cần reconciliation step CancelShipment nếu provider xác nhận tạo shipment, hoặc chuyển manual review nếu không thể tự giải quyết.

### Bảo vệ transitions

- Mỗi command mang sagaId, step, attempt, correlationId, idempotencyKey.
- Mỗi result event mang eventId, causationId/command ID, step result và provider reference.
- State transition dùng expected state/version.
- Event cũ được ghi nhận ignored/stale, không làm state lùi.
- Late success có thể kích hoạt **một compensation bổ sung**, không nhất thiết chỉ bị bỏ qua.
- Nếu có thứ tự theo business aggregate, thêm sequence/version; Kafka key theo sagaId có thể giữ thứ tự trong partition nhưng không loại bỏ late external callbacks hoặc duplicate events.

### Một state transition không hợp lệ

```text
Current state: COMPENSATING_PAYMENT
Incoming event: ShipmentCreated (causation = old create-shipment command)

Unsafe:
  set state = COMPLETED

Safer:
  record late success
  reconcile provider shipment reference
  enqueue CancelShipment if required
  continue compensation / MANUAL_REVIEW
```

## 13. Failure windows cần chủ động kiểm thử

| Failure window | Trạng thái có thể xảy ra | Kết quả an toàn cần test |
|---|---|---|
| DB state committed, outbox relay chưa publish | Saga có state/command intent, broker chưa có command | Relay restart publish lại |
| Broker publish thành công, relay crash trước đánh dấu published | Command có thể publish duplicate | Consumer inbox/idempotency ngăn effect trùng |
| Participant external action thành công, response mất | Outcome unknown | Query/retry cùng idempotency key, không tạo side effect thứ hai |
| Participant DB commit, result event chưa publish | Local effect đã bền, coordinator chưa biết | Result outbox relay publish lại |
| Coordinator nhận result, crash trước state update | Event sẽ được giao lại | Inbox/transition idempotency |
| Compensation thành công, response event mất | Provider đã bù, Saga còn pending | Retry cùng compensation key, provider trả known result |
| Compensation fail vĩnh viễn | Saga chưa hội tụ | MANUAL_REVIEW, alert và reconciliation |
| Event cũ tới sau terminal state | State đã hoàn tất/bù | Ignore/reconcile theo version, không mở Saga lại tùy tiện |
| Consumer rebalance trong lúc xử lý | Duplicate event có thể tới consumer khác | DB idempotency + offset semantics |
| DB transaction rollback | State/marker/outbox phải rollback cùng nhau | Không gửi command không có intent durable |

Test không cần kill process ngẫu nhiên. Có thể tạo test seam/hook có kiểm soát ở ranh giới quan trọng: sau commit trước ACK, sau provider success trước persist result, hoặc sau outbox publish trước marking published. Dùng latch/barrier và restart container/context có chủ đích. Tránh Thread.sleep với hy vọng crash xảy ra đúng thời điểm.

## 14. Compensation failure và quy trình manual intervention

Saga không nên mắc kẹt vô hạn ở COMPENSATING. Cần quy định:

- Max attempts/backoff cho compensation.
- Deadline hoặc reservation lease.
- Error categories có thể tự retry.
- Điều kiện chuyển MANUAL_REVIEW.
- Người/nhóm chịu trách nhiệm.
- Command/operator action được phép chạy lại.
- Audit trail và idempotency key giữ xuyên manual retry.
- Cách xử lý khách hàng/hoàn tiền/đền bù khi không thể khôi phục nguyên trạng.

### State machine bù lỗi

```mermaid
stateDiagram-v2
    [*] --> COMPENSATING
    COMPENSATING --> COMPENSATED: all required actions confirmed
    COMPENSATING --> COMPENSATION_RETRY_PENDING: transient error
    COMPENSATION_RETRY_PENDING --> COMPENSATING: retry due
    COMPENSATING --> MANUAL_REVIEW: attempts/deadline exceeded
    MANUAL_REVIEW --> COMPENSATING: operator approved retry
    MANUAL_REVIEW --> MANUALLY_RESOLVED: operator records resolution
    COMPENSATED --> [*]
    MANUALLY_RESOLVED --> [*]
```

### Không dùng COMPENSATED cho “đã gửi lệnh bù”

Có ít nhất ba trạng thái:

- COMPENSATION_REQUESTED: command đã được ghi durable.
- COMPENSATION_IN_PROGRESS: participant đang thực hiện.
- COMPENSATED: provider/participant xác nhận action bù hoàn tất theo contract.

Nếu chỉ có outbox row ReleaseInventory mà chưa có InventoryReleased, chưa được kết luận hàng đã được giải phóng.

## 15. Kiểm thử từng loại compensation độc lập trước full Saga

Mỗi compensating action cũng là một use case, cần test riêng.

### 15.1. Inventory release

- Reservation tồn tại và thuộc sagaId → release đúng một lần.
- Reservation đã release → trả cùng kết quả, không cộng tồn kho lần hai.
- Reservation không tồn tại → no-op hoặc domain error theo contract.
- Reservation thuộc Saga khác → không được release.
- Inventory provider tạm unavailable → retryable failure, giữ trạng thái chưa bù.
- Release hết hạn hoặc đã được consume → reconciliation/manual path.

### 15.2. Payment void/refund

- Authorization chưa capture → void.
- Authorization đã capture → void không còn hợp lệ; cần refund nếu business cho phép.
- Payment đã void → duplicate request trả known result.
- Provider timeout sau khi nhận void → query theo authorization/idempotency reference.
- Refund pending → Saga không được ghi COMPENSATED nếu refund là compensation bắt buộc.
- Refund bị từ chối → manual review và alert.

### 15.3. Shipment cancellation

- Shipment chưa dispatch → cancel thành công.
- Shipment đã dispatch → có thể cần return flow thay vì cancel.
- Provider không tìm thấy reference → unknown outcome cần reconcile.
- Cancel bị duplicate → trả status hiện tại.
- Cancellation fee → ghi nhận financial adjustment theo policy.

Test compensation như một thao tác thật trên dependency tương ứng; không chỉ verify coordinator gọi method voidPayment.

## 16. JUnit + Spring TestContext: test local transaction và state transition

Các unit/in-process integration tests hữu ích để kiểm tra transition logic mà không cần khởi động Kafka cho mọi case. Nhưng phải phân biệt scope:

| Cấp test | Dependency | Điều chứng minh |
|---|---|---|
| Unit state machine | Fake repositories/events | Transition và quyết định retry/bù |
| Spring service integration | Spring context + PostgreSQL thật | Transaction, version, outbox và constraints |
| Messaging integration | Kafka broker thật + listener container | Publish, consume, duplicate/replay, offset behavior |
| External provider integration | HTTP client thật + WireMock | Request/idempotency/error mapping |
| Full Saga integration | Các boundary thật kết hợp fake provider có kiểm soát | Workflow và compensation end-to-end theo scenario |
| Production-like system test | Multi-node, broker, proxy, provider sandbox | Failure/availability ở topology triển khai |

### Ví dụ service test cho transition

```java
@SpringBootTest
class SagaTransitionIT {

    @Autowired OrderSagaCoordinator coordinator;
    @Autowired SagaRepository sagas;
    @Autowired OutboxRepository outbox;

    @Test
    void shipmentFailure_startsPaymentCompensation() {
        UUID sagaId = UUID.randomUUID();

        // Fixture đã lưu Saga state CREATING_SHIPMENT.
        seedSaga(sagaId, SagaState.CREATING_SHIPMENT);

        coordinator.onShipmentFailed(
            new ShipmentFailed(
                UUID.randomUUID(),
                sagaId,
                "create-shipment",
                "PROVIDER_REJECTED"
            )
        );

        SagaInstance actual = sagas.findById(sagaId).orElseThrow();

        assertThat(actual.getState())
            .isEqualTo(SagaState.COMPENSATING_PAYMENT);

        assertThat(outbox.findByAggregateId(sagaId))
            .extracting(OutboxEvent::eventType)
            .contains("VoidPaymentAuthorization");
    }
}
```

Đoạn test này chỉ chứng minh Spring service/DB transition nếu PostgreSQL và repositories thật được cấu hình; nó **chưa** chứng minh outbox relay publish hoặc Payment provider đã void. seedSaga, DTOs và repositories là fixture/implementation minh họa, cần thay theo domain code thực tế.

## 17. Full integration: PostgreSQL + Kafka + HTTP provider stub

Một nhóm test Saga quan trọng nên có:

- PostgreSQL Testcontainers: Saga state, step history, outbox/inbox và business rows.
- Kafka Testcontainers: commands/results qua broker thật.
- WireMock hoặc MockWebServer: provider thanh toán/vận chuyển giả lập qua HTTP socket thật.
- Spring Boot context: orchestrator, listener containers, repositories, transaction managers và relay.
- JUnit/Awaitility: đợi trạng thái cuối theo sagaId, không sleep tùy ý.

### 17.1. Cấu hình container (khung)

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderSagaCompensationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("saga_it");

    // Thêm KafkaContainer từ Testcontainers version đã pin.
    // Kafka image/constructor phụ thuộc phiên bản thư viện.

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);

        // registry.add("spring.kafka.bootstrap-servers",
        //              kafka::getBootstrapServers);
        // registry.add("payment.base-url", paymentStub::baseUrl);
        // registry.add("shipping.base-url", shippingStub::baseUrl);
    }

    // Inject HTTP client, JdbcTemplate, SagaRepository,
    // KafkaTemplate, listener registry, provider stub probes.
}
```

Đây là **khung minh họa**, không phải class tự chạy: phải khai báo Kafka container, stub server lifecycle, topic/group, Flyway migrations, credentials test và application properties thật. Không để property trong comment rồi kết luận test đang dùng Kafka/HTTP thật.

### 17.2. Một test: shipment thất bại, payment và inventory được bù

Giả sử luồng:

1. API tạo order và Saga.
2. Inventory listener giữ hàng.
3. Payment provider trả authorization thành công.
4. Shipping provider trả lỗi vĩnh viễn.
5. Orchestrator phát VoidPaymentAuthorization.
6. Payment xác nhận void.
7. Orchestrator phát ReleaseInventory.
8. Inventory xác nhận release.
9. Saga chuyển COMPENSATED, order chuyển CANCELLED hoặc trạng thái tương đương.

Test nên:

- Dùng sagaId, orderId, requestId mới.
- Stub Payment authorize thành công, void thành công.
- Stub Shipping create trả permanent rejection.
- Gọi API start Saga qua HTTP thật hoặc application command qua boundary đã chọn.
- Chờ SagaState.COMPENSATED bằng Awaitility.
- Query PostgreSQL: order trạng thái cancel, payment step/compensation đã complete, inventory reservation không còn active, outbox/inbox phù hợp.
- Verify WireMock: authorization đúng số lần theo policy, shipment create đã được gọi, payment void và compensation requests mang đúng idempotency key.
- Query/consume Kafka nếu test tuyên bố đã kiểm tra commands/events qua broker.

### 17.3. Pseudocode JUnit cho outcome

```java
@Test
void shipmentPermanentFailure_compensatesPaymentAndInventory() {
    UUID sagaId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    paymentStub.authorizeSuccessfully();
    paymentStub.voidSuccessfully();
    shippingStub.rejectShipmentPermanently();

    startOrderSaga(orderId, sagaId);

    await().atMost(Duration.ofSeconds(20))
        .untilAsserted(() -> {
            SagaInstance saga = sagaRepository
                .findById(sagaId).orElseThrow();

            assertThat(saga.getState())
                .isEqualTo(SagaState.COMPENSATED);
        });

    assertThat(orderStatus(orderId)).isEqualTo("CANCELLED");
    assertThat(activeReservationCount(sagaId)).isZero();
    assertThat(paymentAuthorizationStatus(sagaId))
        .isEqualTo("VOIDED");

    paymentStub.verifyVoidOnceFor(sagaId);
    shippingStub.verifyCreateOnceFor(sagaId);
}
```

Các helper như paymentStub, shippingStub, startOrderSaga, query methods là abstraction test fixture giả định. Test phải xác minh request thật đã được gửi và DB readback sau commit; không dùng mock PaymentGateway nếu mục tiêu là provider HTTP boundary.

## 18. Ma trận scenario bắt buộc cho Saga

| Scenario | Given/When | Expected final state | Side effects cần assert |
|---|---|---|---|
| Happy path | Tất cả steps thành công | COMPLETED | Inventory reserved, payment authorized, shipment created |
| Inventory rejected | Step đầu từ chối | FAILED/CANCELLED | Không authorize payment, không shipment |
| Payment declined | Inventory reserved, payment fail vĩnh viễn | COMPENSATED | Inventory released; không shipment |
| Shipping rejected | Inventory + payment thành công, shipment fail | COMPENSATED | Payment void; inventory released |
| Shipping timeout, outcome unknown | Provider có thể đã tạo shipment | RECONCILING/pending | Query provider bằng idempotency key; không tạo shipment trùng |
| Compensation transient failure | Void/release trả 503 | COMPENSATING rồi retry | Chưa báo compensated trước ACK bù |
| Compensation permanent failure | Provider không thể bù | MANUAL_REVIEW | Alert, audit và reconciliation |
| Duplicate success event | Cùng eventId tới hai lần | State không đổi lần hai | Một business effect |
| Duplicate compensation command | Cùng key được gửi lại | Kết quả bù không đổi | Không release/refund hai lần |
| Late forward success | Success đến sau khi bắt đầu bù | Reconcile/compensate tiếp | Không chuyển nhầm sang COMPLETED |
| Out-of-order events | Version cũ đến sau version mới | State không lùi | Version/sequence invariant |
| Coordinator restart | Crash sau DB commit trước publish | Saga tiếp tục | Outbox relay phát lại command |
| Participant restart | Crash sau DB commit trước result publish | Saga tiếp tục | Result outbox publish lại |
| Concurrent result events | Hai transitions cùng version | Một transition hợp lệ | Optimistic locking/inbox chống double command |

Không cần chạy tất cả failure-injection scenarios trong mọi pull request, nhưng các kịch bản critical nên có regression tests phù hợp risk và pipeline.

## 19. Kiểm thử timeout, retry và idempotency của provider

### 19.1. Timeout sau provider success

Một test quan trọng cho POST create shipment:

- WireMock/provider stub ghi nhận request với idempotency key K.
- Lần đầu provider thực hiện action nhưng response bị delay/lost.
- Client timeout, Saga state thành OUTCOME_UNKNOWN.
- Orchestrator gọi endpoint status lookup theo K hoặc retry cùng K.
- Provider trả shipment reference đã tạo trước đó.
- Saga chỉ ghi một shipment reference.

Không chỉ stub 503: 503 thường là response có chủ đích, không mô phỏng đầy đủ tình huống server đã commit side effect nhưng client không nhận response.

### 19.2. Idempotency conflict

Cùng key K nhưng payload khác phải bị từ chối theo contract. Test:

```text
POST /shipments
Idempotency-Key: saga-42:create-shipment
Body: order=O-42, destination=HCM

Retry:
Idempotency-Key: saga-42:create-shipment
Body: order=O-42, destination=HN

Expected:
  conflict / reject
  no second shipment
  alert or contract error
```

Không dùng lại key cho một hành động mới có payload khác. Nếu muốn tạo shipment mới sau khi business chỉnh địa chỉ, đó là một attempt/action mới có semantics rõ, không phải retry vô thức.

### 19.3. Retry budget và compensation deadline

Một retry policy cần tối thiểu:

- Max attempts.
- Backoff có jitter.
- Overall deadline.
- Phân loại lỗi retryable.
- Idempotency key giữ ổn định.
- Trạng thái observable giữa các attempts.
- Manual escalation khi hết budget.

Test dùng clock/test profile ngắn để xác minh transitions; không để suite chờ production timeout dài.

## 20. Event ordering, concurrency và optimistic locking

Saga có thể nhận PaymentAuthorized và PaymentDeclined do duplicate/late callbacks hoặc lỗi tích hợp. Một Saga không nên chấp nhận cả hai như hai kết quả độc lập.

### Invariant nên kiểm tra

- Một step không thể vừa SUCCEEDED vừa FAILED ở cùng attempt.
- COMPLETED không được chuyển ngược thành COMPENSATING bởi event cũ, trừ workflow sửa sai được thiết kế riêng.
- COMPENSATED chỉ khi mọi compensation bắt buộc đã xác nhận.
- MANUAL_REVIEW không tự quay về forward flow khi chưa có quyết định/operator action.
- Mỗi command/action có idempotency key riêng.
- Version của Saga tăng theo mỗi transition bền vững.
- Một eventId được apply tối đa một lần trong cùng consumer scope.
- Một late success có side effect bên ngoài phải được reconcile, không chỉ bỏ qua trong DB.

### Concurrent handlers

Hai result events có thể cùng đọc state CREATING_SHIPMENT rồi cố transition khác nhau. Dùng optimistic version hoặc row lock (SELECT ... FOR UPDATE). Nếu optimistic lock conflict, reload và xử lý event theo state mới. Test nên chạy hai handlers đồng thời có barrier, không dựa vào sleep để tạo race.

### Ordering trong Kafka không giải quyết mọi thứ

Partition key sagaId giúp các records cùng Saga đi cùng partition và giữ thứ tự append trong partition. Tuy vậy:

- Provider callbacks có thể đến muộn.
- Retry topic có thể làm thứ tự processing thay đổi.
- Nhiều topics không có một global order.
- External requests có thể hoàn tất ngược thứ tự gửi.
- Một consumer có thể commit DB transaction chậm hơn record tiếp theo nếu xử lý async.

State machine vẫn cần version/correlation/causation và transition validation.

## 21. Saga cancellation do người dùng và cancellation do failure

Người dùng có thể bấm hủy khi Saga đang ở AUTHORIZING_PAYMENT hoặc CREATING_SHIPMENT. Đây là một event cạnh tranh với kết quả forward đang bay.

### Cancellation protocol

1. Lưu yêu cầu cancel và chuyển state sang CANCELLATION_REQUESTED.
2. Ngăn tạo thêm forward commands nếu step chưa bắt đầu.
3. Nếu command đang in-flight, query/reconcile outcome trước khi quyết định bù.
4. Bù các steps đã thành công theo dependency graph.
5. Chỉ báo CANCELLED khi policy hoàn tất; nếu bù thất bại thì MANUAL_REVIEW.

### Race cần test

```text
T0 CreateShipment command sent
T1 User requests cancellation
T2 Saga begins cancellation/reconciliation
T3 Shipping provider returns ShipmentCreated
T4 Saga must cancel/reconcile that shipment
T5 Payment void + inventory release
T6 Mark cancelled only when required actions complete
```

Không được đơn giản xóa Saga row ở T1; command và callback đang lưu thông ngoài process. Cancellation là một **workflow** khác có thể cần compensation, không phải DELETE row.

## 22. Observability: theo dõi Saga từ đầu tới cuối

Một Saga cần correlation xuyên các service:

| Field | Dùng để làm gì |
|---|---|
| sagaId | Nhận diện workflow |
| businessId | Order/payment/booking domain identity |
| eventId | Dedup và trace một event |
| commandId | Nhận diện yêu cầu tới participant |
| causationId | Event/command nào gây ra event hiện tại |
| correlationId | Nối logs/traces của cùng request/workflow |
| stepName | Forward/compensation step |
| attempt | Retry number |
| state/version | Transition hiện tại và optimistic version |
| providerReference | Đối chiếu với hệ thống ngoài |
| lastErrorCode | Phân loại failure mà không lộ secret |

### Metrics hữu ích

- Saga started/completed/compensated/manual-review count.
- Saga age và time spent in each state.
- Forward step latency/failure/retry count.
- Compensation success/failure/retry count.
- Unknown-outcome count.
- Outbox age/unpublished count.
- Inbox duplicate count.
- DLT count.
- Provider idempotency conflict count.
- Number of active reservations/authorizations belonging to old Sagas.

**Không log** token, payment card data, provider secrets hoặc payload nhạy cảm. Dùng IDs đã kiểm soát và sanitized error details.

## 23. Sai lầm phổ biến và cách sửa

### Sai lầm 1 — “Saga rollback được mọi service như một DB transaction”

Không. Saga commit local transactions và dùng business compensations. **Sửa:** mô tả rõ từng side effect, compensation và trạng thái trung gian.

### Sai lầm 2 — Xóa order row là đã giải phóng inventory/payment

Không. Hệ thống ngoài vẫn có state riêng. **Sửa:** gọi release/void/refund thật qua command/adapter và verify participant state.

### Sai lầm 3 — Đánh dấu COMPENSATED ngay khi ghi command outbox

Command mới được ghi durable, participant chưa làm xong. **Sửa:** chờ result event/confirmation cho mọi compensation bắt buộc.

### Sai lầm 4 — Retry mọi exception vô hạn

Permanent validation/business errors không tự hết; giữ reservation và tiền authorization quá lâu. **Sửa:** phân loại lỗi, retry budget, deadline và manual review.

### Sai lầm 5 — Timeout nghĩa là provider chưa thực hiện

Provider có thể đã commit nhưng response bị mất. **Sửa:** idempotency key và reconciliation/status lookup.

### Sai lầm 6 — Compensation là inverse toán học

Refund, cancel booking hoặc gửi email điều chỉnh có side effects/fees riêng. **Sửa:** định nghĩa business outcome và audit.

### Sai lầm 7 — Bù mọi step song song không xét dependency

Có thể release inventory trước khi void payment hoặc cancel một resource còn phụ thuộc. **Sửa:** mô hình hóa dependency graph và thứ tự bù.

### Sai lầm 8 — Không chống duplicate command/event

Outbox relay và Kafka consumer có thể giao lặp. **Sửa:** inbox/unique eventId và action-scoped idempotency keys.

### Sai lầm 9 — Ghi inbox trước effect ở transaction khác

Effect fail nhưng inbox marker vẫn commit, retry bị bỏ qua. **Sửa:** inbox + business mutation + result outbox cùng local DB transaction.

### Sai lầm 10 — Late success được coi như success bình thường

Saga đã bắt đầu bù có thể phát sinh resource mới sau đó. **Sửa:** version/state guard và reconciliation bổ sung.

### Sai lầm 11 — Test chỉ verify coordinator gọi compensation method

Không chứng minh HTTP/Kafka/DB participant thực hiện side effect. **Sửa:** Testcontainers + provider stub thật, readback participant DB và request verification.

### Sai lầm 12 — Dùng JUnit rollback để cleanup toàn bộ Saga

Kafka, Redis và provider stub không tự rollback cùng PostgreSQL. **Sửa:** isolate resources và cleanup theo Saga ID/namespace.

### Sai lầm 13 — Một test full workflow pass được xem là đã kiểm tra mọi crash window

Không. Happy path không kiểm tra duplicate/replay/compensation failure. **Sửa:** thêm failure matrix có chủ đích.

### Sai lầm 14 — DLT nghĩa là workflow đã hoàn thành

DLT chỉ cách ly record; business effect có thể chưa có. **Sửa:** giữ Saga failed/manual review và quy trình replay/reconciliation.

## 24. Bài thực hành: kiểm chứng Saga đặt hàng có bước bù

**Bối cảnh:** Order service điều phối Inventory, Payment và Shipping. Mỗi service sở hữu database riêng. Commands/results đi qua Kafka. Payment/Shipping provider được gọi qua HTTP adapter. Order/Saga database lưu trạng thái và outbox.

### Nhiệm vụ A — Happy path

**Given:** inventory đủ, payment authorize thành công, shipping tạo vận đơn thành công.

**When:** client gửi POST /api/orders.

**Then:**

- Order row và Saga row được tạo bền vững.
- Inventory reservation active.
- Payment authorization active.
- Shipment reference tồn tại.
- Saga COMPLETED, order CONFIRMED.
- Event/outbox IDs và correlation nhất quán.

### Nhiệm vụ B — Payment bị từ chối

**Given:** inventory reserve thành công, payment trả permanent decline.

**When:** Saga xử lý PaymentDeclined.

**Then:**

- Không tạo shipment.
- ReleaseInventory được thực hiện và xác nhận.
- Order CANCELLED hoặc domain failure state.
- Saga COMPENSATED chỉ sau InventoryReleased.
- Duplicate PaymentDeclined không release hàng lần hai.

### Nhiệm vụ C — Shipping thất bại

**Given:** inventory reserve và payment authorize đã thành công; shipping trả permanent rejection.

**When:** orchestrator bắt đầu compensation.

**Then:**

- Void payment authorization được xác nhận.
- Sau đó release inventory được xác nhận.
- Không có shipment active.
- Saga chỉ kết thúc COMPENSATED khi cả hai bước bù thành công.

### Nhiệm vụ D — Timeout không rõ kết quả

**Given:** Shipping provider nhận create request và tạo shipment nhưng response bị mất.

**When:** client timeout.

**Then:**

- Saga không gửi POST thứ hai với key mới.
- Query provider theo idempotency key/reference.
- Nhận lại shipment đã tạo và tiến workflow hoặc bù theo cancellation state.
- Chỉ một shipment được ghi nhận.

### Nhiệm vụ E — Compensation thất bại

**Given:** Shipping fail; Payment void trả 503 nhiều lần hoặc lỗi vĩnh viễn.

**When:** retry budget hết.

**Then:**

- Saga vẫn MANUAL_REVIEW, không COMPENSATED.
- Inventory chưa release nếu thứ tự yêu cầu void trước release.
- Có alert/audit/error code, không log credential.
- Operator retry cùng idempotency key hoặc ghi nhận resolution có audit.

### Nhiệm vụ F — Crash/replay

**Given:** participant đã commit inventory reservation và inbox marker, nhưng result event chưa publish.

**When:** participant process restart và outbox relay chạy lại.

**Then:**

- Result event được publish.
- Inventory không reserve lần hai.
- Coordinator tiến đúng step.
- Outbox row được đánh dấu published theo relay policy.

### Phiếu bằng chứng

| Boundary | Expected | Bằng chứng |
|---|---|---|
| API → Saga | Workflow tạo durable | HTTP response + Saga row |
| Saga → broker | Command durable/published | Outbox + Kafka record metadata |
| Participant → DB | Local effect và inbox atomic | DB readback + transaction failure test |
| Participant → provider | Forward/compensation request | WireMock journal/idempotency key |
| Provider → participant | Result/unknown outcome | Response, query/reconciliation |
| Compensation | Mọi bước bù bắt buộc complete | Participant state + Saga step state |
| Crash/replay | Không mất intent, không nhân side effect | Restart, inbox/outbox và DB assertions |
| Manual review | Failure không bị đánh dấu thành công | Saga state + alert/audit |

**Tiêu chí hoàn thành:** ít nhất một test chạy workflow qua nhiều boundary với PostgreSQL/Kafka thật và provider stub có HTTP socket; một test chứng minh bù khi step sau thất bại; một test duplicate/replay hoặc timeout ambiguity; mọi kết luận COMPLETED/COMPENSATED phải được đối chiếu với participant state thực.

## 25. Checklist review trước khi merge

- [ ] Saga workflow có state machine và completion boundary được định nghĩa?
- [ ] Orchestration/choreography được chọn có lý do, có correlation và observability?
- [ ] Mỗi participant có local transaction và ownership dữ liệu rõ?
- [ ] Business state và outbox intent được commit cùng transaction?
- [ ] Inbox marker, business effect và result outbox có cùng transaction?
- [ ] Mỗi forward/compensation action có idempotency key riêng?
- [ ] Timeout được phân biệt với provider rejection và outcome unknown?
- [ ] Retry có giới hạn, backoff/jitter, deadline và error classification?
- [ ] Compensation được định nghĩa theo nghiệp vụ, không giả định inverse hoàn hảo?
- [ ] Bù theo dependency order; partial compensation có state rõ?
- [ ] COMPENSATED chỉ được đặt sau khi mọi bù bắt buộc được xác nhận?
- [ ] Compensation failure có retry và manual review/alert?
- [ ] Late success/out-of-order events không làm Saga quay về state sai?
- [ ] Optimistic locking/version ngăn concurrent transitions mâu thuẫn?
- [ ] DLT được xem là failure isolation, không phải business success?
- [ ] Saga cancellation của người dùng có xử lý command đang in-flight?
- [ ] Test dùng PostgreSQL/Kafka Testcontainers thật khi mục tiêu cần kiểm chứng?
- [ ] HTTP provider adapter thật được kiểm tra qua WireMock/MockWebServer khi phù hợp?
- [ ] Test assert Saga state, participant DB state, outbox/inbox và external references?
- [ ] Crash windows sau commit/trước publish hoặc trước ACK có regression?
- [ ] Test isolation dùng Saga IDs/topic/group/schema riêng, không cleanup khi consumer còn chạy?
- [ ] @Transactional của JUnit không bị hiểu nhầm là rollback broker/provider?
- [ ] CI thực sự discovery required tests và giữ evidence đã sanitize?

## 26. Câu hỏi tự kiểm tra

**1. Saga có phải một transaction ACID duy nhất xuyên nhiều service không?** Không. Nó là chuỗi local transactions và compensating actions.

**2. Vì sao xóa order row không hoàn tác reservation ở Inventory?** Vì Inventory sở hữu state và transaction riêng; cần command release được xử lý ở chính participant.

**3. Compensation có luôn khôi phục đúng trạng thái ban đầu không?** Không. Có thể phát sinh phí, thời gian chờ hoặc side effect không thể đảo ngược; mục tiêu là trạng thái nghiệp vụ chấp nhận được.

**4. Khi nào cần orchestration?** Khi workflow nhiều bước/nhánh/bù và cần state/điều phối tập trung; choreography phù hợp khi service tự phản ứng theo events và dependencies được kiểm soát.

**5. Vì sao mỗi compensation cần idempotency key riêng?** Để retry cùng hành động bù không thực hiện hai lần và không bị nhầm với forward action của cùng Saga.

**6. Timeout sau POST provider có chứng minh request chưa được xử lý không?** Không. Provider có thể đã commit side effect rồi response bị mất; cần idempotency/reconciliation.

**7. Khi nào Saga được gọi COMPENSATED?** Sau khi mọi compensation bắt buộc đã được participant xác nhận theo contract, không phải khi command mới được ghi vào outbox.

**8. Outbox giải quyết dual-write gap nào?** Nó commit business state và publish intent trong cùng local DB transaction, sau đó relay publish có thể retry.

**9. Inbox marker phải cùng transaction với business mutation vì sao?** Nếu marker commit mà mutation rollback, replay sẽ bị bỏ qua và gây mất effect.

**10. Kafka key theo sagaId có loại bỏ mọi out-of-order event không?** Không. Nó giữ ordering trong một partition log; retry topics, external callbacks và nhiều topics vẫn có thể tạo event đến muộn.

**11. Nếu compensation thất bại vĩnh viễn thì sao?** Saga cần MANUAL_REVIEW, alert, audit và quy trình operator/reconciliation; không giả vờ COMPENSATED.

**12. DLT có nghĩa nghiệp vụ thành công không?** Không. Nó chỉ cho biết record được cách ly; business effect có thể chưa xảy ra.

**13. Vì sao phải test late forward success trong lúc đang bù?** Provider có thể trả kết quả thành công sau timeout; nếu không reconcile, resource mới có thể tồn tại sau khi Saga tưởng đã hủy.

**14. @Transactional trên JUnit có rollback HTTP/Kafka/provider side effects không?** Không. Những resource/thread/process đó có transaction và lifecycle riêng.

**15. Happy path test có chứng minh compensation không?** Không. Phải kích hoạt failure ở từng step và assert participant state sau bù.

**16. Test coordinator gọi voidPayment() đã đủ chưa?** Chưa. Cần chứng minh HTTP/provider action được thực hiện, kết quả được ghi nhận và Saga state chuyển đúng.

**17. Vì sao cần optimistic version cho Saga?** Để ngăn nhiều handlers đồng thời transition từ một state cũ và phát command mâu thuẫn.

**18. Chỉ assert Saga row COMPENSATED đã đủ chưa?** Chưa. Cần kiểm tra reservation đã release, payment authorization đã void/refund và các participant states theo yêu cầu.

**19. Nếu notification email đã gửi trước khi Saga fail, có thể undo email không?** Không. Có thể gửi thông báo điều chỉnh hoặc xử lý hỗ trợ, nhưng không xóa được email đã nhận.

**20. Câu hỏi quan trọng nhất khi thiết kế Saga là gì?** Với mỗi bước và mỗi failure window: **state nào đã commit, side effect nào có thể đã xảy ra, làm sao xác minh outcome, và action bù nào đưa workflow về trạng thái nghiệp vụ an toàn?**

**Kết luận:** Saga điều phối nhiều local transactions và dùng compensating actions để hội tụ khi workflow phân tán thất bại. Một thiết kế tốt phải có state machine bền vững, outbox/inbox, idempotency theo từng action, retry có giới hạn, reconciliation cho timeout không rõ kết quả và manual review khi không thể tự bù. Integration tests cần kích hoạt lỗi tại các ranh giới thật, dùng PostgreSQL/Kafka Testcontainers và provider stub có kiểm soát, rồi đọc lại state của từng participant. Chỉ khi các hành động bù bắt buộc đã được xác nhận mới kết luận Saga COMPENSATED; chỉ khi mọi điều kiện thành công đã được xác nhận mới kết luận Saga COMPLETED.
