# Thông điệp không định tuyến được tại DLX và rủi ro thất lạc

Giả sử một đơn hàng được giao cho consumer nhưng xử lý thất bại. Ứng dụng gọi `basic.nack(deliveryTag, false, false)` với kỳ vọng RabbitMQ sẽ đưa message vào **dead-letter queue (DLQ)** để điều tra. Queue chính giảm từ 10 xuống 9 message; DLQ vẫn bằng 0. Consumer đã NACK thành công, publisher từng nhận confirm ACK, broker không báo lỗi rõ ràng cho producer. **Message đã đi đâu?**

Câu trả lời có thể nằm ở **dead-letter exchange (DLX)**: DLX không tồn tại, routing key không khớp binding, không có queue đích, hoặc queue đích không thể tiếp nhận message. Việc message rời queue nguồn **không tự chứng minh nó đã được lưu ở DLQ**. Đặc biệt, đường dead-letter mặc định của RabbitMQ có thể làm message **mất hẳn** khi chuyển tiếp thất bại, trong khi **quorum queue được cấu hình at-least-once dead-lettering** có cơ chế giữ lại message ở nguồn cho tới khi đích xác nhận.

Bài thuộc chương **TTL và dead lettering** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Ngoài việc xây hệ thống nhắn tin bất đồng bộ bằng exchange, queue, binding và Java/Spring AMQP, chúng ta sẽ kết nối chủ đề với publisher confirms, consumer acknowledgements, retry, quorum queue, flow control, bảo mật và vận hành cluster. Trọng tâm là **phát hiện, phòng ngừa và khôi phục message không định tuyến được tại DLX**, không chỉ hướng dẫn cách khai báo DLQ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Trình bày chính xác **message dead-letter được republish qua exchange** chứ không “tự chuyển thẳng” từ một queue sang DLQ.
2. Phân biệt **không có DLX**, **DLX tồn tại nhưng không có binding khớp**, **queue đích không khả dụng**, **queue đích từ chối message** và **message bị xóa vì chính sách**.
3. Giải thích việc RabbitMQ chọn **dead-letter routing key**: dùng khóa cấu hình tại queue nguồn hoặc sử dụng routing key ban đầu khi không cấu hình.
4. Phân biệt **publisher confirm của producer gửi message gốc** với **publisher confirms nội bộ khi dead-lettering**.
5. Hiểu **at-most-once** mặc định và **at-least-once dead-lettering trên source quorum queue**: phạm vi bảo đảm, yêu cầu cấu hình, giới hạn và nguy cơ duplicate.
6. Thiết kế topology/policy với DLX–DLQ, kiểm thử cả trường hợp binding bị mất và target thiếu quorum.
7. Viết ví dụ RabbitMQ Java Client và Spring AMQP tạo/quan sát các trường hợp route thất bại.
8. Sử dụng `x-death`, queue metrics, broker log, runbook và nguồn replay/outbox để điều tra message đã rời queue nguồn mà không thấy ở DLQ.

## 2. Luồng dead-letter diễn ra như thế nào?

Một message có thể bị dead-letter khỏi queue nguồn khi consumer reject với `requeue=false`, khi message TTL hết hạn, khi message bị loại theo queue length limit hoặc khi quorum queue đạt delivery limit theo semantics tương ứng. RabbitMQ **republish** message đó tới **DLX** được cấu hình cho queue nguồn; DLX lại dùng exchange type, routing key và bindings để tìm queue đích.

```mermaid
flowchart LR
    P["Producer"] --> EX["orders.events"]
    EX -->|"orders.created"| SOURCE[("orders.work / source queue")]
    SOURCE -->|"TTL expired / reject / maxlen / delivery limit"| DLX["orders.dlx / direct exchange"]
    DLX -->|"orders.failed"| TARGET[("orders.dead / DLQ")]
    DLX -.->|"Không route được"| DROP["At-most-once: rủi ro discard"]
    SOURCE -.->|"Source quorum + at-least-once"| HOLD["Giữ dead-letter pending, thử lại"]
    HOLD -.-> DLX
```

**DLX vẫn là một exchange RabbitMQ thông thường**: có thể là `direct`, `topic`, `fanout` hoặc exchange type khác được hỗ trợ. DLQ chỉ là **một queue đích**, không phải thuộc tính tự nhiên của DLX. Một DLX có thể route tới **nhiều queue**, một queue, hoặc **không queue nào**.

### Những ranh giới trách nhiệm

| Giai đoạn | Thành phần chịu trách nhiệm | Bằng chứng chính | Điều chưa chắc |
| --- | --- | --- | --- |
| Producer phát message ban đầu | Ứng dụng publisher | Publish attempt, publisher confirms | Consumer đã xử lý |
| Exchange chính route vào nguồn | Broker routing | Binding, queue nguồn | Message sẽ được giữ mãi |
| Queue quyết định dead-letter | Queue nguồn | Reject/expiry/limit, `x-death` nếu message được chuyển | DLQ đã nhận thành công |
| DLX tìm queue đích | Exchange type + bindings | Topology và routing key | Có một binding đúng |
| Queue đích tiếp nhận | Target queue/storage | Target queue ingress/confirm nội bộ nếu dùng | Business đã xử lý |
| Replay/điều tra | Ứng dụng quản trị/consumer | Event ID, processed events, outbox | Không tạo duplicate |

Một publisher confirm ACK của message gốc **không bảo chứng** việc dead-letter xảy ra trong tương lai. Consumer NACK với `requeue=false` cũng **không phải một phiếu bảo đảm rằng DLQ nhận thành công**.

## 3. Vì sao DLX không định tuyến được?

Ví dụ cụ thể:

```text
Exchange chính:    orders.events  (topic)
Queue nguồn:       orders.work

Queue nguồn có policy:
  dead-letter-exchange    = orders.dlx
  dead-letter-routing-key = orders.failed

DLX:              orders.dlx  (direct)
Queue đích:       orders.dead
Binding hiện tại: orders.dlx --[order.failed]--> orders.dead

Khi reject message:
  dead-letter routing key là "orders.failed"
  nhưng binding lại là "order.failed"
  => KHÔNG CÓ QUEUE ĐÍCH KHỚP.
```

Chỉ một ký tự khác nhau ở routing key đã làm đường dead-letter không đưa message đến `orders.dead`. Với **direct exchange**, routing key phải trùng chính xác. Với **topic exchange**, cần hiểu wildcard `*` và `#`; với **fanout exchange**, routing key thường không dùng để chọn queue đích.

### Bảng các nguyên nhân dễ gặp

| Nguyên nhân | Broker có thể làm gì? | Cách nhận diện | Khắc phục |
| --- | --- | --- | --- |
| **DLX chưa được tạo** | Dead-letter mặc định có thể discard message | Tên DLX trong policy nhưng `list_exchanges` không có | Provision DLX trước khi message bị reject/expire |
| **DLX tồn tại nhưng không có binding phù hợp** | Message unroutable tại DLX | So sánh dead-letter key với toàn bộ bindings | Thêm/sửa binding, kiểm tra queue đích |
| **Sai exchange type** | Key dự kiến không khớp routing semantics | Direct/topic/fanout khác contract | Sửa topology theo exchange type thực |
| **Không đặt `dead-letter-routing-key`** | Broker dùng khóa gốc của message | Policy không có key; binding chỉ nhận `failed` | Dùng key mặc định đúng hoặc đặt explicit DLX key |
| **Source/target nhầm vhost** | DLX không thể route qua vhost khác trực tiếp | Exchange và queue nằm khác vhost | Đặt topology trong đúng vhost hoặc bridge có hợp đồng riêng |
| **Queue đích bị xóa** | Binding không còn đích phù hợp | `list_queues` và `list_bindings` | Provision queue target trước traffic |
| **Queue đích quorum mất đa số** | Có route về mặt topology nhưng target không xác nhận nhận | Quorum health, logs dead-letter forwarding | Khôi phục majority, dùng at-least-once nếu dữ liệu quan trọng |
| **Target đạt giới hạn và reject publish** | Target không nhận message | Queue policy, overflow, broker logs | Giải tỏa capacity, điều chỉnh retention/limits |
| **DLX route tới một queue khác ngoài ý muốn** | Không có “NO_ROUTE”, nhưng đúng DLQ lại trống | Kiểm tra mọi bindings, alternate exchange | Kiểm thử contract đích, không chỉ số lượng queue route |
| **Dead-letter cycle** | Message có thể quay về queue nguồn; RabbitMQ có thể ngắt vòng lặp | `x-death`, topology thành vòng | Sửa đường retry, hạn chế số lần thử |

