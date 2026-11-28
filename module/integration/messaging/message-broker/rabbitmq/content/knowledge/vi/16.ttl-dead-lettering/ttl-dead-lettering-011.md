# Khác biệt bảo đảm dead lettering giữa các loại queue

## Mục tiêu học tập

Kết thúc bài học, bạn có thể:

- Phân biệt **queue nguồn (source queue)**, **Dead Letter Exchange (DLX)** và **queue đích dead-letter (DLQ/parking queue)**, xác định chính xác ranh giới mà RabbitMQ đưa ra bảo đảm.
- Giải thích vì sao **classic queue và quorum queue mặc định chuyển dead-letter theo at-most-once**, kể cả khi message được publish persistent, source queue durable và publisher đã nhận confirm ACK.
- Cấu hình **quorum source queue** sử dụng `dead-letter-strategy=at-least-once`, `overflow=reject-publish` và DLX hợp lệ; mô tả internal dead-letter consumer, publisher confirms và khả năng **duplicate** ở đích.
- Phân biệt **loại queue nguồn** quyết định chiến lược dead-letter với **loại đích** (classic queue, quorum queue, stream) quyết định điều kiện nhận/lưu/đọc message.
- Đánh giá các trường hợp khó: **không có binding**, DLQ không khả dụng, **mất quorum**, queue đích từ chối publish, DLX route tới nhiều queue, thay đổi policy đang có outstanding dead letters và resource alarms.
- Hiểu sự khác biệt giữa **RabbitMQ Streams** và work queues về retention/offset, vì stream **không làm DLX source** theo cơ chế queue thông thường.
- Thực hành Java Client, RabbitMQ policies và Spring AMQP để kiểm tra `x-death`, ACK/NACK, retention, monitoring, retry và idempotency.

## 1. Tình huống thực tế: Billing đã reject nhưng DLQ vẫn rỗng

Hệ thống bán hàng dùng RabbitMQ để chuyển sự kiện `order.created.v1` từ Order Service đến Billing Service. Một message có JSON lỗi định dạng được consumer chủ động từ chối:

```java
long deliveryTag = delivery.getEnvelope().getDeliveryTag();
channel.basicReject(deliveryTag, false); // reject, không requeue
```

Ở thời điểm đó, node đặt DLQ đang khởi động lại hoặc queue đích là quorum queue vừa mất đa số replica. Billing ghi log “REJECTED”, nhưng vài phút sau operator không thấy message ở DLQ. Tại sao?

Vì **consumer reject** chỉ là quyết định hoàn tất delivery theo hướng **không requeue trên source queue**. Để message thực sự được lưu ở đích, RabbitMQ còn phải **publish lại nội bộ từ source queue qua DLX**, định tuyến theo binding và được target queue chấp nhận. Với **dead-lettering at-most-once**, source có thể xóa trách nhiệm trước khi có bằng chứng đích đã nhận.

```mermaid
flowchart LR
    P["Order Service<br/>publish + confirm"] --> M{"Main exchange"}
    M --> S[("Billing source queue")]
    S --> C["Billing consumer"]
    C -->|"reject requeue=false"| S
    S -->|"broker dead-letter publish"| X{"DLX"}
    X --> D[("Billing DLQ")]
    D --> O["Điều tra / replay"]
    X -.->|"Đích không nhận"| F["Có thể mất với at-most-once"]
```

**Câu hỏi của bài học không phải “queue nào an toàn hơn trong mọi tình huống?”** mà là: *khi một message cần rời source queue để tới dead-letter target, nguồn có giữ trách nhiệm đến lúc target xác nhận hay không?*

### 1.1. Định nghĩa các mốc

| Mốc | Điều đã xảy ra | Điều **chưa** được chứng minh |
|---|---|---|
| `basic.publish` từ Order Service | Publisher gửi tới exchange | Broker/queue đích đã nhận và lưu |
| Publisher confirm ACK | Broker xác nhận publish theo semantics của queue đích ở **lần publish ban đầu** | Billing đã xử lý hoặc DLQ cuối cùng nhận được |
| `basic.deliver` tới Billing | Message được giao cho consumer | DB đã commit |
| `basic.reject(...,false)` | Consumer đề nghị broker bỏ delivery khỏi work queue thay vì requeue | DLQ đã nhận bản sao an toàn |
| Dead-letter publish nội bộ | Broker định tuyến qua DLX | Mọi target queue đều xác nhận, trừ khi có cơ chế bảo vệ riêng |
| Target confirm trong quorum at-least-once DLX | Internal worker thấy target queue(s) đã xác nhận | Consumer DLQ đã xử lý nghiệp vụ |
| DLQ consumer ACK | DLQ message hoàn tất đối với consumer đó | Mọi hệ thống ngoài DB đã hoàn thành nếu code thiếu transaction/idempotency |

### 1.2. Một message chỉ dead-letter khi có **nguyên nhân**

RabbitMQ có bốn nhóm nguyên nhân phổ biến:

1. `basic.reject`/`basic.nack` với `requeue=false` — `x-death.reason=rejected`.
2. Message TTL hết hạn — `expired`.
3. Queue vượt giới hạn độ dài theo cơ chế loại message — `maxlen`.
4. Quorum queue vượt delivery limit — `delivery_limit`.

Không có DLX **không** làm source queue tự có một nơi lưu message lỗi. Ngược lại, có DLX **không** biến `basicAck`, `basicNack(...,true)` hay publisher `basic.return` thành sự kiện dead-letter.

### 1.3. Phạm vi bảo đảm cần hỏi đúng

Khi nói “at-least-once dead lettering”, ta chỉ nói đến **chặng chuyển nội bộ source queue → DLX → target queue(s)** theo các điều kiện cụ thể. Đây không phải lời hứa:

- Producer chỉ publish đúng một lần.
- Consumer Billing không bao giờ crash.
- Message sẽ có chính xác một bản sao ở DLQ.
- DLQ worker sẽ xử lý xong trước một deadline bất kỳ.
- Dữ liệu sẽ sống mãi dù operator xóa queue, đổi policy không tương thích hoặc cluster mất toàn bộ dữ liệu.

Muốn bảo đảm end-to-end cần thêm **publisher confirms, manual ACK, retry có giới hạn, transactional outbox, idempotent consumer và quy trình phục hồi DLQ**.

## 2. Bảng so sánh nhanh theo **loại queue nguồn**

| Loại **source queue** | Có thể làm DLX source? | Dead-letter strategy thông dụng | Khi target không nhận | Ghi chú |
|---|---|---|---|---|
| **Classic queue** | Có | **At-most-once** | Message có thể đã rời nguồn và mất | Durable + persistent không biến chặng DLX thành at-least-once |
| **Quorum queue, mặc định** | Có | **At-most-once** | Cũng có thể mất trên đường dead-letter | Quorum replication bảo vệ dữ liệu nguồn, **khác** bảo đảm chuyển nội bộ |
| **Quorum queue, opt-in an toàn** | Có | **At-least-once** khi đủ điều kiện | Source giữ dead-letter pending, internal worker retry | Có thể duplicate ở target; yêu cầu `reject-publish`, DLX, feature support |
| **RabbitMQ Stream / Super Stream** | **Không** theo DLX source queue truyền thống | Retention + offset/replay, không có dead-letter strategy ở trên | Xử lý lỗi qua ứng dụng/stream processing | Không đặt `x-dead-letter-exchange` rồi giả định Stream sẽ dead-letter như classic/quorum |

**Dễ nhầm:** một **stream có thể là target** của một lần dead-letter từ quorum source qua exchange khi được route phù hợp; nhưng **stream tự nó không hỗ trợ dead-letter exchanges theo cách một classic/quorum source queue hỗ trợ**.

### 2.1. Loại queue **đích** là một trục đánh giá khác

| Source → target | Chiến lược chuyển ở source | Đích cần đáp ứng |
|---|---|---|
| Classic → Classic | At-most-once | Queue đích tồn tại; durable/persistent nếu muốn sống qua restart |
| Classic → Quorum | At-most-once | Quorum đích đủ replica khả dụng để chấp nhận publish |
| Quorum mặc định → Quorum | At-most-once | Dù hai bên quorum, chặng giữa vẫn có thể mất |
| Quorum at-least-once → Classic | At-least-once với prerequisites | Classic đích xác nhận nhận; cân nhắc tính sẵn sàng node chứa queue |
| Quorum at-least-once → Quorum | At-least-once với prerequisites | Target phải có quorum để xác nhận; thiếu quorum thì source chờ |
| Quorum at-least-once → Stream | At-least-once với prerequisites và route hợp lệ | Stream chấp nhận publish, retention/offset và consumer flow riêng |

**Bảo đảm chuyển bắt đầu từ source**, không tự suy ra từ việc **target được gọi là “quorum”**. Ngược lại, một source quorum ở at-least-once mode **không khiến target classic được nhân bản nhiều replica** hay target stream có thời gian lưu vô hạn.

### 2.2. Hai trục để tránh thiết kế sai

```mermaid
flowchart TD
    A{"Nguồn là loại nào?"}
    A -->|"Classic"| C["Internal DLX at-most-once"]
    A -->|"Quorum"| Q{"Chiến lược hiệu lực?"}
    A -->|"Stream"| S["Không phải DLX source kiểu queue"]
    Q -->|"Mặc định / drop-head"| C
    Q -->|"at-least-once + prerequisites"| L["Giữ pending đến confirms"]
    C --> T{"DLX route tới target(s)?"}
    L --> T
    T -->|"Classic"| TC["Đích classic: durable/persistent/availability"]
    T -->|"Quorum"| TQ["Đích quorum: quorum health"]
    T -->|"Stream"| TS["Đích stream: retention/offset"]
```

## 3. Tại sao **classic queue** chỉ có chuyển dead-letter at-most-once?

Khi classic source queue gặp điều kiện dead-letter, RabbitMQ **publish lại message qua exchange DLX**. Theo chiến lược mặc định, bước publish này **không chờ publisher confirms nội bộ** từ mọi queue đích trước khi bỏ trách nhiệm ở source.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant S as Classic source
    participant X as DLX
    participant D as Target DLQ
    C->>S: basic.reject(requeue=false)
    Note over S: Message bị loại khỏi đường work
    S->>X: Publish lại nội bộ (không chờ target confirm)
    X-->>D: Route nếu target có sẵn
    Note over D: Có thể không nhận vì offline / reject / thiếu route
```

### 3.1. Những trường hợp mất message

- DLX chưa tồn tại tại thời điểm source dead-letter.
- Không binding nào khớp routing key của dead-letter.
- Target classic queue đang ở node không khả dụng.
- Target quorum queue không có đa số replica nên không thể nhận an toàn.
- Target đạt limit và dùng overflow `reject-publish`.
- Có network partition hoặc sự cố quá trình chuyển.

Với những trường hợp này, source classic có thể đã bỏ message, còn target không giữ bản sao. Cần **monitor và điều tra**, không kết luận “DLQ rỗng nghĩa không có lỗi”.

### 3.2. Durable queue và persistent message giải quyết phần nào?

```text
Source classic durable + message persistent:
  giúp giữ message ở nguồn theo cơ chế durability tương ứng.

Source dead-letter bằng at-most-once:
  không đợi target xác nhận publish nội bộ.

Target durable + persistent:
  có ích NẾU message đã thực sự tới target,
  nhưng không thể cứu chặng chuyển đã thất bại.
```

**Publisher confirm ACK** trong lần gửi ban đầu cũng không phải confirm cho **bước dead-letter xảy ra sau đó**. Mỗi ranh giới có cơ chế riêng.

### 3.3. Classic queue không có cấu hình opt-in tương đương?

Theo tài liệu RabbitMQ hiện hành, **at-least-once dead-lettering nội bộ là tính năng dành cho quorum source queues**, không phải một flag tùy ý bật trên classic source. Nếu đội vận hành buộc phải dùng classic source mà muốn tăng mức độ an toàn, cân nhắc **thiết kế ứng dụng riêng**:

- Consumer republish sang retry/parking exchange bằng publisher confirms/returns và **chỉ ACK message gốc sau confirm**.
- Ghi trạng thái chuyển/retry vào outbox bền vững, worker publish từ outbox.
- Chấp nhận khả năng **duplicate** (target nhận rồi ACK source mất), dùng idempotency.

**Không gọi giải pháp client tự republish là broker “at-least-once DLX”.** Nó có failure windows và trách nhiệm vận hành khác.

## 4. **Quorum source**: replication không tự nâng dead-letter strategy

Quorum queue sử dụng replication dựa trên Raft để bảo vệ message trong phạm vi cơ chế và điều kiện quorum. Với producer dùng publisher confirms, message được xác nhận theo semantics replication của queue. Với consumer dùng manual ACK, message chưa hoàn tất có thể redeliver nếu connection/channel bị mất.

Tuy nhiên, **quorum queue mặc định vẫn có `dead-letter-strategy=at-most-once`**. Đó là một lựa chọn thiết kế để tránh nguồn giữ vô hạn message dead-letter khi đích lỗi, giảm nguy cơ tiêu thụ tài nguyên.

### 4.1. Phản ví dụ quan trọng

```text
Source = quorum, đủ replica, healthy
Target = quorum, đang mất quorum
Dead-letter-strategy = at-most-once (mặc định)

