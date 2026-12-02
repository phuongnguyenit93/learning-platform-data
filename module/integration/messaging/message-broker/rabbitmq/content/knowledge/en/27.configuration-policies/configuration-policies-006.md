# Cấu hình TTL, DLX, giới hạn queue bằng policy

## Mục tiêu học tập

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, producer gửi sự kiện qua **exchange**, broker định tuyến theo **binding/routing key** vào **queue**, và consumer xử lý, ACK/NACK. Tuy nhiên, khi consumer ngừng hoạt động hoặc tăng tải đột ngột, queue có thể tích lũy hàng triệu message; khi message đã quá hạn nghiệp vụ hoặc xử lý thất bại, cần quyết định có bỏ, dead-letter, lưu để điều tra hay phát lại.

Chương **Cấu hình và chính sách** giới thiệu cách quản lý hành vi của queue bằng **RabbitMQ policy** thay vì nhúng cứng mọi tham số vào mã Java/Spring AMQP. Bài này tập trung vào ba nhóm tham số:

1. **TTL**: `message-ttl` (thời gian sống của message trong queue), `expires` (thời gian không dùng đến trước khi queue bị xóa).
2. **DLX (Dead Letter Exchange)**: `dead-letter-exchange` và `dead-letter-routing-key`, nơi chuyển message đã hết hạn hoặc bị từ chối.
3. **Giới hạn queue**: `max-length`, `max-length-bytes` và `overflow` để kiểm soát backlog và phản ứng khi queue đầy.

Học xong, bạn có thể:

- Dùng `rabbitmqctl set_policy`, Management UI/API để khai báo, xem và cập nhật policy theo vhost/regex.
- Giải thích đúng thời điểm message hết hạn, hành vi dead-letter, phân biệt giới hạn số message với tổng byte.
- Hiểu sự khác nhau giữa **regular policy**, **client `x-arguments`** và **operator policy**, cũng như precedence/priority.
- Viết topology Spring Boot bằng `Queue`/`DirectExchange`/`Binding` mà không hardcode TTL/DLX/length; kiểm thử các policy trên RabbitMQ lab.
- Lập kế hoạch rollout và rollback policy an toàn, tránh vô tình xóa backlog, drop event hay cấu hình DLQ thành vòng lặp.

> **Phạm vi:** RabbitMQ AMQP 0-9-1, queue classic/quorum và Java/Spring AMQP. Các key policy được nêu theo tài liệu RabbitMQ 4.x; mức độ hỗ trợ thay đổi theo **loại queue**. RabbitMQ Streams có retention riêng, không đồng nhất với TTL của classic/quorum queue. Với Spring Boot 3.x và 4.0–4.1 dùng `spring-boot-starter-amqp`; từ Spring Boot 4.2 dùng `spring-boot-starter-rabbitmq` cho AMQP 0-9-1.

## 1. Policy là gì và giải quyết vấn đề nào?

RabbitMQ **policy** là cấu hình dạng JSON cho một tập queue/exchange phù hợp với **regex tên tài nguyên trong một virtual host**. Policy có thể được cập nhật khi broker đang chạy và áp dụng cho queue hiện có hoặc queue được tạo sau này, tùy key và loại queue.

```mermaid
flowchart LR
    P["Order publisher"] -->|"order.created"| E{{"orders.events<br/>direct exchange"}}
    E --> Q[("lab.orders.work.q")]
    Q --> C["Billing consumer"]
    POL["Regular policy<br/>message-ttl<br/>dead-letter-exchange<br/>max-length<br/>overflow"] -.-> Q
    Q -->|"expired / reject / overflow"| D{{"lab.orders.dlx"}}
    D -->|"orders.failed"| DLQ[("lab.orders.dead.q")]
    OPS["Operator policy<br/>resource guardrails"] -.-> Q
```

Ví dụ, một ứng dụng Spring Boot đang khai báo queue `lab.orders.work.q` không cần redeploy chỉ để thay `message-ttl` từ 60 giây lên 90 giây, nếu tham số này **chỉ được điều khiển bằng policy**. Việc cập nhật policy sẽ làm RabbitMQ áp dụng lại cấu hình cho queue khớp regex.

### Vì sao không đặt toàn bộ vào x-arguments trong code?

```java
// Cách gắn chặt cấu hình vận hành vào code:
Queue queue = QueueBuilder.durable("lab.orders.work.q")
        .ttl(60_000)
        .deadLetterExchange("lab.orders.dlx")
        .deadLetterRoutingKey("orders.failed")
        .maxLength(1_000)
        .build();
```

Đoạn trên cho thấy cách tạo queue với `x-message-ttl`, `x-dead-letter-exchange` và `x-max-length`. Nó hợp lệ trong một số ứng dụng nhỏ, nhưng bất tiện khi cần đổi policy mà không deploy lại hoặc thay đổi các queue đang tồn tại. Nếu queue đã có tham số khai báo không tương thích, redeclare có thể bị broker từ chối bằng `PRECONDITION_FAILED`.

**Cách ưu tiên cho bài này:** mã ứng dụng quản lý **tên queue/exchange/binding**, còn TTL, DLX, giới hạn backlog và overflow nằm trong policy đã được quản trị. Với tham số bắt buộc cố định lúc khai báo, như **queue type** (`x-queue-type`) hoặc số mức priority classic queue (`x-max-priority`), vẫn phải quyết định tại thời điểm tạo queue; không dùng policy để đổi queue type từ classic sang quorum.

## 2. Cấu trúc và phạm vi của một policy

Một policy có năm thuộc tính cốt lõi:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `name` | Tên policy trong vhost | `lab-orders-guard` |
| `pattern` | Regex khớp tên queue/exchange | `^lab\.orders\.work\.q$` |
| `definition` | JSON các tham số policy | `{"message-ttl":60000}` |
| `priority` | Độ ưu tiên nếu nhiều regular policy cùng match | `10` |
| `apply-to` | Chỉ áp dụng cho queue, exchange, classic/quorum/stream... | `queues` |

**Chú ý:** policy thuộc **một vhost**. Hai queue cùng tên trong hai vhost khác nhau không mặc nhiên dùng cùng policy. Trong ví dụ, các lệnh mặc định chạy trên vhost `/`; môi trường khác phải thêm `-p <vhost>`, chẳng hạn `-p /orders-lab`, vào lệnh quản trị.

### Viết regex có chủ đích