**Unroutable** (không có queue đích) và **unavailable/rejected target** (có route nhưng queue không chấp nhận) là hai loại lỗi khác nhau. Cả hai đều quan trọng đối với an toàn dead-letter, nhưng cách điều tra và sửa không giống nhau.

## 4. RabbitMQ chọn dead-letter routing key nào?

Queue nguồn có thể cấu hình:

- `dead-letter-exchange` trong policy hoặc `x-dead-letter-exchange` khi khai báo queue.
- `dead-letter-routing-key` trong policy hoặc `x-dead-letter-routing-key` khi khai báo.

**Nếu có dead-letter routing key tường minh**, RabbitMQ dùng key này để republish message sang DLX. **Nếu không có**, RabbitMQ sử dụng routing key ban đầu của message (và có thể các routing key gốc khác liên quan tới phân phối theo thuộc tính `CC/BCC` của AMQP 0-9-1).

| Message vào queue với key | Cấu hình dead-letter key | Key dùng khi đến DLX |
| --- | --- | --- |
| `orders.created` | `orders.failed` | `orders.failed` |
| `orders.created` | Không có | `orders.created` |
| `payments.failed` | `errors.any` | `errors.any` |
| `inventory.reserved` | Không có | `inventory.reserved` |

Ví dụ một DLX direct chỉ có binding `errors.any`. Nếu queue nguồn không cấu hình dead-letter routing key mà message gốc dùng `orders.created`, DLX **không định tuyến vào queue errors** dù tên DLX, queue và connection đều hợp lệ.

### Không suy key từ `messageId` hay `x-death`

Đừng viết code giả định DLX tự đổi routing key thành `failed`, `retry` hay tên queue đích. Tên routing key phải được xác định bởi **topology/policy**. `x-death` cho biết lịch sử dead-letter, không phải lệnh định tuyến mới. `messageId`/`eventId` phục vụ theo dõi và idempotency; chúng không tự được dùng làm key trừ khi chính ứng dụng gửi như vậy.

### Nếu DLX có alternate exchange?

Một DLX về bản chất là exchange; topology có thể sử dụng **alternate exchange** để cung cấp đường dự phòng cho các message unroutable. Tuy nhiên:

- Phải chứng minh tuyến dự phòng thực sự đi đến queue hợp lệ.
- Đường dự phòng có thể không phải DLQ nghiệp vụ cần điều tra.
- Không có bằng chứng **queue đích kỳ vọng** đã nhận chỉ vì message có thể được route qua alternate exchange.
- Mọi thay đổi exchange/binding/alternate route cần được kiểm thử trên phiên bản RabbitMQ đang chạy.

Đặt một DLX mặc định có đường dự phòng có thể giảm nguy cơ discard do thiếu binding, nhưng **không thay thế** phân quyền, confirms, retention và đối soát nguồn–đích.

## 5. Không có DLX và DLX không có queue đích: khác nhau

Hai tình huống dẫn tới kết quả tương tự ở chế độ dead-letter mặc định, nhưng khác nguyên nhân:

**A. Queue nguồn không được cấu hình DLX.** Khi message bị loại do TTL/reject/limit, không có đường dead-letter; message có thể bị discard theo semantics. Việc bật publisher confirm cho lần publish gốc không thay đổi điều này.

**B. Queue nguồn có DLX nhưng DLX không route được.** RabbitMQ republish nội bộ tới exchange nhưng không có queue nhận. Với đường mặc định at-most-once, source message có thể bị loại trong khi không có bản nào ở DLQ.

```mermaid
flowchart TD
    REASON["Message expired hoặc nack(requeue=false)"] --> HAS{"Source có dead-letter-exchange?"}
    HAS -->|"Không"| LOST["Discard theo semantics queue"]
    HAS -->|"Có"| EXISTS{"Exchange có tồn tại?"}
    EXISTS -->|"Không"| DEFAULT["At-most-once: nguy cơ mất"]
    EXISTS -->|"Có"| ROUTE{"DLX route tới queue nào?"}
    ROUTE -->|"Không queue"| DEFAULT
    ROUTE -->|"Có queue"| TARGET{"Target nhận bền vững?"}
    TARGET -->|"Có"| DEAD["Đến DLQ/target"]
    TARGET -->|"Không"| DEFAULT
    HAS -.->|"Source quorum với strategy at-least-once hợp lệ"| SAFE["Internal consumer giữ và retry"]
    SAFE -.-> EXISTS
```

Sơ đồ trên minh họa **mặc định at-most-once** ở các nhánh mất và **lựa chọn an toàn hơn trên source quorum**. Không coi việc producer gửi `mandatory=true` ở publish gốc là điều kiện điều khiển lần republish nội bộ về DLX.

## 6. Thứ tự quan trọng: producer ACK, consumer NACK, DLX routing

Đây là một kịch bản dễ đánh lừa hệ thống giám sát:

```mermaid
sequenceDiagram
    participant P as Producer
    participant R as RabbitMQ
    participant Q as Queue nguồn
    participant C as Consumer
    participant X as DLX direct
    participant D as DLQ
    P->>R: basic.publish(M, mandatory=true)
    R->>Q: Route tới orders.work
    R-->>P: Publisher confirm ACK
    Q->>C: basic.deliver(M)
    C-->>Q: basic.nack(tag, multiple=false, requeue=false)
    Q->>X: Internal dead-letter publish key=orders.failed
    Note over X,D: Binding chỉ có order.failed
    X--xD: Không có queue đích khớp
    Note over P,C: Publisher ACK và consumer NACK đều không xác nhận DLQ nhận
```

### Ba tín hiệu không thể thay thế nhau

| Tín hiệu | Chiều | Phạm vi xác nhận |
| --- | --- | --- |
| **Publisher confirm ACK** | RabbitMQ → producer | Lần publish gốc đã được broker xác nhận theo queue semantics |
| **Consumer NACK, requeue=false** | Consumer → RabbitMQ | Consumer từ chối một delivery; yêu cầu queue xử lý theo reject/dead-letter |
| **Internal DLX publisher confirm** | Broker target → dead-letter worker nội bộ | Chỉ có trong chiến lược dead-letter an toàn thích hợp; hỗ trợ xác nhận chuyển tới target |

**Không có một `basic.return` tự động gửi ngược về publisher gốc chỉ vì một message sau đó trở thành unroutable tại DLX.** `basic.return` trong lần gửi gốc (khi `mandatory=true`) liên quan tới **routing ban đầu**. Việc dead-letter có thể xảy ra hàng giờ hoặc hàng ngày sau đó, khi producer đã đóng connection.

### Vì sao không chỉ dựa vào số `messages_ready`?

Khi một message không vào được DLQ, queue nguồn có thể đã giảm vì message bị discard; target không tăng. Nhưng nếu DLQ có consumer tự động ACK nhanh, target cũng có thể giảm về 0 mặc dù message đã vào thành công. Muốn chứng minh mất, cần **đối soát event ID và business outcome**, kết hợp DLX binding, broker metrics/logs và các nguồn replay.

## 7. At-most-once dead-lettering: mặc định có cửa sổ mất dữ liệu

Theo [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx), dead-letter mặc định republish từ queue nguồn **không bật publisher confirms nội bộ**. Message bị loại khỏi queue nguồn sau bước chuyển tiếp mà **không chờ target xác nhận đã lưu**.

### Ví dụ những lỗi làm mất

1. `dead-letter-exchange` được tham chiếu nhưng chưa tồn tại đúng lúc message bị dead-letter.
2. DLX direct hoặc topic có binding sai, nên không có queue đích.
3. Target classic queue nằm trên node đang down.
4. Target quorum queue mất majority nên không nhận được.
5. Target queue đầy và cấu hình overflow từ chối publish.
6. Network partition hoặc sự cố cluster làm chuyển tiếp thất bại.

**Default at-most-once DLX không phải một transaction hai queue.** Nó ưu tiên không giữ mãi dead-letter ở nguồn để hạn chế tài nguyên, nhưng đánh đổi nguy cơ mất message nếu đích không nhận.

### Một bảng bằng chứng sau sự cố