Consumer source reject requeue=false
  → Source chuyển ra DLX không đợi confirms nội bộ
  → Target không thể xác nhận vì thiếu quorum
  → Message có thể mất trên đường chuyển
```

**Hai queue quorum ở hai đầu không làm cho phép chuyển giữa chúng trở thành một transaction phân tán.**

### 4.2. Khi nào mặc định at-most-once vẫn phù hợp?

Một số dead letters mang tính thông tin, có thể tái tạo từ upstream (telemetry, thống kê best effort) và không đáng đổi lấy rủi ro source bị tắc khi đích không sẵn sàng. Khi đó at-most-once có thể là **lựa chọn có chủ đích** cùng:

- Quy định rõ dữ liệu nào được phép mất trên chặng dead-letter.
- Alert cơ bản cho DLX/đích.
- Cách đối soát lại từ hệ thống nguồn khi cần.
- SLO và trách nhiệm phục hồi tương ứng.

Đối với lệnh xuất hóa đơn, chuyển tiền hoặc sự kiện không thể tái tạo, **đừng chọn at-most-once chỉ vì source đã là quorum**.

## 5. **Quorum at-least-once dead lettering** vận hành như thế nào?

Khi source queue là quorum queue **và chiến lược at-least-once đã hiệu lực**, RabbitMQ sử dụng một **internal dead-letter consumer** để thay mặt source publish lại các message cần dead-letter.

Khác với at-most-once:

1. Message dead-letter **vẫn được giữ có trách nhiệm tại source quorum queue**.
2. Internal dead-letter consumer đọc các message này.
3. Nó publish qua DLX tới target queue(s) và dùng **publisher confirms** nội bộ.
4. Khi **tất cả target queues được định tuyến tới đã xác nhận**, internal worker mới hoàn tất message tại source.
5. Nếu không route được hoặc một target không xác nhận, worker **retry định kỳ**; message có thể được giữ ở source.

```mermaid
sequenceDiagram
    participant C as Billing Consumer
    participant S as Quorum Source
    participant W as Internal DL Worker
    participant X as DLX
    participant D1 as Classic DLQ
    participant D2 as Quorum Audit DLQ
    C->>S: basic.reject(requeue=false)
    Note over S: Giữ trách nhiệm với dead letter
    S-->>W: Lấy pending dead-letter
    W->>X: Broker publish nội bộ
    X-->>D1: Route
    X-->>D2: Route
    D1-->>W: Publisher confirm ACK
    Note over D2: Tạm unavailable / chưa confirm
    W->>X: Retry publish khi cần
    X-->>D2: Route lại
    D2-->>W: Publisher confirm ACK
    W->>S: Acknowledge internal transfer
    Note over S: Chỉ hoàn tất source sau confirms
```

**Sơ đồ là mô hình khái niệm**, không biểu diễn chi tiết gói tin AMQP nội bộ. Không có API nào cho client Billing “ACK DLX” thủ công thay internal worker; publisher confirm của chặng này được broker xử lý.

### 5.1. Tại sao phải chờ **tất cả** target?

Một DLX (topic/direct/fanout) có thể route một dead letter tới nhiều target. Ví dụ:

```text
Source Quorum Q
      |
      v
   Fanout DLX
    /      \
DLQ Audit  DLQ Recovery
  ACK        Chưa ACK
```

Nếu recovery target không confirm, source **chưa được coi là chuyển xong**, dù audit target đã có message. Internal worker retry có thể khiến **audit target nhận duplicate** khi route lại.

Đừng bật nhiều bindings “cho chắc” mà không đánh giá tất cả target: mỗi target mới tạo thêm **phụ thuộc về availability, quota, storage và idempotency** cho quá trình chuyển của source.

### 5.2. At-least-once **chuyển**, không phải exactly-once **nhận**

Giả sử target classic DLQ nhận `evt-9001`, nhưng confirm bị mất do leader failover hoặc network interruption. Source vẫn thấy kết quả chuyển **chưa rõ**, nên internal worker có thể publish lại.

```text
Source giữ evt-9001
  → Target nhận evt-9001
  → Confirm không đến internal worker
  → Retry
  → Target nhận evt-9001 lần thứ hai
  → Cả hai có thể được consumer DLQ quan sát
```

**Thành công của at-least-once DLX không loại bỏ duplicate.** Việc chống trùng cần dựa vào `eventId`/business key và unique constraint/outbox ở ứng dụng xử lý DLQ.

### 5.3. Nếu DLX không tồn tại hoặc không route?

Trong cấu hình at-least-once đủ điều kiện, source có thể giữ message cần dead-letter và internal worker thử lại khi:

- DLX không tồn tại.
- Routing key không có queue đích phù hợp (tương tự trường hợp publish `mandatory` không route).
- Một target trong số nhiều target không thể xác nhận.
- Target từ chối publish vì đã đầy hoặc bị mất quorum.

Trong khi đó, cùng những sự cố này với **at-most-once** có thể khiến message đã bị loại khỏi source mà chưa được đích nhận.

### 5.4. Nội bộ không đồng nghĩa không tốn tài nguyên

Mỗi source quorum queue bật at-least-once có **internal dead-letter consumer** đặt ở node leader của queue. Theo tài liệu RabbitMQ, worker này **giữ body của những dead letters đang chuyển trong bộ nhớ**, dùng **prefetch 32 message theo mặc định** để hạn chế in-flight khi thiếu confirms; khi cần throughput dead-letter rất cao, broker có cấu hình chuyên biệt `dead_letter_worker_consumer_prefetch`.

**Không nhầm con số 32 với prefetch của Billing consumer.** Đây là thông số của **internal dead-letter worker**, không phải `channel.basicQos(32)` của ứng dụng. Không tăng giá trị này tùy tiện khi DLQ đang down: tăng buffer không chữa lỗi route/replication và có thể tăng memory pressure.

### 5.5. Khi nào có thể coi việc chuyển đã được xác nhận?

Với at-least-once source quorum queue khỏe mạnh và cấu hình phù hợp:

```text
Consumer reject/NACK (không requeue)
    → message chờ chuyển ở source
    → worker publish qua DLX
    → tất cả target xác nhận
    → source hoàn tất dead-letter transfer
```

Tại ranh giới cuối, broker đã có bằng chứng các target **chấp nhận message** theo confirms. Điều này **không chứng minh** worker đọc DLQ đã giải quyết lỗi schema hoặc nghiệp vụ; có thể message vẫn nằm ready trong parking nhiều ngày.

## 6. Điều kiện bắt buộc của quorum at-least-once DLX

Theo tài liệu [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), muốn bật at-least-once cho **source quorum queue**, cần thỏa đồng thời những điều kiện:

| Điều kiện | Giá trị yêu cầu | Vì sao quan trọng? |
|---|---|---|
| Source queue type | **`quorum`** | Internal confirmed transfer chỉ hỗ trợ với quorum source |
| Dead-letter strategy | **`at-least-once`** | Default vẫn là `at-most-once` |
| Overflow strategy | **`reject-publish`** | `drop-head` không tương thích với at-least-once DLX |
| Dead-letter exchange | Có `dead-letter-exchange` | Broker phải biết nơi publish lại |
| Stream feature support | Feature flag `stream_queue` đã bật nếu phiên bản yêu cầu | Phụ thuộc implementation; cluster mới thường bật sẵn |
| Topology đích | DLX tồn tại, binding phù hợp, target queue sẵn sàng | Nếu thiếu, source giữ message nhưng không thể hoàn tất chuyển |
| Dung lượng nguồn | Khuyến nghị `max-length`/`max-length-bytes` + giám sát | Pending dead letters vẫn chiếm resource limit |

`dead-letter-routing-key` không phải điều kiện bắt buộc trong mọi topology: nếu thiếu, broker có thể dùng các routing key hiện có của message. Nhưng với DLX direct và nhiều nguồn, **chỉ định routing key rõ ràng giúp tránh sai binding**.

### 6.1. Vì sao `overflow=reject-publish` là bắt buộc?

`drop-head` mặc định có thể loại message cũ để nhường chỗ cho publish mới. Nó mâu thuẫn với việc source phải **giữ dead letters chưa được xác nhận**. Vì vậy:

```text
Source quorum
dead-letter-strategy = at-least-once
overflow             = drop-head

=> at-least-once KHÔNG có hiệu lực; fallback về at-most-once.
```

Ngay cả **khi bạn chưa đặt `max-length`**, tài liệu RabbitMQ vẫn nói rõ **`drop-head` không tương thích**, nên không có lý do “queue tôi không đặt limit, vậy bỏ qua `overflow` cũng được”.

Đúng hơn:

```text
Source quorum
dead-letter-strategy = at-least-once
overflow             = reject-publish
dead-letter-exchange = lab.dlg.dead

=> Có thể dùng at-least-once transfer nếu các điều kiện khác đều đạt.
```

### 6.2. Vì sao `reject-publish` ảnh hưởng producer?

Khi source queue đã tới giới hạn và overflow là `reject-publish`, broker có thể **từ chối publish mới** thay vì loại message cũ. Với quorum source giữ nhiều pending dead letters vì target đang unavailable, áp lực này có thể xuất hiện sớm hơn dự kiến.

Ứng dụng producer cần:

- Dùng **publisher confirms** và xử lý NACK/timeout như kết quả publish thất bại hoặc chưa rõ.
- Có transactional outbox/retry có backoff, giữ nguyên `eventId`.
- Đặt mức giới hạn in-flight/publish rate để không tạo retry storm.
- Theo dõi queue depth, pending dead-letter backlog, disk và thời gian target không khả dụng.

**At-least-once DLX ưu tiên giữ message**, không phải giữ write availability vô điều kiện. Đó là **đánh đổi có chủ đích**.

### 6.3. `stream_queue` feature flag và tính tương thích

Tính năng at-least-once DLX của quorum source phụ thuộc implementation có liên quan đến `stream_queue` feature flag. Trên một số cluster cũ, operator cần xác minh/bật flag nếu chưa bật.

**Không đồng nghĩa** source đã trở thành RabbitMQ Stream, hoặc DLQ bắt buộc là Stream. Source vẫn là `x-queue-type=quorum`, còn target có thể là classic, quorum hoặc stream. Tham chiếu trực tiếp tới [Quorum Queues — Activating at-least-once Dead Lettering](https://www.rabbitmq.com/docs/quorum-queues).

### 6.4. Kiểm tra cấu hình **hiệu lực** chứ không chỉ file policy

RabbitMQ hỗ trợ policy và optional queue arguments. Nếu ứng dụng đã khai báo `x-dead-letter-exchange`, `x-overflow` hoặc `x-dead-letter-strategy` vào queue, những giá trị đó có thể **ưu tiên hơn user policy** tương ứng.

Do đó phải kiểm tra:

1. Queue source có `type=quorum` thực tế hay không?
2. Policy nào đang khớp (và có policy ưu tiên cao khác không)?
3. Queue arguments nào đã hardcode từ khi tạo?
4. Overflow hiệu lực đúng `reject-publish` không?
5. DLX, bindings và target thực sự tồn tại không?
6. RabbitMQ version/feature flag có hỗ trợ tính năng không?

Không đánh dấu “đã bật at-least-once” chỉ vì một lệnh `set_policy` trả về thành công.

## 7. Kịch bản lỗi: điều gì khác giữa hai chiến lược?

| Sự cố tại thời điểm dead-letter | **At-most-once** (classic / quorum mặc định) | **Quorum at-least-once** đủ điều kiện |
|---|---|---|
| DLX không tồn tại | Message có thể mất | Source giữ pending và retry |
| DLX có nhưng không binding | Message có thể mất | Source giữ, chờ routing được sửa |
| Target classic queue node down | Message có thể mất | Internal worker đợi target confirm |
| Target quorum queue mất quorum | Message có thể mất | Source giữ pending, không hoàn tất chuyển |
| Target overflow `reject-publish` | Message có thể mất | Source giữ pending, target cần được khôi phục/giải phóng |
| Một trong nhiều target chưa ACK publish | Không có bảo đảm giữ source | Source đợi **tất cả** target xác nhận |
| Internal confirm kết quả chưa rõ | Không có retry confirm đảm bảo | Có thể retry và tạo **duplicate** |
| DLQ xuống trong thời gian dài | Nguồn thường đã bỏ message | Source có thể đầy, chặn publisher mới |
| Operator đổi strategy về at-most-once | Không còn pending transfer được giữ theo strategy an toàn | **Có thể xóa ngay outstanding dead letters chưa confirm** |
| Nguồn/cluster bị xóa hoặc phá hủy | Không có bảo đảm phục hồi từ deletion | At-least-once không cứu dữ liệu bị xóa có chủ đích |

### 7.1. Bảo đảm luôn có giả định

Không một chiến lược nào bảo đảm “message không thể mất trong mọi hoàn cảnh”. Ví dụ:

- Operator xóa source queue hoặc purge dữ liệu.
- Broker mất toàn bộ bản sao/đĩa tới mức không thể phục hồi.
- Chính sách bị đổi khi dead-letter còn pending.
- DLQ có retention rất ngắn và xóa message sau khi đã xác nhận nhận.
- Người vận hành chạy công cụ consume tự động ACK trên DLQ mà chưa lưu chứng cứ.

At-least-once bảo đảm chặng **delivery to targets** trong điều kiện cluster/topology/strategy còn hiệu lực, không thay cho backup/restore, quyền hạn tối thiểu và incident response.

## 8. Nguy cơ khi thay đổi policy đang có dead letters chờ xác nhận

Với quorum source, RabbitMQ cho phép đổi dead-letter strategy bằng policy/arguments theo khả năng hỗ trợ. Nhưng **thay đổi cấu hình không phải lúc nào cũng vô hại**.

### 8.1. Đổi trực tiếp từ at-least-once về at-most-once

```text
T0: Source quorum đang at-least-once
T1: Target DLQ down; có 120 dead letters đang chờ confirm
T2: Operator đổi dead-letter-strategy về at-most-once
T3: Những dead letters chưa được tất cả target xác nhận
    có thể bị XÓA khỏi source theo semantics RabbitMQ.