| Pattern | Khớp với | Rủi ro |
| --- | --- | --- |
| `.*` | Gần như tất cả tên queue trong phạm vi `apply-to` | Có thể làm TTL/DLX ảnh hưởng cả queue không liên quan |
| `^lab\.orders\.` | Các queue bắt đầu bằng `lab.orders.` | Có thể bao gồm cả DLQ/retry queue của domain |
| `^lab\.orders\.work\.q$` | Chỉ queue `lab.orders.work.q` | Thích hợp kiểm thử một queue rõ ràng |
| `^lab\.orders\.(created|cancelled)\.q$` | Hai queue tên cụ thể theo domain | Phù hợp nhiều queue đã thống nhất contract |

Regex `.` không escape là ký tự đại diện cho **bất kỳ một ký tự**, vì vậy `^lab.orders` có thể khớp hơn mong muốn. Dùng `\.` để khớp dấu chấm thật.

### Một queue áp dụng bao nhiêu regular policy?

RabbitMQ chọn **tối đa một regular policy** cho mỗi queue/exchange khi có nhiều policy cùng khớp. Policy với **priority lớn hơn** được ưu tiên; nếu priority bằng nhau, kết quả lựa chọn có thể không xác định. RabbitMQ **không tự cộng dồn** một policy TTL và một policy DLX chỉ vì cả hai khớp queue.

Vì vậy, nếu muốn cùng lúc có **TTL + DLX + max-length + overflow** trên một queue, phương án đơn giản nhất là **đặt cả bốn nhóm key vào cùng một policy**. Operator policy là tầng cấu hình riêng, được xử lý theo quy tắc merging dành cho operator, không phải một regular policy thứ hai để bổ sung tùy ý.

## 3. TTL: message và queue là hai thứ khác nhau

### 3.1. Message TTL — `message-ttl`

`message-ttl` giới hạn thời gian message được giữ **trong một queue**, tính bằng **mili giây**. Ví dụ:

```json
{
  "message-ttl": 60000
}
```

Đây là **60 giây**, không phải 60 giây kể từ khi consumer nhận message. Nếu một publish đi vào hai queue, mỗi queue có thể có TTL khác nhau và message có thể hết hạn ở queue A nhưng vẫn còn ở queue B.

- Giá trị là **số nguyên không âm** tính bằng millisecond; `0` có nghĩa message hết hạn gần như ngay khi tới queue nếu không được giao ngay cho consumer.
- TTL được áp dụng cho **message chờ** trong queue. Một consumer đã nhận message và đang xử lý không bị RabbitMQ “thu hồi ACK” chỉ vì queue TTL hết hạn.
- RabbitMQ bảo đảm expired messages không được deliver như message hợp lệ sau expiry; nhưng việc **dọn tài nguyên và dead-letter** có thể chưa diễn ra đúng tại mốc thời gian tuyệt đối, nhất là khi message đã hết hạn nằm sau message khác.
- Requeue/redelivery **không làm mới** TTL đã tính của message như một yêu cầu mới.
- Thay policy TTL trên queue đang có backlog có thể làm các message cũ **hết hạn ngay theo giá trị mới**, gây sự thay đổi số message đột ngột.

Với per-message TTL (`expiration` do publisher gắn), nếu đồng thời có per-queue TTL, thời hạn hiệu lực là thời hạn ngắn hơn. Per-message `expiration` là **chuỗi biểu diễn số mili giây** trong AMQP 0-9-1 properties; không phải key `message-ttl` của policy.

### 3.2. Queue TTL — `expires`

`expires` lại quyết định thời gian **queue không được sử dụng** trước khi RabbitMQ xóa **toàn bộ queue**:

```json
{
  "expires": 1800000
}
```

Giá trị `1800000` là **30 phút**. Một queue được xem là không còn được sử dụng khi không có consumer, không được redeclare gần đây và không có `basic.get` trong khoảng thời gian tương ứng. Queue có thể được xóa sau khi đủ thời gian, nhưng không có cam kết xóa đúng từng mili giây.

**Cảnh báo rất quan trọng:** khi **cả queue hết hạn**, các message còn trong queue **không được dead-letter** do sự kiện queue bị xóa. Queue TTL vì vậy không phải cách “đưa backlog còn lại sang DLQ”!

Queue expiration phù hợp chủ yếu cho **queue tạm**, ví dụ reply queue RPC không còn requester. Không nên tùy tiện đặt `expires` trên queue nghiệp vụ durable mà ứng dụng cần giữ trong thời gian bảo trì hoặc downtime dài, vì queue có thể bị xóa cùng toàn bộ backlog.

| Thuộc tính | `message-ttl` | `expires` |
| --- | --- | --- |
| Đối tượng hết hạn | Từng message trong queue | **Bản thân queue** |
| Đơn vị | Mili giây | Mili giây |
| Giá trị `0` | Có nghĩa expiry ngay nếu chưa deliver | **Không hợp lệ**: phải lớn hơn 0 |
| Có tạo dead-letter? | Có thể, nếu queue có DLX và định tuyến phù hợp | **Không**, khi xóa cả queue |
| Trường hợp sử dụng | Đơn hàng chờ quá hạn, retry delay, dữ liệu thời gian thực có hạn | Reply queue tạm hoặc queue không cần giữ lâu |

### 3.3. Đặt message TTL bằng policy

Ví dụ riêng, chỉ áp dụng cho một queue đã chọn:

```bash
rabbitmqctl set_policy lab-orders-ttl \
  '^lab\.orders\.work\.q$' \
  '{"message-ttl":60000}' \
  --apply-to queues --priority 10
```

Đây là ví dụ độc lập để hiểu syntax. **Khi cần DLX và giới hạn queue trên cùng queue**, hãy dùng **policy tổng hợp** ở mục 6 thay vì tạo đồng thời ba regular policy chồng nhau có priority khác nhau.

### 3.4. TTL và thời điểm dead-letter

```mermaid
flowchart TD
    P["Publish OrderCreated"] --> Q[("Queue<br/>message-ttl=60s")]
    Q --> C{"Consumer nhận<br/>trước khi TTL hết?"}
    C -->|"Có"| W["Xử lý + ACK/NACK"]
    C -->|"Không"| X["Expired"]
    X --> D{"Có DLX và binding<br/>hợp lệ?"}
    D -->|"Có"| DLQ[("Dead-letter queue")]
    D -->|"Không"| DROP["Message không được giữ lại"]
```

TTL **không** thay thế retry/backoff hoặc cam kết xử lý. Message có thể hết hạn khi producer gửi nhưng consumer ngừng hoạt động; nếu nghiệp vụ bắt buộc xử lý mọi đơn hàng, đặt TTL ngắn chỉ để giảm queue depth có thể gây mất sự kiện quan trọng.

## 4. DLX: chuyển message đã chết sang nơi xử lý khác

**Dead Letter Exchange** là exchange bình thường, được broker dùng để **republish** message từ queue nguồn khi một trong các tình huống sau xảy ra:

1. Consumer `basicReject(tag, false)` hoặc `basicNack(tag, false, false)`.
2. Message trong queue **hết TTL**.
3. Queue vượt **max-length/max-length-bytes** và broker phải loại message theo overflow policy.
4. **Quorum queue** vượt `delivery-limit` (khi được cấu hình/hỗ trợ).

Ngược lại, **consumer ACK thành công** không làm dead-letter, `basicNack(tag, false, true)` yêu cầu **requeue** chứ không đưa sang DLX, và **queue bị xóa vì expires** cũng không dead-letter backlog. <https://www.rabbitmq.com/docs/dlx>

### 4.1. Hai key DLX quan trọng

```json
{
  "dead-letter-exchange": "lab.orders.dlx",
  "dead-letter-routing-key": "orders.failed"
}
```

- `dead-letter-exchange` là **tên exchange trong cùng vhost** được dùng khi dead-letter.
- `dead-letter-routing-key` là **routing key mới** broker sử dụng khi republish. Nếu không đặt, message thường giữ các routing key từ lần publish trước theo quy tắc của RabbitMQ.
- DLX **không tự tạo** queue đích. Phải có exchange, queue và binding tương ứng để message có chỗ đến.

Ví dụ direct DLX:

```text
Publisher --order.created--> lab.orders.events
                                   |
                                   v
                            lab.orders.work.q
                               |  |  |
                     TTL expired |  | basic.nack(requeue=false)
                            overflow |
                               |  |  |
                               v  v  v
                              lab.orders.dlx
                                 |
                       orders.failed binding
                                 |
                                 v
                            lab.orders.dead.q
```

### 4.2. Thiếu DLX hoặc sai routing dẫn tới điều gì?

Nếu queue có `dead-letter-exchange` nhưng exchange đích không tồn tại đúng lúc broker cần dead-letter, message có thể bị mất. Nếu DLX tồn tại nhưng **không có binding nào match `orders.failed`**, message cũng có thể không được giữ. Một publisher ACK cho lần gửi ban đầu **không bảo đảm** lần republish nội bộ này thành công.

Vì vậy, phải kiểm tra **toàn tuyến**:

- DLX có tồn tại, kiểu exchange chính xác không?
- DLQ đã được tạo và binding đúng routing key chưa?
- Broker có quyền và có khả năng ghi message đến đích không?
- DLQ có TTL/max-length khác làm message biến mất trước khi điều tra không?

**Quyền tại lúc khai báo queue:** RabbitMQ kiểm tra quyền `configure` trên queue, `read` trên queue và `write` trên DLX đối với người dùng khai báo queue có DLX, theo mô hình quyền được tài liệu RabbitMQ mô tả. Đội platform nên cấp quyền có chủ đích, không mở regex quyền toàn vhost chỉ để sửa lỗi triển khai.

### 4.3. Không tự coi DLX là bảo đảm “không mất dữ liệu”

Dead-lettering là một lần publish nội bộ. Ở cấu hình mặc định, broker có thể chuyển message mà **không chờ publisher confirm nội bộ**, nên sự cố đích có thể làm mất message. Quorum queues hỗ trợ cơ chế **at-least-once dead-lettering** khi được bật và cấu hình đúng; cần đánh giá giới hạn, lưu lượng, destination availability, tài nguyên và operator policy trước khi dùng. <https://www.rabbitmq.com/docs/dlx>

Với dữ liệu tài chính/đơn hàng không chấp nhận mất, DLQ chỉ là một phần; vẫn cần producer outbox, publisher confirms, consumer idempotency, giám sát backlog và phương án replay/đối soát.

### 4.4. Tránh vòng lặp dead-letter

Nếu queue A có DLX dẫn về chính A hoặc tạo chuỗi A → B → A không được kiểm soát, các message có thể lặp hoặc bị RabbitMQ loại trong một số chu kỳ không có explicit rejection. Hãy vẽ sơ đồ trước khi cấu hình retry bằng TTL + DLX:

```text
Consumer NACK requeue=false
    -> retry.exchange
    -> retry.queue (message-ttl=10s)
    -> original.exchange
    -> work.queue
```

Nếu thực sự thiết kế retry kiểu trên, cần **giới hạn số lần thử**, backoff, idempotency, DLQ cuối cùng và bảo đảm routing ổn định. Quorum queues các phiên bản mới có tính năng delayed retry riêng; không nên tự tạo một vòng dead-letter vô hạn chỉ vì “chờ 10 giây rồi thử lại”.

### 4.5. Theo dõi nguyên nhân qua `x-death`