| Kết quả quan sát | Kết luận có thể đưa ra | Điều phải kiểm tra thêm |
| --- | --- | --- |
| Producer nhận confirm ACK | Publish gốc được broker xác nhận | Route/expiry/reject/DLX sau đó |
| Consumer NACK không requeue | Delivery bị từ chối theo yêu cầu | Message có được target nhận hay không |
| Source ready/unacked giảm | Message không còn ở trạng thái đo đó | Có bị discard, dead-letter, ACK, purge, consume không |
| DLQ depth bằng 0 | Không có message sẵn chờ trong DLQ ở thời điểm đo | DLQ consumer, TTL, purge, sai DLX binding |
| Broker báo không forward dead letters | Có vấn đề chuyển tiếp tới DLX/target | Source strategy, majority, queue capacity |
| Outbox còn event ID | Có khả năng xây dựng cơ chế replay | Event đã được xử lý chưa; business deadline còn hợp lệ? |

**Nói “RabbitMQ đã làm mất một message” phải dựa vào chứng cứ**, không chỉ hai con số queue depth.

## 8. Quorum at-least-once dead-lettering thay đổi điều gì?

**Quorum queue nguồn** có cơ chế **at-least-once dead-lettering** cho phép broker giữ các message đã dead-letter trong nguồn tới khi **internal dead-letter consumer** republish vào target queue(s) và quan sát publisher confirms tương ứng.

```mermaid
sequenceDiagram
    participant S as Source quorum queue
    participant W as Internal DL worker
    participant X as DLX
    participant T as Target DLQ
    S->>W: Dead-letter M, giữ M ở nguồn
    W->>X: Publish M tới DLX
    X-->>W: Không có binding hoặc target unavailable
    Note over S,W: M chưa được xóa khỏi source
    W->>W: Retry có kiểm soát theo broker
    Note over X: Operator sửa binding
    W->>X: Republish M
    X->>T: Route vào DLQ
    T-->>W: Internal publisher confirm
    W-->>S: Xác nhận chuyển thành công
    Note over S: M có thể được giải phóng khỏi nguồn
```

Tài liệu chính thức nêu rõ một số trường hợp khiến dead-letter chưa được gỡ khỏi nguồn:

- DLX được cấu hình **không tồn tại**.
- Message **không route được đến bất kỳ queue nào**.
- Một trong các target queue **không confirm**: target thiếu quorum, không khả dụng hoặc từ chối publish vì length limit.