```

Việc “tắt chế độ an toàn để giải phóng hàng đợi” có thể biến một tình huống tắc nghẽn có thể phục hồi thành **mất dữ liệu không thể replay từ source**.

### 8.2. Đổi gián tiếp qua overflow

```text
dead-letter-strategy = at-least-once
overflow             = reject-publish

Operator đổi overflow → drop-head

=> at-least-once không còn hiệu lực;
   outstanding dead letters chưa confirm có thể bị loại.
```

Đây là lý do không thể tách riêng hai policy keys khi duyệt change request. Nếu thay đổi overflow, hãy đánh giá **chính sách dead-letter** và những pending transfers hiện có.

### 8.3. Quy trình thay đổi an toàn

1. Kiểm tra loại queue, policy/arguments hiệu lực, DLX, bindings và target health.
2. Đo pending dead-letter messages và backlog, có thể cần đối chiếu broker metrics/logs.
3. Đánh giá liệu target có đang chờ confirm do mất quorum/limit/missing binding hay không.
4. Ưu tiên **sửa đích để drain pending** trong khi còn giữ at-least-once, thay vì hạ strategy.
5. Nếu buộc phải hạ strategy, phải có **quyết định chấp nhận mất dữ liệu**, audit và kế hoạch đối soát/khôi phục từ upstream.
6. Đối chiếu kết quả sau thay đổi bằng event IDs và trạng thái nghiệp vụ; không chỉ tin vào queue depth.

**Không đưa lệnh đổi strategy về at-most-once vào runbook như “lệnh sửa sự cố an toàn mặc định”.**

## 9. Đích **classic**, **quorum** hay **stream** có ý nghĩa gì?

At-least-once DLX nói đến việc source chờ **target(s) chấp nhận**; sau đó target lại có cơ chế lưu/đọc riêng. Do đó cần đánh giá **hai lớp liên tiếp**:

```text
Lớp A: Source → DLX → Target accepted
       (dead-letter transfer guarantee)

Lớp B: Target lưu message & worker xử lý
       (durability + retention + consumption guarantee)
```

### 9.1. Classic DLQ làm target

Classic DLQ là một queue RabbitMQ thông thường:

- Có thể cấu hình durable/non-durable.
- Có thể giới hạn `max-length`, TTL, overflow, v.v.
- Không nhân bản dữ liệu giữa các node theo quorum queue semantics hiện đại.
- Khi source quorum ở at-least-once mode, internal worker có thể chờ confirm của classic target.

**Quan trọng:** target classic có thể ACK publish nhưng message về sau bị xóa vì TTL/purge, hoặc node chứa queue bị mất không thể phục hồi. Source không còn giữ bản sao sau khi confirm hợp lệ, nên **không bảo đảm dữ liệu tồn tại vĩnh viễn**.

### 9.2. Quorum DLQ làm target

Quorum DLQ có replica dựa trên quorum consensus; publisher confirms giúp đánh giá target đã chấp nhận message theo semantics replication.

Nếu DLQ quorum không có quorum hoạt động:

```text
Source quorum at-least-once
         ↓
DLX route
         ↓
Target quorum mất majority
         ↓
Không có target publisher confirm thành công
         ↓
Source tiếp tục giữ pending dead letter
```

Thiết kế có thể **an toàn hơn về mặt dữ liệu** khi target phục hồi, nhưng đổi lại source có thể bị áp lực disk và từ chối publish mới.

**Không nhầm:** cả source và target đều quorum mà source vẫn **at-most-once** thì target mất quorum vẫn có thể làm message mất trên đường.

### 9.3. RabbitMQ Stream làm target

RabbitMQ Stream là **append-only log với retention/offset**, không có semantics “ACK xong xóa message” như work queues. Stream có thể dùng làm **target của một lần dead-letter** từ quorum source khi routing qua exchange phù hợp.

Khi target stream nhận event:

- Event đi vào log và chịu chính sách retention (tuổi, dung lượng).
- Consumer stream theo dõi offset/checkpoint, có thể đọc lại trong retention.
- Việc stream nhận thành công **không có nghĩa** downstream worker đã process event.
- Hết retention hoặc operator xóa stream, source không còn giữ message đã chuyển xong.

**Chiều ngược lại không giống vậy:** chính stream **không hỗ trợ DLX source semantics** của classic/quorum queues. Muốn xử lý poison record từ stream, thiết kế **application-managed retry/error stream, offset progression và checkpoint**, chứ không gọi `basicReject(...,false)` rồi giả định broker sẽ route tới DLQ như work queue.

### 9.4. Một bảng hai chiều

| Source strategy | Target Classic | Target Quorum | Target Stream |
|---|---|---|---|
| Classic at-most-once | Chuyển có thể mất; target giữ theo classic durability | Chuyển có thể mất nếu target quorum unavailable | Chuyển có thể mất; log retention sau khi nhận |
| Quorum at-most-once | Vẫn có thể mất | Vẫn có thể mất dù cả hai quorum | Vẫn có thể mất |
| Quorum at-least-once | Chờ classic target confirm; có thể duplicate | Chờ quorum target confirm; có thể bị chặn nếu mất quorum | Chờ stream target confirm; consumer quản lý offset/retention |

**Quyết định target không thay thế lựa chọn source strategy.** Chọn một đích quorum không “nâng cấp” đường chuyển của classic source.

## 10. Message persistence qua ranh giới dead-letter

Một chi tiết có thể gây mất dữ liệu khi broker restart:

> Quorum source queue lưu message vào disk theo semantics quorum, **kể cả khi bản gốc được publisher đánh dấu transient**. Nhưng khi dead-letter, **delivery mode gốc được giữ**; nếu đích cần tồn tại qua restart, phải tính cả durability của target và delivery mode của message.

### 10.1. Ví dụ trạng thái dễ nhầm

```java
// Publisher gửi transient:
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .deliveryMode(1) // non-persistent
                .messageId("evt-101")
                .build();
```

Message có thể được quorum source lưu ổn định theo cơ chế của nó, nhưng khi chuyển sang **classic DLQ**, thuộc tính delivery mode ban đầu vẫn là non-persistent. **Không suy từ “source quorum” rằng message transient ở classic DLQ sẽ sống qua mọi restart**.

### 10.2. Chọn thuộc tính cho công việc quan trọng

```java
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .deliveryMode(2) // PERSISTENT
                .contentType("application/json")
                .messageId(eventId)
                .build();
```

Để giảm rủi ro dữ liệu mất ở target classic:

1. Đích là durable queue.
2. Message được publish gốc với **deliveryMode=2 (persistent)**.
3. Nguồn sử dụng dead-letter transfer strategy phù hợp.
4. Producer dùng publisher confirms và theo dõi routing/returns ở lần publish ban đầu.
5. Có monitoring/backup/retention riêng cho DLQ, không phụ thuộc source.

**Persistent + durable không xóa bỏ failure window của at-most-once transfer.**

### 10.3. Một bảng ví dụ

| Nguồn | Delivery mode ban đầu | Đích classic | Nguy cơ |
|---|---|---|---|
| Quorum at-least-once | 1 (transient) | Durable | Transfer có confirms nhưng target message không có cam kết durability tương đương persistent |
| Quorum at-least-once | 2 (persistent) | Durable | Phù hợp hơn cho lưu bền sau transfer, vẫn có duplicate/replay concerns |
| Quorum at-most-once | 2 (persistent) | Durable | Có thể mất **trước khi vào target** |
| Classic at-most-once | 2 (persistent) | Durable | Cũng có thể mất ở chặng DLX |

Không gọi dòng thứ hai là **exactly once**: target có thể nhận trùng khi source retry chuyển, và worker có thể retry nghiệp vụ.

## 11. `x-death` và các dạng duplicate cần phân biệt

RabbitMQ thêm metadata cho lịch sử dead lettering của message, thường là:

- `x-death`: các thông tin được gộp theo cặp `queue + reason`.
- `x-first-death-*`: queue/exchange/reason lần dead-letter đầu.
- `x-last-death-*`: queue/exchange/reason lần gần nhất khi phiên bản hỗ trợ.

Các reason thường gồm `rejected`, `expired`, `maxlen`, `delivery_limit`.

### 11.1. Ví dụ minh họa của `x-death`

```json
{
  "headers": {
    "x-first-death-queue": "lab.dlg.quorum.safe",
    "x-first-death-reason": "rejected",
    "x-death": [
      {
        "queue": "lab.dlg.quorum.safe",
        "reason": "rejected",
        "count": 1,
        "exchange": "lab.dlg.main"
      }
    ]
  }
}
```

**Đây chỉ là hình dung JSON**. Java Client nhận `x-death` dạng AMQP headers với `Map`/`List` và các kiểu cụ thể; không phải một JSON body mặc định.

### 11.2. Duplicate **không nhất thiết làm `x-death.count` tăng**

Phân biệt:

1. **Consumer redelivery:** source giao lại delivery chưa ACK, chưa chắc đã dead-letter.
2. **Publisher retry:** producer gửi lại cùng `eventId` vì publisher confirm timeout; broker có thể nhận hai bản publish.
3. **Quorum DLX internal retry:** cùng dead-lettered message được internal worker publish lại do thiếu target confirm; đích có thể giữ hai bản.
4. **Operator replay:** người vận hành publish lại message từ DLQ tới main exchange.

`x-death.count` ghi nhận lịch sử dead-letter broker theo queue/reason; **không phải** một bộ đếm thống nhất của bốn loại duplicate trên. Dùng `eventId`, unique constraints và retry state của ứng dụng.

### 11.3. Đọc history trong Java

```java
Map<String, Object> headers = delivery.getProperties().getHeaders();
if (headers != null) {
    Object rawHistory = headers.get("x-death");
    Object firstReason = headers.get("x-first-death-reason");
    System.out.printf(
            "event=%s first=%s history=%s%n",
            delivery.getProperties().getMessageId(),
            firstReason, rawHistory);
}
```

Đoạn này là **fragment trong callback** có biến `delivery` đã được broker giao; không nên cast mù dữ liệu headers sang JSON string. Log tối thiểu ID/reason thay vì body chứa dữ liệu khách hàng.

### 11.4. Dedupe ở đích

Nếu worker điều tra DLQ có side effect (tạo ticket, ghi audit, sửa trạng thái workflow), dùng:

```sql
CREATE TABLE handled_dead_letters (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    action VARCHAR(50) NOT NULL,
    handled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id, action)
);
```

Khóa phù hợp phụ thuộc hợp đồng: nếu một event cần **nhiều loại action khác nhau**, khóa chỉ theo `eventId` có thể sai. Ngược lại, nếu cùng ticket được tạo bởi các event IDs khác nhau, cần thêm **unique business key** để tránh side effect trùng.

**Chống trùng là trách nhiệm nghiệp vụ của consumer, không phải một property tự động của DLX.**

## 12. Ví dụ chính sách RabbitMQ: ba source queues, một DLX

Ta sẽ thực hành với ba source queues:

- `lab.dlg.classic.work`: classic source, DLX theo at-most-once.
- `lab.dlg.quorum.default`: quorum source, **mặc định at-most-once**.
- `lab.dlg.quorum.safe`: quorum source, **chủ động bật at-least-once**.

Ba message dùng ba routing keys khác nhau nhưng qua **một DLX direct**:

```mermaid
flowchart LR
    P["Java publisher"] --> M{"lab.dlg.main"}
    M -->|"job.classic"| C[("classic.work")]
    M -->|"job.default"| QD[("quorum.default")]
    M -->|"job.safe"| QS[("quorum.safe")]
    C -->|"At-most-once"| D{"lab.dlg.dead"}
    QD -->|"At-most-once"| D
    QS -->|"At-least-once"| W["Internal DL worker + confirms"]
    W --> D
    D -->|"dead.classic"| PC[("parking.classic<br/>classic")]
    D -->|"dead.default"| PD[("parking.default<br/>classic")]
    D -->|"dead.safe"| PS[("parking.safe<br/>quorum")]
