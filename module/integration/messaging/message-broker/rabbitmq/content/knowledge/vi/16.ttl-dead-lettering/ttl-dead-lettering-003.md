# Thông điệp hết hạn được loại bỏ khi nào

Giả sử một thông điệp `order.payment.remind` được đưa vào RabbitMQ lúc 10:00:00 với **TTL 30 giây**. Đến 10:00:30, ứng dụng nhìn thấy số message trong queue vẫn chưa giảm. Có phải RabbitMQ đã bỏ qua TTL? Liệu consumer còn nhận được message đó? Khi nào message được chuyển qua dead-letter exchange (DLX), khi nào nó biến mất hẳn và liệu có cách nào bảo đảm việc loại bỏ diễn ra chính xác ở mốc 10:00:30.000?

Các câu hỏi này dẫn tới sự phân biệt quan trọng: **thời điểm một message hết hạn**, **thời điểm broker nhận diện nó đã hết hạn**, **thời điểm message không còn được phép giao cho consumer** và **thời điểm nó được dọn hoặc dead-letter thực sự** không phải lúc nào cũng trùng nhau.

Bài thuộc chương **TTL và dead lettering** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Ta sẽ phân tích TTL trên queue và trên từng message, cơ chế loại bỏ của classic/quorum queue, tác động của queue head, retry qua DLX và cách kiểm chứng bằng RabbitMQ Java Client hoặc Spring AMQP. Những hiểu biết này liên quan trực tiếp tới publisher confirms, consumer acknowledgement, khả năng mất dữ liệu, giới hạn tải, tính bền vững của queue và vận hành cluster.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích TTL được tính từ **thời gian message nằm trong từng queue**, thay vì mặc định tính từ lúc dữ liệu nghiệp vụ được tạo.
2. Phân biệt **đã hết hạn theo TTL** với **đã bị dọn vật lý/được chuyển qua DLX**.
3. Xác định khi nào RabbitMQ được phép giao một message, kể cả trường hợp TTL bằng `0` và cuộc đua giao–hết hạn.
4. So sánh **per-queue message TTL** (`x-message-ttl`/`message-ttl`) với **per-message TTL** (property `expiration`).
5. Giải thích lý do message đã hết hạn vẫn có thể xuất hiện trong số liệu queue khi bị kẹt phía sau message chưa hết hạn.
6. Phân biệt **message TTL** với **queue TTL** (`x-expires`/`expires`), đặc biệt hành vi dead-letter.
7. Thiết kế cấu hình DLX, dead-letter routing key và xử lý các tình huống đích DLX không khả dụng.
8. Viết ví dụ Java Client/Spring AMQP, kiểm tra `x-death` và thực hành các kịch bản TTL thực tế.
9. Chẩn đoán queue depth, retention, time-sensitive jobs và các trường hợp TTL không đủ để bảo đảm deadline nghiệp vụ.

## 2. Định nghĩa trước khi nói “xóa”

RabbitMQ hỗ trợ **time-to-live (TTL)** cho message trong queue: sau khi message đã ở queue quá thời hạn hợp lệ, nó **hết hạn** (*expired*). Theo ngữ nghĩa của RabbitMQ, message hết hạn **không được tiếp tục giao mới cho consumer** bằng `basic.deliver` hoặc trả về qua `basic.get-ok`.

Tuy nhiên, việc xử lý message hết hạn có nhiều giai đoạn:

| Khái niệm | Ý nghĩa | Dấu hiệu có thể quan sát |
| --- | --- | --- |
| **Enqueue** | Một bản message vào một queue cụ thể | Queue có thể tăng `messages_ready` |
| **TTL deadline** | Mốc mà bản message ở queue không còn hợp lệ | Tính theo thời gian lưu queue và TTL hiệu lực |
| **Logical expiration** | Message không còn đủ điều kiện được giao mới | `basic.get` không được trả message đã hết hạn |
| **Expiration cleanup** | Queue xử lý/dọn entry đã hết hạn | Queue depth thay đổi, entry được loại |
| **Dead-lettering** | Message bị loại do TTL được republish sang DLX nếu cấu hình | DLQ nhận message; `x-death.reason=expired` |
| **Permanent discard** | Không còn message ở nguồn hoặc queue đích hợp lệ | Cần đối soát nguồn sự thật, DLX và retention |

**Không thể suy trực tiếp “quá hạn = đã xóa khỏi RAM/disk ngay lập tức”.** Trong một số trường hợp, RabbitMQ còn giữ entry đã hết hạn cho đến khi có điều kiện dọn phù hợp. Ngược lại, không thấy message trong queue gốc cũng **không chứng minh nó đã vào DLQ**.

### Một mốc thời gian minh họa

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as RabbitMQ Queue
    participant C as Consumer
    participant D as DLQ
    P->>Q: Publish M tại 10:00:00, TTL=30s
    Note over Q: M đang sẵn sàng trong queue
    Note over Q: 10:00:30 - TTL deadline
    Note over Q,C: M hết hạn: không được giao mới cho consumer
    Note over Q: Sau deadline - queue nhận diện/dọn entry
    Q-->>D: Dead-letter qua DLX nếu cấu hình hợp lệ
    Note over D: M ở DLQ có vòng đời riêng
```

Sơ đồ thể hiện **quan hệ nhân quả**, không hứa broker gửi sang DLQ đúng 10:00:30.000. Khi không có DLX, hoặc việc chuyển dead-letter không có đích hợp lệ, message có thể **bị loại bỏ** thay vì xuất hiện trong DLQ.

## 3. TTL bắt đầu từ lúc nào?

Với một bản message ở queue, thời hạn message TTL gắn với **thời gian message nằm trong queue đó**. Không nên mặc định TTL chạy từ:

- Lúc Order Service tạo object sự kiện.
- Lúc producer commit vào transactional outbox.
- Lúc request HTTP được nhận.
- Lúc publisher bắt đầu gọi `basic.publish` nhưng message chưa vào queue.
- Lúc consumer bắt đầu thực thi callback.

Ví dụ:

```text
09:00:00  Order Service commit outbox(eventId=evt-1)
09:05:00  Outbox worker mới có thể publish event
09:05:01  Message vào queue Q; TTL trên Q = 30 giây
09:05:31  Message ở Q chạm TTL deadline
```

Nếu hợp đồng nghiệp vụ yêu cầu hoàn tất trước **09:01:00**, message đã quá hạn nghiệp vụ **ngay cả khi TTL ở queue vẫn chưa chạy đủ 30 giây**. Khi đó cần thêm metadata deadline tuyệt đối như `expiresAt`, không dùng TTL làm tiêu chí thời gian duy nhất.

### Mỗi queue có vòng đời TTL độc lập

Một lần publish vào topic exchange có thể route cùng nội dung sang nhiều queue:

```mermaid
flowchart LR
    PUB["Publisher: evt-1"] --> E["orders.events"]
    E -->|"orders.created"| BILL[("billing.orders / TTL 30s")]
    E -->|"orders.created"| AUDIT[("audit.orders / TTL 10m")]
    E -->|"orders.created"| ANALYTICS[("analytics.orders / no TTL")]
    BILL -->|"Expire tại queue Billing"| BD["Billing DLX hoặc discard"]
    AUDIT -->|"Expire độc lập"| AD["Audit DLX hoặc discard"]
```

Nếu Billing chưa xử lý sau 30 giây, bản message trong `billing.orders` có thể hết hạn; bản trong `audit.orders` vẫn có thể hợp lệ trong 10 phút; bản trong `analytics.orders` không có TTL có thể tiếp tục tồn tại theo các chính sách khác.

**Hết hạn trong một queue không làm cùng lần publish biến mất khỏi tất cả các queue khác.** Publisher confirm phản ánh đường publish theo semantics của broker, không chứng minh consumer của Billing/Audit đã xử lý.

## 4. Hai loại message TTL và cách kết hợp

### 4.1. TTL theo queue: `message-ttl` hoặc `x-message-ttl`

Đặt TTL cho **mọi message** ở queue, ví dụ 60.000 ms = 60 giây:

```bash
# Linux/bash; vhost / chỉ dành cho minh họa.
rabbitmqctl set_policy -p / ttl_demo \
  '^ttl\.demo\.work$' \
  '{"message-ttl":60000}' \
  --apply-to queues
```

Trong khai báo queue:

```java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-message-ttl", 60_000); // Số nguyên: milliseconds.

channel.queueDeclare(
        "ttl.demo.work", true, false, false, arguments);