Broker sẽ thử lại định kỳ; message có thể xuất hiện **trùng ở target** nếu một lần forward có kết quả không rõ, hoặc có nhiều target và chỉ một target chưa xác nhận. **At-least-once không có nghĩa exactly-once delivery.** Tham khảo [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

### Điều kiện bật chiến lược at-least-once

| Điều kiện | Giá trị/thực hành | Tại sao |
| --- | --- | --- |
| **Loại queue nguồn** | `quorum` | Tính năng at-least-once dead-letter gắn với source quorum queue |
| **DLX** | `dead-letter-exchange` hợp lệ | Có đường republish nội bộ |
| **Chiến lược** | `dead-letter-strategy=at-least-once` | Yêu cầu giữ nguồn và đợi confirms |
| **Overflow** | `overflow=reject-publish` | Không tương thích với `drop-head` |
| **Feature/release** | Xác minh hỗ trợ theo RabbitMQ version; các release cũ có yêu cầu feature flag | Không mặc định mọi cluster có cùng điều kiện |
| **Target** | Exchange/bindings/queues rõ ràng; capacity và majority đủ | Không giữ dead-letter pending vô thời hạn |
| **Observability** | Pending dead-letters, source limits, target availability, logs | Phát hiện retry bị kẹt |

Ví dụ policy **lab** cho một quorum queue có tên `orders.work.quorum`:

```bash
rabbitmqctl set_policy -p / orders_safe_dlx \
  '^orders\.work\.quorum$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --apply-to quorum_queues
```

Đây chỉ là policy mẫu: **không tạo exchange/queue/binding**, không đổi queue classic thành quorum và không tự kiểm chứng target đủ sức nhận. Phải provision topology trước và theo dõi chính xác policy có áp dụng hay bị `x-arguments` của queue ghi đè.

### Đánh đổi quan trọng của at-least-once

- Những message đã dead-letter nhưng chưa forward xong **vẫn chiếm tài nguyên source quorum queue**.
- Khi DLX hỏng lâu, queue nguồn có thể tăng đến limit và **từ chối publisher mới** (đổi một lỗi mất DLQ thành một sự cố backpressure có thể quan sát).
- Internal dead-letter consumer dùng memory/CPU, và có prefetch giới hạn; không coi đây là một kênh chuyển tiếp miễn phí.
- Nếu DLX route tới nhiều targets, một target chưa confirm có thể khiến toàn message tiếp tục pending và việc retry tạo duplicate ở targets đã nhận.
- Đổi `dead-letter-strategy` từ at-least-once về at-most-once, hoặc đổi overflow từ `reject-publish` sang `drop-head`, có thể **xóa những dead-letter pending chưa confirm**. Không làm như vậy trên production nếu chưa đánh giá và có kế hoạch khôi phục.
- Trạng thái đã được broker giữ an toàn hơn **không giải quyết khả năng mất dữ liệu trước lần publish gốc** hoặc consumer ACK trước business commit.

## 9. Chọn chiến lược theo độ quan trọng của message

| Trường hợp | Chiến lược cân nhắc | Điều kiện bổ sung |
| --- | --- | --- |
| Log/telemetry có thể mất một tỷ lệ nhỏ | At-most-once DLX hoặc không cần DLX theo hợp đồng | Nói rõ retention và mức chấp nhận mất |
| Event thanh toán/đối soát không được bỏ qua | Quorum source + at-least-once DLX khi môi trường hỗ trợ | Outbox/replay, consumer idempotent, metrics, DLQ durability |
| Retry message lỗi tạm thời | Delay/retry thiết kế có giới hạn | Không tạo dead-letter cycle vô hạn |
| Poison message không thể parse | Quarantine queue được bảo vệ | Giữ metadata an toàn, phân quyền, manual replay |
| DLX có nhiều target đích | Thận trọng với at-least-once retry gây trùng | Idempotency ở từng subscriber/target |
| Cluster đang thiếu memory/disk | Không bật bừa at-least-once chỉ để “cứu mọi message” | Capacity planning, tài nguyên, limits, cảnh báo |

**At-least-once dead-lettering không thay thế source of truth của business event.** Nếu hệ thống không thể chấp nhận mất một `order.created`, producer phải giữ ý định publish trong outbox, consumer phải ACK sau commit và có nguồn replay khi đường queue/cluster gặp lỗi hoặc bị cấu hình sai.

## 10. Provision DLX và DLQ bằng policy, không chỉ bằng tên

Một topology đơn giản, dễ kiểm thử:

```text
orders.events (topic)
  -- orders.created --> orders.work [source queue]

orders.work:
  dead-letter-exchange    = orders.dlx
  dead-letter-routing-key = orders.failed

orders.dlx (direct)
  -- orders.failed --> orders.dead [target DLQ]
```

Để triển khai:

1. Tạo đúng vhost và các quyền cho tài khoản provision/deploy.
2. Khai báo exchange `orders.events`, DLX `orders.dlx` với loại exchange đúng.
3. Tạo queue nguồn `orders.work` và target `orders.dead` với loại, durability và giới hạn phù hợp.
4. Bind queue nguồn theo `orders.created`, queue target theo `orders.failed`.
5. Áp policy DLX cho **source queue** (không đặt policy vào target rồi chờ nguồn chuyển).
6. **Đọc lại topology thực tế**: queue arguments, effective policy, exchange list, binding list.
7. Thử một synthetic message bị reject; xác minh `eventId` và `x-death` **ở DLQ**, không chỉ queue nguồn giảm.

### Chính sách cho classic hoặc quorum source

Ví dụ policy để minh họa cơ chế **dead-letter mặc định**, không bật at-least-once:

```bash
rabbitmqctl set_policy -p / orders_dlx \
  '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}' \
  --apply-to queues
```

**Policy không tự tạo DLX và DLQ.** Trong môi trường production, quản lý topology bằng code IaC/operator/provisioning riêng và áp policy theo thứ tự deployment đúng. Nếu queue nguồn đã khai báo `x-dead-letter-exchange` hoặc `x-dead-letter-routing-key`, các arguments tường minh có thể **ghi đè policy tương ứng**, khiến thay policy không có tác dụng như tưởng.

### Permissions phải được xét trước

Đối với queue dùng DLX, RabbitMQ kiểm tra các quyền tương ứng tại thời điểm khai báo queue; người khai báo queue cần quyền cấu hình queue, quyền đọc queue nguồn và quyền ghi vào DLX theo hợp đồng. Khi triển khai:

- Không dùng tài khoản admin rộng quyền cho service chỉ để tránh lỗi.
- Tạo/kiểm tra permission regex cho source queue và DLX bằng tài khoản provision phù hợp.
- Không lộ user/password trong lesson code hoặc logs.
- Xác minh target exchange nằm **cùng virtual host** với source queue; RabbitMQ không tự dead-letter qua vhost khác.
- Khi thay đổi permission hoặc topology, thử luồng **gửi–reject–đến DLQ** như một bài kiểm thử triển khai.

Lỗi permission lúc khai báo/đăng ký topology và lỗi **không route được lúc message bị dead-letter** là hai thời điểm khác nhau. Không cố sửa lỗi thiếu binding bằng cách nâng mọi quyền lên `.*`.

## 11. Java Client: minh họa DLX không có binding khớp

Chương trình lab sau cố ý tạo **một binding sai** để minh họa message từ nguồn classic queue không đến DLQ ở chế độ dead-letter mặc định. Sau đó chương trình bổ sung binding đúng và thử một message thứ hai. Nó dùng queue/exchange có hậu tố ngẫu nhiên để giảm nguy cơ đụng topology lab cũ.

Điều kiện: RabbitMQ Java Client, broker AMQP 0-9-1 ở `localhost`, tài khoản có quyền tạo exchange/queue/binding và **vhost lab** được phép. Không chạy ví dụ này trên broker chứa dữ liệu production.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public final class UnroutableDeadLetterLab {
    private static void sendAndReject(
            Channel ch, String sourceQueue, String eventId) throws Exception {

        byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                .getBytes(StandardCharsets.UTF_8);

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2)
                .build();

        ch.basicPublish("", sourceQueue, true, props, body);
        ch.waitForConfirmsOrDie(5_000L);

        // Lab không có consumer; chủ động lấy message để NACK.
        GetResponse received = ch.basicGet(sourceQueue, false);
        if (received == null) {
            throw new IllegalStateException("Source queue unexpectedly empty");
        }

        ch.basicNack(
                received.getEnvelope().getDeliveryTag(),
                false,  // chỉ NACK một delivery
                false); // không requeue => dead-letter

        System.out.println("NACKED source eventId=" + eventId);
    }

    private static GetResponse pollDeadQueue(
            Channel ch, String deadQueue) throws Exception {
        for (int i = 0; i < 15; i++) {
            GetResponse response = ch.basicGet(deadQueue, false);
            if (response != null) {
                return response;
            }
            Thread.sleep(200L);
        }
        return null;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        String suffix = UUID.randomUUID().toString().substring(0, 8);
        String source = "dlx.lab.source." + suffix;
        String deadQueue = "dlx.lab.dead." + suffix;
        String dlx = "dlx.lab.exchange." + suffix;

        try (Connection connection = factory.newConnection();
             Channel ch = connection.createChannel()) {

            ch.exchangeDeclare(dlx, BuiltinExchangeType.DIRECT, true);
            ch.queueDeclare(deadQueue, true, false, false, null);

            // CỐ Ý SAI binding:
            ch.queueBind(deadQueue, dlx, "orders.faild");

            Map<String, Object> argsMap = new HashMap<>();
            argsMap.put("x-queue-type", "classic");
            argsMap.put("x-dead-letter-exchange", dlx);
            argsMap.put("x-dead-letter-routing-key", "orders.failed");
            ch.queueDeclare(source, true, false, false, argsMap);
            ch.confirmSelect();

            sendAndReject(ch, source, "evt-dlx-missing-route");
            GetResponse missing = pollDeadQueue(ch, deadQueue);
            System.out.println(
                    "First message observed in DLQ? " + (missing != null));

            if (missing != null) {
                // Nếu có dữ liệu bất ngờ, không nuốt delivery lab.
                ch.basicAck(
                        missing.getEnvelope().getDeliveryTag(), false);
            }

            // BỔ SUNG binding đúng; message ĐẦU đã mất trong
            // at-most-once không tự động quay về.
            ch.queueBind(deadQueue, dlx, "orders.failed");
            sendAndReject(ch, source, "evt-dlx-correct-route");

            GetResponse routed = pollDeadQueue(ch, deadQueue);
            if (routed != null) {
                System.out.println(
                        "DLQ messageId=" + routed.getProps().getMessageId());
                System.out.println(
                        "x-death=" + routed.getProps().getHeaders()
                                .get("x-death"));
                ch.basicAck(
                        routed.getEnvelope().getDeliveryTag(), false);
            } else {
                System.out.println(
                        "No DLQ message observed; inspect topology/logs");
            }

            // Lab-only cleanup; KHÔNG làm điều này với production.
            ch.queueDelete(source);
            ch.queueDelete(deadQueue);
            ch.exchangeDelete(dlx);
        }
    }
}
```

### Kết quả mong đợi

| Lượt thử | Dead-letter routing key | DLX binding | Kết quả theo topology |
| --- | --- | --- | --- |
| Lượt 1 | `orders.failed` | Chỉ có `orders.faild` | **Không khớp**; với source classic/default at-most-once, có nguy cơ message bị discard |
| Lượt 2 | `orders.failed` | Có thêm `orders.failed` | Có route tới `dlx.lab.dead.*`; quan sát `messageId` và `x-death` |

**Quan trọng về kết quả thử:** chương trình không đọc được một message từ DLQ trong 3 giây **không tự chứng minh message đã mất vĩnh viễn**, nếu không biết chắc topology, thời điểm queue xử lý và các yếu tố khác. Nhưng trong lượt 1, ta đã **chủ động thiết lập lỗi định tuyến** và dùng source classic mặc định at-most-once để minh họa cửa sổ mất.

### Vì sao dùng publisher confirm cho lần publish gốc?

`waitForConfirmsOrDie` giúp xác nhận rằng lần gửi vào **source queue** đã được broker xử lý. Nó không xác nhận lần broker chuyển message tới DLX sau `basicNack`. Nếu một message bị discard trong luồng dead-letter mặc định, publisher gốc không nhận thêm một NACK mới cho publish đã được confirm trước đó.

### Những giới hạn của ví dụ

- Đây là **test topology** chứ không phải logic consumer nghiệp vụ; `basicGet` được dùng trong lab và không nên dùng để rút message production chỉ để kiểm tra.
- Code không triển khai transactional outbox, late confirms, nguồn replay, consumer idempotency hoặc xử lý exception đầy đủ.
- Chưa so sánh với **quorum at-least-once**. Muốn kiểm thử chế độ ấy, tạo queue nguồn **mới** kiểu quorum cùng policy/arguments hợp lệ, không redeclare classic queue hiện tại.
- Đường cleanup sau test xóa đúng các topology có hậu tố ngẫu nhiên do chương trình tạo ra; khi có ngoại lệ giữa chừng, cần quy trình dọn tài nguyên lab còn sót.
- Không dựa trên thời gian `Thread.sleep` như một đảm bảo dead-letter delivery chính xác; poll có thể không thấy một target đang chậm.

## 12. Java Client: kiểm tra DLX tồn tại và binding được khai báo

Một ứng dụng có thể chạy **preflight topology** trước khi mở consumer traffic. Java Client hỗ trợ **passive declare** để xác minh exchange/queue có tồn tại, nhưng **passive declare không chứng minh binding đúng**.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class DlxExistenceCheck {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection()) {
            // Dùng channel riêng cho từng passive declare.
            // Khi entity không tồn tại, broker có thể đóng channel đó.
            try (Channel exChannel = connection.createChannel()) {
                exChannel.exchangeDeclarePassive("orders.dlx");
            }
            try (Channel qChannel = connection.createChannel()) {
                qChannel.queueDeclarePassive("orders.dead");
            }
        }
    }
}
```

Đoạn code sẽ báo exception nếu exchange/queue không tồn tại. **Đây không phải kiểm tra đầy đủ:** vẫn cần xác minh exchange type, routing key, **binding và khả năng queue đích nhận**, tốt nhất bằng một synthetic end-to-end dead-letter test trên môi trường được phép.

