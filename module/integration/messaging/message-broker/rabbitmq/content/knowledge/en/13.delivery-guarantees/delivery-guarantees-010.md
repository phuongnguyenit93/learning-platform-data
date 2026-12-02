# Lập ma trận sự cố để kiểm chứng cam kết giao nhận

**Chương:** Bảo đảm giao nhận  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding, routing và gửi nhận qua Java/Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Hệ thống xử lý đơn hàng có publisher phát sự kiện `OrderCreated` và consumer cập nhật tồn kho. Nhà phát triển tuyên bố: “Chúng ta dùng durable queue, persistent message, publisher confirms và manual ACK, vậy chắc chắn không mất và không xử lý trùng sự kiện.” Tuyên bố ấy **chưa đủ cơ sở**. Nếu kết nối đứt sau khi broker lưu event nhưng trước khi publisher nhận confirm, publisher có thể phát lại cùng event. Nếu consumer cập nhật database xong nhưng ACK bị mất, broker có thể giao lại event. Nếu exchange không tìm được queue, publisher có thể nhận confirm ACK cho message đã bị bỏ. Nếu queue có TTL hoặc overflow `drop-head`, message có thể được xác nhận khi publish rồi vẫn biến mất theo chính sách.

Để kiểm tra chính xác cam kết giao nhận, thay vì thử một vài lần “publish rồi xem queue có message không”, ta cần xây dựng **ma trận sự cố (failure-injection matrix)**. Mỗi hàng xác định **điểm gây lỗi**, **trạng thái trước lỗi**, **kết quả có thể xảy ra**, **bằng chứng cần thu thập**, **bất biến cần assert** và **cách phục hồi**. Ma trận giúp phân biệt ba lớp thường bị gộp thành một:

- **Giao nhận ở tầng RabbitMQ**: một lần publish đã được chấp nhận, route, lưu và giao như thế nào.
- **Xử lý ở tầng ứng dụng**: một delivery có tạo side effect nghiệp vụ hay không.
- **Khả năng phục hồi của toàn hệ thống**: khi có kết quả chưa rõ, dữ liệu có còn nguồn bền để retry, kiểm tra và chống trùng không.

> **Thông điệp trung tâm:** “At-least-once delivery” không có nghĩa “exactly-once business processing”. Muốn kiểm chứng một cam kết, phải xác định rõ **đơn vị đếm**, **failure model**, **cửa sổ quan sát** và **điều kiện tiên quyết**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa chính xác `at-most-once`, `at-least-once` và `exactly-once effect` theo phạm vi **logical event**, **queue**, **delivery** và **business side effect**.
2. Vẽ chuỗi trạng thái từ database/outbox đến publish, routing, publisher confirm, consumer delivery, business commit và consumer ACK.
3. Lập ma trận cho các lỗi mạng, timeout, crash, leader failover, queue overflow, TTL, no-route, retry và dead-letter.
4. Phân biệt kết quả **đã xác nhận**, **không được xác nhận**, **chắc chắn không route** và **không biết (UNKNOWN)**.
5. Xác định expected result là **một tập khả năng** khi mạng đứt, không biến tất cả timeout thành “message mất”.
6. Thiết kế test oracle dựa trên `eventId`, `publishAttemptId`, `consumerName`, database state và logs/metrics thay vì chỉ dựa vào queue depth.
7. Viết Java RabbitMQ client để kiểm chứng baseline, redelivery, duplicate publish và mandatory return.
8. Biết cách cấu hình Spring AMQP để gắn correlation data và manual acknowledgements.
9. Đánh giá điều kiện độ bền của durable classic/quorum queue, overflow, TTL và at-least-once dead-lettering.
10. Viết báo cáo kiểm thử với mức độ bằng chứng, giới hạn thử nghiệm và quyết định đạt/không đạt/không đủ bằng chứng.

## 2. Ba loại cam kết cần phân biệt

### 2.1. At-most-once: có thể mất, không chủ động giao lại cùng delivery

Trong mô hình tiêu thụ auto-ack, broker coi delivery đã được xác nhận khi giao theo semantics của chế độ ấy. Consumer có thể chết trước khi xử lý xong, tạo **mất tác vụ nghiệp vụ**. Cơ chế này phù hợp khi việc mất vài mẫu telemetry được chấp nhận, nhưng không phù hợp để khẳng định đã xử lý đơn hàng.

```text
Publish E-01 → Queue → Auto-ack delivery → Consumer crash
                                    ↓
                    Không có requeue của delivery này
                    vì broker coi nó đã hoàn tất
```

**Giới hạn thuật ngữ:** at-most-once của **một queued message** không đảm bảo logical event chỉ xuất hiện một lần nếu chính publisher publish lại cùng `eventId`.

### 2.2. At-least-once: ưu tiên không bỏ sót, chấp nhận có thể giao lại

Một kiến trúc thường dùng:

- Producer lưu công việc bền (ví dụ transactional outbox).
- Publisher dùng confirms và kiểm tra mandatory returns/routing contract.
- Khi chưa biết broker đã chấp nhận hay chưa, producer retry với **cùng eventId**.
- Queue/replication có độ bền phù hợp, không có chính sách cố ý loại message trước khi được xử lý.
- Consumer manual ACK **sau** khi commit nghiệp vụ; delivery chưa ACK có thể requeue.
- Consumer xử lý trùng an toàn.

```mermaid
flowchart LR
    DB[("DB + Outbox")] --> P["Outbox relay<br/>publish + confirm"]
    P --> X{"RabbitMQ exchange"}
    X --> Q[("Durable / quorum queue")]
    Q --> C["Consumer manual ACK"]
    C --> B[("Business DB<br/>idempotent commit")]
    B -->|"Commit thành công"| ACK["Consumer ACK"]
    P -.->|"Không nhận confirm → retry<br/>cùng eventId"| X
    C -.->|"Crash trước ACK → redelivery"| Q
```

Cam kết at-least-once là **có điều kiện**: broker và downstream cuối cùng phục hồi; nhà phát triển không purge/delete queue; retention/TTL/overflow không chủ động loại message; nguồn công việc bền không bị mất; retry không bị ngắt vĩnh viễn; quyền và topology hợp lệ.

### 2.3. Exactly-once effect: kết quả nghiệp vụ không bị nhân đôi

“Exactly-once” cần hỏi: *exactly once cái gì?*

- Một **publish attempt** có thể gửi một message đến một queue.
- Một **logical event** có thể được publish nhiều lần sau reconnect.
- Một **queued message** có thể được delivery nhiều lần do chưa ACK.
- Một **business side effect** có thể được làm idempotent để chỉ xảy ra một lần **theo khóa nghiệp vụ**, dù message có nhiều delivery.

Ví dụ idempotency:

```text
Logical event: E-101 = reserve stock for order O-101
Publish attempts: P1, P2 (P1 ACK bị mất)
Consumer deliveries: D1, D2, D3 (D2 crash trước ACK)
Business transaction applied: 1 lần

=> Delivery at-least-once, business effect effectively once
   trong phạm vi key và database transaction đã thiết kế.
```

**Không có “exactly-once end-to-end” tự động** chỉ bằng publisher confirms và consumer ACK. Side effect ngoài database, như email hoặc API thanh toán, phải có idempotency key/durable workflow riêng.

### 2.4. Bảng tóm tắt phạm vi

| Mệnh đề | Có thể chấp nhận khi | Không được suy thêm |
|---|---|---|
| “At-most-once delivery” | Delivery bị coi hoàn tất ngay, không retry khi consumer chết | Producer không thể publish trùng |
| “At-least-once delivery” | Có nguồn bền, confirms, manual ACK, retry và retention phù hợp | Consumer chỉ chạy handler một lần |
| “Idempotent processing” | DB ghi nhận eventId và side effect trong cùng transaction | Không bao giờ có duplicate delivery/log |
| “Durable queue” | Queue định nghĩa sống qua restart theo config | Message transient chưa confirm chắc chắn bền |
| “Persistent message + confirm” | Broker đã chấp nhận theo quy tắc độ bền queue | Consumer đã xử lý hoặc dữ liệu tồn tại bất kể mọi thảm họa |
| “Quorum queue” | Quorum replicas chấp nhận message và còn đủ điều kiện phục hồi | Chịu được mất đa số replica hoặc hạ tầng lưu trữ toàn bộ |
| “At-least-once DLX” | Quorum source và cấu hình DLX đúng, đích cuối cùng sẵn sàng | Không có duplicate ở DLQ |

## 3. Từ cam kết mơ hồ thành bất biến có thể kiểm chứng

Trước khi viết ma trận, hãy định nghĩa **bất biến (invariant)**. Một invariant chỉ có nghĩa trong failure model và phạm vi đã nêu.