```

**Phân biệt:**

- Source `quorum.default` vẫn là quorum nhưng **chưa bật confirmed DLX transfer**.
- Target `parking.safe` là quorum để minh họa quorum nhận DLX; nó không phải **điều kiện bắt buộc** để nguồn `quorum.safe` chuyển at-least-once.
- Lab cố ý **chưa bind routing key `dead.safe` lúc đầu** để xem source an toàn giữ pending; sau đó tạo binding để hoàn tất. Điều này chỉ được thử trong **vhost lab không có dữ liệu thật**.

### 12.1. Tạo topology trước khi đặt policy

Chương trình Java phần sau có mode `setup` để tạo exchange, source queues, parking queues và các binding cho classic/default. **Không có policy/arguments DLX trên source khi mới chạy setup**; hãy cài policy theo các lệnh dưới đây **trước khi publish/reject**.

### 12.2. Ba policy theo đúng tên nguồn

Lệnh mẫu dưới đây dành cho shell có `rabbitmqctl`. Nếu dùng PowerShell, cú pháp escape JSON khác; hãy dùng Management UI/API hoặc chuẩn hóa lệnh theo môi trường thực tế.

```bash
# 1. Classic source: default internal transfer at-most-once.
rabbitmqctl set_policy -p rabbitmq_lab dlg-classic \
  '^lab[.]dlg[.]classic[.]work$' \
  '{"dead-letter-exchange":"lab.dlg.dead","dead-letter-routing-key":"dead.classic"}' \
  --apply-to queues

# 2. Quorum source mặc định at-most-once.
rabbitmqctl set_policy -p rabbitmq_lab dlg-quorum-default \
  '^lab[.]dlg[.]quorum[.]default$' \
  '{"dead-letter-exchange":"lab.dlg.dead","dead-letter-routing-key":"dead.default"}' \
  --apply-to queues

# 3. Quorum source at-least-once + reject-publish.
rabbitmqctl set_policy -p rabbitmq_lab dlg-quorum-safe \
  '^lab[.]dlg[.]quorum[.]safe$' \
  '{"dead-letter-exchange":"lab.dlg.dead","dead-letter-routing-key":"dead.safe","dead-letter-strategy":"at-least-once","overflow":"reject-publish","max-length":10000}' \
  --apply-to queues
```

Lưu ý:

- Policy thứ ba **chỉ an toàn nếu source thực sự là quorum** và cluster hỗ trợ at-least-once DLX; xác minh `stream_queue` feature support nếu phiên bản yêu cầu.
- `max-length=10000` là giá trị minh họa để giới hạn nguồn, **không phải khuyến nghị chung**. Khi đích down, pending dead letters tính vào resource limit; producer có thể bị reject.
- Trong production nên đặt regex/policy priority và quyền thay đổi qua cấu hình hạ tầng có kiểm soát. Không chạy pattern quá rộng kiểu `.*` trên vhost có ứng dụng khác.
- Nếu queue cùng tên đã bị khai báo trước với `x-overflow=drop-head` hoặc `x-dead-letter-exchange` hardcode, policy mới có thể không tạo hiệu lực như mong muốn; **kiểm tra effective config** trước khi thử.

### 12.3. Không dùng policy để đổi queue type

`x-queue-type` được định nghĩa khi tạo queue; không thể chuyển classic → quorum bằng cách chỉ đổi policy DLX. Nếu đã có queue cùng tên khác type/arguments, RabbitMQ thường báo lỗi `PRECONDITION_FAILED` khi khai báo không tương đương.

Quy trình migration cần kế hoạch lưu/chuyển dữ liệu, dừng consumer/publisher theo thứ tự và kiểm tra backlogs; **không xóa queue có dữ liệu quan trọng** chỉ để ví dụ chạy.

### 12.4. Lệnh kiểm tra policy và topology

Nếu broker ở container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_policies -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
```

**Danh sách policy không tự chứng minh policy đã có hiệu lực ở queue**. Xem thêm queue details/effective arguments qua Management UI/API và đối chiếu tên/vhost/type.

## 13. Java Client — dựng topology, publish, reject, sửa binding và inspect

Lab dùng **Java 17+**, RabbitMQ Java Client dependency `com.rabbitmq:amqp-client`, AMQP 0-9-1 ở `localhost:5672`, vhost `rabbitmq_lab`, user `lab_student` có quyền tương ứng. Mật khẩu được lấy từ biến môi trường `RABBITMQ_PASSWORD`.

### 13.1. Chương trình đa chế độ

Để tránh quá nhiều class phụ, ví dụ có một entrypoint với các mode:

```text
DlxGuaranteeLab setup
DlxGuaranteeLab publish
DlxGuaranteeLab reject
DlxGuaranteeLab inspect
DlxGuaranteeLab bind-safe
DlxGuaranteeLab inspect
```