### Kiểm tra binding qua CLI hoặc API

```bash
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_queues -p / name type durable arguments
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
```

Nếu `orders.dlx` là direct exchange, hãy kiểm tra **binding cụ thể `orders.failed` dẫn tới `orders.dead`**. Một binding `orders.created` trên cùng DLX không giúp gì cho message được dead-letter với key `orders.failed`.

## 13. Spring AMQP: provision DLX và thực hiện phép thử

Ví dụ Spring dùng queue/exchange tên riêng `dlx.spring.*`. Đó là một **topology lab độc lập** với mã Java Client ở mục 11. Spring `QueueBuilder` giúp khai báo trực quan, nhưng hardcoded queue arguments vẫn có rủi ro khi thay đổi trên queue đang tồn tại.

### 13.1. Spring topology beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DlxSpringLabTopology {
    @Bean
    DirectExchange dlxLabDirectExchange() {
        return new DirectExchange("dlx.spring.dead", true, false);
    }

    @Bean
    Queue dlxLabSource() {
        return QueueBuilder.durable("dlx.spring.source")
                .deadLetterExchange("dlx.spring.dead")
                .deadLetterRoutingKey("orders.failed")
                .build();
    }

    @Bean
    Queue dlxLabTarget() {
        return QueueBuilder.durable("dlx.spring.parking").build();
    }

    @Bean
    Binding dlxLabBinding(
            @Qualifier("dlxLabTarget") Queue target,
            @Qualifier("dlxLabDirectExchange") DirectExchange dlx) {
        return BindingBuilder.bind(target).to(dlx).with("orders.failed");
    }
}
```

Với `RabbitAdmin` được cấu hình, các beans có thể được đăng ký trên broker. **Topology lab đúng** gồm queue nguồn có DLX, exchange `dlx.spring.dead` và binding đúng `orders.failed`. Đây không phải bảo đảm at-least-once DLX; nếu queue type mặc định là classic, đường dead-letter vẫn theo semantics mặc định.

Để mô phỏng sai binding, dùng một vhost/topology lab **khác** và khai báo binding `orders.faild` thay cho `orders.failed`. Không tự sửa/xóa binding của môi trường production đang có event cần được giữ.

### 13.2. Consumer từ chối message để dead-letter

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class RejectionLabListener {

    @RabbitListener(
            queues = "dlx.spring.source",
            ackMode = "MANUAL")
    public void rejectForLab(Message message, Channel channel)
            throws IOException {
        long deliveryTag =
                message.getMessageProperties().getDeliveryTag();

        // Chỉ dùng trong lab, KHÔNG reject mọi message production.
        channel.basicNack(
                deliveryTag,
                false,  // không NACK các delivery khác
                false); // không requeue => queue dead-letter
    }
}
```

Khi gửi một message hợp lệ vào `dlx.spring.source`, listener lab NACK không requeue và broker cố gắng dead-letter. Nếu binding đúng, `dlx.spring.parking` có thể nhận message. Nếu binding sai và source dùng at-most-once, không có bằng chứng message đã vào target dù listener NACK bình thường.

**Spring `ackMode="MANUAL"`** yêu cầu ứng dụng tự ACK/NACK đúng channel và delivery tag. Trong production, cần xử lý mã lỗi, commit nghiệp vụ trước ACK, phân biệt lỗi transient/permanent và không gửi NACK không requeue theo phản xạ nếu đường DLX chưa được kiểm chứng.

### 13.3. Quan sát message đến DLQ

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DeadLetterObserver {

    @RabbitListener(
            queues = "dlx.spring.parking",
            ackMode = "AUTO")
    public void observe(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        Object deaths = message.getMessageProperties()
                .getHeaders().get("x-death");

        System.out.println("DLQ eventId=" + eventId);
        System.out.println("DLQ x-death=" + deaths);

        // Production phải ghi kết quả điều tra/quarantine bền vững
        // trước khi return, không chỉ log rồi ACK.
    }
}
```

Đây là observer minh họa: Spring container ở AUTO thường ACK sau khi listener return thành công. Vì thế, **DLQ depth có thể luôn bằng 0 khi listener này đang chạy**, dù messages đã đi vào và được xử lý. Nếu muốn kiểm tra backlog qua Management UI trong lab, tạm không chạy observer.

### 13.4. Spring producer confirm không chứng minh dead-letter thành công

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Các cài đặt này giúp **producer** quan sát confirms/returns của **lần publish gốc**. Chúng **không gửi kết quả route tại DLX trở lại `RabbitTemplate`** nhiều giờ sau khi consumer reject/TTL expire. Nếu muốn theo dõi dead-letter end-to-end, phải bổ sung metrics/kiểm thử topology và **bản ghi event tại target/quarantine**.

## 14. `x-death` giúp chứng minh điều gì?

Khi một message được dead-letter, RabbitMQ thêm/chỉnh sửa các header lịch sử:

- `x-death`: danh sách các lần dead-letter được **nén theo cặp (queue, reason)**, mục mới nhất nằm trước.
- `x-first-death-queue`, `x-first-death-reason`, `x-first-death-exchange`: thông tin lần dead-letter đầu.
- `x-last-death-queue`, `x-last-death-reason`, `x-last-death-exchange`: thông tin lần gần nhất.
- Một số trường trong `x-death` có thể gồm `count`, `exchange`, `routing-keys`, `time` và `original-expiration` khi có per-message expiration.

Ví dụ biểu diễn dạng **diễn giải**, không phải JSON nguyên trạng của AMQP table:

```text
x-first-death-queue  = orders.work
x-first-death-reason = rejected
x-first-death-exchange = orders.events

x-death[0]:
  queue         = orders.work
  reason        = rejected
  count         = 1
  exchange      = orders.events
  routing-keys  = [orders.created]
```

Nếu observer ở `orders.dead` đọc được message với `x-death.reason=rejected` và `eventId` kỳ vọng, đó là bằng chứng nó **đã được chuyển tới và giao từ queue đích**. Tuy nhiên:

1. Nếu message **mất trước khi đến DLQ**, không có bản `x-death` nào ở DLQ để tra. **Thiếu `x-death` không chứng minh không có lỗi**; có thể chính message đã biến mất.
2. `x-death.count` **không phải số lần callback consumer từng chạy**. Nó là thống kê dead-letter theo cặp queue/reason và có thể bị nén.
3. `reason=expired` khác `reason=rejected`, `maxlen` và `delivery_limit`; không gán tất cả dead-letter cho consumer NACK.
4. `original-expiration` chỉ là metadata TTL trước khi dead-letter, không chứng minh message còn hiệu lực nghiệp vụ khi replay.
5. Đừng lấy header do message bất kỳ mang theo làm bằng chứng ủy quyền hoặc tính hợp lệ nghiệp vụ; cần validate schema, event ID và quyền truy cập.

### Đường dead-letter không đồng nghĩa tạo một event nghiệp vụ mới

Một event `OrderCreated(eventId=evt-123)` từ source queue bị dead-letter sang DLQ vẫn là **cùng event nghiệp vụ**. `x-death` có thể thay đổi, routing key có thể đổi, nhưng replay phải **giữ event ID ổn định** để consumer phát hiện duplicate. Nếu operator tự tạo event ID mới khi replay một payload cũ, tính idempotency có thể bị phá và side effect bị thực hiện hai lần.

## 15. Queue TTL, message TTL, overflow và delivery limit có thể tạo lỗi DLX

Những nguyên nhân làm message rời queue nguồn không đồng nhất:

| Sự kiện | `x-death.reason` thường thấy khi đến target | Điều cần chú ý |
| --- | --- | --- |
| Consumer `basic.reject/basic.nack(requeue=false)` | `rejected` | Nếu target lỗi, NACK không chứng minh DLQ đã nhận |
| Message hết `x-message-ttl` hoặc property `expiration` | `expired` | TTL hết hạn không bảo đảm dead-letter lập tức tới target |
| Queue length overflow làm loại message | `maxlen` | Có thể làm mất message ngay lúc broker đang chịu tải |
| Quorum queue vượt delivery limit | `delivery_limit` | Poison message/crash loop; cần DLQ được bảo vệ |
| **Queue bị xóa vì `x-expires`** | **Không có** dead-letter cho từng message | Queue TTL xóa cả queue không sử dụng; không đi qua DLX theo từng message |
| Quản trị viên `purge` hoặc delete queue | Không được coi là dead-letter bình thường | Đã xóa trực tiếp; cần backup/replay nếu cần |

Đặc biệt, **đặt DLX trên source queue không làm cho mọi cách mất dữ liệu đều được cứu**. Queue expired, purge/delete, sai nghiệp vụ ACK trước commit và một số tình huống cluster/storage có cơ chế riêng.

### TTL và DLX trong retry

Retry qua TTL thường có đường:

```mermaid
flowchart LR
    A["jobs.work exchange"] --> Q[("jobs.work")]
    Q -->|"reject transient"| REX["jobs.retry.dlx"]
    REX --> RET[("jobs.retry.10s / TTL=10s")]
    RET -->|"expired"| A
    Q -->|"permanent failure"| FEX["jobs.failed.dlx"]
    FEX --> DLQ[("jobs.failed / quarantine")]