| Mã | Bất biến cần kiểm tra | Điều kiện |
|---|---|---|
| **I-P1** | Mỗi `eventId` được ghi vào outbox bền trong cùng DB transaction với thay đổi nghiệp vụ | DB transaction commit thành công |
| **I-P2** | Không xóa outbox event khi publisher chưa có bằng chứng confirm và route phù hợp | Relay có status machine bền |
| **I-R1** | Publish đến exchange không route được sẽ **không** bị tính là đã đến queue nghiệp vụ | `mandatory=true` và returns/AE được kiểm tra |
| **I-Q1** | Message đã confirm và chưa hết hạn/overflow/delete được giữ theo khả năng chịu lỗi của queue | Durable/persistent/quorum config và failure trong giới hạn |
| **I-C1** | Consumer không ACK trước khi business transaction và idempotency marker commit | Manual ACK/Spring AUTO phù hợp |
| **I-C2** | Duplicate delivery không tạo duplicate business effect | Unique key + transaction hoặc đích bên ngoài hỗ trợ idempotency |
| **I-C3** | Delivery chưa ACK sau channel close có thể được giao lại | Manual ACK, broker phát hiện close/loss |
| **I-D1** | Message bị từ chối có đích DLQ đúng hoặc được đánh dấu có chủ đích là discarded | DLX bindings, queue policy, retry strategy |
| **I-O1** | Một bài test chỉ được tuyên bố PASS khi có đủ bằng chứng cho oracle của nó | Logs, trace, DB snapshot, broker metrics |
| **I-O2** | Không suy NACK/timeout là “chắc chắn mọi queue chưa nhận” | Multiple routing/unknown outcome có thể partial |

### 3.1. Viết invariant bằng ngôn ngữ định lượng

Thay vì “không bị trùng”:

```text
Given:
  consumer_name = inventory-reserver
  event_id      = E-101
  workload      = reserve stock exactly once per event

Expected after convergence:
  count(processed_events where consumer='inventory-reserver'
                         and event_id='E-101') = 1

  delta(reserved_quantity for order O-101) = requested quantity

Allowed:
  delivery_attempt_count(E-101) >= 1

Not allowed:
  second stock decrement for E-101
```

Từ “convergence” ở đây nghĩa là sau khi hệ thống hồi phục và đã có đủ thời gian cho retry theo policy. Không đặt thời hạn bằng 0 cho một hệ thống bất đồng bộ.

### 3.2. Định nghĩa miền quan sát và giả định

Một bản cam kết thử nghiệm nên ghi tối thiểu:

```yaml
scenario_id: F-CONSUMER-AFTER-DB-COMMIT
event_id: E-101
queue: orders.work
queue_type: quorum
publisher_confirms: true
mandatory: true
consumer_acknowledge: manual
idempotency: database-unique-key
fault: consumer_connection_closed_after_db_commit_before_ack
recovery: new_consumer_after_connection_close
assertion: business_effect_count_equals_1
allowed_delivery_attempts: ">= 2"
exclusions: [queue_deleted, retention_expired, majority_storage_loss]
```

Đây là **mẫu tài liệu test case**, không phải cấu hình YAML mà worker cần tạo trong repository. Các trường giúp nhóm phát triển và vận hành thống nhất về cái gì đã được kiểm thử.

## 4. Trục thời gian: các điểm chèn sự cố

Một chuỗi xử lý đầy đủ có thể có các mốc:

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as Business DB / Outbox
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    participant C as Consumer
    participant S as Side-effect DB

    API->>DB: T0: COMMIT order + outbox E1
    P->>DB: T1: Đọc E1 cần publish
    P->>B: T2: basic.publish(E1)
    B->>Q: T3: Route / accept / persist
    B-->>P: T4: Publisher confirm ACK
    P->>DB: T5: Mark outbox sent
    Q-->>C: T6: Deliver E1
    C->>S: T7: Commit idempotency + business effect
    C-->>B: T8: Consumer ACK
    Note over P,C: Sự cố ở mỗi khoảng T0..T8 gây outcome khác nhau
```

**Các khoảng thử nghiệm quan trọng:**

- **T0–T1:** tiến trình API chết sau DB commit nhưng trước publish.
- **T2–T3:** publish frame rời client, broker có thể chưa nhận.
- **T3–T4:** broker đã lưu nhưng confirm chưa đến publisher.
- **T4–T5:** confirm tới, relay chưa đánh dấu outbox đã gửi.
- **T5–T6:** message nằm trong queue, có thể gặp queue policy/failover.
- **T6–T7:** consumer nhận nhưng chưa commit nghiệp vụ.
- **T7–T8:** nghiệp vụ đã commit nhưng ACK chưa tới broker.
- **Sau T8:** consumer ACK xong; việc replay cùng event qua publish mới vẫn có thể xảy ra.

Tại **T3–T4**, outage có thể làm publisher không biết message đã bền hay chưa. Tại **T7–T8**, outage có thể làm consumer không biết broker đã nhận ACK hay chưa. Đây là hai **unknown outcome windows** kinh điển.

## 5. Xây cấu trúc ma trận sự cố

Một ma trận hữu ích có các cột:

1. **ID**: mã ổn định để tự động hóa/regression.
2. **Điểm lỗi**: publisher, network, routing, queue, consumer, DB, DLX, cluster.
3. **Fault injection**: hành động gây lỗi chính xác; **chỉ trên lab cô lập**.
4. **Trạng thái trước lỗi**: event đã commit? confirm đã đến? delivery đang Unacked?
5. **Kết quả có thể**: LOST, DUPLICATE, REDLIVERED, UNKNOWN, PARTIAL, BLOCKED, EXPECTED_DROP.
6. **Oracle / invariant**: điều kiện PASS/FAIL cụ thể.
7. **Bằng chứng**: publisher attempt log, confirm/return, queue snapshot, inbox/outbox và business DB.
8. **Khả năng hồi phục**: cần retry, DLQ, backoff, idempotency, failover hay thao tác vận hành.

Một scenario có thể có **nhiều kết quả hợp lệ**. Ví dụ network partition trước confirm: message **có thể** đã được broker lưu hoặc **có thể** chưa. Chỉ có một expected-result chính xác cho cả hai nhánh là **publisher chưa thể kết luận**; hệ thống phải giữ outbox và retry an toàn.

## 6. Ma trận A — Sự cố phía publisher và mạng

| ID | Fault / thời điểm | Kết quả có thể xảy ra | Bất biến và bằng chứng cần kiểm |
|---|---|---|---|
| **P-00** | Baseline: publish persistent, queue durable, confirm ACK, route hợp lệ | Broker nhận trách nhiệm publish | Confirm ACK + no-return + eventId trong queue hoặc consumer log |
| **P-01** | API crash sau commit DB + outbox, trước relay đọc | Message chưa được publish lúc crash | **I-P1/I-P2**: outbox còn NEW; relay phục hồi và gửi được |
| **P-02** | Relay crash trước `basicPublish` | Có thể chưa có publish attempt | Outbox không bị đánh dấu SENT khi chưa có confirm |
| **P-03** | Đứt mạng sau `basicPublish` nhưng trước confirm | UNKNOWN: broker có thể đã/ chưa nhận | Không khẳng định LOST; retry same eventId; consumer idempotent |
| **P-04** | Broker đã lưu message nhưng ACK confirm mất | Publish lại có thể gây 2 queued copies cùng eventId | Business side effect đúng một lần theo key |
| **P-05** | Relay nhận ACK, chết trước mark outbox SENT | Outbox còn NEW và sẽ phát lại | Không mất event; chấp nhận duplicate publish; idempotency PASS |
| **P-06** | Broker gửi publisher NACK | Không được xác nhận thành công; có thể partial delivery với nhiều queue | Ghi attempt NACK, giữ event; không suy mọi queue đều chưa nhận |
| **P-07** | Publisher gửi đến exchange không tồn tại | Channel-level error, channel đóng | Phân loại lỗi topology/quyền; không retry nóng, không mark SENT |
| **P-08** | Timeout do broker flow/disk alarm | UNKNOWN hoặc chậm, pending tích lũy | Outstanding window và nguồn bền không vượt giới hạn |
| **P-09** | Consumer xử lý thành công nhưng outbox relay retry event đã gửi | Cùng logical event được thấy lại | Idempotency theo subscription/aggregate bảo vệ side effect |
| **P-10** | Process restart giữa một batch chưa confirm | Một phần batch có thể đã vào queue | Mọi event chưa có bằng chứng được giữ trong outbox, retry có kiểm soát |

**Kết luận ma trận A:** đảm bảo không mất logical event **không** đến từ việc ném exception ở `basicPublish`. Nó đến từ sự phối hợp **nguồn bền + confirms + retry an toàn + idempotent consumer**. <https://www.rabbitmq.com/docs/reliability>

### 6.1. P-03: hai lịch sử không thể phân biệt từ client

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as Broker
    participant Q as Queue

    Note over P,Q: Lịch sử A: message không tới broker
    P-xB: basic.publish E1 mất trên mạng
    Note over P: Timeout, không có ACK

    Note over P,Q: Lịch sử B: broker nhận nhưng ACK bị mất
    P->>B: basic.publish E1
    B->>Q: Accept E1
    B--xP: Publisher confirm ACK thất lạc
    Note over P: Timeout, cũng không có ACK
```

Publisher nhìn thấy **cùng một triệu chứng**: không nhận ACK. Nếu hệ thống chọn **không retry**, lịch sử A mất event. Nếu **retry**, lịch sử B có thể tạo duplicate. Để thỏa **at-least-once**, thường chọn retry và chấp nhận yêu cầu chống trùng ở downstream.

### 6.2. Không có “exactly-once publish” bằng messageId mặc định

RabbitMQ không mặc định khử trùng theo `messageId`, `correlationId`, `eventId` hoặc hash body. Hai lệnh `basicPublish` mang cùng `eventId` vẫn là hai publish attempts độc lập.

Vì vậy oracle cần tách:

```text
logicalEventId=E-101
  publishAttempts = [P-001, P-002]
  queueCopies     = [copy-from-P-001, copy-from-P-002]
  deliveries      = [D-001, D-002, D-003]
  businessEffect  = one database update
```