Không chạy `publish/reject` **trước khi hoàn tất policy ở phần 12**, nếu không source chưa có DLX có thể **loại mất message mà không có target**.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public class DlxGuaranteeLab {
    static final String MAIN = "lab.dlg.main";
    static final String DLX = "lab.dlg.dead";

    static final String SRC_CLASSIC = "lab.dlg.classic.work";
    static final String SRC_DEFAULT = "lab.dlg.quorum.default";
    static final String SRC_SAFE = "lab.dlg.quorum.safe";

    static final String PARK_CLASSIC = "lab.dlg.parking.classic";
    static final String PARK_DEFAULT = "lab.dlg.parking.default";
    static final String PARK_SAFE = "lab.dlg.parking.safe";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: setup|publish|reject|inspect|bind-safe");
        }
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {
            switch (args[0]) {
                case "setup" -> setup(ch);
                case "publish" -> publish(ch);
                case "reject" -> reject(ch);
                case "inspect" -> inspect(ch);
                case "bind-safe" -> bindSafe(ch);
                default -> throw new IllegalArgumentException(args[0]);
            }
        }
    }

    static void setup(Channel ch) throws Exception {
        ch.exchangeDeclare(MAIN, BuiltinExchangeType.DIRECT, true);
        ch.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);

        // Source types được khai báo rõ, không phụ thuộc vhost default.
        ch.queueDeclare(SRC_CLASSIC, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueDeclare(SRC_DEFAULT, true, false, false,
                Map.of("x-queue-type", "quorum"));
        ch.queueDeclare(SRC_SAFE, true, false, false,
                Map.of("x-queue-type", "quorum"));

        ch.queueBind(SRC_CLASSIC, MAIN, "job.classic");
        ch.queueBind(SRC_DEFAULT, MAIN, "job.default");
        ch.queueBind(SRC_SAFE, MAIN, "job.safe");

        // Mỗi target được tách để quan sát rõ từng source.
        ch.queueDeclare(PARK_CLASSIC, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueDeclare(PARK_DEFAULT, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueDeclare(PARK_SAFE, true, false, false,
                Map.of("x-queue-type", "quorum"));

        ch.queueBind(PARK_CLASSIC, DLX, "dead.classic");
        ch.queueBind(PARK_DEFAULT, DLX, "dead.default");

        // Cố ý CHƯA bind PARK_SAFE cho key dead.safe:
        // thử an toàn khi route thiếu, sau đó chạy bind-safe.
        System.out.println(
                "Setup complete; apply policies before publish/reject.");
    }

    static void bindSafe(Channel ch) throws Exception {
        ch.queueBind(PARK_SAFE, DLX, "dead.safe");
        System.out.println("Bound dead.safe -> parking.safe");
    }

    static void publish(Channel ch) throws Exception {
        AtomicInteger returned = new AtomicInteger();
        ch.addReturnListener((code, reason, exchange, routingKey,
                              properties, body) -> {
            returned.incrementAndGet();
            System.err.printf(
                    "RETURN %s: %s%n", routingKey, reason);
        });
        ch.confirmSelect();

        send(ch, "job.classic", "dlg-classic-001");
        send(ch, "job.default", "dlg-default-001");
        send(ch, "job.safe", "dlg-safe-001");

        ch.waitForConfirmsOrDie(10_000);
        if (returned.get() != 0) {
            throw new IllegalStateException(
                    "Unroutable original publish: " + returned.get());
        }
        System.out.println("Three source publishes broker-confirmed");
    }

    static void send(Channel ch, String key, String id)
            throws Exception {
        String json = """
                {"eventId":"%s","schemaVersion":1}
                """.formatted(id);
        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(id)
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .deliveryMode(2) // PERSISTENT: quan trọng cho classic DLQ
                        .build();
        ch.basicPublish(
                MAIN, key, true, props,
                json.getBytes(StandardCharsets.UTF_8));
    }

    static void reject(Channel ch) throws Exception {
        rejectExpected(ch, SRC_CLASSIC, "dlg-classic-001");
        rejectExpected(ch, SRC_DEFAULT, "dlg-default-001");
        rejectExpected(ch, SRC_SAFE, "dlg-safe-001");
    }

    static void rejectExpected(
            Channel ch, String queue, String expectedId)
            throws Exception {
        GetResponse delivery = ch.basicGet(queue, false);
        if (delivery == null) {
            System.out.println("No ready message: " + queue);
            return;
        }
        long tag = delivery.getEnvelope().getDeliveryTag();
        String observedId = delivery.getProps().getMessageId();
        if (!expectedId.equals(observedId)) {
            // Không làm mất message từ lần chạy cũ/đồng đội khác.
            ch.basicNack(tag, false, true);
            throw new IllegalStateException(
                    "Unexpected message on " + queue + ": " + observedId);
        }
        ch.basicReject(tag, false);
        System.out.printf(
                "REJECT source=%s event=%s%n", queue, expectedId);
    }

    static void inspect(Channel ch) throws Exception {
        inspectOne(ch, PARK_CLASSIC);
        inspectOne(ch, PARK_DEFAULT);
        inspectOne(ch, PARK_SAFE);
    }

    static void inspectOne(Channel ch, String queue) throws Exception {
        GetResponse msg = ch.basicGet(queue, false);
        if (msg == null) {
            System.out.println(queue + " empty");
            return;
        }
        long tag = msg.getEnvelope().getDeliveryTag();
        try {
            String id = msg.getProps().getMessageId();
            Map<String, Object> headers = msg.getProps().getHeaders();
            System.out.println("QUEUE=" + queue + " ID=" + id);
            System.out.println("x-death=" +
                    (headers == null ? null : headers.get("x-death")));
            System.out.println("BODY=" + new String(
                    msg.getBody(), StandardCharsets.UTF_8));
        } finally {
            // Lab inspector: giữ lại message để operator có thể điều tra.
            // Không dùng polling/requeue vòng lặp trong production.
            ch.basicNack(tag, false, true);
        }
    }
}
```

### 13.2. Các giới hạn cố ý của lab Java

- `basicGet(...,false)` được dùng **chỉ để chủ động kích hoạt reject một message**, không khuyến nghị polling nhanh trong production. `basic.qos` không điều tiết basic.get như push consumer.
- Program `setup` không hardcode `x-dead-letter-exchange` vào queue, vì phần policy sẽ quản lý DLX. Việc thay policy không bị cản bởi hardcoded arguments từ demo.
- `reject` kiểm tra `messageId` trước khi từ chối để tránh reject nhầm message cũ. Vì vậy cần queue/vhost sạch và **chỉ một người thực hành** để thấy đúng kết quả.
- `inspect` gọi NACK/requeue một lần để giữ message trong target; nó có thể thay đổi thứ tự quan sát. Không biến inspector thành worker đọc đi đọc lại vô hạn.
- `setup` chạy lại **không unbind `dead.safe` nếu trước đó đã chạy `bind-safe`**; để thử thiếu binding lần nữa, dùng **vhost/tên queue lab mới** được phép, không xóa DLQ có dữ liệu có giá trị.
- Đây là lab về **transfer guarantees**, không có xử lý database. Với job thật phải thêm transaction, schema validation, retry, DLQ workflow và audit.

## 14. Chạy lab và phân tích kết quả theo từng loại nguồn

### 14.1. Thứ tự bắt buộc

**Chỉ chạy trên broker/vhost lab có dữ liệu giả lập.** Trong một môi trường trống, thứ tự:

1. Tạo vhost/user/permissions phù hợp theo hạ tầng lab.
2. Chạy `DlxGuaranteeLab setup` để tạo exchanges, queues, bindings (chưa tạo binding `dead.safe`).
3. Áp dụng **ba policies** ở phần 12.
4. Kiểm tra source queue types, effective policies, DLX name, overflow và target topology.
5. Chạy `DlxGuaranteeLab publish`; xác minh publisher confirms/returns.
6. Chạy `DlxGuaranteeLab reject` để dead-letter ba message mẫu.
7. Kiểm tra queue lengths và logs; sau đó chạy `DlxGuaranteeLab inspect`.
8. Bổ sung binding bằng `DlxGuaranteeLab bind-safe`.
9. Kiểm tra source `quorum.safe` có thể giải phóng pending, target `parking.safe` có message.
10. Chạy `DlxGuaranteeLab inspect` lần nữa, đọc `x-death` và xác minh event IDs.

**Không chạy Spring listener của phần sau đồng thời với lab này**, vì nó có thể nhận/ACK message trước khi bạn chủ động gọi `reject`.

### 14.2. Kết quả mong đợi với route classic/default hợp lệ

| Event ID | Source | Source strategy | Target | Khi có đầy đủ binding |
|---|---|---|---|---|
| `dlg-classic-001` | classic | At-most-once | parking.classic | Thường được chuyển và thấy `reason=rejected` |
| `dlg-default-001` | quorum | At-most-once mặc định | parking.default | Thường được chuyển, nhưng không có confirmed transfer guarantee |
| `dlg-safe-001` | quorum | At-least-once | parking.safe | Chuyển sau khi có binding; source giữ pending khi chưa route |

Đây là **dự đoán hành vi theo tài liệu và cấu hình**, không phải log đã đo trong môi trường của người học.

### 14.3. Kết quả khi thiếu `dead.safe` binding

```text
Source quorum.safe     : at-least-once, reject-publish
DLX lab.dlg.dead       : tồn tại
Target parking.safe    : tồn tại, nhưng chưa có binding dead.safe

Consumer reject dlg-safe-001
    ↓
Không có target được route
    ↓
Internal dead-letter worker KHÔNG nhận đủ confirms/route
    ↓
Source giữ dead-letter pending và retry định kỳ
```

**Không lấy `messages_ready=0` của source để kết luận message đã mất.** Message dead-letter pending có thể không còn trong ready delivery thông thường nhưng vẫn chiếm tài nguyên tại source. Kết hợp effective strategy, source backlog/resource metrics, logs và event ID; không chỉ dựa một con số.

Nếu RabbitMQ **không** có effective at-least-once (ví dụ overflow vẫn `drop-head`), event có thể mất. Khi thấy khác kỳ vọng, phải kiểm tra **prerequisites** trước khi kết luận broker có bug.

### 14.4. Khôi phục bằng `bind-safe`

Sau khi xác minh setup:

```text
DlxGuaranteeLab bind-safe
    ↓
Binding dead.safe → lab.dlg.parking.safe (quorum target)
    ↓
Internal worker retry publish
    ↓
Target quorum xác nhận
    ↓
Source hoàn tất dead-letter transfer
```

Thời điểm hoàn tất **không nhất thiết ngay lập tức**; worker retry theo lịch/cơ chế broker và target cần đủ quorum. Đây là lý do phải theo dõi theo thời gian thay vì kiểm tra một snapshot ngay sau khi tạo binding.

### 14.5. Vì sao không nên “thử xem mất message” bằng cách kill target production?

Khi làm DLX at-most-once:

- **Không có bằng chứng rằng mọi lần reject sẽ mất**; nếu target khỏe, dead-letter vẫn thường thành công.
- Muốn chứng minh failure window phải có sự kiện phù hợp đúng thời điểm và khả năng tái tạo; kết quả lab có thể không lặp lại một cách xác định.
- Không nên làm target unavailable thật trong cluster production để kiểm thử.
- Dùng staging, failure injection có giới hạn và synthetic event IDs; đánh giá rủi ro mất/duplicate **bằng contract và test plan**, không cố tình tạo sự cố mất dữ liệu thật.

### 14.6. Đọc `x-death` trong inspector

Sau khi event nằm trong parking target, `inspect` sẽ in thông tin giống:

```text
QUEUE=lab.dlg.parking.safe ID=dlg-safe-001
x-death=[{queue=lab.dlg.quorum.safe, reason=rejected, count=1, ...}]
```

Output chính xác là **AMQP data types** và thay đổi theo phiên bản/Java Client. Đừng coi số entries của `x-death` là số lần internal worker retry chặng DLX: broker có thể publish lại cùng dead letter vì thiếu confirms **mà không tạo một lần từ chối mới ở source queue**.

### 14.7. Tập trung vào điều có thể đo

Một test có giá trị cần ghi nhận:

```text
eventId               : dlg-safe-001
sourceQueueType       : quorum
deadLetterStrategy    : at-least-once (effective)
sourceOverflow        : reject-publish
dlxName               : lab.dlg.dead
deadLetterRoutingKey  : dead.safe
targetQueueType       : quorum
targetBindingPresent  : false → true
targetQuorumHealthy   : true
observedAtTarget      : eventually true
businessProcessed     : chưa (chỉ lab)
```

**Phân biệt “nhận ở target” với “business processed”.** Lab này chủ ý dừng tại transfer boundary; các ví dụ Spring tiếp theo minh họa đường xử lý nghiệp vụ sau khi nhận.

## 15. Spring AMQP — source provisioning, ACK sau commit và lỗi vĩnh viễn

Trong Spring Boot, `spring-boot-starter-amqp` quản lý connection/consumer qua `@RabbitListener`. Chính sách dead-letter strategy là **thuộc tính của broker source queue**, không phải một flag tùy ý đặt trên method listener.

### 15.1. Không để Spring tự thay đổi queue arguments của lab

Các source queues ở phần 13 được provision trước. Nếu viết `@Bean Queue(...)` để khai báo lại queue cùng tên với `x-queue-type`/`x-overflow` khác, có thể xảy ra `PRECONDITION_FAILED` và làm listener startup thất bại.

Trong ví dụ này, **hạ tầng lab đã tạo queue/exchanges và policies**; Spring chỉ đăng ký consumer. Production nên quản lý topology bằng IaC/policies với migration plan, không mặc định application được quyền `configure` trên mọi resource.

### 15.2. Listener container với manual ACK

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SafeDlxConsumerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory safeDlxFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(2);
        return factory;
    }
}
```

**Spring `AcknowledgeMode.MANUAL`** cho phép ứng dụng chủ động `basicAck`/`basicReject`. `AcknowledgeMode.AUTO` của Spring **không đồng nghĩa** AMQP `autoAck=true`; trong Spring AUTO, container thông thường quyết định ACK/NACK dựa vào kết quả listener.

**Lưu ý**: `prefetch=5` là giới hạn delivery unacked của consumer, **không quyết định at-least-once DLX**. Cơ chế an toàn chuyển từ quorum source do broker xử lý bằng internal worker riêng.

### 15.3. PostgreSQL: idempotent event processing

```sql
CREATE TABLE processed_message_events (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE order_receipts (
    order_id VARCHAR(160) PRIMARY KEY,
    event_id VARCHAR(160) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Hai ràng buộc quan trọng:

- `(consumer_group,event_id)` ngăn cùng consumer group xử lý một event nhiều lần.
- `order_id` unique ngăn hai events khác IDs tạo biên nhận trùng cho cùng order.

### 15.4. Transaction service

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreated(String eventId, String orderId) {}

@Service
class OrderReceiptService {
    private final JdbcTemplate jdbc;

    OrderReceiptService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreated event) {
        int firstTime = jdbc.update(
                """
                INSERT INTO processed_message_events
                    (consumer_group, event_id)
                VALUES ('billing', ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                event.eventId());

        if (firstTime == 0) {
            // Event đã xử lý ở consumer group này; không ghi lại.
            return;
        }

        jdbc.update(
                """
                INSERT INTO order_receipts (order_id, event_id)
                VALUES (?, ?)
                """,
                event.orderId(), event.eventId());
        // Nếu INSERT receipt lỗi, transaction rollback cả
        // processed_message_events; không ACK oan.
    }
}
```

`@Transactional` nằm trên **bean service riêng** được listener gọi qua Spring proxy; cần datasource/transaction manager phù hợp. Đây là side effect **trong cùng PostgreSQL transaction**, không bao gồm gửi email/HTTP/object storage ngoài DB.

### 15.5. Listener kiểm tra schema và ACK/NACK

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

class InvalidEventContract extends RuntimeException {
    InvalidEventContract(String reason) { super(reason); }
    InvalidEventContract(String reason, Throwable cause) {
        super(reason, cause);
    }
}

@Component
class SafeQuorumListener {
    private final ObjectMapper mapper;
    private final OrderReceiptService service;

    SafeQuorumListener(ObjectMapper mapper, OrderReceiptService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.dlg.quorum.safe",
            containerFactory = "safeDlxFactory")
    public void consume(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderCreated event;
        try {
            event = parse(message);
        } catch (InvalidEventContract invalid) {
            // Requeue=false: broker dead-letter từ quorum source.
            channel.basicReject(tag, false);
            return;
        }

        try {
            service.apply(event);
        } catch (DataAccessException dbProblem) {
            // Lab: park lỗi DB để điều tra, không tạo requeue storm.
            // Production: phân loại transient/permanent, retry có delay,
            // số lần giới hạn, backoff và bảo toàn event ID.
            channel.basicReject(tag, false);
            return;
        }

        // Transaction đã commit hoặc duplicate được nhận diện:
        channel.basicAck(tag, false);
    }

    private OrderCreated parse(Message message) {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())) {
            throw new InvalidEventContract("Unexpected content type");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new InvalidEventContract("Invalid body size");
        }

        JsonNode json;
        try {
            json = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new InvalidEventContract("Malformed JSON", ex);
        }
        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1) {
            throw new InvalidEventContract("Invalid event contract");
        }
        return new OrderCreated(
                json.path("eventId").asText(),
                json.path("orderId").asText());
    }
}
```

**Giải thích ranh giới:**

1. Payload lỗi cố định → listener reject không requeue; vì **source quorum at-least-once**, broker giữ dead-letter pending cho tới confirms từ target(s).
2. DB lỗi ở **bản lab** → park thay vì requeue nóng; production cần delayed retry khi có thể phục hồi.
3. Thành công/duplicate → ACK sau commit.
4. Nếu DB commit nhưng ACK mất, RabbitMQ có thể redeliver event; unique key tránh hai receipts.
5. Nếu DLQ nhận message hai lần do internal retry, **worker đọc DLQ cũng phải idempotent**.

**Không catch exception từ chính `basicAck` để gửi `basicReject` lần nữa:** ACK có thể đã được broker nhận trước khi mất kết nối; reject lại cùng tag có thể sai hoặc lỗi protocol.

### 15.6. Cấu hình kết nối và publisher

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

Spring publisher với `RabbitTemplate` và `CorrelationData(eventId)` vẫn cần đối chiếu confirm/returns và outbox ở **lần publish ban đầu**. Bật `publisher-confirm-type: correlated` **không** đồng nghĩa đã bật at-least-once DLX ở source queue.

### 15.7. Vấn đề riêng của observer ở DLQ

Nếu đặt:

```java
@RabbitListener(queues = "lab.dlg.parking.safe")
public void observe(Message message) {
    System.out.println(message.getMessageProperties().getMessageId());
}
```

Spring listener dùng AUTO ACK có thể **tiêu thụ và xóa message khỏi parking** chỉ vì method đã log và return. **Không** triển khai listener tự động trên DLQ khi chưa có workflow xử lý/ghi audit bền vững. Để kiểm tra chứng cứ, dùng Management UI/inspect tool có quyền giới hạn, hoặc consumer lưu đầy đủ trạng thái trước ACK.

**Chú ý hợp đồng của hai ví dụ khác nhau:** Java transfer lab publish body chỉ có `eventId` và `schemaVersion` để minh họa `basicReject`. Spring business listener còn yêu cầu `orderId`; khi thử Spring riêng, publisher phải gửi event **đúng schema** và không để hai consumer cùng nhận message trong lúc đo DLX.

## 16. Giám sát, resource budget và backpressure

At-least-once dead-lettering đổi từ “có thể mất khi đích hỏng” sang “**nguồn giữ message và có thể tắc khi đích hỏng**”. Đây là đánh đổi cần thể hiện trong capacity plan.

### 16.1. Một kịch bản backlog

Giả sử Billing nhận 1.000 message/giây, trong đó 5% bị reject:

```text
Work incoming rate          ≈ 1.000 msg/s
Dead-letter generated rate  ≈ 50 msg/s
DLQ downtime                = 20 phút (1.200 giây)

Số dead letters cần giữ thêm ≈ 50 × 1.200
                             = 60.000 message