```

Với queue production, **policy thường được ưu tiên** vì có thể thay đổi mà không phải sửa code khai báo queue rồi tái triển khai. Hardcode `x-arguments` vào queue đang tồn tại có thể gây `406 PRECONDITION_FAILED` nếu redeclare với tham số khác; kiểm tra policy/operator policy và khả năng cập nhật trước khi thay đổi.

### 4.2. TTL theo từng message: property `expiration`

Publisher chỉ định thời hạn cho một message:

```java
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .deliveryMode(2)
                .expiration("15000") // Chuỗi số: 15.000 ms.
                .build();

channel.basicPublish(
        "orders.events",
        "orders.created",
        true,
        properties,
        jsonBytes);
```

**Quan trọng về kiểu dữ liệu:** `x-message-ttl` ở queue là số nguyên mili-giây; `expiration` trong AMQP 0-9-1 message properties phải là **chuỗi biểu diễn số mili-giây không âm**, ví dụ `"15000"`, không phải `"15s"` hoặc timestamp ISO 8601.

### 4.3. Khi cả hai cùng có hiệu lực

RabbitMQ lấy **giá trị thấp hơn**:

\[
\operatorname{effectiveTTL}(M,Q)
= \min(\operatorname{messageTTL}(Q),\operatorname{expiration}(M))
\]

Nếu chỉ một giá trị được khai báo, dùng giá trị ấy. Nếu không có cả hai, message không hết hạn bởi cơ chế TTL này, nhưng vẫn có thể bị remove vì overflow, queue delete/purge, consumer ACK/reject hay quy tắc khác.

| Queue TTL | Message `expiration` | TTL hiệu lực | Nhận xét |
| ---: | ---: | ---: | --- |
| 60.000 ms | Không có | 60.000 ms | Queue áp lên mọi message |
| Không có | 15.000 ms | 15.000 ms | Publisher quyết định |
| 60.000 ms | 15.000 ms | **15.000 ms** | Lấy giá trị ngắn hơn |
| 5.000 ms | 15.000 ms | **5.000 ms** | Queue áp trần ngắn hơn |
| Không có | Không có | Không có TTL message | Không có expiration do TTL |
| 0 ms | 60.000 ms | **0 ms** | Cơ chế TTL bằng 0 có quy tắc riêng |

Nếu có **operator policy**, RabbitMQ có thể áp đặt giới hạn thấp hơn nữa để bảo vệ tài nguyên. Không coi TTL do producer yêu cầu là quyền vượt giới hạn của broker.

## 5. TTL bằng 0 không phải “broker phải từ chối publish”

Theo tài liệu RabbitMQ, đặt message TTL `0` cho queue là một cách yêu cầu message chỉ còn hợp lệ khi **có thể giao ngay cho consumer**; nếu không, message sẽ hết hạn khi đến queue. Điều này khác `immediate` publishing flag (RabbitMQ không hỗ trợ flag `immediate` trên server).

Một số hệ quả:

- Nếu consumer đã sẵn sàng và broker có thể giao ngay, message **có thể được deliver**.
- Nếu message không thể được giao ngay, message **có thể expire**.
- `mandatory=true` không biến mọi message hết hạn vì TTL=0 thành `basic.return`: `mandatory` liên quan **routing tới queue**, còn TTL=0 liên quan **khả năng message còn sống trong queue**.
- Nếu queue có DLX phù hợp, message expire có thể được dead-letter.
- Không dùng TTL=0 làm API “chứng minh consumer đã hoàn tất”, bởi delivery không bằng business commit.

**Bài thực hành TTL=0** phải sử dụng môi trường lab và đo trên nhiều lần thử. Việc consumer vừa đăng ký không bảo đảm thread xử lý luôn sẵn sàng nhận message đúng thời điểm giao.

## 6. Hết hạn không đồng nghĩa được dọn ngay

Đây là nội dung trọng tâm của câu hỏi **“Thông điệp hết hạn được loại bỏ khi nào?”**

RabbitMQ bảo đảm rằng một message đã hết hạn **sẽ không được giao mới** cho consumer hoặc trả về bởi `basic.get`. Broker cố gắng dọn các message hết hạn vào hoặc ngay sau thời hạn, nhưng **thời điểm loại khỏi queue/statistics và thời điểm chuyển sang DLX có thể bị trì hoãn** theo cách tổ chức queue.

### 6.1. Khi một message đến đầu queue

Trong cơ chế TTL có liên quan vị trí queue, việc dọn xảy ra khi message đến **head of queue** — vị trí có thể xem xét để giao hoặc loại. Nếu phía trước message đã hết hạn vẫn có message chưa hết hạn, nó có thể chưa được dọn ngay.

```text
Thời điểm hiện tại: 10:00:20

Đầu queue                                         Cuối queue
┌────────────────┬────────────────┬────────────────┐
│ M1 TTL=10 phút │ M2 TTL=5 giây  │ M3 TTL=5 giây  │
│ Còn hợp lệ     │ Đã hết hạn     │ Đã hết hạn     │
└────────────────┴────────────────┴────────────────┘