RabbitMQ bổ sung `x-death` header vào message AMQP 0-9-1 khi dead-letter, có thông tin queue nguồn, reason (`expired`, `rejected`, `maxlen`, `delivery_limit` tùy trường hợp) và số lần. Có thể kiểm tra header bằng Java/Spring AMQP:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "lab.orders.dead.q")
public void inspectDeadLetter(Message message) {
    Object xDeath = message.getMessageProperties()
            .getHeaders().get("x-death");
    System.out.println("dead-letter history = " + xDeath);
}
```

Đây là mã minh họa quan sát metadata. Trong production, tránh log toàn bộ body hoặc header nhạy cảm; `x-death` không thay thế **business retry counter** được kiểm soát ở tầng ứng dụng cho mọi workflow.

## 5. Giới hạn queue: max-length, max-length-bytes và overflow

Khi consumer tắt hoặc xử lý chậm hơn publish rate, queue có thể tăng backlog. RabbitMQ cho phép đặt:

| Key policy | Kiểu | Ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| `max-length` | Số nguyên không âm | `1000` | Giới hạn số message tính theo quy tắc của queue |
| `max-length-bytes` | Số nguyên không âm | `10485760` | Giới hạn tổng byte **body** của các message tính vào length |
| `overflow` | Chuỗi | `drop-head` | Khi vượt giới hạn, loại message cũ ở đầu queue |
| `overflow` | Chuỗi | `reject-publish` | Từ chối message mới khi queue đầy, có thể báo NACK cho publisher confirm |
| `overflow` | Chuỗi | `reject-publish-dlx` | Từ chối publish mới **và** dead-letter message bị từ chối theo hỗ trợ của queue |

Nếu cả `max-length` và `max-length-bytes` được đặt, **giới hạn nào bị chạm trước sẽ có hiệu lực**. `max-length-bytes` dựa trên **body bytes**, không bao gồm toàn bộ overhead metadata, index, replication hoặc các chi phí disk khác.

**Điểm dễ nhầm:** giới hạn length của classic queue chủ yếu tính các message **ready**, không phải các message đang ở trạng thái **unacked** trên consumer. Đối với quorum queue, một số message delayed/retry và pending at-least-once dead lettering cũng được tính; cần xem tài liệu loại queue đang dùng. Không được coi `max-length` là mức trần cho tổng RAM/disk mà broker có thể sử dụng.

### 5.1. Overflow mặc định: drop-head

```json
{
  "max-length": 1000,
  "overflow": "drop-head"
}
```

Khi đầy, broker ưu tiên giữ **các message mới** và loại các message **cũ nhất** ở đầu queue. Nếu DLX đúng thì message bị loại có thể được dead-letter; nếu không thì backlog cũ bị mất.

**Không dùng `drop-head` cho luồng bắt buộc xử lý đầy đủ mọi nghiệp vụ** chỉ để “queue không tăng”. Ví dụ, loại đơn hàng cũ khi consumer Billing đang offline là quyết định mất dữ liệu nghiệp vụ.

### 5.2. Overflow reject-publish

```json
{
  "max-length": 1000,
  "overflow": "reject-publish"
}
```

Khi queue đầy, broker từ chối các publish mới tới queue đó. Nếu bật **publisher confirms**, broker có thể gửi `basic.nack` tới publisher. Producer phải coi NACK là kết quả không thành công, **giữ event trong outbox** và retry có backoff/cảnh báo; không tự bỏ message vì lời gọi `convertAndSend` trả về bình thường.

Nếu một message được route đến **nhiều queue** và **một queue từ chối**, broker có thể báo publisher NACK dù những queue khác **đã nhận message**. Vì vậy retry cùng event ID có thể tạo duplicate ở các queue đã chấp nhận; consumer cần idempotency. <https://www.rabbitmq.com/docs/maxlength>

### 5.3. Overflow reject-publish-dlx

`reject-publish-dlx` thêm đường dead-letter cho message mới bị từ chối. Điều này không tự bảo đảm DLQ luôn nhận được: DLX/binding/queue đích phải tồn tại, và độ tin cậy của dead-lettering vẫn phụ thuộc loại queue/cấu hình. Nếu DLQ cũng đầy hoặc các policy chồng chéo, có thể tiếp tục mất message.

**Không mặc định dùng `reject-publish-dlx` như giải pháp tổng quát để không mất dữ liệu**. Với backlog quan trọng, hãy thử hành vi này trên đúng phiên bản broker và queue type, theo dõi cả NACK của producer lẫn nội dung DLQ.

### 5.4. Giới hạn queue không phải giới hạn prefetch hoặc toàn cluster

| Cơ chế | Kiểm soát gì? | Không kiểm soát gì? |
| --- | --- | --- |
| `max-length` | Backlog message tính vào giới hạn queue | Tổng số delivery **unacked** |
| `max-length-bytes` | Tổng byte body trong backlog được tính | RAM/disk cluster thực tế |
| `prefetch` | Số delivery in-flight phía consumer theo QoS | Tổng queue depth khi consumer chết |
| Broker disk/memory alarms | Backpressure khi tài nguyên broker gặp ngưỡng | Logic retry/idempotency phía ứng dụng |
| Publisher confirms | Producer biết broker ACK/NACK cho publish | Consumer đã hoàn tất nghiệp vụ |

Do đó, chọn queue length limit phải dựa trên **message rate**, kích thước trung bình, SLA consumer, thời gian bảo trì, số replica và lượng disk được cấp; không chọn số 1000 một cách máy móc.

## 6. Ví dụ end-to-end: một policy cho TTL + DLX + queue limit

Tình huống lab:

```text
Vhost mặc định:         /
Source exchange:        lab.orders.events        (direct)
Source queue:           lab.orders.work.q        (durable)
Source binding key:     order.created

Dead-letter exchange:   lab.orders.dlx           (direct)
Dead-letter queue:      lab.orders.dead.q        (durable)
Dead-letter binding:    orders.failed

Source queue policy:
    message-ttl          60000 ms (60 giây)
    dead-letter-exchange lab.orders.dlx
    dead-letter-routing-key orders.failed
    max-length           1000 message
    max-length-bytes     10485760 byte (~10 MiB body)
    overflow             reject-publish
```

### 6.1. Tạo policy tổng hợp bằng rabbitmqctl

Các lệnh sau dùng **Bash/Linux trong RabbitMQ node/container có CLI và quyền quản trị**, trên vhost mặc định `/`:

```bash
rabbitmqctl set_policy lab-orders-guard \
  '^lab\.orders\.work\.q$' \
  '{"message-ttl":60000,"dead-letter-exchange":"lab.orders.dlx","dead-letter-routing-key":"orders.failed","max-length":1000,"max-length-bytes":10485760,"overflow":"reject-publish"}' \
  --apply-to queues \
  --priority 10