```

Đây là **ước lượng lý tưởng hóa**, chưa tính kích thước body, replication overhead, metadata, retry, existing backlog và biến động tải. Nếu trung bình một message là 4 KiB, chỉ riêng body đã xấp xỉ 240.000 KiB (khoảng 234 MiB), **chưa tính Raft/log/replica/metadata/overhead**.

Nếu source quorum có `max-length=10.000` và toàn bộ các pending dead letters đều chiếm giới hạn, broker có thể từ chối thêm publish khi backlog cao. Chính sách `reject-publish` bảo vệ dữ liệu đang giữ, nhưng đòi **publisher backpressure và outbox** để không mất công việc tại upstream.

### 16.2. Năm đường nghẽn cần theo dõi

| Vị trí | Triệu chứng | Cách xử lý |
|---|---|---|
| Source queue normal backlog | `messages_ready` tăng, ack rate thấp | Scale/điều tiết consumer, kiểm tra DB/prefetch |
| Pending dead-letter ở source | Đích không confirm, source giữ thêm message | Sửa target route/quorum/limit, giám sát resource |
| Internal dead-letter worker | Transfer rate giảm, retries hoặc confirms chậm | Kiểm tra target health và broker logs; không chỉ tăng prefetch |
| DLX binding/topology | Source pending mãi, target rỗng | Sửa exchange/binding/route theo config đã kiểm tra |
| Target DLQ | DLQ đầy, thiếu quorum, TTL quá ngắn | Quản lý retention/capacity/availability và incident owner |

**Không chỉ nhìn `messages_ready=0` rồi kết luận source đã sạch.** Dead-lettered messages chờ chuyển có thể không xuất hiện như delivery thông thường. Cần kết hợp queue resource metrics, dead-letter transfer observability, logs, target state và event IDs; **các tên metric cụ thể phụ thuộc phiên bản/plugin**.

### 16.3. Internal worker memory budget

Theo tài liệu RabbitMQ, internal worker của mỗi quorum source dùng `prefetch=32` theo mặc định và giữ bodies của các pending in-flight trong memory. Với nhiều nguồn cùng bật at-least-once:

```text
20 source quorum queues
× 32 internal in-flight dead letters mỗi source
≈ tối đa 640 message bodies được internal workers giữ
  ở trạng thái cần chuyển theo giới hạn mặc định,
  chưa tính thành phần khác.
```

Đây là phép **ước lượng khái niệm**; không phải một hợp đồng sử dụng RAM chính xác của RabbitMQ. Số byte thực tế phụ thuộc kích thước body, implementation, leader placement và cơ chế runtime.

Nếu event trung bình 1 MiB thay vì 1 KiB, cùng count đó tạo memory pressure khác nhau rất lớn. Khi target unavailable, **không tăng `dead_letter_worker_consumer_prefetch` như phản xạ**; hãy giải quyết nguyên nhân không confirm trước.

### 16.4. Đo trong ứng dụng và broker

| Metric | Tại sao cần |
|---|---|
| Publish rate và confirm timeout/NACK | Nhìn nguồn bị backpressure vì source full |
| Work queue ready/unacked và consumer count | Phân biệt consumer backlog với DLX backlog |
| Dead-letter rate theo reason | Thấy lỗi payload, TTL, maxlen, quorum delivery_limit |
| DLQ ready/oldest message age | SLA xử lý sự kiện bị park |
| Internal transfer retry / forwarding errors | Xác định chặng chuyển đang tắc |
| DLX/target binding changes | Phát hiện thao tác cấu hình sai |
| Quorum health/leader changes | Xác định target không confirm do mất quorum |
| Broker memory/disk alarms | Biết khi nào resource pressure ảnh hưởng publisher |
| Source queue resource limits/usage | Pending dead letters có thể chiếm giới hạn nguồn |
| Duplicate rate theo `eventId` | Quorum internal retry, publisher retry, lost consumer ACK |
| Business outcomes / pending workflow age | Không nhầm “vào DLQ” với “đã sửa nghiệp vụ” |

### 16.5. CLI cho vhost lab

Với container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_policies -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
```

Những lệnh trên chỉ là **một phần** chẩn đoán. Phải xem Management API/Prometheus/broker logs tương ứng để kiểm tra transfer pending/retry và effective policy. Quyền CLI là quyền quản trị; **không trao quyền admin cho tài khoản ứng dụng consumer** chỉ để xem metrics.

### 16.6. SLO thay vì chỉ “DLQ không rỗng”

Ví dụ hai SLO riêng:

1. **Dead-letter transfer SLO:** 99,9% message cần park được target xác nhận trong giới hạn thời gian khi broker/target đáp ứng giả định hệ thống.
2. **Business recovery SLO:** 95% message park thuộc lỗi transient được xử lý hoặc có owner xác nhận trong thời gian đã cam kết.

Chúng là **ví dụ chỉ tiêu để thiết kế**, không phải cam kết mặc định của RabbitMQ. Một event thanh toán bị park có thể cần alert ngay khi **chỉ có một message**, thay vì đợi DLQ depth vượt 1.000.

## 17. Khi nào nên chọn loại queue và dead-letter strategy nào?

| Workload | Source/strategy hợp lý để đánh giá | Lý do và lưu ý |
|---|---|---|
| Telemetry best-effort có nguồn tái tạo | Classic/quorum với at-most-once DLX nếu chấp nhận mất dead letters | Giảm source blocked khi đích lỗi |
| Billing events không được mất âm thầm | Quorum source + at-least-once DLX | Cần target availability, storage, idempotency, outbox |
| Notification email có retry nhưng có thể đối soát | Quorum/at-least-once hoặc outbox-retry tùy SLO | Chống gửi trùng bằng notification ID |
| Order state changes cần retention/replay lâu | Stream/event store + application retry/offset | Stream không có DLX source kiểu work queue |
| Nhiều nhóm muốn đọc lại mọi event lịch sử | Stream hoặc event log | Work queue DLQ không phải global replay log |
| Hàng đợi tạm, dữ liệu lỗi không có giá trị | Classic phù hợp theo lifecycle | Không dùng quorum chỉ vì có thuật ngữ “safety” |
| Hệ hiện có classic nhưng yêu cầu transfer an toàn | Kế hoạch migrate sang quorum hoặc application-managed outbox transfer | Không có flag magic biến classic internal DLX thành confirmed transfer |

**Điều kiện chọn at-least-once:** không chỉ “business critical”, mà còn phải trả lời:

- Source và target có tồn tại đủ lâu, có quorum khi cần?
- Có ngân sách disk/memory khi target down?
- Publisher phản ứng được với `reject-publish` không?
- Có người xử lý pending/parking và rủi ro duplicate không?
- Có ràng buộc latency/throughput và kiểm thử failover không?

Nếu không, tuy có chiến lược an toàn hơn về mặt chặng chuyển, **tổng thể hệ thống vẫn có thể tắc và vi phạm SLO**.

## 18. Migration từ classic sang quorum: không thể đổi chỉ bằng policy

RabbitMQ **không cho đổi loại queue hiện hữu từ classic sang quorum tại chỗ** chỉ bằng `set_policy` hay `queueDeclare` với arguments khác. Queue type là thuộc tính cấu trúc.

### 18.1. Một kế hoạch migration an toàn

1. Đánh giá lượng backlog, consumer group, routing/bindings và tính đúng thứ tự nghiệp vụ.
2. Tạo quorum queue **mới tên khác**, có DLX policy at-least-once + overflow reject-publish.
3. Tạo/kiểm tra target DLQ và bindings; chạy synthetic failure tests.
4. Chuyển publisher routing một cách có kiểm soát (canary/dual-read/single-writer per-key nếu cần).
5. Drain/backfill messages trong source classic cũ theo phương án xác nhận và tránh mất.
6. Giữ idempotency theo event ID vì giai đoạn chuyển có thể tạo **duplicate**.
7. Kiểm tra trạng thái nghiệp vụ, publish confirms, consumer ACK, DLQ recovery và source safety.
8. Chỉ decommission queue cũ sau khi đối soát, chấp thuận retention và hoàn tất runbook.

**Không xóa queue classic đang có dữ liệu** rồi declare lại cùng tên là quorum: đó là mất dữ liệu, không phải migration.

### 18.2. Đừng “nâng cấp một đầu” rồi tự suy end-to-end an toàn

Ví dụ chỉ chuyển target DLQ thành quorum:

```text
Classic source → DLX (at-most-once) → Quorum DLQ
```

Mặc dù target được replication, **chặng source→target vẫn at-most-once**. Nếu business yêu cầu confirmed transfer, cần nâng **source strategy** hoặc dùng application-managed confirmed republish/outbox.

### 18.3. Đánh giá thay đổi trong một cluster đang chạy

Với quorum at-least-once đang hoạt động:

- Tránh đổi sang `drop-head` hoặc at-most-once trong khi còn pending transfers.
- Không áp policy mới chỉ vì nó “giúp source bớt đầy” mà không có đánh giá data loss.
- Khi thay binding, nhớ DLX có thể route tới nhiều target; một target mới có thể chặn confirmed completion.
- Nếu thay quorum replica membership, cần kiểm tra target availability và publish confirmation.
- Dùng staging để thử leader failover và downtime, không cố tình làm mất quorum production.

### 18.4. Một phương án khác khi không thể migrate

Nếu chưa đổi được classic source, consumer có thể **tự republish** message lỗi tới parking/retry bằng publisher confirms, rồi ACK message nguồn **sau khi đã xác nhận đích nhận**.

```text
Consumer đọc classic source (manual ACK)
    ↓
Xử lý lỗi → publish parking với persistent message
    ↓
Đợi publisher confirm + mandatory return check
    ↓
ACK source delivery
```

**Failure window:** nếu parking đã nhận nhưng consumer chết trước ACK nguồn, source redeliver → có thể gửi parking lần nữa. Vì vậy phương án này **at-least-once theo logic ứng dụng** chứ không phải exactly once, và cần chống trùng, giám sát pending confirms, timeout UNKNOWN và tránh dùng cùng channel thiếu an toàn.

### 18.5. Phân quyền và audit migration

Hạn chế:

- Quyền thay policy/queue type/topology cho operator được phê duyệt.
- Quyền replay DLQ cho các workflow có idempotency/audit.
- Quyền đọc payload lỗi vì DLQ có thể chứa dữ liệu nhạy cảm.
- Số lượng người có thể thay `dead-letter-strategy` và `overflow` trong production.

Giữ change log, event ID, thời gian thay đổi, số pending dead letters trước/sau thay đổi và kết quả đối soát.

## 19. So sánh các **nguyên nhân dead-letter** theo queue type

Lựa chọn strategy giải quyết **chặng chuyển**, còn bản thân **nguyên nhân** message bị dead-letter vẫn phụ thuộc queue type và configuration.

| Nguyên nhân | Classic source | Quorum source | Stream source |
|---|---|---|---|
| `basicReject(tag,false)` / `basicNack(...,false)` | Có thể DLX, **at-most-once transfer** | Có thể DLX, transfer default at-most-once hoặc opt-in at-least-once | Không có DLX source semantics của work queue |
| Per-message/per-queue message TTL | Có thể dead-letter `expired` | Có thể dead-letter `expired` | Stream dùng **retention**, không giống message TTL DLX |
| `max-length` / `max-length-bytes` với drop policy | Có thể dead-letter `maxlen` | Có thể dead-letter theo semantics limit/overflow | Stream dùng retention/segment cleanup, không phải `maxlen` DLX |
| Quorum `delivery-limit` | Không có feature này | Có thể dead-letter `delivery_limit` | Không có quorum queue delivery limit theo cùng cơ chế |
| Consumer nhận lại vì connection crash | Redelivery theo ACK semantics | Redelivery và có thể tích lũy unsuccessful deliveries | Offset/checkpoint/replay theo stream client |

### 19.1. Giới hạn `max-length` và chiến lược an toàn có mâu thuẫn?

Không, nếu hiểu đúng: at-least-once trên quorum yêu cầu `overflow=reject-publish`. Nghĩa là **khi queue đầy**, broker ưu tiên **từ chối publish mới** thay vì bỏ message cũ để nhường chỗ.

Vì vậy không nên viết testcase “source safe at-least-once sẽ drop-head message A vì `max-length`, rồi bảo đảm A đến DLQ”. **Chế độ drop-head sẽ khiến chiến lược at-least-once không còn hiệu lực.**

### 19.2. Delivery limit là một hành vi khác biệt của quorum

Quorum queue có cơ chế poison message handling để tránh một message thất bại/requeue mãi. Khi vượt delivery limit, broker có thể dead-letter với `x-death.reason=delivery_limit` nếu DLX được cấu hình.

**Đừng gộp:** một message nhận `basicNack(requeue=true)` ban đầu **chưa lập tức** có `x-death.reason=rejected`; nếu sau nhiều unsuccessful deliveries bị quorum source loại vì limit thì reason thuộc **delivery limit**.

### 19.3. Nếu yêu cầu retry lâu, không nên chỉ dựa vào DLX

Với lỗi DB tạm thời:

- Retry có **delay/backoff**, giới hạn lượt và deadline.
- Khi cần parking, dead-letter qua DLX tới queue đích phù hợp.
- Nếu retry bằng consumer tự republish, cần publisher confirms và ACK nguồn an toàn.
- Nếu chuyển qua DLX, cần hiểu **source type/strategy** và khả năng duplicate/mất.
- Giữ `eventId` và idempotency để tránh lập hóa đơn/thu tiền nhiều lần.

Khi message đã vào DLQ, workflow nghiệp vụ **chưa hoàn tất**. Có thể cần operator, nâng cấp schema consumer, sửa target, backfill từ event store và replay có kiểm soát.

### 19.4. Một bảng trách nhiệm