```

**Nếu binding của một trong các DLX sai**, message có thể mất **ở một trong hai bước chuyển**, không chỉ ở bước cuối. Cần kiểm thử cả:

- Từ work tới retry queue.
- Từ retry queue quay về work.
- Từ work tới failed/quarantine queue khi đạt giới hạn retry.

Hơn nữa, một message V2 nằm trong retry queue có thể khiến V3 được xử lý trước; nếu nghiệp vụ cần strict ordering theo aggregate, phải có version gate/pause/reconciliation. DLX không tự giữ thứ tự commit khi message di chuyển qua nhiều queue.

### Thận trọng với dead-letter cycle

Nếu exchange/binding lại đưa message từ DLX về queue nguồn và message tiếp tục bị dead-letter, có thể tạo vòng lặp. RabbitMQ có cơ chế phát hiện một số chu kỳ không có rejection và **drop** message để ngăn loop vô hạn. Nhưng không dựa vào điều đó như chính sách retry.

Nên định nghĩa rõ **retry budget**, những error nào được retry, backoff, business deadline và đích cuối/quarantine. Khi dùng quorum queues trên RabbitMQ release hỗ trợ **native delayed retry**, hãy đánh giá tính năng này thay cho DLX cycle nếu mục tiêu chính là retry tạm thời. Xem [Dead Letter Exchanges — Delayed Retries](https://www.rabbitmq.com/docs/dlx).

## 16. Nếu DLX có nhiều target queues thì sao?

Ví dụ một DLX fanout route message dead-letter tới:

```text
orders.dlx (fanout)
  ├── orders.dead.audit
  └── orders.dead.operations
```

Với source quorum at-least-once, internal consumer cần xác nhận việc chuyển tới **các target liên quan**. Nếu Audit target đã nhận và confirm, nhưng Operations target đang thiếu quorum, việc chuyển chưa hoàn tất và source còn giữ dead-letter pending. Khi internal worker retry, **Audit có thể nhận lại** một bản cùng event ID.

```mermaid
sequenceDiagram
    participant S as Source quorum queue
    participant W as Internal DL worker
    participant X as Fanout DLX
    participant A as Audit DLQ
    participant B as Operations DLQ
    S->>W: Dead-letter evt-9
    W->>X: Republish evt-9
    X->>A: Route evt-9
    A-->>W: Confirm ACK
    X--xB: Target B thiếu quorum
    Note over W: Chưa đủ confirms; giữ source pending
    W->>X: Retry evt-9
    X->>A: Có thể nhận bản thứ hai
    X->>B: Khi phục hồi, nhận evt-9
    B-->>W: Confirm ACK
    Note over A,B: Các target cần idempotency riêng
```

Không giả định một dead-letter event chỉ xuất hiện đúng một lần trong từng DLQ chỉ vì source at-least-once. Nếu business cần mọi đích xử lý đúng một lần, phải dùng processed-event key theo **subscriber** và transaction tương ứng.

## 17. Quản lý trạng thái trước và sau sự cố

Một mô hình trạng thái vận hành có thể giúp tránh đánh dấu sai:

```text
Producer/business:
    EVENT_COMMITTED
       -> PUBLISH_ATTEMPT
       -> BROKER_CONFIRMED | NACKED | RETURNED | UNKNOWN

Source queue:
    READY -> DELIVERED_UNACKED
          -> ACKED (business processing completed)
          -> DEAD_LETTER_TRIGGERED

Dead-letter transfer:
    AT_MOST_ONCE:
        DLX_ATTEMPT -> ROUTED/ACCEPTED | UNROUTABLE/LOST_RISK

    QUORUM_AT_LEAST_ONCE:
        DL_PENDING_IN_SOURCE
           -> RETRY_UNTIL_TARGETS_CONFIRMED
           -> TRANSFERRED_TO_TARGET

Target DLQ:
    READY -> INVESTIGATING -> REPLAYED / RESOLVED
```

Đây là **mô hình để thiết kế observability**, không phải tập state được RabbitMQ lưu sẵn và công bố đầy đủ. Với at-most-once, broker có thể **không có record để đối chiếu sau khi message bị mất**. Vì vậy, một hệ thống nghiêm túc cần dữ liệu từ **producer outbox, event store, subscriber DB** và nguồn audit/metrics, không chỉ các hàng trong DLQ.

### Vì sao sửa binding sau sự cố không tự cứu message?

Nếu source queue đã dead-letter theo **at-most-once** rồi message không route tới queue đích, việc tạo binding đúng sau đó **không thể tự kéo lại một message đã bị discard**. Chỉ có thể:

- Replay từ outbox/event log/source of truth nếu còn dữ liệu.
- Tái tạo business event từ transaction nguồn theo contract được duyệt.
- Đối soát để tránh publish lại event mà subscriber đã thực sự xử lý.

Ngược lại, với **source quorum at-least-once**, một message vẫn còn pending có thể được internal worker chuyển sau khi operator sửa binding hoặc khôi phục queue đích. Đây là khác biệt quyết định về khả năng phục hồi khi DLX lỗi.

## 18. Monitoring: tìm dấu hiệu mất và tắc nghẽn ở DLX

| Tín hiệu | Nguồn | Câu hỏi cần trả lời |
| --- | --- | --- |
| Queue source `messages_ready`/`messages_unacknowledged` | RabbitMQ | Message có đang chờ consumer hay chờ ACK không? |
| Source queue type, arguments, applied policy | RabbitMQ | Có thực sự bật DLX và at-least-once không? |
| Exchange list + binding list | RabbitMQ | Dead-letter routing key có khớp queue đích không? |
| Dead-letter rates/reasons nếu exporter hỗ trợ | RabbitMQ/Management | Số message bị reject/expire/limit tăng không? |
| DLQ ingress/ready/unacked | RabbitMQ | DLQ có được nhận, và consumer DLQ có đang rút nó không? |
| Quorum leader/majority availability | RabbitMQ | Target có thể xác nhận nhận không? |
| Broker log dead-letter forwarding failures | RabbitMQ nodes | Có lỗi không thể forward hay queue target từ chối không? |
| Internal DL pending/retained state nếu expose | Broker + nguồn đối soát | At-least-once có đang giữ message chờ target không? |
| Source memory/disk alarm, reject-publish | RabbitMQ | Dead-letter pending có ép source đầy tài nguyên không? |
| Producer outbox/event-store lag | Ứng dụng | Có nguồn phục hồi message mất sau at-most-once không? |
| Distinct `eventId` của target DLQ và subscriber | Ứng dụng/DB | Bao nhiêu event thực sự đến nơi hoặc xử lý nghiệp vụ? |

Một vài metrics như “DLX unroutable message total” hoặc “internal dead-letter pending” **không có tên/khả năng hiển thị giống nhau ở mọi RabbitMQ version/exporter**. Đừng tự giả định đã có bộ đếm chính xác cho mọi trường hợp. Nên bổ sung synthetic tests, log-based alerts và đối soát event IDs để phát hiện điểm mù.

### Các lệnh kiểm tra nhanh

```bash
# Xem exchange type và DLX có tồn tại không:
rabbitmqctl list_exchanges -p / name type durable

# Kiểm tra source/target queue type, arguments và backlog:
rabbitmqctl list_queues -p / \
  name type durable arguments messages_ready messages_unacknowledged consumers

# Kiểm tra bindings từ DLX tới queue đích:
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key