Không có consumer.
M2/M3 có thể vẫn chiếm tài nguyên và vẫn xuất hiện trong thống kê
cho đến khi RabbitMQ có điều kiện dọn các entry đó.
```

Khi M1 được tiêu thụ hoặc loại, M2/M3 tới vị trí có thể dọn và bị loại/dead-letter. Đây là lý do **queue depth không phải bộ đếm những message còn hợp lệ theo TTL tại thời điểm hiện tại**.

### 6.2. Classic queues

Theo tài liệu TTL hiện hành, classic queue thực hiện dead-letter cho message hết hạn trong những trường hợp như:

- **Message đạt đầu queue**.
- **Queue được thông báo về thay đổi policy** có ảnh hưởng đến nó.

Với per-message TTL áp dụng lên queue đã có message, các entry đã hết hạn có thể tồn tại **sau deadline**, bị kẹt phía sau message chưa hết hạn, vẫn được tính trong queue statistics và vẫn dùng tài nguyên. Điều này đặc biệt dễ thấy khi không có consumer hoặc khi các message có TTL dài/ngắn đan xen.

### 6.3. Quorum queues

Tài liệu TTL hiện hành mô tả quorum queue **dead-letter những message hết hạn khi chúng đến đầu queue**. Với môi trường có ưu tiên message hoặc tính năng theo release, hành vi dọn có thể có tối ưu khác; không lấy một quan sát của priority queue làm lời hứa áp dụng cho mọi queue type. Hãy kiểm tra tài liệu **đúng RabbitMQ release** đang chạy.

Quorum replication giúp bảo vệ dữ liệu queue theo consensus, **không biến TTL thành timer chính xác tới mili-giây**. Nếu quorum/leader thiếu khả dụng, việc tiến triển của queue và chuyển dead-letter còn có thể bị ảnh hưởng.

### Bảng tổng kết thời điểm

| Tình huống | Đã hết hạn theo TTL? | Consumer được giao mới? | Có thể còn trong queue/statistics? |
| --- | --- | --- | --- |
| M ở queue chưa đủ TTL | Chưa | Có, nếu có điều kiện giao | Có |
| M hết hạn ở đầu queue | Có | **Không** | Có thể bị dọn/dead-letter sớm |
| M hết hạn ở sau message chưa hết hạn | Có | **Không** | **Có thể có**, tùy queue type và cleanup |
| Policy TTL mới áp dụng trên queue có backlog | Có thể, theo TTL mới | Message hết hạn không được giao mới | Có thể còn cho đến thời điểm cleanup |
| M đã giao trước deadline, đang unacked | Không còn ở trạng thái ready để xét TTL như message chờ giao | Đã được giao | Nằm trong lifecycle delivery/ACK khác |
| M ở hai queue khác TTL | Xét độc lập tại mỗi queue | Từng queue quyết định | Có thể còn ở queue kia |

Đừng dự đoán rằng `messages_ready` sẽ giảm **đúng bằng số message đã qua hạn** sau một lần `sleep(TTL)`; bài lab nên quan sát theo nhiều mốc và hiểu cleanup là bất đồng bộ/nhạy với vị trí trong queue.

## 7. Message đã được giao trước TTL thì sao?

Giả sử queue có TTL 10 giây:

```text
10:00:00.000  Message M vào queue, TTL=10s
10:00:09.900  RabbitMQ deliver M cho Consumer A, autoAck=false
10:00:10.000  Deadline TTL tính theo thời gian nằm trong queue
10:00:35.000  Consumer A hoàn thành transaction nghiệp vụ
10:00:35.010  Consumer A gửi basic.ack
```

**TTL message không phải “thời hạn xử lý callback”**. M đã được giao khi còn hợp lệ; RabbitMQ không tự hủy thread xử lý của A ở mốc 10:00:10 chỉ vì thời hạn TTL ban đầu đã qua. Delivery đang chờ ACK thuộc cơ chế **consumer acknowledgements**, có heartbeat, acknowledgement timeout (theo queue/version) và các điều kiện connection/channel khác.

### Khi M được requeue

RabbitMQ **giữ thời điểm hết hạn gốc** khi message được requeue, chẳng hạn `basic.nack(..., requeue=true)` hoặc channel đóng. Requeue không làm đồng hồ TTL tự động bắt đầu lại từ đầu.

Ví dụ M nhận sau 9,9 giây trong một queue có TTL 10 giây; 20 giây sau consumer crash khiến M được requeue. Vì deadline gốc đã qua, queue có thể xử lý M như **đã hết hạn** thay vì giao lại vô hạn. Khi dùng retry/requeue, phải thiết kế độ trễ và khả năng khôi phục phù hợp.

### Cuộc đua giữa expire và deliver

Tài liệu RabbitMQ lưu ý có thể có **race condition tự nhiên**: message có thể hết hạn **sau khi broker đã ghi delivery lên socket nhưng trước khi message đến code consumer**. Vì vậy:

- Broker bảo đảm không chủ động giao message **đã hết hạn tại lúc xét giao**.
- Nhưng consumer **vẫn có thể nhận được message sau mốc deadline theo đồng hồ riêng**, do mạng và scheduling.
- Ứng dụng cần kiểm tra `businessDeadline`/**`expiresAt`** trước side effect nếu hạn nghiệp vụ là cứng.

Đừng mô tả TTL như một service-level guarantee rằng “không có callback nào chạy sau thời hạn” hoặc “nghiệp vụ không bao giờ xử lý muộn”.

## 8. TTL và hạn cuối nghiệp vụ không phải một cơ chế

Một email giảm giá chỉ có giá trị tới 18:00 hôm nay, trong khi producer có thể retry/outbox nhiều giờ. Nếu chỉ đặt `expiration="60000"` khi publish lúc 19:00, message vẫn có TTL 60 giây **mặc dù chương trình không được gửi email đó nữa**.

Đối với yêu cầu này, dùng:

```json
{
  "eventId": "evt-discount-1001",
  "eventType": "promotion.notify",
  "schemaVersion": 1,
  "expiresAt": "2026-11-28T11:00:00Z",
  "recipientRef": "customer/12345"
}
```

Giả sử `expiresAt` là mốc UTC phù hợp với hợp đồng (18:00 tại Việt Nam tương ứng 11:00Z trong ngày minh họa). Ứng dụng:

1. **Producer:** đọc đồng hồ đã đồng bộ, tính thời gian còn lại tới deadline. Nếu hết hạn thì ghi trạng thái `EXPIRED_BEFORE_PUBLISH` và **không publish**.
2. **Publisher:** nếu còn hạn, có thể đặt per-message TTL ≤ số mili-giây còn lại, sau khi xem giới hạn queue/operator policy.
3. **Consumer:** kiểm tra `expiresAt` **một lần nữa** ngay trước tác động nghiệp vụ không thể đảo ngược.
4. **Retry:** không tự đặt lại deadline tuyệt đối khi publish lại cùng event.
5. **Đối soát:** phân biệt event bị hết hạn hợp lệ theo business contract với event bị mất do sự cố.

Đây là **hai lớp bảo vệ bổ sung**: TTL giúp broker loại message chờ quá lâu; `expiresAt` giúp hệ thống tôn trọng deadline nghiệp vụ xuyên outbox, queue, network và consumer.

## 9. Message hết hạn có tự vào dead-letter queue không?

**Không.** RabbitMQ cần **dead-letter exchange** được cấu hình cho **queue nguồn**. Khi message hết hạn và bị queue xử lý để loại, broker có thể republish sang DLX theo routing key. DLX là **exchange**, không phải queue; nó cần binding tới ít nhất một queue phù hợp để message được lưu.

```mermaid
flowchart LR
    PUB["Publisher"] --> EX["main.events"]
    EX --> MAIN[("main.work / TTL 5s")]
    MAIN -->|"Message expired"| DLX["main.dlx / direct exchange"]
    DLX -->|"routing key: expired"| DLQ[("main.expired / DLQ")]
    MAIN -.->|"Không DLX"| DROP["Discard"]
    DLX -.->|"Sai binding/đích lỗi"| RISK["Nguy cơ mất khi dead-letter"]
```

### Những điểm phải nhớ

- **TTL expiration là một trong các lý do dead-letter**, bên cạnh `basic.reject/basic.nack(requeue=false)`, overflow và quorum delivery limit.
- **Không có DLX:** message hết hạn bị loại khỏi queue nguồn mà không xuất hiện trong DLQ.
- **Có DLX nhưng không có queue đích:** việc chuyển có thể không route được và message có thể mất.
- **DLX exchange không tồn tại khi dead-letter:** chuyển tiếp có thể thất bại, với mặc định at-most-once message có thể bị bỏ.
- **Message không tự ở trong DLQ chỉ vì đã hết TTL**; phải kiểm chứng queue đích thực sự nhận được.
- **Queue TTL (`x-expires`) xóa cả queue không dead-letter từng message bên trong**.

### Kiểm tra `x-death`

Khi RabbitMQ dead-letter một message, nó bổ sung metadata như `x-death` (AMQP 0-9-1) với lý do:

```text
x-death[0].reason = expired
x-death[0].queue  = main.work
x-death[0].count  = 1
```

Ví dụ chỉ mô tả các trường thường dùng; `x-death` là danh sách cấu trúc header, có thể gồm nhiều mục và thông tin lần chết theo queue/reason. RabbitMQ còn có `x-first-death-*` và `x-last-death-*`. Trong AMQP 0-9-1, giá trị `expiration` gốc có thể được ghi vào metadata `original-expiration`; bản thân property TTL cũ được loại khi dead-letter để message không tự hết hạn lần nữa theo cùng TTL tại queue đích.

**Không đọc `x-death` như một đồng hồ xác định chính xác mili-giây cleanup.** Nó là thông tin lịch sử dead-letter; dùng thêm logs/metrics và thời điểm nghiệp vụ để đối soát.

## 10. Dead-lettering mặc định không bảo đảm chuyển tiếp không mất

Một nhầm lẫn phổ biến là:

> “Có `x-dead-letter-exchange` rồi thì message hết hạn chắc chắn có trong DLQ.”

Điều này **không chính xác**. Theo cơ chế dead-letter mặc định của RabbitMQ, việc republish tới DLX thường diễn ra **không dùng publisher confirms nội bộ**. Message có thể bị gỡ khỏi queue nguồn trước khi đích xác nhận đã lưu bền vững. Nếu target queue không khả dụng, thiếu quorum hoặc đích không route được, việc dead-letter có cửa sổ **mất dữ liệu**.

| Điều kiện | Có thể xảy ra | Hành động |
| --- | --- | --- |
| DLX chưa tồn tại khi message hết hạn | Message không có exchange hợp lệ để chuyển | Provision và kiểm thử DLX trước khi phát traffic |
| DLX tồn tại nhưng binding sai | Message không vào DLQ mong muốn | Kiểm tra dead-letter routing key và bindings |
| DLQ target là quorum queue đang thiếu majority | Target không xác nhận lưu được | Theo dõi quorum health; chọn safety strategy phù hợp |
| DLQ có giới hạn/overflow | Target có thể reject hoặc discard theo policy | Xem max-length/bytes và mức tải |
| Queue nguồn classic dùng dead-letter mặc định | Có cửa sổ mất khi republish không được xác nhận | Cần nguồn replay/outbox, cảnh báo và đối soát |
| Queue nguồn quorum dùng at-least-once DLX hợp lệ | Source giữ message dead-letter chờ target confirm | Đánh đổi tài nguyên, có thể duplicate ở target |

### At-least-once dead-lettering trên quorum queue

Với **quorum source queue**, RabbitMQ có thể hỗ trợ **at-least-once dead-lettering**: một internal dead-letter consumer giữ message nguồn cho tới khi publish sang target queue(s) được xác nhận theo cơ chế nội bộ. Đây là lựa chọn thích hợp khi mất message trong quá trình chuyển DLX không được chấp nhận.

Các điều kiện triển khai cần kiểm tra theo RabbitMQ release:

- Queue **nguồn** là **quorum queue** hỗ trợ tính năng.
- Có `dead-letter-exchange` hợp lệ và routing key/binding đúng.
- Chính sách `dead-letter-strategy=at-least-once`.
- Chính sách overflow `reject-publish`, không dùng `drop-head` nếu cơ chế yêu cầu.
- Đủ tài nguyên và quyền; target queues có thể xác nhận message.
- Theo dõi số dead-letter pending, memory và retry của internal consumer.

Ví dụ policy **tham khảo cho lab**, áp dụng khi topology đã được provision:

```bash
rabbitmqctl set_policy -p / critical_expiration \
  '^ttl\.critical\.work$' \
  '{"message-ttl":60000,"dead-letter-exchange":"ttl.critical.dlx","dead-letter-routing-key":"expired","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --apply-to quorum_queues