| Thành phần | Trách nhiệm |
|---|---|
| Producer | Publish đúng event ID, durable/persistent, confirms, returns/outbox |
| Source queue | Xử lý delivery, TTL, queue limits, dead-letter strategy |
| Internal dead-letter worker (quorum at-least-once) | Forward + chờ target confirms + retry |
| DLX | Routing theo type/bindings/routing key |
| Target queue/stream | Chấp nhận và lưu theo type/retention riêng |
| DLQ consumer/replay worker | Dedupe, ghi audit, sửa lỗi, replay khi an toàn |
| Operator/SRE | Thay policy có kiểm soát, quorum health, capacity, alert, runbooks |

Không một hàng nào thay hoàn toàn tất cả các hàng còn lại.

## 20. Ma trận kiểm thử bảo đảm dead-letter

Thực hiện các test gây lỗi **chỉ trên môi trường/vhost lab cô lập**, với message IDs giả lập. Đặc biệt không xóa DLQ hoặc làm mất quorum của hệ thống đang có dữ liệu thật.

| ID | Bối cảnh thử | Kết quả đúng cần quan sát |
|---|---|---|
| T1 | Classic source, DLX/target khỏe, reject false | Thường message đến target với reason `rejected`; transfer vẫn at-most-once |
| T2 | Classic source, DLX không tồn tại khi reject | Có thể mất, target không nhận |
| T3 | Classic source, DLX tồn tại nhưng thiếu binding | Có thể mất, không tự tạo binding/queue |
| T4 | Classic source, target quorum mất quorum | Có thể mất tại chặng dead-letter |
| T5 | Classic source durable + persistent message | Không tự biến chuyển DLX thành at-least-once |
| T6 | Quorum source default strategy, target healthy | Dead-letter thường thành công, vẫn at-most-once |
| T7 | Quorum source mặc định, target down | Có nguy cơ mất message trên đường chuyển |
| T8 | Quorum source + `dead-letter-strategy=at-least-once` nhưng `overflow=drop-head` | At-least-once không có hiệu lực; fallback at-most-once |
| T9 | Quorum source at-least-once + `reject-publish` + DLX, target khỏe | Internal worker chờ confirms rồi hoàn tất source |
| T10 | Quorum at-least-once, DLX chưa tồn tại | Source giữ pending/retry khi đủ prerequisites |
| T11 | Quorum at-least-once, DLX thiếu binding | Source giữ pending; sửa binding có thể giúp chuyển thành công |
| T12 | Quorum at-least-once, target classic unavailable | Source chờ, không kết luận chuyển đã xong |
| T13 | Quorum at-least-once, target quorum mất quorum | Không có confirm thành công; source giữ pending |
| T14 | Quorum at-least-once, target từ chối vì overflow | Source giữ pending và retry; capacity/backpressure cần xử lý |
| T15 | Quorum at-least-once, DLX route tới hai targets, một target down | Source chờ **tất cả**; target đã nhận có nguy cơ thấy duplicate |
| T16 | Internal DL worker publish thành công nhưng mất confirm | Target có thể nhận bản sao khi retry; cần idempotency |
| T17 | Source pending dead letters tích lũy | Chúng chiếm resource limits, source có thể reject publish mới |
| T18 | Operator đổi at-least-once → at-most-once khi còn pending | Outstanding dead letters chưa confirm có thể bị xóa |
| T19 | Operator đổi `reject-publish` → `drop-head` | At-least-once vô hiệu hóa; pending có nguy cơ bị xóa |
| T20 | Classic → Quorum target | Quorum target không nâng transfer strategy của classic source |
| T21 | Quorum at-least-once → Classic durable target | Chờ classic target confirms nhưng cần delivery mode persistent |
| T22 | Quorum source chứa transient message → classic target | Original delivery mode được giữ; durability đích có thể không đáp ứng kỳ vọng |
| T23 | Quorum at-least-once → Stream target | Đích có log/retention; source chờ target nhận, không đợi stream consumer process |
| T24 | Stream làm source, cố cấu hình DLX như classic | Không có semantics DLX source truyền thống |
| T25 | Stream retention xóa message sau khi được target xác nhận | At-least-once transfer không thay thế retention của stream |
| T26 | Một message bị reject rồi vào DLQ, `x-death` có reason `rejected` | Metadata phản ánh nguyên nhân broker dead-letter |
| T27 | Cùng event ID đến DLQ hai lần do internal retry | `x-death` không phải bộ đếm hoàn hảo cho mọi duplicate |
| T28 | Poison message từ quorum vượt delivery limit | Reason có thể `delivery_limit` theo config/version |
| T29 | Message queue TTL hết hạn | Reason `expired`; thời gian xuất hiện DLQ không phải timer chính xác |
| T30 | Overflow source safe là `reject-publish`, producer gửi quá giới hạn | Nguồn có thể NACK/reject publish mới thay vì drop-head old message |
| T31 | Spring listener ACK sau DB commit nhưng ACK mất | Source có thể redeliver; unique key ngăn nghiệp vụ trùng |
| T32 | Spring listener reject lỗi schema, quorum at-least-once | Broker giữ dead-letter tới target confirms khi prerequisites đúng |
| T33 | Spring DLQ observer AUTO ACK chỉ log | Có thể làm mất chứng cứ parking sau khi log |
| T34 | Publisher gốc nhận confirm ACK nhưng sau đó consumer reject | Publisher ACK không tự phản ánh DLX result |
| T35 | Quorum DLQ tắt lâu, source quay về normal queue drain | Source vẫn có thể bị pending dead letters chiếm dung lượng |
| T36 | Thay binding tạo thêm target mới | At-least-once transfer mới cần tính confirms của target mới được route |
| T37 | Source/vhost bị operator xóa | Không chiến lược DLX nào tự phục hồi từ việc xóa dữ liệu có chủ đích |
| T38 | DLQ có TTL ngắn và operator xử lý chậm | Message có thể hết hạn/xóa ở đích dù đã chuyển thành công |
| T39 | Quorum source thiếu `stream_queue` support trên phiên bản yêu cầu | Cần khắc phục prerequisites; không coi policy bật là đủ |
| T40 | Đổi classic source sang quorum bằng redeclare cùng tên | Queue type không đổi tại chỗ; cần migration |

### 20.1. Test quan trọng nhất: không route rồi sửa route

Trên `lab.dlg.quorum.safe`, thử:

1. Bỏ binding `dead.safe` **chỉ trong topology lab lúc tạo mới**, không đụng production.
2. Gửi/reject một event duy nhất.
3. Quan sát event chưa tới `parking.safe`; source giữ trách nhiệm nếu strategy hiệu lực.
4. Tạo binding `dead.safe`.
5. Đợi internal worker retry, kiểm tra event ID có ở target.
6. Đối chiếu source/target metrics và policy, không xem một snapshot là bằng chứng đầy đủ.

Đây là failure injection **không yêu cầu kill broker hay xóa queue**, thích hợp hơn việc cố tình làm quorum production mất đa số replica.

### 20.2. Test đồng thời hai target

Ở lab độc lập, cho một routing key từ DLX match **hai target queues**, nhưng để một target thiếu khả năng confirm. Khi source bật at-least-once, nó cần chờ confirms từ tất cả target được route. Sau khi target khôi phục, một target đã nhận trước có thể nhận thêm bản sao.

**Kết quả cần xác minh:** message ID cố định, số bản ghi tại mỗi target, effective source strategy và tình trạng pending. Không ép một bản sao duplicate luôn xuất hiện trong mọi lần thử: đó là **rủi ro có thể xảy ra**, phụ thuộc timing.

### 20.3. Kịch bản không được thử trên production

Không cố ý:

- Xóa DLX/target queue hoặc purge hàng đợi chứa dữ liệu thật.
- Hạ chiến lược source at-least-once xuống at-most-once khi đang pending.
- Đổi overflow sang drop-head để “giải phóng backlog”.
- Tắt nhiều node quorum khiến target mất majority.
- Đẩy hàng triệu message lỗi chỉ để đo memory limits.
- Chạy một DLQ consumer tự động ACK/erase chứng cứ đang điều tra.

Thay bằng **staging, synthetic events, limit nhỏ, dashboards và rollback plan**.

## 21. Bài tập thực hành có đáp án

### Bài 1 — Hai queue quorum có phải chuyển at-least-once?

Một hệ thống có:

```text
Source = quorum
Target = quorum
Dead-letter strategy = mặc định
```

**Câu hỏi:** có thể nói “message chắc chắn không mất trên đường chuyển” không?

**Đáp án:** Không. Quorum source **mặc định at-most-once dead lettering**; queue đích quorum chỉ ảnh hưởng khả năng nhận/lưu nếu message thực sự đến nó.

### Bài 2 — Thiếu một prerequisite

Source queue là quorum, policy đặt `dead-letter-strategy=at-least-once` và DLX đúng, nhưng vẫn giữ `overflow=drop-head` mặc định.

**Đáp án:** At-least-once **không có hiệu lực**, fallback về at-most-once theo tài liệu RabbitMQ. Phải đặt `overflow=reject-publish` và xác minh effective config.

### Bài 3 — Sửa binding khi source đang chờ

Source quorum safe có at-least-once, DLX tồn tại nhưng binding key sai. Consumer reject một event.

**Câu hỏi:** operator nên sửa gì trước?

**Đáp án:** Kiểm tra effective policy, DLX routing key và binding đích; **khôi phục route** để internal worker retry. Không hạ strategy về at-most-once hoặc xóa source chỉ để giảm backlog.

### Bài 4 — Target classic vs target quorum

Hai source quorum đều at-least-once; một route vào classic DLQ, một route vào quorum DLQ.

**Câu hỏi:** transfer guarantee khác nhau không?

**Đáp án:** Nếu các prerequisites và target confirms thỏa, cả hai đều có **at-least-once transfer** từ nguồn. Điều khác là **durability/replication/availability/retention của đích**, không phải chiến lược chuyển được suy từ target type.

### Bài 5 — Một đích không xác nhận

Fanout DLX route tới DLQ Audit và DLQ Recovery. Audit đã confirm, Recovery đang down.

**Câu hỏi:** source at-least-once có thể hoàn tất dead-letter chưa?

**Đáp án:** Chưa; internal worker cần confirms từ **tất cả target được route**. Việc retry có thể khiến Audit nhận duplicate, nên worker Audit phải idempotent.

### Bài 6 — Tại sao source đầy dù consumer ACK hết?

Billing consumer xử lý xong/park lỗi nên queue ready rất thấp, nhưng quorum source vẫn gần max-length và publisher bị NACK.

**Gợi ý:** pending dead letters chưa được target xác nhận vẫn chiếm nguồn. Kiểm tra DLX/target availability, internal retry logs, source resource limits và `reject-publish`, không chỉ `messages_ready`.

### Bài 7 — Persistent ở đích

Producer gửi delivery mode `1` (transient) vào quorum source. Source chuyển at-least-once tới một classic durable DLQ.

**Câu hỏi:** có thể đảm bảo message đích tồn tại qua restart chỉ vì source quorum không?

**Đáp án:** Không. Original delivery mode được giữ khi dead-letter; classic durable target vẫn cần **persistent message** nếu yêu cầu durability tương ứng.

### Bài 8 — Chuyển strategy có rủi ro gì?

Operator muốn đổi:

```text
dead-letter-strategy: at-least-once → at-most-once
```

khi có 100 message đang chờ target confirm.

**Đáp án:** Những dead letters chưa confirm có thể bị xóa khỏi source. Cần ưu tiên phục hồi target/drain hoặc có chấp thuận mất dữ liệu và quy trình đối soát chính thức.

### Bài 9 — Thay overflow

Một policy mới chỉ đổi `reject-publish` thành `drop-head` cho source đang at-least-once.

**Đáp án:** Đó là thay đổi **an toàn dữ liệu** chứ không chỉ throughput/capacity. At-least-once sẽ bị vô hiệu hóa, outstanding dead letters có rủi ro mất.

### Bài 10 — Stream có hai vai trò khác nhau

**Câu hỏi:** một RabbitMQ stream có thể làm target DLX từ quorum source không? Nó có thể tự dead-letter poison records như classic source không?

**Đáp án:** Stream có thể làm **target** khi route phù hợp; nhưng stream **không có DLX source queue semantics**. Xử lý lỗi đọc stream cần application retry/offset/checkpoint/replay và retention.

### Bài 11 — Tính dung lượng pending

Mỗi giây có 20 dead letters, target unavailable 15 phút, body trung bình 8 KiB. Bỏ qua metadata/overhead/replication.

**Câu hỏi:** nguồn có thể cần giữ khoảng bao nhiêu bodies và bytes?

**Đáp án:** 20 × (15 × 60) = **18.000 message**. Kích thước body gần đúng 18.000 × 8 KiB = **144.000 KiB (~140,6 MiB)** trước overhead. Không dùng giá trị này làm sizing cuối cùng: replication/disk/memory và publish rate biến thiên.

### Bài 12 — Phân biệt ba ACK

Một job có ba xác nhận khác nhau:

```text
P: Publisher confirm ACK của main publish
D: Internal DLX target publisher confirms
C: Consumer ACK của DLQ worker
```

**Câu hỏi:** xác nhận nào chứng minh Billing/Recovery đã xử lý nghiệp vụ xong?