## 7. Ma trận B — Routing, queue policy và cluster

| ID | Fault / cấu hình | Kết quả có thể xảy ra | Phép kiểm chứng |
|---|---|---|---|
| **R-01** | Không có binding; `mandatory=false` | Message có thể bị drop, confirm vẫn ACK | Đối chiếu routing graph và queue Ready; không coi ACK là routed |
| **R-02** | Không có binding; `mandatory=true` | `basic.return` rồi confirm ACK | Ghi return và confirm cho đúng eventId |
| **R-03** | Có alternate exchange sang parking queue | Không return, nhưng event không vào queue nghiệp vụ | Kiểm tra AE binding và parking queue |
| **R-04** | Một publish fanout đến 3 queue | 3 queued copies phân biệt, mỗi queue 1 copy | Đếm theo queue đích, không đếm tổng log toàn bộ consumers |
| **R-05** | Nhiều binding đến cùng một queue | Một queued copy/queue/publish | Kiểm tra messageId + bindings, loại trừ publish retry |
| **Q-01** | Queue có TTL ngắn, không có consumer | Message hết hạn, bị discard hoặc DLX | Đây có thể là **expected drop**, không kết luận broker “mất không lý do” |
| **Q-02** | `max-length` với `drop-head` | Message cũ bị loại để nhường chỗ message mới | Confirm ACK của message cũ không ngăn eviction theo policy |
| **Q-03** | `max-length` với `reject-publish` | Publish mới có thể NACK | Theo dõi publisher NACK và queue depth |
| **Q-04** | Fanout: một queue reject publish, queue khác nhận | Publisher NACK, nhưng **partial success** có thể có | Kiểm tra eventId ở **từng queue đích** |
| **Q-05** | Durable queue + persistent message nhưng không confirm | Broker crash trước khi persist có thể làm mất | Thử failure window trong lab; không suy durable=true là đủ |
| **Q-06** | Publisher nhận confirm cho persistent message trên durable queue | Broker đã nhận trách nhiệm theo semantics lưu bền | Test node restart trong failure model đã định |
| **Q-07** | Quorum leader của queue fail, còn đủ majority | Leader election và consumer/publisher tạm gián đoạn | Kiểm tra message đã confirm, quorum health, recovery |
| **Q-08** | Mất quorum majority | Queue có thể không tiếp tục xác nhận/giao bình thường | Không hứa availability hoặc durability ngoài failure tolerance |
| **Q-09** | Queue/cluster bị xóa dữ liệu hoặc mất toàn bộ disk replicas | Data loss ngoài mô hình single-node failover | Không xem publisher confirm là backup |
| **Q-10** | Queue auto-delete/exclusive mất owner connection | Resource không tồn tại sau connection close | Phân biệt lifecycle policy với lỗi durability |