```

**Không áp cấu hình này bừa bãi vào queue production.** Các tham số và hạn chế có thể khác giữa release; phải kiểm tra khả năng hỗ trợ và điều kiện áp dụng của môi trường. Nếu target không nhận được message, source quorum queue có thể **giữ những message dead-letter đang pending**, khiến quota/byte limit trở thành mối quan tâm vận hành. Một internal retry sau kết quả không rõ có thể tạo **duplicate ở DLQ**; consumer DLQ/replay vẫn cần idempotency.

### Không đổi at-least-once thành at-most-once tùy tiện

Nếu đội vận hành đang có dead-letter pending trong quorum queue với strategy at-least-once, đổi policy sang at-most-once hoặc áp overflow không tương thích có thể làm thay đổi cách giữ các message pending. Trước mọi thay đổi, hãy:

1. Ghi snapshot queue settings, số message pending dead-letter và target health.
2. Xác minh có nguồn replay/backup hợp lệ hay không.
3. Kiểm thử policy mới trên cluster lab cùng RabbitMQ version.
4. Đặt giới hạn an toàn cho resource usage, giám sát và kế hoạch rollback.

## 11. Message TTL khác queue TTL (`x-expires`)

Hai thiết lập này thường bị nhầm vì đều được gọi là TTL:

| Đặc tính | **Message TTL** | **Queue TTL** |
| --- | --- | --- |
| Mục đích | Giới hạn thời gian message được giữ trong queue | Xóa queue sau thời gian không sử dụng |
| Policy key | `message-ttl` | `expires` |
| Queue declaration argument | `x-message-ttl` | `x-expires` |
| Đơn vị | Mili-giây | Mili-giây |
| Giá trị `0` | Có ý nghĩa đặc biệt với message TTL | **Không hợp lệ**: queue expires phải dương |
| Thời điểm xét | Khi message ở queue đủ thời hạn | Khi queue không được sử dụng đủ thời hạn |
| Kết quả | Message hết hạn và có thể dead-letter nếu có DLX | **Toàn bộ queue bị xóa** |
| Dead-letter những message đang ở trong | **Có**, khi TTL expiry và DLX được cấu hình | **Không**: queue expired không dead-letter các message bên trong |
| Dùng phù hợp | Hạn lưu message, delayed retry cần cân nhắc | Queue tạm/RPC reply queue không dùng nữa |

RabbitMQ xác định queue “không sử dụng” khi **không có consumer online**, không được redeclare gần đây và không có `basic.get` trong khoảng thời gian xét theo quy tắc release. Sau thời gian đó, broker **bảo đảm queue sẽ bị xóa**, nhưng không hứa xóa đúng tức thì ở giây kết thúc ngưỡng.

```java
Map<String, Object> args = new HashMap<>();
args.put("x-expires", 180_000); // Queue không dùng 3 phút.
channel.queueDeclare(
        "rpc.reply.temporary", false, false, false, args);
```

Ví dụ dành cho queue tạm phù hợp lifecycle; không áp `x-expires` lên queue nghiệp vụ cần tồn tại lâu nếu không muốn queue bị xóa khi consumer offline. Một queue không có consumer **không tự động là empty queue**; nếu queue TTL làm xóa cả queue, các message còn đó **không được dead-letter riêng lẻ**.

## 12. Thay đổi TTL của queue đang có dữ liệu

Giả sử queue `billing.notifications` đã có hàng trăm nghìn message. Ban đầu không có TTL; đội vận hành thêm policy:

```bash
rabbitmqctl set_policy -p / billing_ttl \
  '^billing\.notifications$' \
  '{"message-ttl":30000}' \
  --apply-to queues
```

Đây là một **thay đổi có thể ảnh hưởng message tồn đọng**, không phải chỉ các lần publish trong tương lai. Một số entry trong backlog có thể trở thành hết hạn theo policy mới.

**Không được suy rằng cả backlog sẽ biến mất ngay**:

- Những entry đủ hạn có thể trở thành **không hợp lệ để giao mới**.
- Những entry ở sau message chưa hết hạn có thể chưa được dọn, nhất là trong tình huống per-message TTL có thời hạn khác nhau.
- Classic queue có thể xử lý expired entries khi chúng đến head hoặc khi nhận thông báo policy change.
- Quorum queue có cơ chế riêng; cần đối chiếu phiên bản/loại queue.
- Queue statistics có thể còn thể hiện những entry expired đang chờ cleanup.
- Với DLX, thay đổi có thể tạo **làn sóng dead-letter** lớn, gây tải lên exchange/queue đích.

### Checklist trước khi đổi policy production

1. Đối soát **mẫu message/tuổi backlog** theo cách không tiết lộ payload nhạy cảm.
2. Xác định số message có thể bị expiry và nhu cầu replay nếu message nghiệp vụ vẫn cần xử lý.
3. Kiểm tra DLX, queue đích, quorum availability, max-length/overflow và tài nguyên broker.
4. Lựa chọn phạm vi regex policy chính xác, tránh áp nhầm sang queue critical khác.
5. Chuẩn bị rollback và cảnh báo theo dõi expired/dead-letter rate.
6. Theo dõi `messages_ready`, `messages_unacknowledged` và backlog đích theo nhiều thời điểm; không đòi mọi entry biến mất tức thì.
7. Đánh giá khả năng dồn tải khi expired messages được dọn hàng loạt.

**Đừng dùng TTL policy mới như công cụ “purge an toàn”**. Nếu mục tiêu thực sự là giải phóng dung lượng bằng xóa dữ liệu, phải có quyết định nghiệp vụ, backup/replay plan, change management và hiểu rằng TTL cleanup không phải lệnh xóa đồng bộ.

## 13. Per-message TTL phía sau message sống lâu

Một ví dụ thường gây nhầm:

```text
Queue Q không có consumer, ba message theo thứ tự enqueue:

M1: enqueue 10:00:00, expiration="600000" (10 phút)
M2: enqueue 10:00:01, expiration="2000"   (2 giây)
M3: enqueue 10:00:02, expiration="1000"   (1 giây)

10:00:05:
  M1 vẫn hợp lệ.
  M2 và M3 đã qua thời hạn.

Điều này KHÔNG có nghĩa M2/M3 nhất thiết được
di chuyển sang DLQ đúng 10:00:03.
```

Với các trường hợp cleanup ở head, M2/M3 có thể bị giữ sau M1. Khi M1 được giao/loại (hoặc queue xử lý chúng do những điều kiện khác), RabbitMQ mới có dịp dọn M2/M3. Đây là hiện tượng **head-of-line effect** trong expiration.

### Điều này ảnh hưởng đến cách dùng TTL làm trì hoãn retry

Nếu một retry queue chứa message với **nhiều TTL khác nhau**, message ngắn hạn có thể nằm sau message dài hạn. Khi đó nó **không nhất thiết được dead-letter đúng lúc TTL kết thúc**. Vì vậy, một hàng đợi retry duy nhất có per-message expiration khác nhau **không tương đương một delayed-message scheduler có bảo đảm thời điểm chính xác**.

Các chiến lược:

- **Retry buckets**: mỗi queue một TTL cố định (ví dụ 10s, 1m, 5m), phân loại retry theo bucket; vẫn có độ trễ vận hành.
- **Delayed retry capability phù hợp queue/version**: với các RabbitMQ release hỗ trợ delayed retry trên quorum queue, xem tài liệu release và so sánh độ an toàn/tài nguyên với DLX cycle.
- **Job store + scheduler ứng dụng**: lưu `nextAttemptAt` bền vững, worker phát khi đến hạn, phù hợp khi cần deadline chính xác theo nghiệp vụ.
- **Từ chối dùng TTL cho lịch chính xác**: nếu giao dịch bắt buộc thực hiện đúng một thời điểm có ràng buộc chặt, cần bộ lập lịch và kiểm tra deadline ở consumer.

## 14. Retry bằng TTL + DLX: hết hạn chỉ là một bước trung gian

Mô hình phổ biến:

```mermaid
flowchart LR
    PUB["Publisher"] --> MAIN_EX["jobs.exchange"]
    MAIN_EX --> MAIN_Q[("jobs.work")]
    MAIN_Q -->|"Consumer xử lý lỗi tạm"| RETRY_EX["jobs.retry.dlx"]
    RETRY_EX --> RETRY_Q[("jobs.retry.10s / message TTL 10s")]
    RETRY_Q -->|"TTL expire"| MAIN_EX
    MAIN_Q -->|"Quá số lần thử / lỗi cố định"| FAIL_DLX["jobs.failed.dlx"]
    FAIL_DLX --> FAIL_Q[("jobs.failed")]