rabbitmqctl list_policies
```

Policy có thể tồn tại **trước khi queue được tạo**. Khi queue `lab.orders.work.q` xuất hiện, broker sẽ áp dụng policy nếu regex và vhost trùng. Nhưng DLX/queue/binding đích vẫn phải được provision đúng lúc cần dead-letter.

**Cảnh báo quoting:** Bash dùng chuỗi JSON trong dấu nháy đơn. Với PowerShell/CMD, quy tắc escape khác. Ví dụ `rabbitmqctl.bat` chạy qua PowerShell cần đặt JSON bằng cú pháp phù hợp theo tài liệu RabbitMQ, chẳng hạn:

```powershell
rabbitmqctl.bat set_policy lab-orders-guard "^lab\.orders\.work\.q$" "{""message-ttl"":60000,""dead-letter-exchange"":""lab.orders.dlx"",""dead-letter-routing-key"":""orders.failed"",""max-length"":1000,""max-length-bytes"":10485760,""overflow"":""reject-publish""}" --apply-to queues --priority 10
```

Trên môi trường Docker lab, cách đơn giản và ít nhầm quoting là chạy `rabbitmqctl` **bên trong container Linux** với Bash/sh; trên Windows hãy kiểm tra giá trị policy bằng `list_policies` sau khi đặt.

### 6.2. Tạo topology bằng Spring AMQP mà không hardcode TTL/DLX/limit

Với Spring Boot 3.x/4.0–4.1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Với Spring Boot 4.2+:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Không tự khai báo version starter khi dự án đã dùng Spring Boot BOM phù hợp.

```java
package com.example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderMessagingTopology {
    public static final String EVENTS_EXCHANGE = "lab.orders.events";
    public static final String WORK_QUEUE = "lab.orders.work.q";
    public static final String EVENTS_KEY = "order.created";

    public static final String DLX = "lab.orders.dlx";
    public static final String DEAD_QUEUE = "lab.orders.dead.q";
    public static final String DEAD_KEY = "orders.failed";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EVENTS_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange ordersDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    // KHÔNG khai báo x-message-ttl, x-dead-letter-exchange,
    // x-max-length hay x-overflow trong queue arguments.
    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable(WORK_QUEUE).build();
    }

    @Bean
    Queue ordersDeadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    Binding ordersBinding(
            Queue ordersWorkQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersWorkQueue)
                .to(ordersExchange).with(EVENTS_KEY);
    }

    @Bean
    Binding deadLetterBinding(
            Queue ordersDeadQueue,
            DirectExchange ordersDeadLetterExchange) {
        return BindingBuilder.bind(ordersDeadQueue)
                .to(ordersDeadLetterExchange).with(DEAD_KEY);
    }
}
```

**Tại sao chỉ policy nguồn?** Regex `^lab\.orders\.work\.q$` không match `lab.orders.dead.q`, nên **DLQ không vô tình có message TTL 60 giây hoặc overflow reject-publish**. Nếu muốn giới hạn DLQ, phải thiết kế policy riêng có retention và cơ chế xử lý mất dữ liệu phù hợp, không copy nguyên TTL nguồn sang queue điều tra.

Khi Spring `RabbitAdmin` được auto-configure và ứng dụng có quyền, các bean exchange/queue/binding sẽ được declare. Trong production, có thể giao topology provisioning cho platform/IaC để quyền runtime hẹp hơn; policy vẫn do người có quyền quản lý broker điều khiển.

### 6.3. Publish một event thử nghiệm

```java
package com.example.messaging;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String eventId, String json) {
        rabbitTemplate.convertAndSend(
                OrderMessagingTopology.EVENTS_EXCHANGE,
                OrderMessagingTopology.EVENTS_KEY,
                json,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

Đây là ví dụ API, không phải đảm bảo gửi an toàn hoàn chỉnh: nên bật **correlated publisher confirms** và **mandatory/returns** nếu nghiệp vụ cần biết broker nhận/định tuyến được. Khi `overflow=reject-publish`, publisher có thể nhận **confirm NACK**; `convertAndSend(...)` trả về bình thường **không** đồng nghĩa message đã được queue chấp nhận.

### 6.4. Spring Boot application.yml

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Spring Boot properties ở trên cấu hình **kết nối và cơ chế xác nhận phía ứng dụng**. Không có property `spring.rabbitmq.message-ttl` tự động thay thế RabbitMQ broker policy; TTL/DLX/length được cấu hình qua **RabbitMQ management plane** như `rabbitmqctl`, HTTP API, Management UI hoặc IaC.

Với môi trường production, không dùng tài khoản `guest` qua mạng ngoài loopback và không lưu credential thật trong source.

## 7. Kiểm tra policy đã áp dụng thật hay chưa

Việc `rabbitmqctl set_policy` thành công chỉ xác nhận broker lưu policy. Cần xác minh **queue cụ thể** đang dùng định nghĩa hiệu lực:

```bash
# User-defined regular policies trong vhost mặc định.
rabbitmqctl list_policies

# Operator policies (nếu có).
rabbitmqctl list_operator_policies

# Tên queue, policy match và definition hiệu lực.
rabbitmqctl list_queues \
  name durable arguments policy operator_policy effective_policy_definition

# Đo backlog và trạng thái tiêu thụ.
rabbitmqctl list_queues \
  name messages messages_ready messages_unacknowledged
```

Các cột `arguments` và `effective_policy_definition` phải được đọc **cùng nhau**: `arguments` là phần client khai báo, còn policy là phần broker áp dụng. Queue có thể báo tên policy đúng nhưng bị client `x-arguments` hoặc operator policy ảnh hưởng đến hành vi thực.

Trên RabbitMQ Management UI, kiểm tra mục **Admin → Policies** và thông tin policy/effective policy trên trang Queue. Với HTTP Management API, có thể kiểm tra `GET /api/policies/{vhost}` và `GET /api/queues/{vhost}/{name}`; encode vhost `/` thành `%2F` nếu gọi API trực tiếp. Cần quyền API/management phù hợp.

### Lưu ý update/delete policy

```bash
# Cập nhật policy cũ bằng cùng tên, giữ nguyên phạm vi:
rabbitmqctl set_policy lab-orders-guard \
  '^lab\.orders\.work\.q$' \
  '{"message-ttl":90000,"dead-letter-exchange":"lab.orders.dlx","dead-letter-routing-key":"orders.failed","max-length":1000,"max-length-bytes":10485760,"overflow":"reject-publish"}' \
  --apply-to queues --priority 10

# Chỉ xóa trong broker lab hoặc theo runbook được phê duyệt:
rabbitmqctl clear_policy lab-orders-guard
```

**Cảnh báo rollback:** `clear_policy` không đưa về “trạng thái an toàn như cũ” nếu một policy khác có priority thấp hơn bắt đầu match queue. Khi điều chỉnh `message-ttl` nhỏ hơn, các message đã tồn tại cũng có thể hết hạn; rollback tăng TTL **không thể khôi phục** message đã expired/drop. Do đó muốn rollback chuẩn, phải lưu **định nghĩa và priority cũ** và đo backlog/DLQ trước khi đổi.

## 8. Client x-arguments, regular policy và operator policy

### 8.1. Client x-arguments so với regular policy

RabbitMQ hỗ trợ cả:

```text
Queue declare (AMQP client):
    x-message-ttl: 30000
    x-dead-letter-exchange: "legacy.dlx"

Regular policy:
    message-ttl: 60000
    dead-letter-exchange: "lab.orders.dlx"
```

**Quy tắc tổng quát:** đối với cùng một key như DLX, **client-specified x-arguments thường ưu tiên hơn regular policy**. Với các giới hạn số, RabbitMQ có các quy tắc chọn giá trị chặt hơn (ví dụ trường hợp max-length), và operator policy có quyền áp giới hạn. Vì thế **không nên viết code dựa trên một suy đoán precedence duy nhất cho mọi key**; hãy xem key/queue type cụ thể, kiểm tra effective policy và thử nghiệm thực tế.

Nếu một queue cũ bị hardcode `x-dead-letter-exchange=legacy.dlx`, chỉ thêm policy `dead-letter-exchange=lab.orders.dlx` sẽ **không tự chuyển DLX**. Cần quản lý migration từ x-arguments cũ sang policy, với kế hoạch an toàn cho queue còn backlog.

### 8.2. Operator policy: hàng rào tài nguyên

Đội vận hành broker có thể thiết lập **operator policy** để giới hạn mức tiêu thụ tài nguyên, ngay cả khi team ứng dụng đặt regular policy lớn hơn.

```bash
# Ví dụ trên vhost mặc định / trong broker lab: chỉ match queue nguồn, không áp lên DLQ.
rabbitmqctl set_operator_policy lab-orders-ops \
  '^lab\.orders\.work\.q$' \
  '{"max-length":500,"max-length-bytes":5242880}' \
  --apply-to queues --priority 10

rabbitmqctl list_operator_policies
```

Nếu regular policy đặt `max-length=1000` nhưng operator policy giới hạn `500`, giá trị hiệu lực sẽ là **500**. Với các key số thuộc loại tài nguyên được operator policy hỗ trợ, broker thường chọn giá trị **chặt hơn** để cưỡng chế guardrail. Operator policy chỉ hỗ trợ một số tham số nhất định, **không phải nơi tùy ý đặt `dead-letter-exchange`**.

| Tầng điều khiển | Ai sở hữu thường gặp | Mục đích |
| --- | --- | --- |
| Client x-arguments | Đội viết ứng dụng | Các cấu hình gắn với việc khai báo queue, gồm một số tham số bất biến |
| Regular policy | Đội ứng dụng/platform được ủy quyền | TTL, DLX, giới hạn queue, routing/behavior có thể đổi runtime |
| Operator policy | Đội vận hành broker | Giới hạn trần an toàn, tránh một tenant gây cạn tài nguyên |

**Không đặt operator policy quá thấp chỉ để “bảo vệ disk”** nếu nó khiến event quan trọng bị drop/reject hàng loạt. Mức giới hạn phải được thiết kế cùng backpressure, publisher retry, storage capacity và SLA xử lý.

### 8.3. Policy không thay thế được mọi queue declaration argument

| Thuộc tính | Có thay đổi qua regular policy? | Ghi chú |
| --- | --- | --- |
| `message-ttl` | Có | Có thể ảnh hưởng backlog cũ |
| `expires` | Có | Xóa queue khi không dùng; cẩn trọng trên durable queues |
| `dead-letter-exchange` | Có | Kiểm tra DLX/permission/binding |
| `dead-letter-routing-key` | Có | Tùy routing mới có thể dẫn đến mất DL |
| `max-length` / `max-length-bytes` | Có | Khi giảm limit, queue có thể drop hoặc từ chối publish |
| `overflow` | Có, với queue type hỗ trợ | Kiểm tra behavior cụ thể |
| `x-queue-type` (`classic`/`quorum`) | **Không** | Cần queue mới/migration nếu đổi type |
| `x-max-priority` của classic queue | **Không** | Quyết định khi declare queue |

## 9. Các tình huống đặc biệt của TTL, DLX và giới hạn queue

### 9.1. TTL không phải cơ chế delay chuẩn cho mọi nghiệp vụ

Một số hệ thống dùng retry queue có TTL và DLX quay lại work queue. Cách này dễ hiểu nhưng gặp rủi ro: message có thể hết TTL không được dọn ngay nếu còn nằm sau các message khác, retry có thể làm requeue loop, và một DLX hop không chắc chắn có thể mất message.

Với luồng cần retry chính xác, hãy so sánh với lịch retry ở application/outbox, scheduler hoặc tính năng delayed retry phù hợp loại queue/broker đang dùng; **không mặc định TTL là bộ định thời chính xác theo mili giây**.

### 9.2. DLQ cũng cần retention, nhưng không thể tùy tiện xóa lỗi

DLQ thường chứa dữ liệu cần điều tra. Nếu gắn `message-ttl=60000` giống work queue, lỗi có thể biến mất trước khi nhóm vận hành kịp xem. Có thể đặt policy retention dài hơn dựa trên quy định nghiệp vụ và bảo mật, nhưng phải xác định ai chịu trách nhiệm replay/quarantine và cảnh báo khi gần đầy.

### 9.3. Quorum queue có khác biệt về dead-letter và length

Quorum queues sử dụng Raft, có `delivery-limit` và hỗ trợ các cơ chế dead-letter/retry riêng. Message đã **unacked** không tính vào length; nhưng delayed messages và những message pending at-least-once dead-lettering có thể được tính khác classic queue. Đừng chạy một cấu hình overflow lên classic queue rồi khẳng định quorum queue sẽ phản ứng hệt như vậy khi queue đầy.

Một queue classic đang tồn tại không thể đổi thành quorum chỉ bằng cách đặt policy hoặc redeclare với `x-queue-type=quorum`. Cần tạo queue mới, chuyển binding, drain backlog và xác minh idempotent consumer.

### 9.4. TTL không có nghĩa producer phải dừng retry

Message source `OrderCreated(eventId=E1001)` đã expired và được dead-letter không làm publisher tự biết hoặc bù lại nghiệp vụ. Nếu producer còn outbox record và retry, cùng event ID có thể xuất hiện lại. Consumer và DLQ replay worker cần **idempotency** (unique event ID/inbox) để tránh tác động trùng.

### 9.5. Cảnh báo khi limit đã chạm

`overflow=reject-publish` không giống backpressure có retry tự động. Publisher phải bật confirm, xử lý NACK và có giới hạn retry/backoff/outbox. Nếu không, việc giới hạn queue chỉ chuyển nguy cơ mất dữ liệu từ broker sang producer.

Nếu một publish fanout vào nhiều queue và chỉ một queue quá tải, producer nhận NACK có thể retry toàn bộ; những queue đã nhận lần đầu sẽ nhận message trùng. Consumer không thể dựa vào một publish attempt là đúng một lần giao.

## 10. Quy trình triển khai policy an toàn

Một policy thay đổi ở runtime có thể ảnh hưởng **ngay lập tức** đến nhiều queue đang có backlog. Nên áp dụng quy trình theo giai đoạn:

1. **Inventory:** liệt kê vhost, queue names, queue types, x-arguments, policies hiện có, owner, queue depth và quyền khai báo.
2. **Chọn mục tiêu:** quyết định TTL (có chấp nhận hết hạn/mất message không?), DLX đích, retention DLQ, max-length/backpressure.
3. **Xác minh regex:** dùng pattern càng hẹp càng tốt; kiểm tra queue được match và không match. Tránh `.*` trong production khi chưa review tác động.
4. **Dựng DLX trước:** provision exchange, DLQ, binding, quyền và test đường dead-letter. Không chỉ đặt `dead-letter-exchange` rồi mong broker tự tạo queue đích.
5. **Kiểm tra client x-arguments:** nếu cùng key đã hardcode, lên kế hoạch migration; policy có thể không ghi đè được.
6. **Đặt policy trên môi trường lab/staging:** kiểm thử expiration, NACK, limit, queue type và hành vi producer/consumer.
7. **Rollout từng vhost/queue:** dùng policy regex cụ thể, quan sát metrics trước khi mở rộng. Lưu JSON config/policy version trong IaC.
8. **Giám sát:** theo dõi expired, dead-letter, drop/reject, publisher confirms, DLQ backlog, consumer latency và disk/memory alarms.
9. **Rollback có điều kiện:** lưu cấu hình cũ; biết rằng các message đã expired/drop không thể tự phục hồi khi tăng TTL trở lại.
10. **Bổ sung cảnh báo/runbook:** ai xử lý DLQ, khi nào replay, điều kiện dừng publish, và cách backfill nếu mất dữ liệu.

### Ma trận tác động khi đổi policy

| Thay đổi | Tác động có thể xảy ra ngay | Việc cần làm trước |
| --- | --- | --- |
| Giảm `message-ttl` | Message cũ hết hạn, dead-letter hoặc bị bỏ | Kiểm tra backlog tuổi lớn, DLQ/binding, sự chấp thuận nghiệp vụ |
| Đặt `expires` trên queue lâu ngày không có consumer | Queue có thể bị xóa cùng backlog | Xác nhận queue không còn cần dữ liệu |
| Đổi `dead-letter-routing-key` | Message lỗi chuyển đến DLQ khác hoặc không route | Tạo binding mới và kiểm tra trước khi chuyển |
| Giảm `max-length` | Drop-head hoặc reject publish tùy overflow | Xác nhận consumer/producer nhận biết và xử lý |
| Đổi `overflow` sang `reject-publish` | Publisher có thể nhận NACK | Bật confirms, outbox và backoff |
| Thêm operator policy | Giới hạn chặt hơn trên queue match | Đánh giá disk, backlog và nguy cơ thay đổi SLO |
| Xóa policy ưu tiên cao | Một policy khác có thể bắt đầu áp dụng | Kiểm tra mọi policy match/priority |

## 11. Thực hành và kiểm thử với RabbitMQ lab

Chuẩn bị broker lab hoặc Testcontainers RabbitMQ; không thực hiện thử nghiệm cố ý drop/reject trên production. Với bài test TTL hoặc length, nên **tạm dừng consumer** để backlog thực sự hình thành, tránh consumer đọc trước lúc quan sát.

### Bài 1 — Message TTL trong 2 giây

1. Tạo policy `^lab\.ttl\.work\.q$` với `{"message-ttl":2000}`.
2. Tạo queue và không chạy consumer; gửi một message persistent.
3. Sau hơn 2 giây, thử `basic.get` và theo dõi message hết hạn.
4. Gắn DLX/DLQ đúng rồi lặp lại; kiểm tra message vào DLQ, không khẳng định broker dọn chính xác tại mili giây 2000.

### Bài 2 — Queue expires

1. Tạo queue tạm tên `lab.rpc.temp.q` không có consumer.
2. Đặt policy `{"expires":10000}` trên queue đó, tránh `0`.
3. Không gọi `basic.get` hay redeclare liên tục, đợi queue đủ thời gian không được sử dụng.
4. Kiểm tra queue bị xóa; giải thích vì sao **message trong queue khi bị xóa không được DLX dead-letter**.

### Bài 3 — DLX do consumer reject

1. Tạo work queue, DLX, DLQ và binding `orders.failed`.
2. Set policy `dead-letter-exchange` / `dead-letter-routing-key` trên work queue.
3. Consumer nhận với manual ACK rồi gọi `basicNack(tag, false, false)`.
4. Kiểm tra DLQ có message, và đọc `x-death.reason` tương ứng.

### Bài 4 — Overflow drop-head

1. Dùng queue mới `lab.limit.drop.q`, policy `{"max-length":2,"overflow":"drop-head"}`.
2. Dừng consumer, publish `E1`, `E2`, `E3`.
3. Kiểm tra message cũ bị loại khỏi nguồn; nếu có DLX phù hợp thì nó có thể được dead-letter.
4. Giải thích vì sao consumer **không nhận được cả E1, E2, E3** từ queue nguồn.

### Bài 5 — Overflow reject-publish và confirms

1. Dùng queue mới `lab.limit.reject.q` với `{"max-length":2,"overflow":"reject-publish"}`.
2. Tắt consumer, gửi đủ backlog, bật publisher confirm trên channel.
3. Gửi message tiếp theo; kiểm tra `basic.nack` từ broker (và trạng thái outbox nếu có).
4. Tạo hai queue cùng nhận một publish, chỉ một queue đầy; kiểm tra rủi ro **partial acceptance và duplicate khi retry**.

### Bài 6 — Precedence: x-arguments vs policy

1. Tạo queue với `x-dead-letter-exchange` trỏ tới một DLX test riêng.
2. Đặt policy cùng tên queue nhưng `dead-letter-exchange` trỏ tới DLX khác.
3. Quan sát đường dead-letter thực tế. Giải thích vì sao cần migration thay vì kỳ vọng policy ghi đè hardcode.

### Bài 7 — Policy priority

1. Tạo hai regular policy cùng match `lab.priority.q`: một priority 1, một priority 5.
2. Xem `list_queues ... policy effective_policy_definition` để xác minh policy ưu tiên cao có hiệu lực.
3. Xóa policy priority 5, kiểm tra policy priority 1 bắt đầu có hiệu lực.
4. Giải thích vì sao không nên tạo hai policy cùng priority match cùng một queue.

### Bài 8 — Operator guardrails

1. Đặt regular policy `max-length=1000` lên queue lab.
2. Đặt operator policy `max-length=50` lên cùng queue.
3. Quan sát effective limit và thử backlog 51 message khi consumer dừng.
4. Đánh giá tác động của overflow tới publisher và độ an toàn dữ liệu.

### Bài 9 — Đổi TTL trên queue đã có backlog

1. Tạo 100 message với TTL policy ban đầu rất dài.
2. Sau một khoảng thời gian, giảm `message-ttl` xuống thấp hơn tuổi của một phần backlog.
3. Đo số message hết hạn, DLQ và độ trễ cleanup.
4. Không yêu cầu kiểm thử “tất cả message phải dead-letter chính xác tại thời điểm đổi policy”; đó không phải cam kết của RabbitMQ.

### Bài 10 — DLQ retention và replay

1. Đưa một message lỗi vào `lab.orders.dead.q` và ghi nhận `eventId`, `x-death`.
2. Viết quy trình replay bằng một publisher có confirms, giữ event ID ổn định.
3. Kiểm tra consumer idempotent và chỉ ACK/xóa bản ghi DLQ sau khi biết kết quả phát lại theo tiêu chí được thống nhất.
4. Phân tích rủi ro khi DLQ cũng bị giới hạn nhỏ hoặc có TTL rất ngắn.

### Bảng kết quả mong đợi

| Test | Dự kiến | Không được suy diễn |
| --- | --- | --- |
| TTL + DLX | Message hết hạn có thể chuyển tới DLQ hợp lệ | Broker dead-letter đúng mili giây |
| Queue expires | Queue không dùng bị xóa sau thời gian phù hợp | Backlog trong queue tự chuyển sang DLQ |
| Consumer NACK false | Message có thể vào DLQ nếu route hợp lệ | NACK false luôn tạo DLQ |
| Drop-head limit | Message cũ bị loại khi queue đầy | Không mất message quan trọng |
| Reject-publish limit | Publisher có thể nhận NACK | Các queue khác không nhận message |
| Policy priority | Regular policy ưu tiên cao được chọn | Mọi regular policy được cộng dồn |
| Operator policy | Guardrail số chặt hơn có hiệu lực | Operator policy chỉ là mô tả không thực thi |

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Set policy thành công nhưng queue không đổi | Regex không match, sai vhost, `apply-to` sai, client x-args ghi đè | Kiểm tra tên queue, `list_policies`, effective policy và arguments |
| TTL “đủ lâu” nhưng message vẫn còn trong queue metrics | Expired message chưa được cleanup do vị trí trong queue, đặc biệt per-message TTL | Không dựa vào thời điểm dọn tức thì; kiểm thử delivery và DLX |
| Queue biến mất cùng toàn bộ backlog | Đặt `expires` thay vì `message-ttl` | Chỉ dùng queue expiry khi được phép xóa cả queue |
| NACK false nhưng DLQ rỗng | DLX/binding thiếu, exchange sai, quyền chưa đủ, dead-letter publish lỗi | Kiểm tra đường DLX và logs, không tự coi DLX bảo đảm bền vững |
| Queue đầy nhưng publisher vẫn “gửi thành công” | Chỉ kiểm tra `convertAndSend`, chưa đọc confirms/NACK | Bật publisher confirms, có outbox/retry |
| Bật max-length mà RAM/disk vẫn tăng | Unacked, message metadata, replication hoặc overhead không tính trong length bytes | Theo dõi unacked, disk/memory alarms, prefetch và queue type |
| DLQ bị dọn mất sau một phút | Policy nguồn `.*` áp luôn lên DLQ | Thu hẹp regex, tạo policy DLQ riêng |
| Policy TTL và DLX không cùng áp dụng | Hai regular policy trùng match; chỉ một policy được chọn | Gộp key cùng một policy hoặc thiết kế priority/range rõ |
| `PRECONDITION_FAILED` khi redeclare queue | Tham số x-argument hoặc queue type bất biến không tương thích | Migration có kiểm soát, tránh đổi tại chỗ |
| Quorum behavior khác classic | Giới hạn/delay/DLX/overflow được triển khai khác nhau | Test đúng queue type và broker version |
| Xóa policy xong behavior thay đổi bất ngờ | Policy priority thấp hơn bắt đầu match | Ghi nhận danh sách policies trước rollout/rollback |
| Dead-letter vòng lặp hoặc mất message | DLX quay lại queue nguồn và không giới hạn | Thiết kế retry có giới hạn, DLQ cuối, quan sát x-death |

## 13. Checklist vận hành

- [ ] Mỗi policy có **owner, vhost, pattern, priority, apply-to** và JSON lưu trong IaC.
- [ ] Phân biệt rõ `message-ttl` với `expires`; chỉ dùng queue expiry khi được phép xóa toàn bộ queue.
- [ ] Gộp các key cần thiết của **một queue** trong policy được chọn, không kỳ vọng nhiều regular policy tự merge.
- [ ] DLX, DLQ và binding được provision, có quyền phù hợp, được kiểm thử trước khi áp dụng.
- [ ] Regex không vô tình match DLQ/retry queues hoặc queue của dịch vụ khác.
- [ ] Kiểm tra client x-arguments và operator policy trước khi tuyên bố cấu hình mới có hiệu lực.
- [ ] Chọn `max-length`/`max-length-bytes` theo backlog SLA và tài nguyên thực, không chỉ theo số lượng message.
- [ ] Chọn overflow có hiểu biết: `drop-head` có thể mất message cũ; `reject-publish` cần publisher xử lý NACK.
- [ ] Producer có confirms/returns/outbox phù hợp; consumer có ACK, retry, idempotency và khả năng replay.
- [ ] Có metrics về expired, dead-letter, rejected publish, ready/unacked, queue depth và broker disk alarms.
- [ ] Thử thay policy trên queue đã có backlog và có phương án rollback không dựa vào phục hồi message đã bị drop.
- [ ] Kiểm thử riêng classic/quorum queue nếu dự án sử dụng cả hai loại.

## Câu hỏi tự kiểm tra

1. RabbitMQ policy được match theo những trường nào? Vì sao cần scope theo vhost và regex cụ thể?
2. Một queue cùng match regular policy TTL priority 1 và DLX priority 10. RabbitMQ có áp dụng cả hai không?
3. `message-ttl=60000` giới hạn điều gì? Nó có tự động hủy nghiệp vụ đang xử lý ở consumer sau 60 giây không?
4. `expires=60000` khác `message-ttl=60000` như thế nào? Khi queue expires, message còn lại có được dead-letter không?
5. DLX được kích hoạt bởi những sự kiện nào? `basicNack(tag, false, true)` có dẫn trực tiếp đến DLX không?
6. Nếu DLX có thật nhưng không có binding tương ứng, vì sao DLQ vẫn không nhận message?
7. `max-length` có tính các delivery đang unacked của classic queue không? `max-length-bytes` có phải tổng memory/disk không?
8. Sự khác nhau giữa `drop-head`, `reject-publish` và `reject-publish-dlx` là gì?
9. Nếu publisher fanout vào hai queue và một queue đầy nên reject-publish, vì sao retry toàn bộ message có thể tạo duplicate?
10. Client đã khai báo `x-dead-letter-exchange=old.dlx`; đặt regular policy `dead-letter-exchange=new.dlx` có chắc thay đổi đích không?
11. Operator policy `max-length=500` và regular policy `max-length=1000` thường cho effective limit bao nhiêu?
12. Vì sao không nên áp policy TTL 60 giây với regex `.*` lên toàn bộ DLQ trong vhost?
13. Điều gì cần đo và kiểm chứng trước khi giảm message TTL cho một queue đang có 10.000 message chờ?
14. Tại sao DLX/TTL/queue limit chưa đủ để thay thế publisher confirms, outbox và consumer idempotency?

## Tài liệu tham khảo

- [RabbitMQ — Policies và Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queue Length Limit và Overflow](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Queues: optional arguments, queue type và lifecycle](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — rabbitmqctl: set_policy, list_policies và list_queues](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — RabbitAdmin và khai báo broker topology](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring Boot — AMQP 0-9-1 và RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