Nguồn kiểm chứng: [Publisher Confirms](https://www.rabbitmq.com/docs/confirms), [Queue Length Limit](https://www.rabbitmq.com/docs/maxlength), [TTL](https://www.rabbitmq.com/docs/ttl), [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

### 7.1. R-02: returned message và confirm ACK có thể cùng xuất hiện

```text
Publisher basic.publish(
    exchange = orders.events,
    routingKey = order.unknown,
    mandatory = true
)

Exchange có thật, không route đến queue nào:
  → broker basic.return(NO_ROUTE)
  → broker basic.ack (publisher confirm)

Kết luận:
  broker đã xử lý yêu cầu publish,
  nhưng không có queue đích sau routing.
```

Nếu chỉ đọc `confirm.isAck()`, test có thể trả PASS sai. Oracle phải kiểm tra **return cùng event** và business routing requirement. Khi có AE, sự kiện có thể được đưa vào parking queue mà không return; cần kiểm tra topology và queue đích mong đợi.

### 7.2. Q-04: publisher NACK không đồng nghĩa mọi queue đều thất bại

RabbitMQ docs về queue length xác nhận: khi một publish được route đến nhiều queue và **một queue từ chối** do overflow `reject-publish`, broker gửi publisher NACK, nhưng các queue khác **vẫn có thể enqueue** message.

```mermaid
flowchart LR
    P["Publish E-42"] --> X{"Fanout exchange"}
    X --> QA[("Queue A đầy<br/>reject-publish")]
    X --> QB[("Queue B còn chỗ<br/>accept E-42")]
    QA -.->|"Một destination từ chối"| N["Publisher NACK"]
```

**Kết quả:** “publisher NACK” là một tín hiệu **không thể coi toàn bộ publish đã được mọi đích chấp nhận**; nhưng “không ai nhận” cũng có thể sai. Retry toàn bộ phải kèm idempotency mỗi subscription.

### 7.3. Quorum queue: xác nhận chỉ có ý nghĩa trong failure model

Quorum queue với publisher confirms chờ message được replication/chấp nhận theo quy tắc quorum. Nếu một minority node chết nhưng vẫn còn đa số, queue có thể phục hồi leader và tiếp tục; có thể có khoảng downtime. Nếu mất đa số, đừng hứa queue tiếp tục phục vụ. Nếu toàn bộ storage replicas bị xóa hoặc bị mất, broker không có khả năng tự khôi phục dữ liệu đã mất như hệ thống backup.

Khi diễn tập, ghi rõ:

```text
queue_type: quorum
members: 3
fault: stop 1 member (minority)
not_the_same_as: stop 2 members (majority lost)
confirm_scope: publishes ACKed before fault
assertion: acknowledged messages eventually available
            after remaining quorum recovers
```

Một single-node Docker lab **không chứng minh** quorum failover. Muốn kiểm tra majority/minority cần cluster **lab nhiều node thật** và thiết kế test theo topology đó.

## 8. Ma trận C — Sự cố consumer, ACK và business database

| ID | Điểm gây lỗi | Kết quả có thể | Oracle cần kiểm |
|---|---|---|---|
| **C-00** | Baseline manual ACK sau DB commit | Một delivery và một side effect | DB changed once, ACK, queue drained |
| **C-01** | Broker auto-ack, consumer chết trước DB commit | Business task có thể bị mất | Delivery không requeue theo cơ chế auto-ack; hiệu ứng nghiệp vụ bằng 0 |
| **C-02** | Manual ACK, consumer chết **trước** DB transaction | Message có thể requeue/redeliver | Sau recovery, handler chạy và commit đúng một lần |
| **C-03** | Manual ACK, DB transaction rollback, channel đóng | Message có thể redeliver | Không có partial DB side effect, eventual retry |
| **C-04** | DB commit xong, consumer chết **trước ACK** | Redelivery; handler có thể chạy hai lần | Unique idempotency key; business effect đúng một lần |
| **C-05** | Consumer gửi ACK nhưng connection mất trước broker nhận | ACK outcome UNKNOWN; có thể redelivery | Không lặp side effect nếu được giao lại |
| **C-06** | Consumer ACK **trước DB commit**, DB sau đó lỗi | Message có thể bị mất về nghiệp vụ | Test **phải FAIL** cam kết at-least-once processing |
| **C-07** | Hai consumer trên cùng queue, một consumer chết khi Unacked | Delivery có thể chuyển sang consumer khác | Correlate eventId/redelivered, not double effect |
| **C-08** | Message lỗi schema bị NACK/requeue vô hạn | Retry storm, không tiến triển | Có giới hạn retry/poison policy và DLQ |
| **C-09** | Consumer ACK nhầm delivery tag / channel | Channel exception, các Unacked có thể requeue | Kiểm tra error handling, tag scope và idempotency |
| **C-10** | Listener Spring retry nội bộ nhiều lần | Một delivery khiến handler nhiều attempts | Side effects trong handler idempotent |
| **C-11** | Handler đã commit, nhưng gửi email API timeout | Side effect bên ngoài có thể đã xảy ra | External idempotency key hoặc workflow trạng thái |
| **C-12** | Graceful shutdown trong lúc có Unacked | Một số commit/ACK, một số requeue | Không silent drop, recovery đúng theo policy |

### 8.1. C-04 là thử nghiệm quan trọng nhất cho tính idempotent

```mermaid
sequenceDiagram
    participant Q as Queue
    participant C1 as Consumer A
    participant DB as Database
    participant C2 as Consumer B

    Q->>C1: Deliver E-100, redelivered=false
    C1->>DB: Insert processed_events + update stock
    DB-->>C1: COMMIT thành công
    C1--xQ: ACK không tới broker
    Note over Q: Message còn trách nhiệm broker
    Q->>C2: Redeliver E-100
    C2->>DB: Insert same unique (consumer,E-100)
    DB-->>C2: Duplicate key: đã xử lý
    C2-->>Q: ACK, không update stock lần hai
```

**Oracle PASS:** có thể có hai delivery logs, nhưng một dòng `processed_events` và một business update. Không được đòi “số delivery đúng một” vì đó không phải cam kết at-least-once.

### 8.2. C-06: một negative test phải FAIL theo thiết kế

Nếu consumer làm:

```java
channel.basicAck(tag, false);
database.updateStock(event); // thất bại sau ACK
```

broker có thể đã xóa delivery và không requeue sau lỗi DB. **Đây là violation** của hợp đồng “at-least-once business processing”. Ma trận phải có test **phát hiện được vi phạm**, không chỉ test happy path toàn PASS.

### 8.3. Trường hợp tự nhiên khác với fault injection có chủ đích

Trong real outage, một số bước có thể xảy ra hoặc chưa xảy ra tại thời điểm process bị kill. Để test đúng `afterCommitBeforeAck`, cần hook/barrier ngay sau DB commit và trước ACK, chứ không chỉ `sleep(100)` rồi kill process ngẫu nhiên. Dùng fault hooks chỉ trong build/test profile; production không nên có endpoint cho phép kích hoạt crash hoặc trì hoãn ACK theo ID tùy ý.

## 9. Ma trận D — Retry, dead-letter, retention và cluster

| ID | Fault / policy | Kết quả có thể | Phép kiểm chứng |
|---|---|---|---|
| **D-01** | JSON/schema lỗi, consumer `requeue=true` liên tục | Hot loop và delivery count tăng theo semantics queue/version | Bounded retry/poison policy chặn vòng lặp |
| **D-02** | Consumer `requeue=false`, DLX có route hợp lệ | Message đi DLQ nếu broker/đích chấp nhận | Kiểm tra DLQ eventId và `x-death` |
| **D-03** | `requeue=false` nhưng DLX/binding không tồn tại | Message có thể bị loại | Test chỉ PASS khi hành vi discard được quy định |
| **D-04** | DLX target down với cơ chế at-most-once | Có rủi ro mất khi broker republish DLX | Không tuyên bố DLX mặc định = at-least-once |
| **D-05** | Quorum source at-least-once DLX, target down | Source giữ dead-letter pending và retry, có thể tăng backlog | Kiểm tra source retained và eventual transfer khi target phục hồi |
| **D-06** | Quorum at-least-once DLX retry khi confirm đích mơ hồ | Target có thể có duplicate | Idempotency/consumer DLQ không xử lý lặp |
| **D-07** | Quorum source at-least-once DLX nhưng dùng `drop-head` | Không đạt điều kiện strategy at-least-once | Yêu cầu `reject-publish` và các cấu hình bắt buộc |
| **D-08** | Đổi strategy at-least-once → at-most-once khi còn pending | Pending dead letters có thể bị xóa theo tài liệu | Chặn hoặc cảnh báo thay đổi policy nguy hiểm |
| **D-09** | Retry queue TTL hết hạn | Message được dead-letter tiếp nếu cấu hình | Theo dõi transfer, routing và max attempts |
| **D-10** | Queue max-length khiến retry queue drop message | Expected loss theo policy, có thể vi phạm SLO | Test retention/backpressure như một phần contract |
| **D-11** | Redelivery nhiều lần với quorum delivery-limit | Message có thể vào DLQ hoặc bị discard | Kiểm tra delivery count, RabbitMQ version và DLX |
| **D-12** | DLQ operator replay một sự kiện đã xử lý | Publish attempt mới, duplicate logical event | Idempotency và audit replay identity |

Các điểm cần nhớ:

- **Dead-lettering là một dạng republish nội bộ**, cũng có thể thất bại.
- Dead-lettering thông thường **không mặc định có publisher confirms** giữa source và DLQ.
- Quorum queue có **at-least-once dead-lettering** theo cấu hình riêng, nhưng có thể tạo duplicate ở DLQ khi retry.
- At-least-once dead-lettering yêu cầu **`overflow=reject-publish`**, không dùng `drop-head`, và còn có các điều kiện broker/strategy khác; kiểm tra version hiện tại trước khi triển khai.
- Khi source giữ dead-letter pending lâu, chúng **chiếm giới hạn tải/độ dài queue**; có thể khiến publisher phía ngoài bị từ chối do queue đầy.
- Với RabbitMQ 4.3+, ý nghĩa của `basic.reject` và `basic.nack` khi requeue đối với poison-message delivery count trên quorum queue **khác nhau**; test theo broker version thực.

Nguồn: [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) và [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

## 10. Quy trình thiết kế một test case từ đầu đến cuối

### 10.1. Chọn một cam kết cụ thể

Ví dụ:

> “Mỗi `OrderCreated` đã được SQL commit cuối cùng làm tăng tổng lượng hàng đã giữ đúng một lần, kể cả khi consumer chết sau commit nhưng trước ACK, miễn broker và database hồi phục và message chưa bị retention/overflow loại.”

Mệnh đề trên có **phạm vi và điều kiện**. Nó mạnh hơn “ứng dụng có manual ACK”.

### 10.2. Chọn fault boundary và cách chèn lỗi

Từ `T0..T8` ở Mục 4, chọn một điểm. Ví dụ `T7–T8` dùng hook sau DB commit và trước `basicAck`. Không “random kill” rồi tưởng rằng đã đánh trúng boundary cần thử.

### 10.3. Cô lập dữ liệu

- Dùng **vhost lab riêng** hoặc queue name có suffix ngẫu nhiên.
- Một test chỉ dùng `eventId` và `scenarioId` riêng.
- Không consumer khác đang chạy cùng queue.
- Không TTL/overflow trong test độ bền cơ bản, trừ khi chính sách đó là chủ đề test.
- Ghi lại broker version, queue type, replication, policy và consumer settings.
- Reset/fresh DB snapshot cho mỗi scenario để thấy business delta.

### 10.4. Thu thập trạng thái trước lỗi

```text
scenario=F-C04
eventId=E-101
outboxStatus=PUBLISHED
publisherConfirm=ACK
queueType=quorum
deliveryCountObserved=1
businessEffectCount=1  # đã commit
consumerAckSent=false
faultHook=AFTER_DB_COMMIT_BEFORE_ACK
```

### 10.5. Chèn lỗi, phục hồi và chờ convergence

- Đóng đúng consumer channel, disconnect một client hoặc kill **process lab**.
- Phục hồi consumer theo kế hoạch.
- Chờ đến khi thấy delivery/DB trạng thái mong đợi hoặc **hết deadline hợp lý**.
- Khi timeout, phân biệt “FAIL về liveness” với “chưa đủ bằng chứng / môi trường test chưa phục hồi”.
- Không hứa hệ thống “không mất message trong mọi điều kiện” chỉ nhờ một lần chạy qua 10 giây.

### 10.6. Đánh giá bằng test oracle

```text
PASS if:
  eventId from redelivery == original eventId
  businessEffectCount(eventId, consumer) == 1
  consumer eventually ACKs / message no longer pending
  no unhandled DLQ/poison event remains

FAIL if:
  businessEffectCount(eventId, consumer) > 1
  no eventual processing despite healthy restored environment
  event marked SENT without route/confirm evidence
  retry source was discarded without explicit policy
```

### 10.7. Ghi rõ mức bằng chứng

Có thể dùng ba mức:

| Mức | Có gì? | Phát biểu cho phép |
|---|---|---|
| **E1 — Mô phỏng logic** | Unit test của state machine/retry | Thuật toán xử lý outcome đúng với giả lập |
| **E2 — Broker lab thật** | RabbitMQ thật, channel close, ACK/NACK, queue snapshot | Cơ chế giao nhận đúng trong cấu hình lab |
| **E3 — Fault injection cụm** | Cluster nhiều node, proxy/network, DB thật, quan sát state | Cam kết được kiểm chứng trong failure model tương ứng |

Một test E2 với một node không thể tuyên bố đã kiểm chứng quorum failover E3.

## 11. Bài lab Java AMQP 0.9.1: bốn kịch bản có oracle rõ

Lab này tự chứa, không cần thư viện test framework. Nó chạy **bốn kịch bản có thể tái hiện an toàn** trên một broker RabbitMQ lab:

1. **Baseline:** publish có confirm + mandatory, consumer manual ACK.
2. **Redelivery:** consumer đọc nhưng đóng channel **trước ACK**; consumer mới nhận lại.
3. **Duplicate publish:** phát **hai lần cùng logical eventId** để mô phỏng retry khi confirm của lần thứ nhất không rõ; consumer thấy hai copies nhưng mô hình idempotency nhận một event logic.
4. **Unroutable:** publish mandatory tới direct exchange không có queue bindings; xác nhận **RETURN + publisher confirm ACK**.

**Giới hạn trung thực:** scenario 2 dùng **channel close có kiểm soát**, không phải crash OS hay mất mạng ngẫu nhiên. Scenario 3 **mô phỏng tác động retry** bằng hai publish có chủ ý, không tự tạo được ACK thật bị mất. Test crash giữa DB commit và ACK cần công cụ/hook DB riêng ở Mục 13.

### 11.1. Môi trường

RabbitMQ AMQP 0.9.1 trên `localhost:5672`; JDK 17+. Nếu chưa có broker, tạo **một container riêng cho lab**:

```bash
docker run -d --name rabbitmq-delivery-matrix-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Không tạo container nếu cổng đã bị dùng. Tài khoản `labuser/labpass` chỉ hợp lệ cho lab cô lập. Với môi trường production, dùng secrets/TLS và quyền tối thiểu; không dùng lệnh xóa volume hoặc kill node đang phục vụ người khác.

Dependency Maven cho AMQP 0.9.1 Java client:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Dự án thật cần theo dependency management của team và version RabbitMQ đang hỗ trợ. Chương trình dùng Java client trực tiếp để nhìn rõ các mốc ACK/NACK.

### 11.2. Chương trình

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public final class DeliveryGuaranteeMatrixLab {
    private static final long CONFIRM_TIMEOUT_MS = 5_000;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().substring(0, 8);
        String prefix = "lab.delivery." + runId;
        String baselineQueue = prefix + ".baseline";
        String requeueQueue = prefix + ".requeue";
        String duplicateQueue = prefix + ".duplicate";
        String unboundExchange = prefix + ".unbound";

        // Set chỉ minh họa idempotency trong MỘT JVM.
        // Không dùng nó để tuyên bố exactly-once sau process crash.
        Set<String> processedInMemory = new HashSet<>();
        Set<String> returnedIds = ConcurrentHashMap.newKeySet();

        try (Connection connection =
                     factory.newConnection("delivery-matrix-" + runId);
             Channel admin = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            admin.queueDeclare(
                    baselineQueue, true, false, false, null);
            admin.queueDeclare(
                    requeueQueue, true, false, false, null);
            admin.queueDeclare(
                    duplicateQueue, true, false, false, null);
            admin.exchangeDeclare(
                    unboundExchange, BuiltinExchangeType.DIRECT, true);

            publisher.addReturnListener(returned -> {
                String id = returned.getProperties().getMessageId();
                returnedIds.add(id);
                System.out.println("RETURN eventId=" + id
                        + " reason=" + returned.getReplyText());
            });

            publisher.confirmSelect();

            // F-BASELINE:
            publishConfirmed(publisher, "", baselineQueue, "E-BASE");
            expectReady(admin, baselineQueue, 1);
            GetResponse baseline = getRequired(consumer, baselineQueue);
            require("E-BASE".equals(messageId(baseline)),
                    "Baseline eventId must match");
            consumer.basicAck(
                    baseline.getEnvelope().getDeliveryTag(), false);
            expectReady(admin, baselineQueue, 0);
            System.out.println("PASS baseline: confirmed + consumed + ACK");

            // F-REDELIVERY:
            publishConfirmed(
                    publisher, "", requeueQueue, "E-REQUEUE");

            try (Channel unfinished = connection.createChannel()) {
                GetResponse first = getRequired(
                        unfinished, requeueQueue);

                require("E-REQUEUE".equals(messageId(first)),
                        "First delivery eventId must match");
                require(!first.getEnvelope().isRedeliver(),
                        "First lab delivery should not be redelivered");

                // Cố ý KHÔNG ACK: channel close sẽ làm broker
                // requeue delivery chưa xác nhận.
            }

            // Dùng consumer channel khác để nhận lại.
            GetResponse again = pollRequired(
                    consumer, requeueQueue, 5_000);

            require("E-REQUEUE".equals(messageId(again)),
                    "Redelivered eventId must match");
            require(again.getEnvelope().isRedeliver(),
                    "Redelivery flag expected after channel close");

            consumer.basicAck(
                    again.getEnvelope().getDeliveryTag(), false);
            expectReady(admin, requeueQueue, 0);
            System.out.println(
                    "PASS redelivery: one publish, multiple deliveries");

            // F-DUPLICATE-PUBLISH:
            // Hai publish attempts của cùng logical event.
            publishConfirmed(
                    publisher, "", duplicateQueue, "E-DUP");
            publishConfirmed(
                    publisher, "", duplicateQueue, "E-DUP");
            expectReady(admin, duplicateQueue, 2);

            for (int i = 0; i < 2; i++) {
                GetResponse delivery = getRequired(
                        consumer, duplicateQueue);
                String id = messageId(delivery);

                require("E-DUP".equals(id),
                        "Both deliveries must carry same eventId");

                boolean firstTime = processedInMemory.add(id);
                System.out.println("DELIVERY eventId=" + id
                        + " firstLogicalProcessing=" + firstTime);

                consumer.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false);
            }

            require(processedInMemory.size() == 1,
                    "Only one logical ID should be processed in lab");
            expectReady(admin, duplicateQueue, 0);
            System.out.println(
                    "PASS duplicate publish: 2 messages, 1 logical ID");

            // F-UNROUTABLE:
            // Exchange có thật nhưng KHÔNG bind queue nào.
            publishConfirmed(
                    publisher, unboundExchange,
                    "does.not.match", "E-NO-ROUTE");

            require(returnedIds.contains("E-NO-ROUTE"),
                    "mandatory return expected for no-route");
            System.out.println(
                    "PASS unroutable: basic.return + confirm ACK");

            System.out.println("ALL LAB SCENARIOS PASS");
            System.out.println("Lab prefix to clean up: " + prefix);
        }

        // Ba durable queues và exchange còn tồn tại sau khi
        // đóng connection. Chỉ xóa tài nguyên có prefix
        // được in ra của đúng run này qua UI/CLI khi đã ghi kết quả.
    }

    private static void publishConfirmed(
            Channel channel, String exchange,
            String routingKey, String eventId) throws Exception {

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("text/plain")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        channel.basicPublish(
                exchange,
                routingKey,
                true, // mandatory: phát hiện không route được
                properties,
                eventId.getBytes(StandardCharsets.UTF_8));

        // Trong lab mỗi lần chỉ một publish chưa confirm.
        // ACK cho no-route vẫn có thể xảy ra.
        channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);
    }

    private static GetResponse getRequired(
            Channel channel, String queue) throws Exception {

        GetResponse response = channel.basicGet(queue, false);
        if (response == null) {
            throw new IllegalStateException(
                    "Expected a delivery in queue " + queue);
        }
        return response;
    }

    private static GetResponse pollRequired(
            Channel channel, String queue, long maxWaitMs)
            throws Exception {

        long deadline = System.nanoTime()
                + maxWaitMs * 1_000_000L;

        do {
            GetResponse response = channel.basicGet(queue, false);
            if (response != null) {
                return response;
            }
            Thread.sleep(25); // Chỉ dùng polling bounded trong lab.
        } while (System.nanoTime() < deadline);

        throw new IllegalStateException(
                "No redelivery within timeout: " + queue);
    }

    private static String messageId(GetResponse delivery) {
        return delivery.getProps().getMessageId();
    }

    private static void expectReady(
            Channel channel, String queue, int expected)
            throws Exception {

        int actual = channel.queueDeclarePassive(queue)
                .getMessageCount();

        if (actual != expected) {
            throw new IllegalStateException(
                    queue + ": ready=" + actual
                    + ", expected=" + expected);
        }
    }

    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new IllegalStateException(reason);
        }
    }
}
```

### 11.3. Kết quả dự kiến

```text
PASS baseline: confirmed + consumed + ACK
PASS redelivery: one publish, multiple deliveries
DELIVERY eventId=E-DUP firstLogicalProcessing=true
DELIVERY eventId=E-DUP firstLogicalProcessing=false
PASS duplicate publish: 2 messages, 1 logical ID
RETURN eventId=E-NO-ROUTE reason=NO_ROUTE
PASS unroutable: basic.return + confirm ACK
ALL LAB SCENARIOS PASS
Lab prefix to clean up: lab.delivery.<run-id>
```

**Ý nghĩa:**

- Baseline chứng minh đường đi đơn giản trong **cấu hình lab**.
- Redelivery chứng minh **một lần publish** có thể dẫn đến **nhiều lần delivery**.
- Duplicate publish chứng minh hai publish attempts có cùng `messageId` có thể tạo **hai queued copies**; `Set` in-memory **chỉ minh họa thuật toán**, không phải idempotency bền.
- No-route chứng minh publisher confirm ACK **không đủ** để kết luận đã đến queue nghiệp vụ.
- Lab **không chứng minh** 3-node quorum durability, process-crash database atomicity hay at-least-once DLX.

### 11.4. Ghi chú về cách dùng oracle trong code

`queueDeclarePassive(...).getMessageCount()` phản ánh **Ready ở thời điểm đo**, không bao gồm tất cả Unacked hoặc lịch sử message đã bị ACK. Code cố tình **không chạy consumer khác**, không có TTL/overflow và sử dụng tên queue mới để kết quả dễ đối chiếu.

Nếu có consumer khác hoặc queue policy không mong đợi, Ready có thể không bằng số publish; đừng suy rằng RabbitMQ đã “mất message” chỉ dựa trên một snapshot.

## 12. Spring AMQP: instrument để thu bằng chứng cho ma trận

Spring hỗ trợ correlated publisher confirms, publisher returns, listener acknowledgement và retry. Trong bài test, cần instrument **cả publisher lẫn consumer**.

### 12.1. Cấu hình publisher có confirms và returns

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Mật khẩu qua SPRING_RABBITMQ_PASSWORD trong lab
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 5
        concurrency: 2
```

Mô hình này giả định Spring Boot với RabbitMQ AMQP 0.9.1. Khi dùng container `direct`, một số thuộc tính listener có namespace khác; kiểm tra phiên bản framework của dự án.

### 12.2. Ghi nhận publisher outcome theo eventId

```java
import java.util.concurrent.CompletableFuture;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class MatrixPublisher {
    private final RabbitTemplate template;

    public MatrixPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CompletableFuture<CorrelationData.Confirm> publish(
            String eventId, String payload) {

        CorrelationData data = new CorrelationData(eventId);

        // caller phải lưu event ở outbox trước khi gọi method.
        template.convertAndSend(
                "orders.events",
                "order.created",
                payload,
                msg -> {
                    msg.getMessageProperties().setMessageId(eventId);
                    msg.getMessageProperties()
                            .setHeader("eventId", eventId);
                    return msg;
                },
                data);

        data.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                recordUnknown(eventId, error);
                return;
            }

            if (!confirm.isAck()) {
                recordNack(eventId, confirm.getReason());
                return;
            }

            if (data.getReturn() != null) {
                recordUnroutable(
                        eventId, data.getReturn().getReplyText());
                return;
            }

            recordBrokerAccepted(eventId);
        });

        return data.getFuture();
    }

    // Pseudocode hooks: ứng dụng phải triển khai database/logs.
    private void recordUnknown(String id, Throwable e) { }
    private void recordNack(String id, String reason) { }
    private void recordUnroutable(String id, String reason) { }
    private void recordBrokerAccepted(String id) { }
}
```

**Vì sao không gọi `recordBrokerAccepted` ngay sau `convertAndSend`?** Vì gửi không đồng nghĩa nhận publisher confirm. `CorrelationData.getFuture()` là bằng chứng xác nhận; khi bật returns, Spring có cơ chế gắn returned message trước confirm future theo điều kiện callback đã tài liệu hóa.

**Giới hạn:** các hàm `record...` chỉ là hooks minh họa. Production cần cập nhật state atomically, đối phó race giữa confirm/timeout/reconnect, không ghi đè trạng thái đã có bằng timeout muộn.

### 12.3. Consumer manual ACK với fault hook chỉ dành cho test

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MatrixOrderConsumer {
    private final IdempotentOrderService service;
    private final TestFaultHook faultHook;

    public MatrixOrderConsumer(
            IdempotentOrderService service,
            TestFaultHook faultHook) {
        this.service = service;
        this.faultHook = faultHook;
    }

    @RabbitListener(
            queues = "orders.work",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties()
                .getMessageId();

        try {
            service.processOnceInTransaction(eventId, message.getBody());

            // Hook chỉ trong test profile: dừng sau DB commit
            // và trước consumer ACK để mô phỏng C-04.
            faultHook.afterCommitBeforeAck(eventId);

            channel.basicAck(tag, false);

        } catch (FatalSchemaException bad) {
            channel.basicReject(tag, false); // DLX nếu có

        } catch (TransientBusinessException temporary) {
            // Nên dùng retry delay/backoff thay vì hot requeue.
            channel.basicNack(tag, false, false);
        }
    }
}
```