```

### Ví dụ một vòng xử lý

1. Message M đến `jobs.work`, consumer nhận manual ACK.
2. Gọi dịch vụ ngoài thất bại tạm thời.
3. Ứng dụng reject/nack không requeue để queue nguồn dead-letter sang `jobs.retry.10s` qua DLX (đã cấu hình topology tương ứng).
4. Trong retry queue, message chờ TTL.
5. Khi message hết hạn **và được queue xử lý để dead-letter**, nó quay về exchange/queue chính.
6. Consumer nhận lại, kiểm tra `eventId` và số lần retry theo hợp đồng.

**TTL 10 giây là thời gian chờ tối thiểu có tính tương đối trong queue**, không phải lời hứa callback retry sẽ bắt đầu đúng `T+10.000s`. Tổng thời gian có thể tăng vì enqueue, cleanup, DLX routing, consumer scheduling, prefetch, resource alarms và cluster failover.

### Những rủi ro cụ thể

| Rủi ro | Cách xuất hiện | Cách phòng ngừa |
| --- | --- | --- |
| Retry sớm/hot loop | `basic.nack(requeue=true)` giao lại ngay | Dùng delay policy hoặc job scheduler có giới hạn |
| Retry muộn | TTL expired nhưng entry chưa được dọn/dead-letter | Không dùng TTL như đồng hồ SLA chính xác |
| Mất khi chuyển queue | DLX target thiếu quorum/routing sai | Kiểm thử target, outbox/replay, at-least-once DLX phù hợp |
| Trùng delivery | ACK/confirm mất, dead-letter retry | Consumer idempotency và event ID ổn định |
| Dead-letter cycle | Message quay qua lại giữa queues | Thiết kế rõ DLX keys, giới hạn attempts, tránh chu kỳ không có reject |
| TTL/property bị thay đổi khi DLX | Message được chuyển với metadata TTL khác | Dựa vào `x-death` và nghiệp vụ, không trông TTL gốc tự lặp |
| Phá thứ tự nghiệp vụ | V2 đang ở retry queue, V3 được xử lý | Version gate/pause theo aggregate khi cần strict ordering |
| TTL quá ngắn so với tải | Message expire trước khi consumer đọc | Capacity planning, backpressure, cảnh báo backlog age |

### RabbitMQ bảo vệ khỏi một số dead-letter cycles

RabbitMQ có cơ chế phát hiện một số chu kỳ dead-letter không có rejection và có thể **drop** message để tránh vòng lặp vô hạn. Tuy vậy, không nên dựa vào cơ chế ấy thay cho retry budget. Với event quan trọng, phải thiết kế **số lần thử tối đa, DLQ/quarantine, retention và đường replay**.

### Đặt giới hạn số lần retry ở đâu?

Có thể theo dõi `x-death`/reason khi cấu trúc và semantics của release phù hợp, hoặc dùng attempt state bền vững trong job store. Đừng giả định mỗi lần message quay về đều làm tăng cùng một bộ đếm theo một cách bất biến trên mọi phiên bản/loại queue. Retry decisions nên dựa vào **event ID, error class, budget và business deadline**, tránh chỉ nhìn mỗi lần callback bị gọi.

## 15. Sự kiện expired khác rejected/maxlen/delivery_limit

Không phải message đi vào DLQ đều do TTL. Có nhiều nguyên nhân dead-letter:

| `x-death.reason` | Sự kiện | Điều cần điều tra |
| --- | --- | --- |
| `expired` | Message TTL trong queue đã hết hạn | Queue/publisher TTL, head-of-line, backlog |
| `rejected` | Consumer `basic.reject` hoặc `basic.nack(requeue=false)` | Error handler, poison message, retry policy |
| `maxlen` | Queue vượt length limit, entry bị loại theo overflow | `max-length`/bytes, input rate, overflow strategy |
| `delivery_limit` | Quorum message vượt giới hạn giao trả/attempt theo semantics release | Poison message, crash loop, delivery count |

Nếu **queue TTL** làm queue bị xóa, các message trong queue **không được dead-letter**; do đó không mong tìm record `reason=expired` cho từng message chỉ vì `x-expires`.

## 16. Ví dụ Java Client: quan sát message TTL 1,5 giây

Chương trình lab dưới đây tạo:

- Direct exchange `ttl.lab.input` và một nguồn `ttl.lab.work`.
- DLX `ttl.lab.dead` và queue đích `ttl.lab.expired`.
- Queue nguồn có `x-message-ttl=10000` (10 giây).
- Một message có per-message `expiration="1500"` (1,5 giây), nên TTL hiệu lực là **1,5 giây**.
- Không có consumer trên queue nguồn; chương trình poll queue dead-letter có giới hạn để quan sát.

Đây là **demo vhost riêng**, cố ý khai báo `x-arguments` để nhìn rõ cơ chế. Production nên dùng policy và topology management thay vì thay queue arguments bằng redeclare.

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

public final class MessageExpiryLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Trong production: TLS, credentials/vhost và least privilege.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            String inputExchange = "ttl.lab.input";
            String sourceQueue = "ttl.lab.work";
            String deadExchange = "ttl.lab.dead";
            String deadQueue = "ttl.lab.expired";

            channel.exchangeDeclare(
                    inputExchange, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    deadExchange, BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare(deadQueue, true, false, false, null);
            channel.queueBind(deadQueue, deadExchange, "expired");

            Map<String, Object> queueArgs = new HashMap<>();
            queueArgs.put("x-message-ttl", 10_000);
            queueArgs.put("x-dead-letter-exchange", deadExchange);
            queueArgs.put("x-dead-letter-routing-key", "expired");
            channel.queueDeclare(
                    sourceQueue, true, false, false, queueArgs);
            channel.queueBind(sourceQueue, inputExchange, "work");

            channel.confirmSelect();
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId("expiry-lab-001")
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .expiration("1500")
                            .build();
            byte[] body = "{\"eventId\":\"expiry-lab-001\"}"
                    .getBytes(StandardCharsets.UTF_8);

            channel.basicPublish(
                    inputExchange, "work", true, properties, body);
            channel.waitForConfirmsOrDie(5_000L);
            System.out.println("Publish confirmed; waiting for expiry");

            boolean found = false;
            for (int attempt = 0; attempt < 30; attempt++) {
                GetResponse response = channel.basicGet(deadQueue, false);
                if (response != null) {
                    Object death = response.getProps().getHeaders()
                            .get("x-death");
                    System.out.println("DLQ body: " + new String(
                            response.getBody(), StandardCharsets.UTF_8));
                    System.out.println("x-death: " + death);
                    channel.basicAck(
                            response.getEnvelope().getDeliveryTag(), false);
                    found = true;
                    break;
                }
                Thread.sleep(200L);
            }
            if (!found) {
                System.out.println(
                        "No DLQ message within observation window; "
                        + "inspect source queue, DLX binding and broker.");
            }
        }
    }
}
```

### Điều chương trình chứng minh — và không chứng minh

- Với queue nguồn rỗng và không có consumer, message 1,5 giây có thể hết hạn rồi được đưa vào DLQ; thời điểm thực tế phụ thuộc việc broker dọn entry.
- `waitForConfirmsOrDie` chứng minh broker đã confirm lần publish, **không** chứng minh message vẫn ở queue nguồn hoặc đã tới DLQ.
- Nếu có message khác đang đứng trước message thí nghiệm, quan sát có thể lâu hơn. Dùng vhost/queue lab sạch để dễ diễn giải.
- Không gặp message ở DLQ trong cửa sổ quan sát không đủ chứng minh TTL không hoạt động; kiểm tra topology, queue source, chính sách và logs.
- `basicGet(deadQueue,false)` nhận message với manual ACK; sau khi kiểm tra chương trình ACK để dọn delivery lab.
- Không chạy chương trình này trên queue production đang có dữ liệu; một lần `basicGet`/ACK trên DLQ có thể xóa dữ liệu điều tra.

### Sửa code để thử hai TTL

Thay `expiration("1500")` bằng `expiration("20000")`. Khi queue TTL vẫn là 10.000 ms, effective TTL sẽ là **10 giây**. Với `expiration("0")`, message chỉ có thể được giao ngay (nếu có consumer phù hợp), nếu không nó có thể expire. **Không đòi thử nghiệm hoàn tất đúng ở thời điểm được tính toán**: đây là kiểm thử logic TTL và dead-letter, không phải benchmark real-time scheduler.