# Xác minh policy thực tế:
rabbitmqctl list_policies -p /

# Tình trạng node/cluster:
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Tên cột và lệnh có thể thay đổi theo release. Dùng vhost thật thay cho `/`; kiểm tra tài khoản có quyền thao tác. Có thể dùng RabbitMQ Management HTTP API hoặc Prometheus nếu bật, nhưng không rút message production bằng `basicGet` chỉ để kiểm tra vì thao tác consume/ACK có thể thay đổi dữ liệu.

### Quan sát kiểu “người dùng báo mất event”

Giả sử `evt-101` có publisher confirm ACK, Billing không ghi DB, source queue không còn message, DLQ trống:

1. Tìm `evt-101` trong **producer DB/outbox** để xác nhận event đã được commit thật.
2. Xác định exchange/routing key/vhost của publish gốc.
3. Kiểm tra source queue type, TTL, overflow, consumer reject/delivery limit.
4. Xác định **đúng thời điểm** message rời nguồn; đối chiếu logs/consumer attempts.
5. Kiểm tra DLX và dead-letter key có hiệu lực lúc sự cố, không chỉ policy mới sau khi sửa.
6. Kiểm tra target đã tồn tại và có binding đúng ở thời điểm đó không.
7. Kiểm tra target consumer/DLQ retention; DLQ trống có thể vì target đã được consume.
8. Phân loại `PROCESSED`, `IN_DLQ`, `DL_PENDING_AT_SOURCE`, `UNROUTABLE_RISK`, `REPLAYABLE` hoặc `UNRECOVERABLE` theo chứng cứ.
9. Chỉ replay sau khi xác minh idempotency, business deadline và an toàn side effects.

Không nên gắn nhãn **LOST** chỉ vì DLQ depth bằng 0, nhưng cũng không được đánh dấu **DELIVERED_TO_DLQ** chỉ vì đã thấy consumer NACK.

## 19. Runbook khắc phục DLX không route được

### Giai đoạn A — Khoanh vùng, tránh gây mất tiếp

1. **Xác định tên source queue, vhost, loại queue và applied DLX policy.**
2. **Đánh giá strategy:** classic/default at-most-once hay source quorum at-least-once.
3. Nếu message quan trọng và đang bị reject/expire liên tục vào một DLX lỗi, **tạm ngừng đường tạo dead-letter mới theo cơ chế an toàn của workload**: pause consumer/giảm input hoặc điều chỉnh lịch xử lý. Tránh ACK bỏ qua công việc chỉ để queue nhìn đẹp.
4. Kiểm tra disk/memory, queue limits, quorum majority và các resource alarms trước khi thay đổi policy.
5. Thu thập bằng chứng topology và trạng thái event IDs/attempts phục vụ đối soát.

### Giai đoạn B — Sửa đường route

6. Nếu DLX không tồn tại, provision exchange **đúng vhost, đúng exchange type**.
7. Nếu DLX tồn tại nhưng không có binding khớp, thêm binding chính xác cho `dead-letter-routing-key`; nếu không cấu hình key riêng, tra original routing keys.
8. Nếu target queue bị xóa, tạo lại **đúng queue type/durability/arguments** theo quy trình deployment; không redeclare với thuộc tính khác.
9. Nếu target thiếu quorum hoặc reject do overflow, khôi phục majority/giải quyết capacity trước khi tiếp tục đẩy thêm message.
10. Kiểm tra permissions và quy tắc quản lý secrets; không nâng quyền toàn vhost chỉ vì không tìm ra routing key.

### Giai đoạn C — Chứng minh đường chuyển hoạt động

11. Gửi **synthetic event riêng**, buộc dead-letter qua đúng source queue, kiểm tra `eventId` tại target DLQ và `x-death.reason`.
12. Với **at-least-once**, theo dõi internal retries, pending resource usage, và khả năng target đã nhận duplicate.
13. Với **at-most-once**, **không kỳ vọng message cũ đã discard tự quay lại**. Đối soát từ outbox/event store và replay có kiểm soát.
14. Kiểm tra business outcome, không chỉ message đã xuất hiện ở target.
15. Gỡ pause từ từ, theo dõi rates, queue backlog, dead-letter ingress, errors và outbox lag.

### Giai đoạn D — Ngăn tái diễn

16. Bổ sung test topology trong pipeline deploy, gồm binding bị xóa và DLX missing.
17. Bật alert cho DLX forwarding errors, target quorum loss, source pending age và DLQ backlog vượt ngưỡng.
18. Quy định owner và retention cho DLQ; bảo vệ dữ liệu nhạy cảm.
19. Đưa quyền thay đổi exchange/binding/policy qua change management.
20. Thực hiện diễn tập định kỳ trên vhost/cluster lab, không gây mất quorum/purge trên production.

## 20. Các lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| “Khai báo tên DLX là đủ” | DLX có thể chưa tồn tại hoặc không có binding | Provision và test đầy đủ exchange–binding–queue |
| “DLX sẽ route message vào queue có tên giống exchange” | Exchange không tự chọn queue theo tên | Binding/routing key là hợp đồng bắt buộc |
| “Consumer NACK(false) nghĩa là DLQ nhận” | NACK không chứa xác nhận target | Kiểm chứng DLQ và dùng strategy phù hợp |
| “Publisher confirm ACK bảo đảm cả DLX tương lai” | Confirm gốc độc lập với dead-letter sau này | Theo dõi internal transfer/business outcome riêng |
| “Không có queue đích thì broker tự giữ message” | Mặc định at-most-once có thể discard | Source quorum at-least-once khi cần, hoặc nguồn replay |
| “Bật quorum queue ở DLQ là đủ để an toàn” | Quorum **target** không sửa chiến lược source | Cần **source quorum** và dead-letter strategy phù hợp |
| “At-least-once nghĩa là không bao giờ có duplicate” | Retry và multi-target có thể tạo bản trùng | Event ID ổn định + idempotent consumer |
| “Đổi overflow sang drop-head không ảnh hưởng DL pending” | Có thể làm rơi từ at-least-once về at-most-once và xóa pending | Review policy/capacity trước khi đổi |
| “DLQ trống nghĩa là không từng nhận gì” | Consumer DLQ có thể ACK nhanh, TTL/purge có thể xóa | Đối soát event ID, logs và target processing |
| “Dùng TTL để tự đưa mọi message quá hạn vào DLQ” | TTL cleanup và dead-letter có thể trễ; DLX có thể lỗi | Đặt deadline nghiệp vụ và giám sát |
| “Replay bằng event ID mới cho chắc” | Consumer không nhận ra duplicate | Giữ event ID, đổi attempt ID và lưu audit |
| “Dùng DLX retry vô hạn” | Hot loop, cycles, tài nguyên và delivery limit | Retry budget, backoff, quarantine |

## 21. Fault injection và bài thực hành

### Lab A — DLX direct không có binding khớp

Tạo source classic queue, DLX direct, DLQ có binding `orders.faild` nhưng source dead-letter key `orders.failed`. Publish một synthetic message, rồi `basic.nack(..., requeue=false)`; quan sát source, target, broker logs. Giải thích vì sao **sửa binding sau đó** không tự khôi phục message đã discard theo at-most-once.

### Lab B — DLX không tồn tại lúc dead-letter

Chỉ trên vhost lab, cấu hình queue nguồn tham chiếu DLX **chưa được provision**, cho message expire hoặc reject. Quan sát sự khác biệt giữa source classic/default at-most-once và source quorum/at-least-once khi tạo DLX sau đó. Kiểm tra source pending và đích sau khi topology được sửa.

### Lab C — Không đặt dead-letter routing key

Tạo source queue với DLX direct nhưng **không** có `dead-letter-routing-key`. Publish message ban đầu với `orders.created`; chỉ bind DLQ vào `orders.failed`. Quan sát kết quả. Thêm binding `orders.created` hoặc đặt key explicit trong một source queue mới; so sánh.

### Lab D — Spring NACK manual

Triển khai `DlxSpringLabTopology` và `RejectionLabListener` trên vhost lab. Gửi event có `messageId` ổn định, quan sát target qua `DeadLetterObserver`. Sau đó tạo **topology lab khác** với binding sai; kiểm tra source NACK không đồng nghĩa observer nhận.

### Lab E — Source quorum at-least-once giữ pending