Các interface `IdempotentOrderService`, `TestFaultHook`, `FatalSchemaException` và `TransientBusinessException` là **thành phần ứng dụng phải tự triển khai**. Ví dụ không phải class độc lập chạy được nếu chưa có các thành phần đó.

**Quan trọng:** fault hook có thể đóng/kết thúc đúng consumer connection để test redelivery, nhưng **không** nên có endpoint trên production cho phép thực hiện hành động này bằng eventId tùy ý. Nếu hook ném exception sau commit và container còn channel hoạt động, vẫn phải xem rõ container/error-handler có thực hiện NACK hay không; test C-04 chuẩn nên điều khiển **connection/channel lifecycle** để chứng minh broker redelivery, không chỉ throw exception.

### 12.4. Spring AUTO khác broker auto-ack

`spring.rabbitmq.listener.simple.acknowledge-mode=auto` là **container tự ACK sau khi handler thành công**, không giống `basicConsume(autoAck=true)`. Trong ma trận C-01 muốn kiểm thử auto-ack ở **broker level**, với Spring tương ứng là `AcknowledgeMode.NONE`, hoặc dùng Java client `basicConsume(..., true, ...)`; không gọi Spring AUTO là at-most-once chỉ vì chữ “auto”.

## 13. Oracle bền cho business effect: SQL unique constraint + transaction