## 17. Spring AMQP: cấu hình TTL và dead-letter trong ứng dụng

Spring AMQP cung cấp `QueueBuilder`, `DirectExchange`, `BindingBuilder` và `RabbitTemplate` để mô tả topology/gửi message. Ví dụ này có tiền tố **`ttl.spring`** riêng để không khai báo lại queue Java lab với tập arguments khác.

### 17.1. Topology beans cho môi trường học tập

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
public class SpringTtlTopology {
    @Bean
    DirectExchange inputExchange() {
        return new DirectExchange("ttl.spring.input", true, false);
    }

    @Bean
    DirectExchange expiryExchange() {
        return new DirectExchange("ttl.spring.dlx", true, false);
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable("ttl.spring.work")
                .ttl(10_000)                       // x-message-ttl, 10s
                .deadLetterExchange("ttl.spring.dlx")
                .deadLetterRoutingKey("expired")
                .build();
    }

    @Bean
    Queue expiredQueue() {
        // Không đặt TTL trên DLQ: cần thời gian để điều tra/replay.
        return QueueBuilder.durable("ttl.spring.expired").build();
    }

    @Bean
    Binding workBinding(
            @Qualifier("workQueue") Queue work,
            @Qualifier("inputExchange") DirectExchange input) {
        return BindingBuilder.bind(work).to(input).with("work");
    }

    @Bean
    Binding expiryBinding(
            @Qualifier("expiredQueue") Queue expired,
            @Qualifier("expiryExchange") DirectExchange dlx) {
        return BindingBuilder.bind(expired).to(dlx).with("expired");
    }
}
```

Với `RabbitAdmin` thích hợp, các bean có thể được provision lên RabbitMQ. **Production nên ưu tiên quản lý TTL/DLX bằng policy** và không tùy tiện thay `x-arguments` của queue đã tồn tại, vì redeclare khác thuộc tính có thể trả `406 PRECONDITION_FAILED`.

Ngoài ra, queue type có thể phụ thuộc **vhost default queue type** và phiên bản RabbitMQ. Đoạn cấu hình trên dành cho một vhost lab có loại queue đã được xác định; không tự suy đây là quorum queue và có at-least-once dead-lettering. Nếu cần quorum, phải khai báo/triển khai topology phù hợp ngay từ đầu.

### 17.2. Gửi message với `expiration` riêng

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringExpiryPublisher {
    private final RabbitTemplate rabbitTemplate;

    public SpringExpiryPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishLabEvent(String eventId) {
        String json = "{\"eventId\":\"" + eventId + "\"}";

        rabbitTemplate.convertAndSend(
                "ttl.spring.input",
                "work",
                json.getBytes(StandardCharsets.UTF_8),
                message -> {
                    message.getMessageProperties()
                            .setMessageId(eventId);
                    message.getMessageProperties()
                            .setContentType("application/json");
                    message.getMessageProperties()
                            .setContentEncoding("UTF-8");
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties()
                            .setExpiration("1500");  // 1,5 giây
                    return message;
                });
    }
}
```

`RabbitTemplate.convertAndSend(...)` gửi message nhưng lời gọi trả về không tự chứng minh broker đã confirm hoặc message sẽ được dead-letter thành công. Nếu event quan trọng, cấu hình **correlated publisher confirms + returns**, giữ transactional outbox và phân loại `ACK/NACK/RETURNED/UNKNOWN` như những bài về publisher confirms. TTL không thay thế bất kỳ phần nào của đường bảo đảm gửi.

### 17.3. Quan sát DLQ bằng Spring listener

Trong lab, **không đăng ký consumer cho queue nguồn `ttl.spring.work`**, để message chờ đủ thời gian hết hạn.

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ExpiredMessageObserver {

    @RabbitListener(
            queues = "ttl.spring.expired",
            ackMode = "AUTO")
    public void onDeadLetter(Message message) {
        Object history =
                message.getMessageProperties().getHeaders().get("x-death");

        String eventId =
                message.getMessageProperties().getMessageId();

        System.out.println(
                "Observed DLQ message eventId=" + eventId);
        System.out.println("x-death=" + history);

        // Demo: method return bình thường thì Spring container ACK
        // delivery ở queue DLQ. Production: lưu điều tra/replay
        // trước khi ACK, không nuốt exception.
    }
}
```

**Spring `ackMode="AUTO"`** khác với AMQP `autoAck=true`: Spring container thường ACK **sau khi listener thành công**, không phải ngay khi broker deliver. Ở production, observer không nên chỉ in log rồi ACK mà không có kho dữ liệu/chiến lược giữ dead-letter phục vụ điều tra.

Nếu muốn nhìn message vẫn nằm trong DLQ qua Management UI hoặc `rabbitmqctl`, **tạm không chạy listener này**; khi listener đang hoạt động, DLQ có thể nhanh chóng trở về depth 0 do các message được consume và ACK.

## 18. Producer confirm và consumer acknowledgement tương tác thế nào với TTL?

Một message có thể:

1. Được producer publish và broker **confirm ACK**.
2. Nằm trong queue cho đến khi TTL kết thúc.
3. Bị queue xử lý để expire và **dead-letter** hoặc discard.
4. **Không bao giờ có consumer delivery** trên queue nguồn.

Đây không phải mâu thuẫn: publisher confirm và message TTL phục vụ **hai câu hỏi khác nhau**.

| Cơ chế | Câu hỏi nó trả lời | Không trả lời |
| --- | --- | --- |
| Publisher confirm ACK | Broker xác nhận publish attempt | Message sẽ được consumer xử lý trước deadline? |
| `mandatory` + `basic.return` | Publish route tới ít nhất một queue theo hợp đồng mandatory? | Message không bị expire sau đó? |
| Message TTL | Message chờ ở queue còn đủ điều kiện giao mới không? | Consumer đã hoàn tất side effect? |
| Consumer manual ACK | Delivery hiện tại đã được consumer xác nhận chưa? | Producer đã xác nhận tất cả publish attempts? |
| DLX | Message bị loại vì TTL/reject/limit có đường chuyển tiếp? | Mọi target chắc chắn đã lưu an toàn? |
| Quorum replication | Queue có cơ chế replication và phục hồi theo majority? | Message đã hết hạn có được giữ vô hạn? |
| Business deadline | Tác vụ còn được phép thực hiện theo hợp đồng? | Broker tự hủy mọi thread consumer? |

### Consumer xử lý sau khi message đã được giao

Một consumer nhận M với manual ACK trước TTL deadline. Sau đó callback gọi HTTP trong 45 giây, trong khi TTL chỉ 10 giây. Broker **không tự gửi `basic.nack` thay consumer** chỉ vì đồng hồ TTL của queue vượt ngưỡng khi delivery đang được xử lý. Nếu callback thất bại, phải áp dụng chính sách ACK/NACK/retry riêng; nếu broker thu hồi consumer vì một consumer acknowledgement timeout khác, đó là **cơ chế khác TTL**.

### Khi nào không nên để message expire?

Không nên đặt TTL cực ngắn với event cần **at-least-once business processing không giới hạn thời gian chờ**. Một event OrderCreated mất trước khi consumer online có thể làm state của Billing thiếu hoàn toàn. Với sự kiện quan trọng:

- Giữ event nguồn ở **outbox/event log** đủ lâu để replay.
- Dùng queue durability/quorum và kiểm soát queue limits.
- Đặt message TTL dựa trên **business retention policy** thay vì chỉ để queue depth “đẹp”.
- Bổ sung DLQ có chính sách bảo vệ/đối soát.
- Nếu một message thật sự có thời hạn nghiệp vụ, đánh dấu hết hạn hợp lệ bằng record riêng, không nhầm với mất dữ liệu không thể khôi phục.

## 19. Quan sát thực tế: queue vẫn có message sau TTL có bình thường không?

Có thể bình thường trong các trường hợp cleanup đang chờ. Điều cần điều tra không phải chỉ tổng số message, mà là **vòng đời từng message và những chính sách đang hiệu lực**.

### Metrics/tín hiệu hữu ích

| Tín hiệu | Ý nghĩa | Diễn giải cẩn thận |
| --- | --- | --- |
| `messages_ready` | Số message đang được queue thống kê là ready | Có thể gồm entry expired chưa được cleanup trong tình huống tương ứng |
| `messages_unacknowledged` | Delivery đã giao cho consumer nhưng chưa ACK | Không coi đây là số message đang chờ TTL |
| TTL policy/queue arguments | Thời hạn hiệu lực trên queue | Cần xét thêm per-message `expiration` và operator policy |
| DLQ depth | Message đã đến queue đích và chưa được consume | DLQ depth 0 không tự chứng minh không có expiry |
| Dead-letter rate/reason | Tốc độ bị chuyển, nguyên nhân như `expired` | Phụ thuộc metrics và công cụ quan sát được bật |
| Queue memory/disk | Tài nguyên broker đang dùng | Expired entries có thể chậm giải phóng nếu chưa cleanup |
| Consumer count/delivery rate | Queue có tiến triển tới head không | Không có consumer có thể làm entry expire phía sau chậm được dọn |
| Quorum health/leader availability | Queue có thể xử lý và replicate không | Thiếu majority khác với việc TTL chưa tới |
| Publisher returns/confirms | Publish có được broker xử lý và route không | Không nói message còn ở queue sau TTL |

### Các lệnh CLI

```bash
# Kiểm tra cấu hình và thống kê queues trong một vhost cụ thể.
rabbitmqctl list_queues -p / \
  name type durable arguments \
  messages_ready messages_unacknowledged consumers