Tạo source quorum queue với `dead-letter-strategy=at-least-once`, `overflow=reject-publish` và DLX hợp lệ nhưng thiếu binding. Reject một event. Xác minh message **không được coi là đã chuyển xong**; thêm binding và theo dõi internal retry tới target. Thực hành trên cluster lab đúng version/feature requirements.

### Lab F — Target quorum thiếu majority

Trong cluster lab, tạo source quorum at-least-once và target quorum queue. Mô phỏng target không thể phục vụ theo quy trình an toàn của cluster lab; xem source giữ dead-letter pending và logs. Khôi phục majority, xác minh target có event. **Không cố ý làm mất quorum production.**

### Lab G — Một DLX hai targets

Dùng DLX fanout route tới hai queue. Cho một target thiếu khả năng confirm trên môi trường thử nghiệm. Kiểm tra khả năng target kia nhận duplicate khi internal worker retry. Cài unique `(subscriber,eventId)` ở consumer mỗi target.

### Lab H — Chính sách thay đổi gây rủi ro

Trên source quorum lab đã có dead-letter pending, thử kiểm tra điều kiện cấu hình `overflow=drop-head` và chiến lược fallback theo tài liệu version. **Chỉ trên dữ liệu synthetic**, trước khi thay policy phải ghi số pending và chuẩn bị rollback. Diễn giải vì sao đổi từ at-least-once sang at-most-once có thể làm mất pending.

### Lab I — DLX retry + TTL

Thiết kế work → retry.10s → work, rồi deliberately làm hỏng binding của đường quay về. Quan sát khi TTL expire nhưng retry message không vào work. Sửa topology, đánh giá an toàn chuyển tiếp theo queue nguồn và kiểm tra duplicate/gap trước khi tiếp tục.

### Lab J — Đối soát business event

Tạo 100 event synthetic trong producer outbox, cố ý làm một số message không route được tại DLX. Đối chiếu event IDs từ producer DB, những message đã commit ở subscriber, target DLQ và đường replay. Phân loại **PROCESSED, IN_DLQ, DL_PENDING, REPLAYABLE, UNKNOWN, UNRECOVERABLE** thay vì đánh dấu tất cả “lost” dựa trên DLQ depth.

### Lab K — Kiểm thử pipeline provisioning

Viết một integration test tự tạo source–DLX–DLQ trên vhost lab, ghi nhận binding key và gửi synthetic event bị reject. Test chỉ PASS khi target consumer/observer xác minh đúng `messageId` và `x-death.reason=rejected`; test phải FAIL nếu xóa binding hoặc đổi key. Cleanup topology test theo ID riêng.

### Lab L — Giới hạn lưu trữ của DLQ

Cho target queue đạt gần max-length/byte limit trên môi trường cô lập, quan sát tình trạng nhận dead-letter của source quorum at-least-once. Đo source memory/disk/backpressure, tuổi message pending và số lần retry/duplicate ở target. Lập kế hoạch capacity và alert, không dùng workload làm đầy disk production.

## 22. Câu hỏi tự kiểm tra

1. DLX là queue hay exchange? Một dead-letter có phải tự động đi vào DLQ không?
2. Message có thể bị dead-letter vì những lý do nào?
3. Nếu queue nguồn có DLX tên `orders.dlx` nhưng DLX chưa được tạo, điều gì có thể xảy ra với strategy mặc định?
4. Nếu DLX direct có binding `orders.failed` nhưng dead-letter key là `orders.faild`, điều gì xảy ra?
5. Nếu không cấu hình `dead-letter-routing-key`, RabbitMQ thường dùng key nào?
6. Tại sao không nên suy dead-letter key từ `messageId` hoặc tên queue nguồn?
7. `mandatory=true` ở publish gốc có phát `basic.return` nếu message bị unroutable tại DLX một giờ sau không?
8. Publisher confirm ACK của producer có xác nhận message đã vào DLQ không?
9. Consumer `basic.nack(requeue=false)` có làm broker trả một publisher NACK về producer ban đầu không?
10. At-most-once dead-lettering mặc định có chờ target confirm không?
11. Vì sao target quorum queue có thể làm dead-letter thất bại khi thiếu majority?
12. Để bật at-least-once dead-lettering, queue **nguồn** cần loại nào?
13. Vì sao `overflow=reject-publish` là điều kiện quan trọng của at-least-once DLX?
14. Khi DLX không có binding, source quorum at-least-once xử lý dead-letter pending ra sao?
15. Nếu DLX route tới hai queues, chỉ một target confirm, có thể xuất hiện duplicate ở target kia hay target đã confirm không?
16. Vì sao at-least-once dead-lettering vẫn cần idempotency?
17. Những gì có thể xảy ra nếu đổi từ at-least-once về at-most-once khi vẫn có pending dead-letters?
18. `x-death` chứng minh điều gì, và tại sao không thể dựa vào nó để tìm message đã không đến target?
19. `x-death.reason=expired` khác `rejected` và `delivery_limit` thế nào?
20. Vì sao DLQ depth = 0 không chứng minh rằng chưa từng có message vào DLQ?
21. Nếu đã sửa binding trong at-most-once, message cũ bị discard có tự quay lại không?
22. Khi thay policy DLX, vì sao phải kiểm tra `x-dead-letter-exchange` hardcode trong queue arguments?
23. RabbitMQ có tự dead-letter các message khi **queue tự expire** bởi `x-expires` không?
24. Điều gì khiến DLX retry cycle có thể bị broker chặn và drop?
25. Nếu event quan trọng bị mất trong chuyển DLX, source of truth nào có thể giúp replay?
26. Vì sao business event ID phải ổn định còn publish attempt ID thay đổi qua các lần retry?
27. Khi một target đạt length limit và reject publish, source quorum at-least-once có thể bị ảnh hưởng tài nguyên thế nào?
28. Muốn đo mất dữ liệu end-to-end, tại sao chỉ số source queue ready và DLQ ready là chưa đủ?

## 23. Tài liệu tham khảo

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers, routing keys, DLX missing, cycles, publisher confirms nội bộ và `x-death`.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): at-least-once dead-lettering, điều kiện `reject-publish`, các trường hợp không route/target không confirm và chi phí tài nguyên.
- [RabbitMQ — At-Least-Once Dead Lettering](https://www.rabbitmq.com/blog/2022/03/29/at-least-once-dead-lettering): động cơ thiết kế, ví dụ về lỗi topology/target, an toàn chuyển tiếp.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue expiration và thời điểm dead-letter.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): overflow và khả năng reject publish của target queue.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): định tuyến direct/topic/fanout, bindings và alternate exchanges.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): sự khác biệt giữa consumer reject, producer confirms và delivery lifecycle.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): metrics, Management và quan sát cluster/queue.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java Client, channels, `basicGet` và ACK/NACK.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): confirms/returns của lần publish gốc.
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): ACK modes, listener behavior và manual NACK.

## 24. Ghi nhớ

**Dead-lettering là một lần republish nội bộ qua exchange.** Nếu DLX không tồn tại, dead-letter routing key không khớp binding hoặc target queue không thể xác nhận nhận message, một message đã rời queue nguồn **chưa chắc đã đến DLQ**. Với **at-most-once dead-lettering mặc định**, đường chuyển có thể làm message bị discard mà producer không nhận thêm confirm/NACK nào: publisher confirm gốc và consumer NACK không chứng minh target đã lưu.

**Source quorum queue với `dead-letter-strategy=at-least-once` và `overflow=reject-publish`**, khi đủ các điều kiện của phiên bản RabbitMQ, dùng internal dead-letter consumer và publisher confirms để **giữ message ở nguồn, thử lại tới khi target nhận**. Điều này giảm nguy cơ mất khi DLX thiếu binding hoặc target không khả dụng, nhưng tạo áp lực memory/storage và **có thể duplicate** ở một hoặc nhiều target. Không tự ý đổi policy sang at-most-once khi còn pending.

Để giữ an toàn, hãy **provision và kiểm thử đầy đủ DLX–binding–DLQ**, kiểm soát permissions, quan sát logs/quorum/capacity, theo dõi `x-death` tại đích và đối soát với source-of-truth/outbox bằng **event ID ổn định**. Nếu một message thực sự đã bị discard trước khi sửa topology, chỉ nguồn replay/đối soát nghiệp vụ mới giúp khôi phục; việc thêm binding đúng **không làm message đã mất tự xuất hiện trở lại**.