Mẫu quan sát của Java lab dùng `HashSet` chỉ đúng trong một JVM. Để kiểm chứng **lỗi process crash**, test oracle phải sống qua restart.

### 13.1. Lược đồ minh họa

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory_reservations (
    order_id VARCHAR(100) PRIMARY KEY,
    reserved_quantity BIGINT NOT NULL
);

CREATE TABLE delivery_test_observations (
    scenario_id VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    attempt_id VARCHAR(100) NOT NULL,
    phase VARCHAR(100) NOT NULL,
    observed_at TIMESTAMP NOT NULL
);
```

Dòng `delivery_test_observations` nên được ghi có kiểm soát để làm **evidence** chứ không thay thế bảng nghiệp vụ. Trong hệ thống thật, schema/kiểu dữ liệu, quản lý schema và retention cần phù hợp platform.

### 13.2. Transaction idempotent

Ví dụ SQL khái niệm kiểu PostgreSQL:

```sql
BEGIN;

WITH claimed AS (
    INSERT INTO processed_events
        (consumer_name, event_id, processed_at)
    VALUES
        ('inventory-reserver', 'E-101', CURRENT_TIMESTAMP)
    ON CONFLICT (consumer_name, event_id) DO NOTHING
    RETURNING event_id
)
INSERT INTO inventory_reservations (order_id, reserved_quantity)
SELECT 'O-101', 3 FROM claimed
ON CONFLICT (order_id)
DO UPDATE SET reserved_quantity =
    inventory_reservations.reserved_quantity
    + EXCLUDED.reserved_quantity;

COMMIT;
```

**Ý nghĩa của `WITH claimed`:** `INSERT ... RETURNING` chỉ trả về một dòng cho eventId **chưa được xử lý**. Nếu unique key đã tồn tại, CTE rỗng, nên `INSERT ... SELECT FROM claimed` cũng không ghi thêm reservation hay cộng lại số lượng. Với nghiệp vụ thật còn phải kiểm tra ràng buộc tồn kho, số lượng, concurrency và trạng thái đơn hàng; đưa các ràng buộc đó vào **cùng transaction**, không dựa vào một thao tác cộng số lượng đơn giản.

Một cách trình bày logic an toàn:

```java
transactionTemplate.executeWithoutResult(tx -> {
    boolean firstProcessing = processedEvents
            .insertIfAbsent("inventory-reserver", event.eventId());

    if (firstProcessing) {
        inventory.reserve(event.orderId(), event.quantity());
    }
});

// Sau commit thành công:
// channel.basicAck(deliveryTag, false);
```

`insertIfAbsent` là API ứng dụng minh họa, cần cài bằng unique constraint/SQL thích hợp và transaction có khả năng kiểm soát tranh chấp giữa nhiều consumer. Điều kiện ID cũng phải có **scope subscription**; event E-101 cần inventory và audit xử lý độc lập, không nên một cờ global khiến subscription thứ hai bị chặn.

### 13.3. Oracle bên ngoài database

Nếu side effect là gửi email hoặc thanh toán, chỉ có row processed trong DB **không chứng minh dịch vụ bên ngoài nhận đúng một yêu cầu**. Ma trận phải thêm:

- `externalRequestId`/idempotency key được service đích chấp nhận.
- Số side effects thật được xác nhận qua provider audit logs.
- Kết quả khi request timeout nhưng provider đã thực hiện.
- Quy tắc retry/backoff/compensation khi API không hỗ trợ idempotency.

Không khẳng định “exactly-once effect” ngoài DB khi chưa có cơ chế đảm bảo tương ứng.

## 14. Diễn tập lỗi mạng, broker và quorum an toàn

Các kịch bản gây lỗi thật chỉ được thực hiện **trên tài nguyên lab được sở hữu riêng**. Lệnh sau là **ví dụ thao tác test**, không phải yêu cầu chạy ngay trên broker của công ty.

### 14.1. Lab mô phỏng connection loss bằng channel close

Trong Java client, đóng channel trước ACK là cách an toàn để kiểm chứng requeue mà không cần kill broker:

```java
Channel unfinished = connection.createChannel();
GetResponse delivery = unfinished.basicGet(queue, false);

// Cố ý không ACK trong bài lab.
// Đóng channel để broker giải phóng delivery Unacked.
unfinished.close();

// Consumer khác (channel riêng) nhận lại và ACK.
```

**Nó chứng minh redelivery**, không chứng minh tính an toàn trước một node crash trong cluster.

### 14.2. Lab với broker process crash cần một broker riêng

Nếu muốn kiểm chứng Q-05/Q-06 trên single-node, hãy:

1. Có **container lab riêng**, dùng named volume để giữ state giữa restart.
2. Kiểm tra đúng container name/id và queue prefix, không đụng broker khác.
3. Publish persistent messages vào durable queue, phân biệt message đã confirm và message chưa confirm.
4. Ở một cửa sổ chèn lỗi được điều khiển, cho broker lab bị dừng đột ngột (ví dụ container process bị kill).
5. Khởi động lại **cùng volume**; so sánh IDs và trạng thái publisher/outbox.
6. Không kỳ vọng deterministic mất message chưa confirm: chúng **có thể** đã persist trước crash.

Nếu cần minh họa command trong lab:

```bash
# CHỈ khi bạn đã xác minh đây là broker lab riêng.
docker kill rabbitmq-delivery-matrix-lab