# Những policy đang được áp cho vhost.
rabbitmqctl list_policies -p /

# Kiểm tra exchange và binding tới DLQ.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key

# Sức khỏe node, disk/memory và trạng thái cluster.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Cú pháp/các cột thực tế có thể khác theo RabbitMQ release và quyền tài khoản. Có thể sử dụng Management HTTP API hoặc Prometheus exporter khi được bật, nhưng **không dùng số liệu queue depth như bằng chứng message đã được xử lý nghiệp vụ**.

### Cách xác minh một event cụ thể an toàn

Nếu `eventId=evt-1001` có hạn 5 phút:

1. Tra producer outbox: event được commit khi nào, publish attempt nào, confirm/return ra sao?
2. Tra queue settings và **vhost** thật; không tự suy queue có TTL chỉ vì tên queue có chữ `ttl`.
3. Kiểm tra queue nguồn có consumer chưa, backlog head-of-line và loại queue.
4. Tra DLQ/observability để tìm `x-death.reason=expired` (nếu có DLX).
5. Đối soát DB subscriber: event đã được xử lý trước khi expire chưa?
6. Phân loại `PROCESSED`, `EXPIRED_AND_ROUTED_TO_DLQ`, `EXPIRED_AND_DISCARDED`, `PENDING_CLEANUP` hoặc `UNKNOWN` theo chứng cứ.
7. Chỉ replay khi nghiệp vụ vẫn cho phép và consumer idempotent.

Không đưa `eventId` hoặc body chứa thông tin nhạy cảm thành **metrics label** có cardinality cao. Sử dụng log/trace/DB audit có thời gian lưu và phân quyền phù hợp.

## 20. Runbook: “TTL 60 giây nhưng message sau 2 phút vẫn còn”

### Bước 1 — Xác định đã đọc đúng queue chưa

Kiểm tra vhost, queue name và queue type. Một exchange có thể fanout tới nhiều queue, nên bản message quan sát được có thể là bản ở một queue **không cấu hình TTL**.

### Bước 2 — Kiểm tra TTL hiệu lực

Đọc policy `message-ttl`, argument `x-message-ttl` và `expiration` của message nếu có bằng chứng hợp lệ. Đơn vị đều là **mili-giây**; `"60000"` là 60 giây chứ không phải 60 phút.

### Bước 3 — Đo từ thời điểm enqueue

Đừng tính từ `createdAt` trong business payload nếu publish bị chậm 3 phút ở outbox. Cần biết khi nào bản message thực tế được đưa vào queue.

### Bước 4 — Phân biệt ready và unacked

Message đã được giao cho consumer với `autoAck=false` có thể đang **unacknowledged**; lúc ấy vấn đề là consumer callback/ACK chứ không phải một message ready chưa được cleanup do TTL.

### Bước 5 — Xem head-of-queue

Nếu dùng per-message TTL với nhiều giá trị, message đã hết hạn có thể đứng sau message còn hợp lệ. Đừng mong tất cả chúng đồng loạt biến mất khỏi metrics đúng tại deadline.

### Bước 6 — Kiểm tra DLX

Nếu source queue đã giảm nhưng DLQ không tăng, hãy kiểm tra **DLX tồn tại, binding, dead-letter routing key, queue target và quorum availability**. Dead-letter mặc định có cửa sổ mất khi chuyển; phải đối soát nguồn event.

### Bước 7 — Kiểm tra policy mới thay đổi

Nếu vừa thay TTL cho queue đang có backlog, có thể có làn sóng expiry hoặc cleanup không đều. Theo dõi trong nhiều mốc thời gian, không chạy lệnh purge trên production để “ép” kiểm tra.

### Bước 8 — Kiểm tra source of truth

Nếu event bắt buộc xử lý chưa có kết quả ở subscriber, kiểm tra outbox/replay source. **Message hết hạn không tự có nghĩa business event được phép bỏ qua**. Quyết định phải dựa trên hợp đồng nghiệp vụ.

### Bước 9 — Thay đổi an toàn

Nếu TTL quá thấp so với queue latency p99, tăng TTL hoặc năng lực consumer **theo kế hoạch và policy**, sau khi đánh giá bảo mật/retention. Nếu mục tiêu là chạy job đúng giờ, dùng scheduler riêng và giữ `expiresAt`/`nextAttemptAt` trong dữ liệu bền vững.

### Bước 10 — Xác minh lại

Tạo event ID lab mới, ghi mốc enqueue, quan sát DLQ `x-death`, kiểm tra subscriber không nhận message quá hạn, và xác nhận hệ thống không mất event quan trọng khi có sự cố.

## 21. Bảng giải thích nhanh các kết quả khó hiểu

| Quan sát | Có phải RabbitMQ sai TTL? | Nguyên nhân thường gặp |
| --- | --- | --- |
| M đã quá TTL nhưng queue depth vẫn cao | **Chưa chắc** | Entry expired chờ cleanup ở phía sau queue |
| Source queue trống, DLQ trống | **Không kết luận được** | Không có DLX, routing sai, DLQ đã consume, discard |
| Message được consumer nhận sau thời gian deadline theo đồng hồ app | **Chưa chắc** | Broker đã gửi delivery trước deadline; network/scheduling race |
| Consumer xử lý hơn TTL nhưng vẫn ACK | **Không trái nghĩa TTL** | TTL queue không phải processing timeout |
| Message bị requeue rồi hết hạn ngay | **Có thể đúng** | Requeue giữ expiry time gốc |
| Queue bị xóa sau `x-expires`, không thấy DLQ | **Đúng semantics** | Queue TTL xóa cả queue, không dead-letter nội dung |
| Per-message TTL 2s, queue TTL 10s, expire khoảng 2s | **Đúng** | Lấy TTL nhỏ hơn |
| Message có `expiration="20000"` nhưng hết sau 5s | **Có thể đúng** | Queue có `x-message-ttl=5000`/operator limit |
| Confirm ACK, rồi message expire | **Đúng** | Publish confirm không ngăn TTL sau này |
| DLQ nhận nhiều bản cùng event ID | **Có thể đúng trong at-least-once** | Retry/republish sau outcome unknown; cần dedup |
| TTL=0 nhưng đôi lúc consumer vẫn nhận | **Đúng cơ chế** | Có thể giao ngay khi consumer sẵn sàng |
| Bật DLX mà message mất khi target không có quorum | **Có thể xảy ra** | Dead-letter mặc định không chờ confirm target |

## 22. Bài thực hành

### Lab A — Message TTL 2 giây

1. Trên vhost lab, tạo queue nguồn và DLQ qua direct DLX.
2. Cấu hình queue nguồn `x-message-ttl=2000`.
3. Publish một event JSON persistent, không đăng ký consumer nguồn.
4. Quan sát queue nguồn và DLQ sau 1 giây, 2 giây, 3 giây, 5 giây.
5. Xác minh `x-death.reason=expired` khi message thật sự vào DLQ.

**Câu hỏi:** DLQ xuất hiện đúng 2.000 ms sau enqueue không? Vì sao không nên hứa thời điểm chính xác?

### Lab B — Per-message TTL ngắn hơn queue TTL

1. Queue có `x-message-ttl=10000`.
2. Publish M1 với `expiration="1500"`, M2 với `expiration="20000"`.
3. Không dùng consumer trên source trong giai đoạn quan sát.
4. So sánh deadline lý thuyết: M1 1,5 giây; M2 10 giây.
5. Kiểm tra thời điểm cleanup có thể không trùng deadline.

### Lab C — Message ngắn hạn đứng sau message dài hạn

1. Tạo queue classic lab không có queue-wide TTL.
2. Publish M1 expiration 10 phút, sau đó M2 expiration 2 giây.
3. Không cho consumer nhận M1.
4. Theo dõi thống kê queue và DLQ sau 5 giây.
5. Sau đó xử lý M1 để M2 tới head và quan sát việc loại/dead-letter.