**Đáp án:** Không xác nhận nào tự chứng minh nếu code chưa gắn ACK với transaction/side effect đúng. P chỉ là broker nhận ban đầu; D là target nhận dead-letter; C là delivery tại DLQ được consumer xác nhận. Cần DB/business status và idempotency.

### Bài 13 — Xử lý trùng ở DLQ

Internal worker gửi một event tới target, target nhận nhưng confirm mất. Lần thử sau target nhận lại cùng event ID.

**Đáp án:** Đây là duplicate có thể xảy ra trong at-least-once transfer. DLQ consumer phải chống trùng dựa trên `eventId` và unique business key, không chỉ dựa `x-death.count`.

### Bài 14 — Một source classic cần tin cậy hơn nhưng chưa migrate

**Câu hỏi:** có thể làm gì thay vì chỉ kỳ vọng classic internal DLX sẽ chờ target confirm?

**Đáp án:** Dùng application-managed confirmed republish + source manual ACK **sau target confirm**, hoặc transactional outbox/retry. Chấp nhận duplicate, xử lý timeout UNKNOWN, returns và idempotency; đó là kiến trúc ứng dụng, không phải native at-least-once DLX của classic.

### Bài 15 — Producer bị blocked

Source quorum at-least-once đang giữ nhiều pending; max-length limit đạt ngưỡng, `reject-publish` bắt đầu NACK publish mới.

**Câu hỏi:** có nên bỏ publisher confirms để “đẩy cho nhanh” không?

**Đáp án:** Không. Việc bỏ confirms làm producer khó biết broker đã từ chối. Nên giảm/giới hạn publish, giữ outbox pending, retry có backoff và phục hồi đích dead-letter.

### Bài 16 — Quorum delivery limit

Một poison message trên quorum queue được requeue nhiều lần và cuối cùng dead-letter với reason `delivery_limit`.

**Câu hỏi:** reason này có ý nghĩa source đang at-least-once transfer không?

**Đáp án:** Không. `delivery_limit` cho biết **nguyên nhân dead-letter**; `dead-letter-strategy` là **bảo đảm của chặng chuyển**, hai khái niệm khác nhau. Source có thể dùng at-most-once hoặc at-least-once strategy khi phù hợp.

### Bài 17 — Queue type migration

Đội vận hành muốn đổi source classic thành quorum bằng cách:

```java
channel.queueDeclare(
    "billing.jobs", true, false, false,
    Map.of("x-queue-type", "quorum"));
```

khi `billing.jobs` đã tồn tại dạng classic.

**Đáp án:** Không chuyển type tại chỗ; có thể gặp lỗi property equivalence. Cần queue mới, chuyển routing/backlog và đối soát/idempotency. **Không delete queue cũ trước khi bảo toàn dữ liệu.**

### Bài 18 — Chọn chỉ số cảnh báo

DLQ depth=0 nhưng source quorum safe giữ 5.000 pending dead letters vì thiếu binding.

**Câu hỏi:** dashboard chỉ báo DLQ depth có đủ không?

**Đáp án:** Không. Phải giám sát **source pending/resource pressure, internal forwarding errors, effective policy và route health**. DLQ rỗng có thể là thất bại chuyển, không phải tất cả job đều tốt.

## 22. Câu hỏi ôn tập nhanh

**Câu 1.** DLX là queue hay exchange?

**Đáp án:** DLX là exchange nhận dead-letter publish nội bộ; DLQ là queue đích được exchange route tới.

**Câu 2.** Classic queue có thể làm DLX source không?

**Đáp án:** Có, nhưng native dead-letter transfer theo kiểu **at-most-once**.

**Câu 3.** Quorum source có mặc định at-least-once dead lettering không?

**Đáp án:** Không. Default là `at-most-once`.

**Câu 4.** Điều kiện tối thiểu để quorum source bật at-least-once?

**Đáp án:** Source là quorum, effective strategy at-least-once, overflow reject-publish, DLX được cấu hình, broker feature support phù hợp; để chuyển xong cần route/target confirms.

**Câu 5.** Bật `at-least-once` nhưng giữ `drop-head` được không?

**Đáp án:** Không có hiệu lực như mong muốn; RabbitMQ fallback về at-most-once.

**Câu 6.** Tại sao `reject-publish` cần thiết?

**Đáp án:** Giúp source không tự loại message cũ khi đầy, để có thể giữ pending dead letters chưa confirm.

**Câu 7.** Tại sao source có thể đầy khi DLQ down?

**Đáp án:** Pending dead letters được giữ tại source và tính vào giới hạn dung lượng/resources.

**Câu 8.** Internal dead-letter worker của quorum dùng confirms của ai?

**Đáp án:** Publisher confirms nội bộ cho việc **publish lại qua DLX tới target queues**, khác publisher confirms ban đầu của ứng dụng.

**Câu 9.** Internal worker chờ một hay mọi target?

**Đáp án:** Chờ **tất cả những target được route** xác nhận theo cơ chế.

**Câu 10.** Quorum at-least-once DLX có bảo đảm target chỉ nhận một bản sao?

**Đáp án:** Không. Retry sau mất confirm có thể tạo duplicate.

**Câu 11.** Chỉ đổi target sang quorum đã đủ at-least-once transfer chưa?

**Đáp án:** Chưa. Source strategy mới quyết định cơ chế transfer.

**Câu 12.** Vì sao source quorum vẫn cần publish original message persistent cho classic target?

**Đáp án:** Delivery mode gốc được giữ khi dead-letter; classic durable target cần persistent message nếu mong durability sau restart.

**Câu 13.** Stream có hỗ trợ DLX source như classic không?

**Đáp án:** Không. Stream dùng log retention/offset và ứng dụng xử lý retry.

**Câu 14.** Stream có thể làm target của quorum DLX không?

**Đáp án:** Có thể khi routing phù hợp; sau đó stream consumer chịu trách nhiệm offset/retention.

**Câu 15.** Nếu DLX không có binding, quorum at-least-once làm gì?

**Đáp án:** Internal worker không hoàn tất transfer; source có thể giữ pending và retry.

**Câu 16.** Đổi at-least-once về at-most-once khi còn pending có rủi ro gì?

**Đáp án:** Những message chưa được target xác nhận có thể bị xóa.

**Câu 17.** `x-death.reason=delivery_limit` có cho biết transfer strategy không?

**Đáp án:** Không. Đây là nguyên nhân từ quorum poison handling, không nói at-least-once hay at-most-once ở chặng chuyển.

**Câu 18.** `basicAck` của Billing có làm event đến DLQ không?

**Đáp án:** Không. Dead-letter cần điều kiện như reject không requeue, TTL, maxlen hay delivery-limit.

**Câu 19.** Vì sao publisher confirm ACK không chứng minh dead-letter transfer?

**Đáp án:** Confirm đó xác nhận **lần publish ban đầu**; dead-letter xảy ra sau đó tại source queue.

**Câu 20.** Tại sao DLQ rỗng vẫn cần điều tra?

**Đáp án:** Message có thể đang pending tại source at-least-once, hoặc đã mất trong transfer at-most-once.

**Câu 21.** Một job đã nằm ở DLQ có nghĩa đã hoàn tất nghiệp vụ chưa?

**Đáp án:** Không. Nó đang cần xử lý/điều tra/replay, có thể chưa có business outcome.

**Câu 22.** Có thể dùng `x-death.count` làm số lần business retry duy nhất không?

**Đáp án:** Không. Nó ghi lịch sử dead-letter theo queue/reason, không đếm mọi republish/internal retry/HTTP attempt.

**Câu 23.** Tại sao cần idempotency ở DLQ?

**Đáp án:** Internal transfer retry hoặc operator replay có thể tạo duplicate và gây side effects lặp.

**Câu 24.** Giới hạn lớn nhất của việc “bật at-least-once ở mọi source” là gì?

**Đáp án:** Không có lựa chọn an toàn miễn phí: tăng resource use và có thể block source/publisher khi target không confirm; cần capacity và monitoring.

## 23. Tài liệu chính thức và phạm vi phiên bản

Các khác biệt giữa classic, quorum và stream phụ thuộc **RabbitMQ version, queue type, configuration, plugin và AMQP client**. Nội dung về at-least-once DLX, internal worker, overflow, target confirms và thay đổi policy dựa trên các tài liệu chính thức:

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): bốn nguyên nhân dead-letter, queue policies/arguments, routing, việc publish lại nội bộ và hạn chế an toàn của dead-lettering mặc định.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): at-most-once mặc định, cách bật at-least-once, yêu cầu `reject-publish`, internal dead-letter consumer, pending message và các caveats rất quan trọng khi đổi strategy.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): stream là append-only log với retention/offset; so sánh feature matrix, trong đó stream không hỗ trợ DLX source như classic queue.
- [RabbitMQ Engineering Blog — At-Least-Once Dead Lettering](https://www.rabbitmq.com/blog/2022/03/29/at-least-once-dead-lettering): nền tảng thiết kế, bảo đảm chuyển và ví dụ classic/quorum/stream target.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`/`max-length-bytes`, `drop-head`, `reject-publish` và liên hệ với dead-lettering.
- [RabbitMQ — TTL and Expiration](https://www.rabbitmq.com/docs/ttl): per-message/per-queue TTL, message expiration và giới hạn thời điểm loại message.
- [RabbitMQ — Policies and Runtime Parameters](https://www.rabbitmq.com/docs/parameters): quản lý policies, priority, thay đổi cấu hình và cách áp dụng.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK/consumer tags, publisher confirms và giới hạn từng chiều.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failures, retries, duplicate, network partitions và data safety.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, `basicGet`, `basicConsume`, `basicReject`, confirms, returns và recovery.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): manual/AUTO/NONE ACK modes, concurrency và prefetch.
- [Spring AMQP — Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): exception handling, container reject/NACK và policy lỗi.

### 23.1. Các câu hỏi phải kiểm tra lại khi nâng phiên bản

| Câu hỏi | Hướng xác minh |
|---|---|
| Quorum source có at-least-once DLX không? | Broker version và effective `dead-letter-strategy` |
| `stream_queue` feature flag có sẵn không? | Feature flags của cluster ở phiên bản đang vận hành |
| Overflow của source là gì? | Queue arguments + effective policies |
| Nhiều target queue có thể không xác nhận? | DLX bindings, target health, target overflow |
| Internal worker dùng prefetch nào? | Quorum queues docs cho version hiện tại + advanced broker config |
| Target classic có đủ durability không? | Durable declaration và original message delivery mode |
| Stream target được route và retention thế nào? | Stream configuration/offsets/retention docs |
| Đổi strategy có thể mất pending không? | Quorum queues caveats, snapshot pending và change review |
| Spring listener thực tế dùng ACK mode gì? | `@RabbitListener` container factory đang chạy |
| Event đã vào DLQ được phục hồi ra sao? | Application retry/outbox/idempotency, không chỉ broker config |

**Không diễn giải các ví dụ trên là đã được biên dịch hoặc chạy live trong môi trường người học.** Chúng là mã học tập và kế hoạch thực hành; cần thực hiện trên broker/version đã chọn, kiểm chứng logs/metrics và schema trước khi đem vào production.

## 24. Tổng kết

**Khác biệt bảo đảm dead lettering giữa các loại queue nằm chủ yếu ở _queue nguồn_ và _dead-letter strategy_, không phải chỉ ở tên loại queue đích.** Classic source hỗ trợ dead-letter nhưng chuyển nội bộ theo **at-most-once**. Quorum source **mặc định cũng at-most-once**, dù có replication; khi đủ điều kiện và chủ động bật `dead-letter-strategy=at-least-once` cùng `overflow=reject-publish`, RabbitMQ có thể **giữ dead letters tại source cho đến khi tất cả target queues đã xác nhận**, rồi mới hoàn tất chặng chuyển.

Điều đó đánh đổi rủi ro **mất message ở at-most-once** lấy rủi ro **pending backlog, source đầy, publisher bị reject và duplicate ở at-least-once**. Chuyển strategy về at-most-once hoặc đổi overflow sang `drop-head` khi còn message chờ xác nhận có thể **xóa outstanding dead letters**, vì vậy phải được đánh giá như một thay đổi ảnh hưởng đến an toàn dữ liệu.

Một **classic/quorum/stream target** có semantics lưu/đọc/retention riêng. Quorum target không tự nâng chặng chuyển của classic source; stream có thể làm target nhưng không làm DLX source theo cơ chế queue thông thường. Khi message từ quorum source được dead-letter tới classic target, **original delivery mode vẫn quan trọng** để bảo đảm durability sau khi message tới đích.

Với RabbitMQ Java Client hoặc Spring AMQP, hệ thống cần phối hợp **publisher confirms, queue routing, manual consumer ACK sau commit, idempotency, retry có giới hạn, target availability, source resource monitoring và runbook DLQ**. Mục tiêu cuối cùng không chỉ là thấy message xuất hiện trong một queue lỗi, mà là **biết được ranh giới nào đã được xác nhận, phát hiện các công việc chưa hoàn tất và khôi phục chúng một cách có kiểm soát, không tạo tác dụng phụ trùng**.