# Khởi động lại đúng container, giữ nguyên volume/data hiện hữu.
docker start rabbitmq-delivery-matrix-lab
```

**Lưu ý:** `docker kill` tạo process failure, nhưng nếu container lab không có persistent volume phù hợp, kết quả sau restart hoặc sau xóa container sẽ không đại diện cho failure model của durable queue. Không dùng `docker rm -v`/`compose down -v` trên môi trường có dữ liệu cần giữ.

### 14.3. Lab quorum failover cần nhiều node

Để kiểm chứng Q-07:

- Cluster ít nhất ba RabbitMQ nodes **lab**, quorum queue có ba members thực sự.
- Publisher ghi với confirms, lưu eventId/confirm timestamps.
- Đợi xác nhận cho một tập message, ngừng đúng **một** node chứa leader.
- Quan sát leader election/quorum health; reconnect publisher/consumer nếu cần.
- Đợi cluster còn đa số phục hồi và kiểm tra messages đã confirm trong phạm vi đã định.
- Khởi động lại node được dừng; quan sát sự đồng bộ và kiểm tra không mất business effect.

**Không so sánh một node lab với cluster ba node rồi coi cùng một SLO**. Cũng không thử dừng hai node trong cụm ba node mà kỳ vọng vẫn có majority; đây là một kịch bản không đủ quorum và có thể mất availability.

### 14.4. Giả lập mạng bằng proxy cần đo đúng failure window

Một proxy test như Toxiproxy (nếu được tổ chức cho phép) có thể cắt kết nối hoặc thêm latency giữa **ứng dụng lab** và broker lab. Muốn chứng minh P-03, cần:

1. Publisher có outbox ID ổn định.
2. Ghi marker ngay trước publish/confirm.
3. Chèn fault đúng điểm sau khi frames được gửi, trước khi confirm được ứng dụng quan sát.
4. Đánh dấu UNKNOWN trên client khi mất confirm.
5. Khôi phục, retry cùng eventId.
6. Đếm publish attempts, queue copies/deliveries và business effect.

Nếu không biết broker đã nhận lần publish đầu chưa, **đừng gán kết luận cưỡng bức rằng message bị mất**; report “hai outcome có thể, hệ thống vẫn bảo đảm không mất nhờ retry”.

## 15. Quan sát hệ thống bằng metric và log

Một báo cáo ma trận đáng tin không chỉ có log ứng dụng.

| Chỉ số | Vai trò |
|---|---|
| `publisher_publish_attempts_total` | Tổng lần gọi publish; khác số logical events |
| `publisher_confirm_ack_total` | Broker ACK publishes |
| `publisher_confirm_nack_total` | Broker NACK publishes |
| `publisher_returns_total` | Unroutable mandatory publishes |
| `publisher_unknown_outcome_total` | Timeout/lost connection trước confirm |
| `outbox_pending_count` / `outbox_oldest_age_seconds` | Công việc bền còn chờ và tuổi lâu nhất |
| `queue_messages_ready` | Message chờ giao trong queue |
| `queue_messages_unacknowledged` | Delivery đã giao chưa ACK |
| `consumer_deliveries_total` | Số lần consumer nhận delivery, kể cả redelivery |
| `consumer_redeliveries_total` | Số delivery có cờ redelivered |
| `consumer_ack_total` / `consumer_nack_total` | Hoàn tất/từ chối delivery |
| `business_effects_applied_total` | Số side effects thực sự committed |
| `idempotency_duplicates_suppressed_total` | Duplicate event đã bị bỏ qua business effect |
| `dlq_messages_ready` / `dlq_oldest_age` | Backlog quarantine cần xử lý |
| `quorum_unavailable_events_total` | Quorum availability/failover trong môi trường có cluster |
| `queue_overflow_rejects_total` | Chính sách từ chối message mới khi queue đầy |

**Tên metric là gợi ý để instrument**, không khẳng định RabbitMQ exporter mặc định cung cấp chính xác mọi metric name. Dữ liệu phải được gắn `scenarioId`/`runId` trong logs/traces; **không dùng eventId làm Prometheus label** vì cardinality cao.

### 15.1. Bằng chứng nào có thể gây hiểu nhầm?

| Bằng chứng đơn lẻ | Vì sao chưa đủ |
|---|---|
| Queue Ready=0 | Message có thể đã consume/ACK, bị TTL/overflow/drop hoặc chưa bao giờ được route |
| Publisher confirm ACK | Không chứng minh đúng business queue hay consumer commit |
| Không có `basic.return` | Có thể có alternate exchange/parking route hoặc mandatory không bật |
| Consumer log “received” | Không chứng minh DB transaction commit |
| Consumer log “ACK sent” | Connection có thể chết trước khi broker nhận ACK |
| `redelivered=false` | Publisher có thể publish lại logical event với cùng eventId nhưng message mới |
| Một dòng trong `processed_events` | Không chứng minh external API/email side effect không bị lặp |
| Node restart thành công | Không chứng minh đã thử broker crash đúng failure window |
| Broker healthy hiện tại | Không chứng minh ở thời điểm lỗi không có partition/quorum loss |

### 15.2. CLI cho queue/vhost lab

Các lệnh read-only minh họa:

```bash
rabbitmqctl list_queues -p / \
  name type durable messages_ready messages_unacknowledged consumers

rabbitmqctl list_exchanges -p / name type

rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
```

Tham số khả dụng có thể khác theo bản RabbitMQ CLI; kiểm tra help nếu lệnh báo tên cột không tồn tại. Với Docker, tiền tố `docker exec rabbitmq-delivery-matrix-lab` chỉ dùng khi đúng container lab. Trên PowerShell, viết lệnh một dòng hoặc sử dụng cú pháp tiếp dòng riêng, không copy dấu `\` của Bash nguyên trạng.

## 16. Mẫu test matrix hoàn chỉnh để bàn giao

Một artifact kiểm thử (có thể là spreadsheet/test management sau này) nên có các cột tối thiểu:

| Cột | Ví dụ | Mục đích |
|---|---|---|
| `ScenarioId` | C-04 | Định danh case |
| `Guarantee` | At-least-once + idempotent effect | Cam kết đang kiểm tra |
| `Environment` | RabbitMQ 4.4 / quorum 3 nodes | Xác định failure model |
| `InitialState` | DB committed, delivery Unacked | Biết điểm bắt đầu |
| `FaultHook` | AfterDbCommitBeforeAck | Chèn lỗi chính xác |
| `ExpectedOutcomes` | Redelivery; no duplicate business effect | Có thể là nhiều kết quả hợp lệ |
| `RecoverySteps` | Reconnect consumer | Phục hồi có chủ đích |
| `Evidence` | trace, DB query, broker metrics | Cách xác minh |
| `Invariant` | effectCount(E-101)=1 | Điều kiện PASS |
| `TimeBudget` | 30 s trong lab | Giới hạn liveness |
| `Observed` | D1,D2; effect=1 | Giá trị thực |
| `Verdict` | PASS/FAIL/INCONCLUSIVE | Không đoán khi bằng chứng thiếu |
| `Owner` | Team messaging | Ai xử lý issue |
| `Reproduction` | Lab command/test name | Lặp lại được |
| `Notes` | Chính sách TTL bị tắt | Ghi rõ ngoại lệ và yếu tố nhiễu |

### 16.1. Ví dụ một hàng test được viết đủ

```text
ScenarioId: C-04
Guarantee: at-least-once processing + idempotent effect
RabbitMQ: 4.4, queue=orders.work, type=quorum, members=3
App: inventory-reserver build abc123
Event: E-101 / Order O-101
Precondition: outbox CONFIRMED; manual ACK; DB is healthy
Fault: stop consumer after DB COMMIT before basicAck
Recovery: restart consumer, allow broker redelivery
Expected: delivery attempt count >=2 (when ACK truly withheld)
          business reservation count for E-101 =1
          eventual ACK and queue drain