**Điểm kiểm tra:** expired message có thể vẫn bị tính trong queue statistics trước khi được cleanup.

### Lab D — Thay TTL policy trên queue có backlog

1. Tạo queue lab với hàng trăm event synthetic và không có TTL.
2. Dừng consumer, ghi nhận số ready và metadata thời điểm enqueue.
3. Thêm policy TTL ngắn theo regex **chỉ khớp queue lab**.
4. Quan sát việc queue chuyển expired entries và lưu lượng dead-letter.
5. Phân tích khác biệt giữa logical expiration, cleanup, DLQ ingress.

Không áp policy ngắn lên queue production để kiểm thử.

### Lab E — TTL bằng 0

1. Trên queue lab mới, đặt message TTL bằng 0.
2. Thử publish khi không có consumer, rồi khi consumer đã đăng ký sẵn.
3. Bật `mandatory=true` và publisher confirms để quan sát returns/ACK.
4. Xác định vì sao TTL=0 không biến message expiry thành `basic.return`.
5. Lặp lại nhiều lần để thấy hành vi phụ thuộc khả năng giao ngay.

### Lab F — Consumer nhận trước TTL nhưng ACK sau TTL

1. Đặt TTL 5 giây, consumer manual ACK với `prefetch=1`.
2. Consumer nhận trong giây đầu, xử lý giả lập 8 giây rồi ACK.
3. Xác minh TTL **không tự hủy thread xử lý**.
4. Trong lab riêng, ngắt connection trước ACK để quan sát requeue và expiry time gốc.
5. Đối soát business effect/idempotency khi có redelivery.

### Lab G — Thiếu DLX hoặc binding sai

1. Tạo source queue lab có TTL ngắn, lần đầu **không cấu hình DLX**.
2. Cho message expire, xác minh không có queue đích để lưu.
3. Tạo queue nguồn **khác** với DLX nhưng binding sai.
4. Quan sát kết quả và RabbitMQ logs.
5. Sửa topology để message mới được dead-letter đúng.

Không chỉnh DLX/binding của queue production đang có dữ liệu.

### Lab H — Queue TTL khác message TTL

1. Tạo queue classic non-durable lab `x-expires=3000` với một message **không có message TTL**.
2. Đảm bảo queue không có consumer, không redeclare và không gọi `basic.get` trong thời gian quan sát.
3. Quan sát queue tự bị xóa sau khoảng không sử dụng.
4. Xác minh nội dung queue **không được dead-letter** chỉ vì queue expired.
5. So sánh với queue khác dùng `x-message-ttl=3000`.

### Lab I — Retry delay qua TTL và DLX

1. Tạo `work`, `retry.10s` và `failed` với DLX/bindings rõ ràng.
2. Cho consumer gặp lỗi tạm, chuyển sang retry queue theo chính sách.
3. Quan sát thời gian từ lúc vào retry queue đến khi quay về work.
4. Đảm bảo giới hạn số lần thử và chống duplicate.
5. Giải thích vì sao dùng một retry queue với TTL khác nhau có thể tạo head-of-line effect.

### Lab J — Quorum at-least-once dead-lettering

1. Dùng cluster lab có quorum queue nguồn và DLQ target đã provision.
2. Bật chính sách at-least-once DLX theo đúng điều kiện release.
3. Cho target tạm không khả dụng theo quy trình lab được phép.
4. Theo dõi source dead-letter pending và target khi phục hồi.
5. Kiểm tra rằng at-least-once chuyển tiếp **không đồng nghĩa exactly-once**, duplicate ở target vẫn cần được xử lý.

Không cố tình làm mất quorum trên production.

## 23. Câu hỏi tự kiểm tra

1. TTL của một message trong RabbitMQ bắt đầu từ lúc producer tạo event hay lúc bản message vào queue?
2. “Message đã hết hạn” và “message đã được dọn khỏi queue” khác nhau như thế nào?
3. RabbitMQ có bảo đảm message hết hạn vẫn được trả qua `basic.get` không?
4. Vì sao một message hết hạn có thể còn trong `messages_ready`?
5. Khi classic queue có per-message TTL, điều kiện nào thường làm expired entry được dọn/dead-letter?
6. Quorum queue thực hiện dead-letter message hết hạn theo vị trí nào?
7. Nếu một publish route tới ba queue có TTL khác nhau, message có chết đồng thời ở cả ba queue không?
8. `x-message-ttl=5000` và `expiration="2000"` cho TTL hiệu lực bao lâu?
9. Vì sao `expiration` phải là chuỗi số, còn `x-message-ttl` là số nguyên?
10. Message TTL bằng 0 có tương đương mandatory return không?
11. Consumer nhận delivery trước deadline rồi xử lý 40 giây: TTL 10 giây có tự hủy callback không?
12. Requeue có tự reset expiry time ban đầu của message không?
13. Vì sao có thể nhận message từ socket sau deadline dù broker không chủ động deliver message đã expired?
14. Publisher confirm ACK có bảo đảm message không expire trong queue sau đó không?
15. Message hết TTL có tự động đi vào DLQ khi không có DLX không?
16. Khi queue itself bị xóa do `x-expires`, các message trong nó có được dead-letter từng cái không?
17. Dead-letter mặc định có cửa sổ mất message trong tình huống target thiếu quorum không?
18. Quorum at-least-once dead-lettering khác cơ chế mặc định ở đâu?
19. Vì sao retry qua một queue có per-message TTL khác nhau có thể bị chậm không dự đoán?
20. Làm sao chứng minh một event hết hạn đã được xử lý hoặc còn nguồn replay?
21. Tại sao đặt TTL policy ngắn hơn trên queue đang có backlog phải được xem là thay đổi có rủi ro?
22. Nếu event đã quá business deadline nhưng vừa mới vào queue, message TTL có tự giúp không?
23. Thông tin `x-death.reason=expired` có phải là consumer NACK không?
24. Vì sao DLQ depth bằng 0 không chứng minh chưa từng có message hết hạn?
25. Khi nào nên dùng job scheduler/deadline ở ứng dụng thay vì coi TTL là công cụ lên lịch chính xác?

## 24. Tài liệu tham khảo chính thức

- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL theo queue/per-message, giá trị 0, thời điểm expiration, head-of-queue và queue TTL.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): các nguyên nhân dead-letter, routing, `x-death`, nguy cơ mất khi chuyển và an toàn của DLX.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum replication, at-least-once dead-letter strategy và các ràng buộc nguồn/đích.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): message/queue TTL, priority và các đặc điểm của classic queue.
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): tương tác giữa ưu tiên message và việc dọn message hết hạn theo queue type.
- [RabbitMQ — Queue Length](https://www.rabbitmq.com/docs/maxlength): overflow và giới hạn dung lượng, cần phân biệt với TTL.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): độc lập giữa publisher confirm, consumer ACK/NACK và TTL.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publish message, message properties và callback.
- [Spring AMQP — RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): consumer container, ACK mode và xử lý delivery.

## 25. Ghi nhớ

**Message hết hạn theo TTL sẽ không còn đủ điều kiện được RabbitMQ giao mới cho consumer, nhưng không bắt buộc được dọn vật lý hoặc dead-letter đúng tại mili-giây deadline.** RabbitMQ cố gắng loại message đã hết hạn sớm, song thời điểm cleanup có thể phụ thuộc vị trí entry trong queue (đặc biệt **head-of-queue**), loại queue, thay đổi policy và tình trạng broker. Những entry đã expired nhưng chưa được dọn có thể vẫn chiếm tài nguyên và được tính trong thống kê queue.

**Per-queue `message-ttl` và per-message `expiration` lấy giá trị nhỏ hơn; mỗi queue xét TTL độc lập.** Message được giao trước deadline không tự bị hủy khi consumer còn xử lý; requeue giữ expiry time ban đầu. TTL không thay cho business deadline, consumer acknowledgement timeout hay một scheduler chính xác.

**Khi message expire, nó chỉ đi vào DLQ nếu source queue có DLX và routing/target hợp lệ.** Chuyển dead-letter mặc định có thể mất message; quorum at-least-once dead-lettering giảm rủi ro trong các điều kiện được hỗ trợ nhưng vẫn có thể duplicate. **Queue TTL `x-expires` xóa cả queue không sử dụng và không dead-letter từng message bên trong**, khác hẳn message TTL. Muốn bảo đảm công việc không mất, cần publisher confirms, nguồn replay/outbox, DLX an toàn, consumer idempotent, giới hạn tải, giám sát và đối soát với hệ thống nghiệp vụ — chứ không chỉ đặt một con số TTL.