Observed: attempts=2; processed rows=1; DB delta=3; final Unacked=0
Verdict: PASS for this failure model
Not tested: entire cluster storage loss, payment API timeout, DLX outage
```

Nếu thực tế không nhận redelivery vì bạn **vô tình ACK trước khi đóng channel**, case không nên PASS; phải ghi **INCONCLUSIVE hoặc SETUP ERROR** và chèn lỗi đúng vị trí.

## 17. Bộ regression test có thứ tự ưu tiên

Không cần chạy toàn bộ ma trận trong mọi pipeline. Có thể phân tầng:

### 17.1. Tier 1 — Mỗi pull request (nhanh, tái hiện tốt)

- Unit test state machine: NEW → PENDING → CONFIRMED / NACK / UNKNOWN.
- Unique key/idempotency trong DB transaction.
- Manual ACK chỉ sau commit.
- Schema invalid → reject/DLQ.
- Retry eventId không đổi.
- Test phân biệt publisher ACK và returned message.
- Test duplicate publish sau confirm timeout mô phỏng.
- Kiểm tra queue declaration/arguments qua integration test container lab.

### 17.2. Tier 2 — Mỗi build/staging release

- Java client kết nối RabbitMQ thật, kiểm tra four scenarios Mục 11.
- Spring listener rollback/requeue và manual ACK.
- Fault hook afterDbCommitBeforeAck với DB test thật.
- Publisher connection reset với outbox pending.
- Queue overflow `reject-publish`, TTL, DLX routing.
- Kiểm tra không có retry storm/CPU spike kéo dài.
- Đo recovery delay và DLQ accumulation.

### 17.3. Tier 3 — Diễn tập cluster định kỳ

- Quorum leader failover mất minority node.
- Publisher confirms trong lúc rolling restart.
- Quorum unavailable khi mất majority; xác nhận hệ thống backpressure đúng.
- DLX target unavailable rồi phục hồi với source quorum at-least-once.
- Cluster alerts, logs và runbook.
- Graceful shutdown/scale-down khi còn Unacked.
- Restore từ backup/DR — đây là một failure model khác với chỉ restart node.

**Không chạy Tier 3 trong CI dùng chung khi nó có thể ảnh hưởng tài nguyên của nhóm khác.** Mỗi test cần môi trường cô lập và rollback/cleanup rõ ràng.

## 18. Những ngộ nhận ma trận phải bắt được

| Ngộ nhận | Test phản ví dụ |
|---|---|
| “Publisher ACK nghĩa là consumer xử lý xong” | P-00 rồi dừng consumer; publisher đã ACK nhưng business effect còn 0 |
| “Durable queue là đủ để không mất persistent message” | Q-05: crash trước confirm/ghi bền |
| “Timeout nghĩa broker không nhận” | P-04: confirm mất sau khi broker lưu |
| “Một lần publish chỉ tạo một business effect chắc chắn” | C-04: consumer redelivery sau commit |
| “MessageId giống nhau thì RabbitMQ tự dedup” | P-04/P-09: gửi hai publish attempts cùng eventId |
| “Producer NACK nghĩa mọi queue đều không nhận” | Q-04: fanout với một queue đầy |
| “Không có return nghĩa đúng queue đích” | R-03: AE parking queue |
| “Spring AUTO là broker auto-ack” | C-01 đối chiếu Spring NONE và AUTO |
| “Requeue liên tục sẽ tự sửa payload lỗi” | D-01: poison-message loop |
| “DLX mặc định bảo đảm at-least-once” | D-04/D-05: target down, so sánh strategy |
| “Quorum chịu mọi loại hỏng” | Q-08/Q-09: majority/storage loss |
| “Một lần test PASS chứng minh mọi failure modes” | E1/E2/E3 evidence levels |

## 19. Câu hỏi và bài tập thực hành

### Bài A — Xác định expected outcomes

Publisher gửi persistent `E-1` tới durable queue, nhưng mạng đứt trước khi publisher nhận confirm. Chọn đáp án đúng:

1. Chắc chắn broker chưa nhận E-1.
2. Chắc chắn broker đã nhận E-1.
3. E-1 có thể đã được broker chấp nhận hoặc chưa; publisher phải xử lý trạng thái UNKNOWN.

**Đáp án:** (3). Việc retry có thể tạo duplicate; không retry có thể làm mất event.

### Bài B — Đếm theo bốn đơn vị

Trong một lần diễn tập:

- Logical events: 10.
- Publisher retry 3 event vì mất confirm, tổng publish attempts 13.
- Một số attempts có route đến queue thành công, queue có 12 copies.
- Consumer nhận 14 deliveries do redelivery.
- Database có 10 business effects được commit.

Hãy giải thích vì sao **14 deliveries không tự động là lỗi**, còn 11 business effects sẽ là dấu hiệu vi phạm idempotency nếu contract là một effect/event.

### Bài C — Sửa ma trận sai

Một test ghi:

```text
Fault: disconnect publisher after basicPublish
Expected: queue Ready=0
PASS when Ready=0
```

Hãy sửa:

- **Expected** phải cho phép những outcome nào?
- **Bằng chứng** nào cần thêm?
- **Sau retry** invariant nào cần assert?
- Vì sao không dùng một snapshot Ready để kết luận lost?

### Bài D — Chọn test về no-route

Một fanout exchange không có binding. Publisher bật `mandatory=true`.

1. Broker có thể gửi `basic.return` không?
2. Broker có thể đồng thời gửi publisher confirm ACK không?
3. Nếu publisher có AE route vào parking queue, phép thử thay đổi thế nào?
4. Nếu exchange **không tồn tại**, đó là NO_ROUTE hay channel error?

### Bài E — Mô tả side effect sau DB commit

Consumer C1 commit trừ tồn kho rồi mất kết nối trước ACK. C2 nhận lại E-42. Thiết kế unique key và transaction để C2 ACK mà không trừ kho lần hai. Nếu side effect là gọi payment API, cần thêm bảo đảm gì?

### Bài F — Bảo đảm trên nhiều queues

Một publish event E-101 được fanout vào Q1, Q2. Q1 bị `reject-publish` do đầy, Q2 còn chỗ.

1. Publisher có thể nhận NACK không?
2. Q2 có thể đã nhận E-101 không?
3. Nếu producer retry, làm sao Q2 không xử lý lặp?
4. Ma trận cần assert riêng những gì ở Q1 và Q2?

### Bài G — Phân biệt DLX modes

Cho source quorum queue at-least-once dead-lettering, DLX target tạm thời không có quorum. Nêu expected behavior, rủi ro backlog/duplicate, và vì sao không đổi overflow sang `drop-head` tùy tiện trong lúc còn dead-letter pending.

### Bài H — Thiết kế regression suite

Từ ma trận A–D, chọn:

- 4 test Tier 1 (unit).
- 3 test Tier 2 (broker integration).
- 2 test Tier 3 (cluster).
- Một invariant cho mỗi test.
- Một evidence type để xác minh.
- Một failure mode **chưa được bao phủ** cần báo cáo trung thực.

## 20. Checklist trước khi tuyên bố cam kết giao nhận

- [ ] Cam kết ghi rõ **logical event**, **delivery** hay **business effect**.
- [ ] Có danh sách điều kiện tiên quyết: queue type, durability, persistence, TTL/overflow, broker version.
- [ ] Có schema `eventId` ổn định qua publisher retries.
- [ ] Outbox event được ghi trong cùng DB transaction với sự kiện nghiệp vụ khi cần tránh dual-write gap.
- [ ] Publisher có confirms, timeout và xử lý UNKNOWN; không mark SENT sớm.
- [ ] Có mandatory returns và kiểm tra AE/routing contract nếu cần đúng destination.
- [ ] Không khẳng định publisher NACK là mọi queue đích đều không nhận.
- [ ] Consumer ACK sau business commit; không ACK trước side effect.
- [ ] Có unique constraint/idempotency phù hợp phạm vi subscription.
- [ ] Có phân biệt publisher retries và broker redelivery trong logs/metrics.
- [ ] Test có fault hook thực sự nằm đúng boundary DB commit/consumer ACK hoặc publish/confirm.
- [ ] Không dựa duy nhất vào queue Ready=0.
- [ ] DLX/DLQ được kiểm tra khả năng route, retention, failure và strategy at-least-once nếu cần.
- [ ] Poison messages có bounded retry/backoff và điểm dừng.
- [ ] Quorum test ghi rõ số nodes/members, minority/majority failure model.
- [ ] Thử consumer process crash/restart trong lab, không chỉ throw exception.
- [ ] Có kiểm tra producer timeout, confirm ACK bị mất, channel close và no-route.
- [ ] Có giới hạn outstanding/backpressure tránh retry storm.
- [ ] Mỗi row trong ma trận có PASS/FAIL/INCONCLUSIVE với bằng chứng cụ thể.
- [ ] Có ghi rõ **không được kiểm chứng** những gì.
- [ ] Logs/traces bảo vệ payload nhạy cảm; metrics không dùng eventId làm high-cardinality labels.
- [ ] Các bài kiểm thử gây lỗi chỉ chạy trên tài nguyên lab được sở hữu riêng.
- [ ] Cleanup đúng queue/exchange/prefix test; không purge/xóa volume dùng chung.

## 21. Tổng kết và tài liệu tham khảo

**Sáu kết luận quan trọng:**

1. **Delivery guarantee không phải một boolean.** Phải nói rõ “không mất logical event”, “có thể giao lại”, “một business effect theo eventId” hoặc “quorum chịu được một node mất”.
2. **Ma trận sự cố phải đánh trúng các cửa sổ mơ hồ**: publish đã tới nhưng confirm mất; business commit xong nhưng consumer ACK mất.
3. **At-least-once đòi đủ cả chuỗi:** nguồn dữ liệu bền, confirms, routing check, queue/retention phù hợp, retry có kiểm soát, consumer manual ACK và idempotency.
4. **Một loại lỗi có thể có nhiều outcome hợp lệ**. Timeout/connection loss không đồng nghĩa message chắc chắn lost, và NACK khi fanout không chứng minh mọi queue đều không nhận.
5. **Queue policies và dead-letter strategy là một phần hợp đồng giao nhận**. TTL, overflow, DLX at-most-once hay quorum majority loss có thể làm thay đổi kết quả mong đợi.
6. **Một lần chạy lab không chứng minh toàn bộ hệ thống an toàn.** Cần unit, broker integration, cluster failover, DB idempotency test và báo cáo giới hạn bằng chứng.

Tài liệu chính thức nên đọc cùng phiên bản broker và client đang triển khai:

1. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher reconnect/retry, consumer redelivery, message safety và idempotency.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, mandatory returns ordering, manual ACK, redelivery sau connection loss.
3. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher returns, confirm strategies, flow control, routing và invalid exchange.
4. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, quorum safety, leader failover, at-least-once dead-lettering và duplicate caveats.
5. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX safety, republishing và điều kiện at-least-once.
6. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `drop-head`, `reject-publish`, partial routing khi một queue reject.
7. [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message expiry và điều kiện expected drop.
8. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, reconnection và acknowledgement timeout.
9. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): consumer callbacks, channel lifecycle, automatic recovery và publisher confirms.
10. [RabbitMQ Tutorial #7 — Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): xác nhận theo message, theo batch và bất đồng bộ.
11. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, returns, publisher confirms và error reporting.
12. [Spring AMQP — Listener Acknowledgement](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): khác biệt Spring AUTO/MANUAL/NONE.
13. [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ACK/NACK sau async completion và error policy.

Khi **lập ma trận sự cố đúng điểm cắt và kiểm chứng bằng eventId, broker confirms, consumer deliveries, outbox/inbox cùng business database**, bạn có thể biến tuyên bố chung chung về “không mất message” thành các cam kết đo được, lặp lại được và có giới hạn rõ ràng — nền tảng để vận hành hệ thống RabbitMQ đáng tin cậy trong thực tế.
