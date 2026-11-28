# Header x-death và lịch sử dead lettering

Một consumer nhận sự kiện `invoice.created` nhưng hệ thống lưu hóa đơn tạm thời lỗi. Ứng dụng **reject không requeue**, RabbitMQ chuyển message qua một **dead-letter exchange (DLX)** tới queue chờ retry. Sau 3 giây, **message TTL** của queue chờ hết hạn, RabbitMQ dead-letter message trở lại queue chính. Khi consumer nhận lần thứ hai, làm sao biết message đã từng bị từ chối ở đâu, vì lý do gì và bao nhiêu lần? RabbitMQ có thể cung cấp **header `x-death`** để mô tả các lần dead-letter trong đường đi của **chính message ấy**.

Nhưng `x-death` thường bị hiểu nhầm: `x-death[0].count` **không phải** “số lần consumer chạy”, một lần `basicNack(..., requeue=true)` **không nhất thiết** tạo thêm entry, và một lần **application republish** không tương đương với **broker dead-letter**. Nếu dùng sai những thông tin này để quyết định retry vô hạn, hệ thống có thể tạo vòng lặp nóng, đưa message vào sai queue hoặc mất dữ liệu khi chuyển sang queue lỗi.

Bài học thuộc chương **TTL và dead lettering**, trong module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**: xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ qua exchange, queue, binding và routing, sử dụng Java/Spring AMQP; kết hợp publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, điều tiết tải, bảo mật và vận hành cụm. Phạm vi kỹ thuật chính là **RabbitMQ AMQP 0-9-1**; các đặc điểm theo phiên bản được ghi rõ khi cần.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu đúng bốn lý do dead-letter thường gặp: `rejected`, `expired`, `maxlen` và `delivery_limit`.
2. Phân biệt **dead-letter** với **consumer requeue/redelivery** và **publisher/application republish**.
3. Đọc đúng cấu trúc `x-death` dạng **array các table**, thứ tự mới nhất trước, và **nén theo `(queue, reason)`**.
4. Hiểu ý nghĩa `queue`, `reason`, `count`, `time`, `exchange`, `routing-keys` và `original-expiration`.
5. Giải thích `x-first-death-*` và `x-last-death-*` dùng để lưu sự kiện đầu/cuối khác gì với `x-death`.
6. Viết Java Client/Spring AMQP kiểm tra lịch sử theo **đúng queue + reason** trước khi lập retry policy.
7. Thực hành luồng **work queue → DLX → retry queue TTL → DLX → work queue** để quan sát `count` tăng.
8. Thiết kế giới hạn retry, DLQ, idempotency, monitoring và lựa chọn cơ chế an toàn hơn khi phù hợp.

## 2. Bối cảnh: dead-letter xảy ra vào lúc nào?

**Dead-lettering** là thao tác broker lấy một message **đã ở trong queue** rồi phát tiếp qua một exchange được khai báo cho queue ấy khi thỏa một điều kiện dead-letter.

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"Exchange chính"}
    E --> Q[("work.q")]
    Q --> C["Consumer"]
    C -->|"basic.reject / basic.nack<br/>requeue=false"| Q
    Q -->|"Dead-letter"| D{"DLX"}
    D --> F[("failed.q hoặc retry.q")]
    F --> A["Inspector đọc x-death"]
~~~

| Lý do ghi vào `x-death.reason` | Điều kiện phía RabbitMQ | Điểm cần nhớ |
| --- | --- | --- |
| `rejected` | Consumer dùng `basic.reject` hoặc `basic.nack` với `requeue=false` | Không nhất thiết là lỗi vĩnh viễn; chỉ phản ánh quyết định không requeue tại thời điểm đó |
| `expired` | Message hết **message TTL** trong queue | Không phải queue TTL/`x-expires` và không phải deadline nghiệp vụ từ header tùy ý |
| `maxlen` | Message bị loại do **queue length limit/overflow** | Cần đối chiếu policy giới hạn, không nhầm với consumer reject |
| `delivery_limit` | Quorum queue vượt điều kiện giới hạn số lần delivery thất bại/return theo phiên bản | Không áp dụng giống nhau cho classic queue hoặc mọi kiểu nack/requeue |

**Nếu cả queue bị xóa/hết thời gian tồn tại (`x-expires`), RabbitMQ không dead-letter tất cả message bên trong**. Message TTL khác queue TTL.

## 3. Những trường hợp không tự tạo `x-death`

| Tình huống | Có thêm lịch sử `x-death` ngay không? | Giải thích |
| --- | --- | --- |
| Publisher gọi `basicPublish` thành công | **Không** | Chỉ mới publish |
| Message được route tới queue lần đầu | **Không** | Đó chưa phải dead-letter |
| Consumer `basicAck(tag,false)` | **Không** | Delivery được xác nhận hoàn tất |
| Consumer `basicNack(tag,false,true)` | **Không trực tiếp** | Requeue thường là một delivery tiếp theo, không phải dead-letter |
| Consumer crash/channel đóng khi còn unacked | **Không trực tiếp** | Broker có thể requeue/redeliver; quorum có đếm lỗi riêng |
| Consumer `basicNack(tag,false,false)`, queue có DLX | **Có**, nếu broker thực hiện dead-letter | Lý do `rejected` |
| Message bị TTL hết hạn, queue có DLX | **Có** | Lý do `expired` |
| Ứng dụng tự publish một message mới vào exchange | **Không phải nối tiếp broker x-death** | Đây là publish attempt mới, cần metadata retry của ứng dụng |

**Không đồng nhất `redelivered=true` với `x-death.count>0`.** Một message có thể bị broker redeliver do consumer crash mà chưa từng dead-letter. Ngược lại, một message qua retry queue TTL rồi trở lại queue chính có thể là **delivery đầu tiên của lần vào queue mới**, nhưng đã có `x-death`.

### Ai tạo `x-death`?

Header này do **RabbitMQ broker tạo/cập nhật khi dead-letter** trong AMQP 0-9-1. **Từ RabbitMQ 4.0**, broker không dùng lại lịch sử `x-death` do một client tự đính kèm trong lần publish mới. Vì vậy **không nên copy hoặc giả lập `x-death` để tạo bộ đếm retry ứng dụng**. Với client/server cũ, cũng không dùng header không xác thực làm bằng chứng bảo mật hay audit bất biến.

## 4. Cấu trúc `x-death`: array các entry, không phải một số

Header `x-death` của AMQP 0-9-1 là **mảng các AMQP field table** (thư viện Java thường biểu diễn bằng `List<?>` chứa các `Map<?, ?>`). Ví dụ dưới đây là một bản **JSON hóa để dễ đọc**, không phải kiểu dữ liệu wire nguyên gốc:

~~~json
{
  "x-death": [
    {
      "queue": "lab.retry.wait.q",
      "reason": "expired",
      "count": 2,
      "time": "2026-11-28T04:10:03Z",
      "exchange": "lab.retry.x",
      "routing-keys": ["wait"]
    },
    {
      "queue": "lab.retry.work.q",
      "reason": "rejected",
      "count": 2,
      "time": "2026-11-28T04:10:00Z",
      "exchange": "lab.work.x",
      "routing-keys": ["work"]
    }
  ]
}
~~~

Hãy đọc ví dụ như sau:

- Message đã bị dead-letter từ **`lab.retry.work.q` do `rejected` hai lần**.
- Message đã bị dead-letter từ **`lab.retry.wait.q` do `expired` hai lần**.
- Entry mới nhất đứng đầu. **Không có bốn entry riêng** tương ứng với bốn lần vì broker **nén theo cặp `(queue, reason)`**.
- `time` là **thời điểm lần đầu tiên** message bị dead-letter **từ queue ấy vì reason ấy**, không phải “thời điểm lần gần nhất”.
- `exchange` và `routing-keys` cũng là thông tin **trước lần dead-letter đầu tiên cho cặp này**.

**Đừng dựa vào vị trí `x-death[0]` để lấy “retry count của work queue”**. Entry mới nhất có thể là `retry.wait.q/expired`, trong khi lần retry nghiệp vụ cần đếm `retry.work.q/rejected`.

## 5. Đọc từng field trong một entry `x-death`

| Key AMQP 0-9-1 | Kiểu thường gặp | Diễn giải đúng |
| --- | --- | --- |
| `queue` | long string | **Queue nguồn**, nơi message rời đi do dead-letter; **không phải queue đích DLQ** |
| `reason` | long string | Nguyên nhân: `rejected`, `expired`, `maxlen`, `delivery_limit` |
| `count` | long | Số lần message dead-letter từ **cùng queue, cùng reason** |
| `time` | AMQP timestamp/Java `Date` | Thời điểm **đầu tiên** của cặp `(queue, reason)` đó |
| `exchange` | long string | Exchange message đi qua **trước khi dead-letter lần đầu từ queue/reason ấy** |
| `routing-keys` | array của long string | Các routing key lúc đó, bao gồm `CC` nếu có, không bao gồm `BCC` |
| `original-expiration` | long string, **tùy chọn** | Giá trị property `expiration` của message trước dead-letter lần đầu, khi đã được đặt |

### `original-expiration` không giống `x-message-ttl`

Nếu publisher đã đặt **per-message TTL** bằng:

~~~java
new AMQP.BasicProperties.Builder()
    .expiration("5000")
    .build();
~~~

RabbitMQ có thể ghi `original-expiration="5000"` trong entry `x-death` rồi **xóa property `expiration` khỏi message khi dead-letter**, để message không lập tức hết hạn lần nữa chỉ vì mang TTL cũ sang queue khác.

Nếu TTL đến từ **queue argument `x-message-ttl` hoặc policy `message-ttl`**, đừng tự suy ra entry luôn có `original-expiration`; đây là **giá trị gốc của property do publisher đặt**, không phải tên khác của queue TTL. Khi hai TTL cùng tồn tại, RabbitMQ áp dụng thời hạn hiệu lực nhỏ hơn.

### Thông tin nào `x-death` không cung cấp?

Nó không ghi lại **mỗi lần consumer nhận message**, không lưu stack trace exception, không đưa ra timestamp độc lập cho tất cả lần retry, không chứng minh việc lưu DLQ là bền và không xác nhận transaction nghiệp vụ. Những thông tin đó cần log/traces, publisher confirms, consumer transaction và audit riêng.

## 6. Vì sao broker nén theo cặp `(queue, reason)`?

Nếu một message đi qua một vòng retry 1.000 lần mà broker ghi **một entry mới cho từng lượt**, header sẽ phình to theo số vòng. RabbitMQ tránh điều này bằng cách **gộp các lần dead-letter cùng một queue và reason**.

Ví dụ:

| Lượt dead-letter | Queue nguồn | Reason | Entry trong `x-death` sau lượt đó |
| --- | --- | --- | --- |
| 1 | `work.q` | `rejected` | `(work.q,rejected,count=1)` |
| 2 | `wait.q` | `expired` | Thêm `(wait.q,expired,count=1)` |
| 3 | `work.q` | `rejected` | Tăng `(work.q,rejected,count=2)` |
| 4 | `wait.q` | `expired` | Tăng `(wait.q,expired,count=2)` |
| 5 | `work.q` | `rejected` | Tăng `(work.q,rejected,count=3)` |

Mảng chỉ cần **hai nhóm** trong ví dụ này, mặc dù đã xảy ra năm sự kiện dead-letter. Nếu cùng queue trước đó bị `expired` rồi về sau bị `rejected`, chúng là **hai nhóm khác nhau** vì reason khác.

~~~mermaid
flowchart TD
    A["work.q → rejected (#1)"] --> B["wait.q → expired (#1)"]
    B --> C["work.q → rejected (#2)"]
    C --> D["wait.q → expired (#2)"]
    D --> H["x-death gồm 2 nhóm:<br/>work/rejected count=2<br/>wait/expired count=2"]
~~~

### Thứ tự entry và độ chính xác

RabbitMQ sắp xếp mảng theo **độ gần đây của sự kiện dead-letter**, entry gần đây hơn đứng trước. **Nhưng `time` của entry nhóm là thời điểm dead-letter đầu tiên của nhóm ấy**, không tự đổi thành “last time” sau khi count tăng. Trong AMQP 1.0 có các thuộc tính lịch sử khác (`first-time`/`last-time`) nhưng bài này đang dùng **`x-death` AMQP 0-9-1**, không nên tự thêm trường `last-time` vào map AMQP 0-9-1.

## 7. `x-first-death-*` và `x-last-death-*`

Ngoài mảng `x-death`, RabbitMQ bổ sung các header tổng quát về **lần dead-letter đầu tiên** và **lần gần nhất**.

| Header | Giá trị |
| --- | --- |
| `x-first-death-queue` | Queue nguồn khi message bị dead-letter **lần đầu** |
| `x-first-death-reason` | Reason của lần đầu |
| `x-first-death-exchange` | Exchange trước lần đầu |
| `x-last-death-queue` | Queue nguồn của **lần dead-letter gần nhất** |
| `x-last-death-reason` | Reason của lần gần nhất |
| `x-last-death-exchange` | Exchange trước lần gần nhất |

**Bộ `x-first-*` được giữ nguyên trong các lần dead-letter tiếp theo**. Bộ `x-last-*` được cập nhật tương ứng với lần gần nhất.

### Timeline minh họa

~~~text
1. work.q reject (requeue=false):
   first.queue=work.q, first.reason=rejected
   last.queue=work.q,  last.reason=rejected

2. wait.q hết TTL:
   first.queue=work.q, first.reason=rejected (không đổi)
   last.queue=wait.q,  last.reason=expired

3. work.q reject lần hai:
   first.queue=work.q, first.reason=rejected (không đổi)
   last.queue=work.q,  last.reason=rejected
~~~

**Bộ first/last không thay mảng `x-death`**: nó không mang `count` theo cặp và cũng không lưu từng bước chi tiết. Khi viết dashboard, cần biết bạn đang hỏi *nguồn lỗi đầu tiên*, *lỗi gần nhất* hay *số lượt dead-letter từ work queue*.

## 8. Phân biệt `x-death` với các ID và header khác

| Trường | Do ai gán? | Nó trả lời câu hỏi gì? |
| --- | --- | --- |
| `x-death` | Broker trong chuỗi **dead-letter** | Message bị dead-letter từ queue nào, reason nào, bao nhiêu lần? |
| `x-first-death-*`, `x-last-death-*` | Broker | Lần dead-letter đầu/cuối ở đâu/vì sao? |
| `redelivered` | Broker trên delivery | Broker có dấu hiệu message đã từng được giao lại? |
| `deliveryTag` | Broker **theo consuming channel** | Delivery nào cần `basicAck/basicNack`? |
| `x-delivery-count` | Quorum queue theo phiên bản/cơ chế delivery failures | Số lần delivery bị coi là thất bại theo broker, **không phải `x-death.count`** |
| `x-acquired-count` | Quorum queue từ RabbitMQ 4.3 | Số lần message được cấp cho consumer; không chắc consumer đã thực sự thấy |
| `messageId` / `eventId` | Ứng dụng publisher | Định danh message/sự kiện nghiệp vụ để trace/idempotency |
| `retry_count` (Spring AMQP 3.2+) | Spring/application | Số lần retry ứng dụng cần theo dõi khi republish thủ công |
| Publisher confirm sequence | Publishing channel | Lần publish nào broker đã confirm? |

RabbitMQ 4.3 có thay đổi đáng chú ý đối với **`basic.nack(requeue=true)` ở quorum queue**: trường hợp này không nhất thiết tăng `x-delivery-count` và không còn là cùng cách đếm delivery limit như các phiên bản trước. **Không thay `x-death.count` bằng `x-delivery-count`** hay ngược lại. Hãy kiểm tra cơ chế/quorum version trước khi đặt giới hạn poison-message.

## 9. Ví dụ header sau hai vòng TTL + DLX

Giả sử luồng:

~~~mermaid
flowchart LR
    P["Publisher"] --> WX{"work.x"}
    WX --> W[("work.q")]
    W -->|"Consumer NACK<br/>requeue=false"| RX{"retry.x (DLX)"}
    RX --> WAIT[("wait.q<br/>TTL=3000ms")]
    WAIT -->|"Expired → DLX"| WX
~~~

Sau hai vòng đầy đủ, consumer nhận message trở lại `work.q`. Một bản hiển thị **đã chuẩn hóa để minh họa** có thể là:

~~~json
{
  "messageId": "event-101",
  "x-first-death-queue": "work.q",
  "x-first-death-reason": "rejected",
  "x-first-death-exchange": "work.x",
  "x-last-death-queue": "wait.q",
  "x-last-death-reason": "expired",
  "x-last-death-exchange": "retry.x",
  "x-death": [
    {"queue": "wait.q", "reason": "expired", "count": 2,
     "time": "first expiry", "exchange": "retry.x",
     "routing-keys": ["wait"]},
    {"queue": "work.q", "reason": "rejected", "count": 2,
     "time": "first rejection", "exchange": "work.x",
     "routing-keys": ["work"]}
  ]
}
~~~

**`time` trong đoạn JSON chỉ là nhãn minh họa**, trên wire AMQP 0-9-1 nó là timestamp chứ không phải chuỗi “first expiry”. `x-last-death-*` là nguồn ở **lần gần nhất (`wait.q/expired`)**, dù `x-first-death-*` vẫn là `work.q/rejected`.

### Đừng tự suy luận tổng attempts từ `count`

Nếu lần nhận đầu tiên của `work.q` không có `x-death`, consumer reject hai lần và đến lần nhận thứ ba mới xử lý thành công, trên lần thứ ba:

~~~text
x-death[work.q,rejected].count = 2
số lần message đã đi qua callback work.q = 3
~~~

Đó là tình huống **minh họa trong một luồng vòng lặp được kiểm soát**. Trong production có thể xảy ra consumer crash/requeue, publisher republish hoặc route khác, nên không thể chuyển công thức này thành quy tắc tổng quát “attemptCount = x-death.count + 1”.

## 10. Queue TTL khác per-message TTL và khác deadline nghiệp vụ

| Cơ chế | Cấu hình | Điều broker làm | Điều không được giả định |
| --- | --- | --- | --- |
| **Queue-level message TTL** | Queue argument `x-message-ttl` hoặc policy `message-ttl` | Message hết hạn khi chờ trong queue | `original-expiration` luôn có |
| **Per-message TTL** | AMQP property `expiration="3000"` | Message riêng lẻ có thời hạn | Chắc chắn được quét/xóa đúng từng mili giây |
| **Queue TTL** | `x-expires`/policy `expires` | Queue không dùng có thể bị xóa sau thời hạn | Mọi message trong queue đều được dead-letter |
| **Business deadline** | `deadlineAt` trong payload/header ứng dụng | **RabbitMQ không tự hiểu** quy tắc nghiệp vụ | TTL tự dừng một transaction đã bắt đầu |

RabbitMQ không giao một message đã bị xác định hết hạn như message sẵn. Nhưng **thời điểm loại khỏi storage / dead-letter** có thể phụ thuộc queue type và vị trí trong queue; nhất là các message có TTL riêng và đứng sau message chưa expired.

Với retry queue dùng **queue-level TTL 3 giây**, những message nằm trong queue chờ có thể được dead-letter sang queue chính sau thời gian giữ tương ứng. Khi message được giao cho consumer **trước khi hết TTL**, việc nó đang xử lý lâu không bị TTL cấp queue tự động hủy giữa chừng.

## 11. Routing key đổi thế nào khi broker dead-letter?

Khi queue có:

~~~text
x-dead-letter-exchange = retry.x
x-dead-letter-routing-key = wait
~~~

Message trước đó được publish vào `work.x` với routing key `work`, nhưng khi dead-letter, broker republish tới `retry.x` dùng routing key `wait`. Đến queue `wait.q`, nếu tiếp tục dead-letter về `work.x` với routing key `work`, routing key hiện tại lại đổi.

~~~mermaid
flowchart TD
    A["work.x / routingKey=work"] --> W[("work.q")]
    W -->|"dead-letter"| B["retry.x / routingKey=wait"]
    B --> Q[("wait.q")]
    Q -->|"TTL expired → dead-letter"| C["work.x / routingKey=work"]
    C --> W
~~~

**`x-death.routing-keys` ghi lại routing key trước lần dead-letter đầu tiên của từng cặp**. Nó không phải chuỗi toàn bộ các routing key mà message từng đi qua. Nếu DLX cấu hình một routing key riêng, các header routing `CC` cũng có thể bị thay đổi; broker không giữ `BCC` như một đường trace có thể dựa vào.

### DLX không tồn tại hoặc không route được

DLX là một **exchange bình thường**. Nếu không tồn tại, binding sai hoặc queue đích không thể tiếp nhận, message có thể **bị mất hoặc kẹt chuyển tiếp**, phụ thuộc queue type và chiến lược dead-letter. Vì vậy:

- Tạo exchange/binding/queue trước khi thử.
- Kiểm tra quyền **read** trên queue nguồn và **write** lên DLX của tài khoản khai báo theo quy tắc RabbitMQ.
- Theo dõi queue lỗi/timeout và dead-letter flow; **sự xuất hiện của `x-death` không chứng minh message đã được lưu an toàn tại queue đích**.

## 12. Dead-letter cycle và nguy cơ loop vô hạn

Một retry pattern phổ biến là **work queue reject → retry wait queue TTL → work queue**. Nó hữu ích để tạo độ trễ mà không phải consumer gọi `Thread.sleep` hàng loạt, nhưng có nguy cơ:

- Poison message bị từ chối vô hạn.
- Retry queue tích backlog và chiếm storage.
- Hết TTL hàng loạt tạo **retry storm**.
- Message thay đổi order khi trở lại queue chính.
- DLX/binding sai khiến message mất trên đường.

RabbitMQ có cơ chế phát hiện **dead-letter cycle** và có thể loại message nếu nó quay vòng mà **không có consumer rejection trong toàn chu kỳ**. Đừng coi đó là một “retry budget” bảo đảm. Vòng lặp minh họa của bài có **consumer reject** nên **phải tự giới hạn retry**.

### Đặt retry budget theo đường đi thực tế

Ví dụ ứng dụng quy định **tối đa 2 lần reject từ `work.q`**, sau đó có thể:

1. Thử xử lý lần thứ ba và ACK nếu thành công (như lab sau).
2. Nếu vẫn lỗi, ghi trạng thái/poison record bền vững, chuyển sang parking queue qua workflow được xác nhận và **chỉ ACK message gốc sau khi hoàn tất trách nhiệm đã thỏa thuận**.
3. Hoặc cấu hình topology/chính sách khác để sau số lần thất bại cho phép đi DLQ thay vì quay vòng. **Không tự giả định DLX sẽ thay routing key theo `x-death.count` nếu bạn chưa có cơ chế điều phối**.

Khi consumer **tự republish sang parking queue rồi ACK message gốc**, đó là **hai thao tác không atomic**: nếu crash giữa publish và ACK có thể tạo duplicate. Cần publisher confirms, idempotency, outbox/audit hoặc cơ chế broker phù hợp để quản lý khoảng lỗi này.

## 13. x-death không phải bằng chứng exactly-once hay audit bất biến

Một record `x-death` cho biết các sự kiện broker **đã quan sát trong chuỗi dead-letter của message**. Nhưng:

- **Không chứng minh consumer commit DB**: broker không thể nhìn vào transaction database bên ngoài.
- **Không chứng minh đủ số lần xử lý**: redelivery do network crash có thể không dead-letter.
- **Không chống publisher duplicate**: hai message mới cùng `eventId` có thể có lịch sử `x-death` khác nhau.
- **Không tự bảo đảm DLQ bền**: chuyển qua DLX có thể gặp lỗi và chiến lược at-most-once.
- **Không thay business retry budget**: mỗi queue/reason có count riêng; route có thể thay đổi.
- **Không phải security token**: x-death không định danh/truy xuất quyền ai đã tạo sự kiện hay xác thực nội dung nghiệp vụ.

Giữ **`eventId` bất biến** qua retry/republish, tách **`publishAttemptId`**, ghi audit trạng thái ở database khi nghiệp vụ cần, và cho consumer idempotent trước khi ACK. `x-death` là **metadata quan sát và hỗ trợ điều phối**, không phải nguồn sự thật duy nhất.

## 14. Quan sát `x-death` trong Java Client: kiểu dữ liệu thực tế

RabbitMQ Java Client đọc headers qua:

~~~java
AMQP.BasicProperties properties = delivery.getProperties();
Map<String, Object> headers = properties.getHeaders();
Object rawXDeath = headers == null ? null : headers.get("x-death");
~~~

**Đừng ép trực tiếp `(List<Map<String, String>>) rawXDeath`.** Kiểu value của AMQP table có thể là `LongString`, `Long`, `Date`, `List`, không phải mọi trường đều là Java `String`. Cần kiểm tra kiểu, phòng trường thiếu và chọn cặp `(queue, reason)` để lấy count.

Một helper an toàn hơn:

~~~java
import com.rabbitmq.client.AMQP;
import java.util.List;
import java.util.Map;

public final class XDeathReader {
    private XDeathReader() {}

    public static long countFor(
            AMQP.BasicProperties properties,
            String expectedQueue,
            String expectedReason) {
        Map<String, Object> headers = properties.getHeaders();
        if (headers == null) {
            return 0L;
        }
        Object raw = headers.get("x-death");
        if (!(raw instanceof List<?>)) {
            return 0L;
        }
        for (Object element : (List<?>) raw) {
            if (!(element instanceof Map<?, ?>)) {
                continue;
            }
            Map<?, ?> death = (Map<?, ?>) element;
            String queue = String.valueOf(death.get("queue"));
            String reason = String.valueOf(death.get("reason"));
            if (expectedQueue.equals(queue)
                    && expectedReason.equals(reason)) {
                Object count = death.get("count");
                return count instanceof Number
                    ? ((Number) count).longValue() : 0L;
            }
        }
        return 0L;
    }

    public static void printHistory(AMQP.BasicProperties properties) {
        Map<String, Object> headers = properties.getHeaders();
        if (headers == null) {
            System.out.println("No headers");
            return;
        }

        System.out.println(
            "first=" + headers.get("x-first-death-queue")
            + " / " + headers.get("x-first-death-reason")
            + ", last=" + headers.get("x-last-death-queue")
            + " / " + headers.get("x-last-death-reason"));

        Object raw = headers.get("x-death");
        if (!(raw instanceof List<?>)) {
            System.out.println("No x-death history yet");
            return;
        }
        for (Object entry : (List<?>) raw) {
            if (!(entry instanceof Map<?, ?>)) {
                continue;
            }
            Map<?, ?> death = (Map<?, ?>) entry;
            System.out.printf(
                "queue=%s reason=%s count=%s firstTime=%s"
                + " exchange=%s routingKeys=%s originalExpiration=%s%n",
                death.get("queue"),
                death.get("reason"),
                death.get("count"),
                death.get("time"),
                death.get("exchange"),
                death.get("routing-keys"),
                death.get("original-expiration"));
        }
    }
}
~~~

Helper chỉ **đọc header**, không quyết định mọi lỗi mạng hay nghiệp vụ. `countFor` trả 0 nếu entry vắng/không đúng kiểu, phù hợp lab nhưng production cần log/cảnh báo khi header bị malformed. `String.valueOf(LongString)` dùng để hiển thị nội dung; Java Client thường trả AMQP long strings có `toString()` dễ đọc, nhưng nếu muốn chuẩn hóa ở đa ngôn ngữ cần xử lý kiểu byte/encoding cẩn thận.

## 15. Thiết lập một vòng TTL/DLX có thể chạy trên Java Client

Lab sử dụng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) với Java 11+, broker ở `localhost:5672`, vhost `xdeath-lab` đã tồn tại và user lab có đủ quyền khai báo, publish, consume. Toàn bộ topology **chỉ dành cho môi trường lab riêng**:

| Thành phần | Giá trị | Nhiệm vụ |
| --- | --- | --- |
| Exchange công việc | `lab.xdeath.work.x`, direct, durable | Nhận message mới và message quay lại |
| Queue công việc | `lab.xdeath.work.q`, durable | Consumer xử lý; `requeue=false` → retry exchange |
| Exchange retry | `lab.xdeath.retry.x`, direct, durable | Đưa message lỗi sang queue chờ |
| Queue chờ retry | `lab.xdeath.wait.q`, durable, `x-message-ttl=3000` | Sau khoảng 3 giây → dead-letter về work exchange |
| Binding chính | `work` | `work.x → work.q` |
| Binding chờ | `wait` | `retry.x → wait.q` |

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"lab.xdeath.work.x"}
    E -->|"routingKey=work"| Q[("lab.xdeath.work.q")]
    Q --> C["Consumer<br/>manual ACK"]
    C -->|"reject, requeue=false"| Q
    Q -->|"DLX: retry.x<br/>routingKey=wait"| R{"lab.xdeath.retry.x"}
    R --> WAIT[("lab.xdeath.wait.q<br/>TTL=3000ms")]
    WAIT -->|"DLX: work.x<br/>routingKey=work"| E
~~~

### Java: topology setup

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

final class XDeathLabTopology {
    static final String WORK_EXCHANGE = "lab.xdeath.work.x";
    static final String RETRY_EXCHANGE = "lab.xdeath.retry.x";
    static final String WORK_QUEUE = "lab.xdeath.work.q";
    static final String WAIT_QUEUE = "lab.xdeath.wait.q";

    private XDeathLabTopology() {}

    static void declare(Channel channel) throws IOException {
        channel.exchangeDeclare(
            WORK_EXCHANGE, BuiltinExchangeType.DIRECT, true);
        channel.exchangeDeclare(
            RETRY_EXCHANGE, BuiltinExchangeType.DIRECT, true);

        channel.queueDeclare(
            WORK_QUEUE, true, false, false,
            Map.of(
                "x-dead-letter-exchange", RETRY_EXCHANGE,
                "x-dead-letter-routing-key", "wait"));

        channel.queueDeclare(
            WAIT_QUEUE, true, false, false,
            Map.of(
                "x-message-ttl", 3_000,
                "x-dead-letter-exchange", WORK_EXCHANGE,
                "x-dead-letter-routing-key", "work"));

        channel.queueBind(
            WORK_QUEUE, WORK_EXCHANGE, "work");
        channel.queueBind(
            WAIT_QUEUE, RETRY_EXCHANGE, "wait");
    }
}
~~~

**Vì sao dùng hardcoded `x-arguments` trong lab?** Để người học có topology tự chứa, chạy thử dễ đối chiếu. Trong production, RabbitMQ khuyến nghị đặt DLX, TTL và routing bằng **policies** khi có thể, để có thể đổi mà không redeclare queue; x-arguments hardcoded có thể làm queue declare không tương đương và đóng channel `PRECONDITION_FAILED` khi cấu hình thay đổi.

### Không để vòng lặp chạy mãi

Queue chờ TTL **không có consumer**. Nếu chạy một consumer vào `wait.q` để “kiểm tra message”, nó có thể rút message khỏi ready queue trước khi TTL hết hạn, làm hỏng kết quả thí nghiệm. Hãy đọc lịch sử **khi message quay về work queue**; consumer ở mục tiếp theo sẽ in header nhận được.

## 16. Java Client: publisher tạo event ổn định và chờ confirm

Tạo file `XDeathLabPublisher.java` cùng thư mục Java với `XDeathLabTopology.java` và `XDeathReader.java`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class XDeathLabPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("xdeath-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            XDeathLabTopology.declare(channel);

            AtomicInteger returns = new AtomicInteger();
            channel.addReturnListener(returned -> {
                returns.incrementAndGet();
                System.err.printf(
                    "RETURN messageId=%s key=%s reason=%s%n",
                    returned.getProperties().getMessageId(),
                    returned.getRoutingKey(),
                    returned.getReplyText());
            });

            channel.confirmSelect();
            String eventId = "event-" + UUID.randomUUID();
            byte[] body = eventId.getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("text/plain")
                    .deliveryMode(2)
                    .build();

            channel.basicPublish(
                XDeathLabTopology.WORK_EXCHANGE,
                "work",
                true, // mandatory, xử lý return riêng
                properties,
                body);

            channel.waitForConfirmsOrDie(5_000L);
            if (returns.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable publish, count=" + returns.get());
            }
            System.out.println(
                "Broker confirmed original eventId=" + eventId);
        }
    }
}
~~~

Ở đây **publisher confirm ACK** là kết quả **broker xác nhận publish attempt**, không phải dấu hiệu message đã xử lý thành công hoặc đã vào DLQ. Trong vòng retry bằng **broker dead-letter**, các lần RabbitMQ chuyển message qua DLX **không phải các lần publisher Java gọi `basicPublish` mới**.

## 17. Java Client: consumer đếm đúng `work.q/rejected`

Mục đích thí nghiệm:

- Lần nhận thứ nhất: chưa có `x-death` → từ chối, không requeue.
- Lần nhận thứ hai: `work.q/rejected.count=1` và `wait.q/expired.count=1` → từ chối tiếp.
- Lần nhận thứ ba: `work.q/rejected.count=2` và `wait.q/expired.count=2` → **giả lập xử lý thành công** rồi ACK.

Chương trình cố tình dừng ở **hai lần reject** để không tạo vòng lặp vô hạn:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

public final class XDeathCycleConsumer {
    private static final long MAX_REJECTIONS = 2L;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("xdeath-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(1);

            DeliverCallback handler = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String eventId =
                    delivery.getProperties().getMessageId();
                long workRejections = XDeathReader.countFor(
                    delivery.getProperties(),
                    XDeathLabTopology.WORK_QUEUE,
                    "rejected");

                System.out.printf(
                    "RECEIVED eventId=%s tag=%d workRejections=%d"
                    + " redelivered=%s%n",
                    eventId, tag, workRejections,
                    delivery.getEnvelope().isRedeliver());
                XDeathReader.printHistory(
                    delivery.getProperties());

                if (workRejections < MAX_REJECTIONS) {
                    System.out.println(
                        "SIMULATED_FAILURE → reject without requeue");
                    channel.basicReject(tag, false);
                    return;
                }

                // LAB ONLY: giả lập nghiệp vụ thành công ở lượt thứ ba.
                // Production: DB transaction idempotent, audit và
                // chỉ ACK sau khi commit thành công.
                System.out.println(
                    "SIMULATED_SUCCESS → ACK eventId=" + eventId);
                channel.basicAck(tag, false);
            };

            channel.basicConsume(
                XDeathLabTopology.WORK_QUEUE,
                false, // manual acknowledgements
                handler,
                consumerTag -> System.err.println(
                    "Cancelled: " + consumerTag));

            System.out.println("Consumer running; Enter to stop");
            System.in.read();
        }
    }
}
~~~

### Vì sao xét đúng `queue + reason`?

Trong lần nhận thứ hai, entry ở vị trí đầu `x-death[0]` thường là **`wait.q/expired`**. Nếu code lấy `x-death[0].count` và cho rằng đó là “số lần reject work”, bạn sẽ nhận **1** theo một lý do **khác**. Về sau, nếu message đi sang queue thứ ba hay có `maxlen`/`delivery_limit`, cách đếm sai đó có thể khiến retry budget hỏng hoàn toàn.

**Đây là ví dụ đếm để quan sát đường broker-DLX cụ thể**, không phải policy retry production. Trong ứng dụng thật, cần xử lý cả message thiếu header, invalid schema, eventId trống, queue rename, thay đổi routing, lost ACK, idempotency và trạng thái terminal; code demo **không được ACK một poison message chỉ vì nó đã bị reject hai lần** nếu chưa có quy trình nghiệp vụ an toàn.

## 18. Lab A: quan sát `x-death` tăng qua hai vòng

**Điều kiện:** vhost `xdeath-lab` riêng, không có message cũ, một consumer work queue; không có consumer nào trên queue chờ `wait.q`.

1. Biên dịch bốn lớp `XDeathLabTopology`, `XDeathReader`, `XDeathLabPublisher`, `XDeathCycleConsumer` với RabbitMQ Java Client.
2. Mở terminal A chạy `XDeathCycleConsumer`.
3. Mở terminal B chạy `XDeathLabPublisher`, chờ broker xác nhận publish.
4. Quan sát console terminal A trong **hai lượt chờ TTL khoảng 3 giây mỗi lượt**. Thời điểm chính xác có thể lệch do scheduler và thời điểm quét message hết hạn.
5. Đối chiếu các trường `x-first-death-*`, `x-last-death-*` và từng nhóm `x-death` với bảng dưới.
6. Xác minh message cuối được ACK, không còn ready/unacked trên queue test, và không phát sinh loop.

~~~text
# Terminal A
java XDeathCycleConsumer

# Terminal B
java XDeathLabPublisher
~~~

### Kết quả dự kiến

| Lượt work consumer nhận | `work.q/rejected.count` | `wait.q/expired.count` | First death | Last death | Quyết định lab |
| --- | ---: | ---: | --- | --- | --- |
| 1 | 0 (không có entry) | 0 | Chưa có | Chưa có | Reject |
| 2 | 1 | 1 | work/rejected | wait/expired | Reject |
| 3 | 2 | 2 | work/rejected | wait/expired | ACK giả lập thành công |

**Không viết assertion dựa vào `redelivered=true`** trong vòng TTL: mỗi lần trở về queue qua DLX là một lượt route/dispatch mới. Flag `redelivered` không thay `x-death`.

### Quan sát queue bằng CLI

~~~bash
rabbitmqctl list_queues -p xdeath-lab name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p xdeath-lab
~~~

Trong thời gian đợi, `wait.q` có thể có message ready, còn `work.q` trống. Sau TTL, chiều ngược lại có thể xảy ra. **Không dùng queue length chụp một thời điểm để kết luận message đã bị mất** khi nó đang chuyển qua DLX.

### Làm thế nào kiểm tra từng bước?

Có thể **tạm dừng consumer của work queue sau khi nó đã reject** và chờ message quay lại, sau đó dùng một **inspector consumer riêng** chỉ trên work queue để in headers. Nhưng inspector phải được thiết kế để ACK/NACK có chủ ý: dùng `basicGet(..., false)` chỉ để nhìn rồi bỏ mặc delivery có thể làm thay đổi trạng thái; trong bài lab, chương trình `XDeathCycleConsumer` đã tự in mỗi lần nhận nên không cần một consumer thứ hai.

## 19. Lab B: `rejected` và `expired` khác nhau

Vòng lặp trên thể hiện hai reason:

~~~mermaid
sequenceDiagram
    participant C as Work Consumer
    participant W as work.q
    participant D as retry.x
    participant R as wait.q
    C->>W: basic.reject(requeue=false)
    Note over W: x-death: work/rejected tăng
    W->>D: Dead-letter routingKey=wait
    D->>R: Message vào wait.q
    Note over R: x-message-ttl=3000
    R-->>W: Expired → DLX work.x<br/>x-death: wait/expired tăng
    W->>C: Deliver lại
~~~

Điểm quan sát:

- Message **bị từ chối bởi consumer ở work queue** → reason **`rejected`**.
- Message **hết thời hạn lưu ở wait queue** → reason **`expired`**.
- Header `x-last-death-*` sau khi message quay lại work queue chỉ **wait/expired**, không phải nguyên nhân lỗi nghiệp vụ gốc.
- Count của `work/rejected` không tăng trong lúc message nằm ở wait queue; nó chỉ tăng khi work queue thực sự dead-letter message do reject tiếp.

Nếu dùng per-message `expiration="3000"` thay vì queue TTL, message có thể hết hạn ngay từ work queue nếu chưa có consumer; đây là **topology/hợp đồng khác**. Cần khai báo cơ chế TTL theo đúng queue cần trì hoãn thay vì gán TTL bừa lên mọi message.

## 20. Lab C: một lần dead-letter đi vào DLQ cuối

Để quan sát **một `x-death` duy nhất**, hãy tạo topology **khác với vòng retry ở trên**:

~~~mermaid
flowchart LR
    E{"lab.final.input.x"} --> Q[("lab.final.input.q")]
    Q -->|"Consumer reject requeue=false"| D{"lab.final.dlx"}
    D --> F[("lab.final.failed.q")]
~~~

Ví dụ Java tạo tài nguyên rồi publish/reject một message lab:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public final class SingleDeadLetterLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("xdeath-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                "lab.final.input.x", BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                "lab.final.dlx", BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare(
                "lab.final.input.q", true, false, false,
                Map.of(
                    "x-dead-letter-exchange", "lab.final.dlx",
                    "x-dead-letter-routing-key", "failed"));
            channel.queueDeclare(
                "lab.final.failed.q", true, false, false, null);
            channel.queueBind(
                "lab.final.input.q", "lab.final.input.x", "input");
            channel.queueBind(
                "lab.final.failed.q", "lab.final.dlx", "failed");

            channel.confirmSelect();
            String eventId = "event-" + UUID.randomUUID();
            var properties = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .deliveryMode(2)
                .build();
            channel.basicPublish(
                "lab.final.input.x", "input", true, properties,
                eventId.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000L);

            GetResponse original = channel.basicGet(
                "lab.final.input.q", false);
            if (original == null) {
                throw new IllegalStateException(
                    "No message in lab.final.input.q");
            }
            channel.basicReject(
                original.getEnvelope().getDeliveryTag(), false);

            GetResponse deadLetter = null;
            for (int i = 0; i < 30; i++) {
                deadLetter = channel.basicGet(
                    "lab.final.failed.q", false);
                if (deadLetter != null) {
                    break;
                }
                Thread.sleep(100L);
            }
            if (deadLetter == null) {
                throw new IllegalStateException(
                    "No message reached lab.final.failed.q");
            }

            XDeathReader.printHistory(deadLetter.getProps());
            channel.basicAck(
                deadLetter.getEnvelope().getDeliveryTag(), false);
            System.out.println("Lab DLQ message inspected and ACKed");
        }
    }
}
~~~

Với topology sạch, dự kiến thấy một entry `(lab.final.input.q, rejected, count=1)`, `x-first-death-queue` và `x-last-death-queue` cùng là `lab.final.input.q`. **Không nhất thiết phải có `original-expiration`**, vì producer không đặt per-message expiration.

**Giới hạn:** code lab chỉ kiểm tra publisher confirms, chưa xử lý publisher returns và không có durable audit transaction. Chạy trên queue riêng bắt đầu trống; nếu còn message từ vòng cũ thì `basicGet` có thể đọc nhầm. Production không dùng `basicGet` + reject/ACK tự động như một workflow phân loại lỗi.

## 21. Spring AMQP: đọc `x-death` qua `MessageProperties`

Với **Spring Boot + `spring-boot-starter-amqp`**, `org.springframework.amqp.core.MessageProperties` có API `getXDeathHeader()` trả về danh sách các map lịch sử. Nếu muốn inspection thô như Java Client, cũng có thể dùng `getHeaders().get("x-death")`.

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

public final class SpringXDeathReader {
    private SpringXDeathReader() {}

    public static long countFor(
            Message message, String expectedQueue,
            String expectedReason) {
        MessageProperties props = message.getMessageProperties();
        List<Map<String, ?>> deaths = props.getXDeathHeader();
        if (deaths == null) {
            return 0L;
        }
        for (Map<String, ?> death : deaths) {
            if (expectedQueue.equals(
                    String.valueOf(death.get("queue")))
                    && expectedReason.equals(
                    String.valueOf(death.get("reason")))) {
                Object count = death.get("count");
                return count instanceof Number
                    ? ((Number) count).longValue() : 0L;
            }
        }
        return 0L;
    }
}
~~~

**Không coi `getXDeathHeader().get(0).get("count")` là retry budget của work queue** khi message luân chuyển giữa work và wait. Helper phải lọc theo **`queue`** và **`reason`**, đúng với thiết kế thực tế.

### Spring `AUTO` khác AMQP `autoAck=true`

Trong Spring AMQP, cấu hình listener `acknowledge-mode: auto` thường nghĩa là **container ACK sau khi listener xử lý thành công**, khác **AMQP `autoAck=true`** của Java Client (broker không chờ ACK thủ công). Nếu ứng dụng cần chủ động `basicReject(tag,false)` cho lab, chuyển sang **Spring MANUAL** và ACK/NACK trên đúng consuming channel.

## 22. Spring AMQP: listener MANUAL quan sát nhiều vòng DLX

Cấu hình thử nghiệm (vhost và topology đã được tạo bằng `XDeathLabTopology` ở mục 15; **không chạy Java consumer và Spring consumer cạnh tranh cùng lúc**):

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: xdeath-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
~~~

**Spring Boot 3 / Spring AMQP 3.x / Java 17+** được dùng để minh họa; kiểm tra lại API của phiên bản dự án thực. Ví dụ:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class XDeathSpringListener {
    private static final String WORK_QUEUE = "lab.xdeath.work.q";
    private final IdempotentTaskService service;

    public XDeathSpringListener(IdempotentTaskService service) {
        this.service = service;
    }

    @RabbitListener(queues = WORK_QUEUE)
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag =
            message.getMessageProperties().getDeliveryTag();
        String eventId =
            message.getMessageProperties().getMessageId();
        long rejections = SpringXDeathReader.countFor(
            message, WORK_QUEUE, "rejected");

        System.out.printf(
            "SPRING eventId=%s workRejected=%d%n",
            eventId, rejections);

        if (rejections < 2) {
            // Chỉ nhằm quan sát một vòng TTL/DLX trong LAB.
            channel.basicReject(tag, false);
            return;
        }

        // Production: validate eventId, payload và giao dịch nghiệp vụ.
        // service.applyOnce phải commit trước khi trả về.
        service.applyOnce(eventId);
        channel.basicAck(tag, false);
    }
}
~~~

### Một service idempotent tối giản dùng PostgreSQL

Khi chạy phiên bản Spring, bạn có thể chuẩn bị bảng lab:

~~~sql
CREATE TABLE IF NOT EXISTS lab_xdeath_processed (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS lab_xdeath_projection (
    event_id      VARCHAR(128) PRIMARY KEY,
    result        VARCHAR(32) NOT NULL
);
~~~

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdempotentTaskService {
    private final JdbcTemplate jdbc;

    public IdempotentTaskService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }
        int inserted = jdbc.update(
            "INSERT INTO lab_xdeath_processed"
            + "(consumer_name,event_id) VALUES (?,?) "
            + "ON CONFLICT DO NOTHING",
            "xdeath-lab", eventId);
        if (inserted == 0) {
            // Cùng eventId đã được transaction trước commit.
            return;
        }
        jdbc.update(
            "INSERT INTO lab_xdeath_projection(event_id,result) "
            + "VALUES (?, 'PROCESSED')",
            eventId);
    }
}
~~~

**Không gửi ACK khi `service.applyOnce` chưa commit**. Nếu process crash **sau commit trước ACK**, broker có thể redeliver message, và unique constraint giúp tránh tác dụng DB lặp. Redelivery kiểu này **không nhất thiết làm `x-death.count` tăng**.

Trong hệ thống thực, Spring `MANUAL` cần error handler và chính sách lỗi tạm/thường trực để không giữ unacked vô hạn. Nếu `applyOnce` ném exception, ví dụ không ACK; **không nên chỉ dựa vào lỗi listener tự động để tạo đúng DLX/retry flow** mà chưa kiểm chứng cấu hình container của bạn.

## 23. Spring 3.2+: `retry_count` khi republish thủ công

**Hai workflow khác nhau cần hai cách theo dõi khác nhau.**

**Workflow A — broker tự dead-letter qua DLX**

~~~text
work.q --rejected--> retry.x --> wait.q --expired--> work.x

RabbitMQ broker tạo/cập nhật x-death.
Consumer có thể đọc x-death[work.q,rejected].count.
~~~

**Workflow B — ứng dụng bắt exception rồi tự publish lại**

~~~text
work.q --> consumer exception
consumer --> RabbitTemplate.send(...) gửi MESSAGE MỚI

Đây là application republish, không phải một bước broker DLX.
Không giả định x-death lịch sử của message gốc còn nguyên.
~~~

Từ **RabbitMQ 4.0**, broker **không sử dụng lịch sử `x-death` do client gửi trong một lần publish**. Spring AMQP **3.2+** bổ sung header **`retry_count`** để ứng dụng tự giữ số lượt retry khi cần **republish thủ công**. Spring có thể khởi tạo retry count từ thông tin x-death trong trường hợp message đã qua DLX, nhưng application **vẫn phải tăng retry_count** khi phát tiếp message mới bằng client API.

~~~java
// Trích đoạn trong một Spring consumer dùng RabbitTemplate.
// Chỉ minh họa API Spring AMQP 3.2+, KHÔNG phải retry policy hoàn chỉnh.
long retries = message.getMessageProperties().getRetryCount();
if (retries < 3) {
    message.getMessageProperties().incrementRetryCount();
    // RabbitTemplate.send(...) là một PUBLISH ATTEMPT MỚI.
    // Cần publisher confirms, returns, idempotency và
    // xử lý crash giữa republish với ACK message nguồn.
}
~~~

| Câu hỏi | Đọc gì? |
| --- | --- |
| “Message này bị reject từ work queue bao nhiêu lần qua DLX?” | `x-death`, lọc **`work.q/rejected`** |
| “Trong ứng dụng, đã có mấy lần RabbitTemplate tự republish?” | **`retry_count` hoặc attempt state bền**, do ứng dụng tăng |
| “Broker đã redeliver message vì consumer crash chưa?” | `redelivered`, quorum delivery metadata khi hỗ trợ |
| “Có thực hiện side effect nghiệp vụ rồi không?” | **DB/idempotency/audit**, không phải bất cứ header nào trên |

**Không trộn một phép đếm `x-death.count` với `retry_count` mà chưa xác định semantics.** Nếu message đi qua cả broker-DLX và application-republish, hai đường đếm có thể chồng lấn hoặc được reset ở những nơi khác nhau. Với yêu cầu kiểm toán chặt, hãy lưu **retry attempt record bền** theo `eventId` và workflow cụ thể.

## 24. Lab D: original-expiration và hai reason `expired`

Trong một **queue lab riêng** không có consumer, thử publish message với property:

~~~java
AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .messageId("event-per-message-ttl")
        .expiration("1500") // TTL của message gốc
        .deliveryMode(2)
        .build();
channel.basicPublish(
    XDeathLabTopology.WORK_EXCHANGE,
    "work",
    true,
    props,
    "test".getBytes(java.nio.charset.StandardCharsets.UTF_8));
~~~

Giả sử **work queue đang trống, không có consumer** và đã bật topology lab:

1. Message chờ ở `work.q`, hết hạn sau khoảng **1,5 giây** theo per-message TTL.
2. Broker dead-letter từ `work.q` qua retry exchange: entry `(work.q,expired,count=1)`, có thể chứa **`original-expiration="1500"`**.
3. Message vào `wait.q`, ở đó **queue-level TTL=3000 ms** tiếp tục có hiệu lực.
4. Khi wait TTL hết hạn, broker dead-letter về work exchange: thêm `(wait.q,expired,count=1)`.
5. Per-message `expiration` gốc đã được bỏ khi dead-letter nên **không cứ 1,5 giây lại tự hết hạn** sau khi quay lại work queue.
6. Khởi động một **inspector trên work queue** để đọc `x-death` rồi ACK message sau khi ghi nhận; không bật consumer khác trước lúc quan sát.

| Cặp `(queue,reason)` | Count dự kiến | `original-expiration` |
| --- | ---: | --- |
| `(work.q,expired)` | 1 | Có thể chứa `"1500"` do per-message expiration |
| `(wait.q,expired)` | 1 | Không mặc định có: TTL đến từ queue config |

**Không đếm “hai entry expired” là hai consumer failures.** Message này **chưa từng được consumer xử lý**, nhưng đã có hai sự kiện dead-letter vì TTL. Mốc TTL là thời gian giữ trong **từng queue**, không phải deadline business.

## 25. Lab E: requeue/redelivery không làm `x-death.count` tăng ngay

Thử với message mới trong work queue, **không chạy vòng retry tự động** ở các consumer trước.

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();

// Lỗi tạm: yêu cầu requeue cùng delivery.
channel.basicNack(tag, false, true);

// Đây KHÔNG phải dead-letter từ work.q.
// XDeathReader.countFor(...,"work.q","rejected")
// không tăng chỉ vì lệnh trên.
~~~

Sau khi broker giao lại, `redelivered` có thể được đánh dấu. Nếu consumer **sau đó** dùng:

~~~java
channel.basicReject(tagOfNewDelivery, false);
~~~

thì queue nguồn **mới** dead-letter message, lý do `rejected`. Chú ý `tagOfNewDelivery` phải là **delivery tag của lần giao mới** trên đúng channel. Không ack/nack hai lần cùng một tag.

**Không chạy thử lặp `basicNack(...,true)` vô hạn**. Với prefetch thấp, nó có thể tạo vòng lặp nóng, tăng CPU/network và làm message khác chậm. Quorum queue còn có cơ chế delivery limit/delayed retry riêng, có thể thay đổi kết quả theo phiên bản.

## 26. Quorum queue: `delivery_limit` và độ tin cậy DLX

Quorum queue có cơ chế phát hiện poison message dựa trên delivery failures/returns theo **semantics từng phiên bản**. Khi vượt điều kiện delivery limit, message có thể được dead-letter với `reason="delivery_limit"`.

| Metadata | Xuất hiện trong tình huống | Không đại diện cho |
| --- | --- | --- |
| `x-death.reason=delivery_limit` | Quorum queue thực sự dead-letter do vượt delivery limit | Mọi lần consumer callback |
| `x-delivery-count` | Quorum queue theo dõi những lần delivery bị coi là thất bại | Mọi sự kiện DLX của message |
| `x-acquired-count` | RabbitMQ 4.3+ theo dõi lần cấp message cho consumer | Bằng chứng consumer đã chạy callback |
| `x-death.count` | Số lần dead-letter từ một queue vì **một reason** | Retry budget toàn cục |

**Theo RabbitMQ 4.3+**, một lần `basic.nack(requeue=true)` **không tự được đếm theo cùng cách cho delivery limit** như ở các phiên bản trước; `basic.reject` có semantics khác. Khi nâng cấp từ 4.2 hoặc thấp hơn, cần kiểm tra lại poison-message workflow, không kỳ vọng `nack(true)` tự dẫn đến `delivery_limit` sau N lần. Quorum queue còn có **native delayed retry từ RabbitMQ 4.3**, có thể là lựa chọn tốt hơn **vòng TTL/DLX** khi chỉ cần trì hoãn redelivery trong cùng queue.

### Dead-letter sang queue đích có phải chắc chắn bền?

**Không mặc định.** Dead-lettering là một kiểu republish bên trong broker và cũng có thể lỗi khi exchange/queue đích không tồn tại, không route được hoặc queue đích không sẵn sàng.

- Luồng DLX thường mặc định có thể dùng cơ chế **at-most-once dead-lettering**, tức có tình huống message nguồn đã rời queue nhưng đích chưa lưu thành công.
- **Source quorum queue** có chế độ **at-least-once dead-lettering** với publisher confirms nội bộ, cần cấu hình và các điều kiện tương thích (chẳng hạn overflow strategy); có thêm chi phí tài nguyên.
- Khi target queue không có quorum, bị full/reject hoặc DLX lỗi, hệ thống có thể backlog/chờ retry nội bộ; không đánh đồng “header x-death đã xuất hiện” với “parking queue đã xác nhận thành công”.
- Với deadline và dữ liệu quan trọng, cần monitor **DLQ ingress, tuổi message, số lỗi dead-letter** và có runbook khôi phục.

**Không dùng khả năng tạo `x-death` thay cho publisher confirms của publisher ban đầu hoặc consumer acknowledgements sau transaction**. Đây là ba tầng trách nhiệm khác nhau.

## 27. Khi nào dùng `x-death` để quyết định retry?

Được dùng như **một tín hiệu** nếu đáp ứng các điều kiện:

1. Chuỗi retry là **broker-driven DLX** có topology và cặp `(queue, reason)` ổn định.
2. Consumer biết rõ **queue nguồn** và **reason** cần đếm.
3. Có **retry cap**, dead-letter parking/audit và đường xử lý terminal không làm mất message.
4. Message không bị application republish làm mất liên tục lịch sử `x-death`.
5. Workflow có **eventId/idempotency** để chịu duplicate do mất ACK/reconnect.
6. Có quan sát đủ để phát hiện DLX/binding sai, poison messages và version changes.

Không phù hợp nếu muốn một **attempt count thống nhất giữa HTTP → outbox → publisher → RabbitMQ → nhiều queue → consumer → API downstream**. Ở mức đó cần **state machine nghiệp vụ bền**, không thể chỉ đọc một header.

### Pseudocode phân loại

~~~text
onDelivery(message):
    validate schema, eventId, source, business deadline
    history = parseXDeath(message.headers)

    workRejects = countFor(
        history, queue="work.q", reason="rejected")

    if alreadyCommitted(eventId):
        ACK
    else if permanentError:
        moveToTerminalWithReliableWorkflowAndAudit()
    else if workRejects < configuredMaxBrokerDeadLetters:
        rejectWithoutRequeue()  // chỉ khi DLX tới wait.q hợp lệ
    else:
        useTerminalPolicy()       // KHÔNG ACK để che lỗi
~~~

**Pseudocode không phải hợp đồng RabbitMQ tự chạy**. Trong Java/Spring, nếu terminal action là **application republish rồi ACK message nguồn**, cần theo dõi confirms và xử lý trạng thái không chắc chắn để tránh cả mất dữ liệu lẫn duplicate.

## 28. Dùng policies thay cho hardcoded DLX/TTL khi vận hành

Các ví dụ lab khai báo `x-dead-letter-exchange`, `x-dead-letter-routing-key` và `x-message-ttl` ngay trong `queueDeclare`. Cách này thuận tiện cho một bài học tự chứa nhưng **khó đổi nóng**: khi queue đã tồn tại, khai báo lại với bộ `x-arguments` khác có thể dẫn tới `PRECONDITION_FAILED` và đóng channel.

Trong production, RabbitMQ khuyến nghị **policies** cho TTL và DLX khi phù hợp. Ví dụ trên **một queue khác không có hardcoded DLX**:

~~~bash
# Lệnh minh họa trên RabbitMQ CLI trong môi trường lab.
# Regex chỉ khớp queue 'app.work.q'.
rabbitmqctl set_policy -p xdeath-lab app-work-dlx '^app\.work\.q$' '{"dead-letter-exchange":"app.retry.x","dead-letter-routing-key":"retry"}' --apply-to queues

# Cấu hình queue chờ 'app.wait.q' có TTL qua policy.
rabbitmqctl set_policy -p xdeath-lab app-wait-ttl '^app\.wait\.q$' '{"message-ttl":3000,"dead-letter-exchange":"app.work.x","dead-letter-routing-key":"work"}' --apply-to queues
~~~

**Đây không phải lệnh đã được chạy.** Trước khi áp dụng phải bảo đảm exchanges, bindings và queue đích tồn tại, account có quyền phù hợp, kiểm tra cú pháp quoting theo shell (PowerShell/cmd có khác biệt), và xem policy nào đang hiệu lực. Không áp dụng hai policy này cho các queue lab `lab.xdeath.work.q`/`lab.xdeath.wait.q` đã có hardcoded arguments rồi mong policy thay thế chúng: client-supplied x-arguments có thể **ưu tiên hơn user policy**.

### Hệ quả đối với `x-death`

Khi đổi DLX/routing hoặc thay queue:

- **History đã có** phản ánh đường đi **trước đó**, không tự đổi tên queue cũ thành tên mới.
- Đổi queue source nghĩa là cặp `(queue,reason)` mới; count mới **không tiếp nối** cặp cũ.
- Nếu message được **client republish** vào topology mới, `x-death` không phải record liên tục đáng tin của lần publish trước.
- Muốn audit toàn bộ lịch sử migration, lưu metadata nghiệp vụ ở **outbox/retry store** bên ngoài.

## 29. Quan sát log và metrics theo đúng cấp độ

Một bản log hữu ích nên chứa **ID nghiệp vụ**, **queue consumer nhận**, **lý do/cặp dead-letter**, **quyết định ACK/NACK** và **kết quả giao dịch**, nhưng không ghi toàn bộ body nhạy cảm:

~~~json
{
  "service": "invoice-consumer",
  "eventId": "invoice-event-101",
  "consumerQueue": "lab.xdeath.work.q",
  "workRejectedCount": 2,
  "waitExpiredCount": 2,
  "xFirstDeathQueue": "lab.xdeath.work.q",
  "xFirstDeathReason": "rejected",
  "xLastDeathQueue": "lab.xdeath.wait.q",
  "xLastDeathReason": "expired",
  "redelivered": false,
  "businessResult": "COMMITTED",
  "ackAction": "ACK_REQUESTED"
}
~~~

Đây là **JSON minh họa do ứng dụng tự tạo**, không phải dạng nguyên thủy của `x-death` trên AMQP; trong message thực tế, `x-death` là một array field tables với những kiểu dữ liệu AMQP. `ACK_REQUESTED` chỉ cho biết ứng dụng gọi ACK; khi mạng lỗi không có per-consumer-ACK receipt riêng để khẳng định broker đã nhận.

| Chỉ số / cảnh báo | Câu hỏi cần trả lời |
| --- | --- |
| Dead-letter events theo **queue + reason** | Vì sao message rời queue? Reject, expired, maxlen hay delivery_limit? |
| Số message ở retry/wait queue | Có đang hình thành backlog do downstream lỗi? |
| Tuổi message ở DLQ/parking queue | Poison message có bị bỏ quên trong nhiều ngày? |
| `workRejectedCount` lớn | Message đang quay vòng quá nhiều hay retry budget bị vô hiệu? |
| `waitExpiredCount` so với work rejected | Đường TTL/DLX có chạy đúng và có chậm bất thường không? |
| Consumer `redelivered` rate | Có crash/ACK lost/requeue mà không qua DLX không? |
| Queue ready/unacknowledged | Backlog ở broker hay nhiều delivery đang bị giữ ở consumer? |
| Publisher ACK/NACK/return/UNKNOWN | Event gốc có được broker xác nhận và route đúng không? |
| DLX route failure và quorum health | Có message đang chờ chuyển DLX hoặc nguy cơ mất trong đường chuyển? |
| Poison-message count, retry exhausted | Bao nhiêu sự kiện cần can thiệp vận hành? |

**Không đưa `eventId`, `messageId`, deliveryTag hoặc raw `x-death` làm nhãn metric Prometheus cho từng message** vì cardinality cao. Giữ chúng trong log/trace và dùng metrics gộp theo queue, reason, loại consumer và môi trường.

## 30. Troubleshooting: đọc header rồi chẩn đoán nguyên nhân

| Quan sát | Nguyên nhân khả dĩ | Hành động kiểm tra |
| --- | --- | --- |
| Message có `redelivered=true` nhưng không có `x-death` | Requeue sau consumer crash/`nack(true)` | Kiểm tra ACK/connection, đừng ép thành dead-letter |
| `x-death` vắng trên lần nhận đầu | Chưa từng broker dead-letter | Bình thường; count theo cặp = 0 |
| `x-death[0].reason=expired` sau lỗi consumer | Entry mới nhất là **wait queue TTL** | Tìm `work.q/rejected` trong **toàn danh sách**, không chỉ phần tử đầu |
| `work/rejected.count` tăng liên tục | Consumer reject loop và retry không giới hạn | Cắt loop, đặt cap/terminal workflow |
| `x-last-death-reason=expired` nhưng lỗi gốc là reject | Lần gần nhất từ retry queue | Đọc `x-first-death-*` và các entries |
| `original-expiration` không có | TTL đến từ queue policy/argument, không phải message property | Kiểm tra cấu hình TTL source |
| `x-death` mất sau khi `RabbitTemplate.send` lại message | Application republish, broker 4.0+ không kế thừa client x-death | Dùng `retry_count`/attempt store của app |
| `x-death.reason=maxlen` | Queue vượt max-length/overflow | Kiểm tra ingress, limits, admission control |
| `x-death.reason=delivery_limit` | Quorum poison handling | Kiểm tra version, `x-delivery-count` và delivery-limit policy |
| DLQ không tăng khi reject | DLX thiếu, binding/routing/key sai, queue đích không có quorum | Kiểm tra topology và broker logs, không mặc định message đã được giữ |
| Retry chậm hơn TTL dự kiến | Queue TTL/expiry scheduling, backlog, broker resources | Đo thời điểm thực, không cam kết TTL chính xác tới mili giây |
| Producer thấy confirm ACK nhưng DLQ rỗng | Confirm chỉ xác nhận **publish ban đầu** | Kiểm tra consumer/reject/DLX flow riêng |

### Một quy trình điều tra theo thứ tự

1. **Xác định eventId** và **queue hiện tại** từ delivery/log.
2. Đọc **cả danh sách `x-death`**; không chỉ entry đầu.
3. Nhóm theo **`(queue,reason)`**, kiểm tra count và `time` lần đầu.
4. Đối chiếu `x-first-*` và `x-last-*` với topology DLX thực.
5. Xem broker logs/Management UI về failed dead-letter, message TTL, retry queue và quorum health.
6. Phân biệt publisher republish với broker DLX; kiểm tra `retry_count`/outbox nếu có.
7. Xác minh consumer **commit DB trước ACK**, có idempotency và terminal policy.
8. Chỉ replay với eventId ổn định, rate limit và audit; theo dõi duplicate.

## 31. An toàn dữ liệu, quyền và vận hành cluster

### Broker và DLX

- **Quyền vhost:** account khai báo queue có DLX cần quyền phù hợp với queue nguồn và exchange đích theo RabbitMQ; publisher/consumer runtime dùng least privilege.
- **TLS:** mã hóa kết nối khi đi qua đường mạng cần bảo vệ, không hardcode password trong code.
- **Nguồn publisher:** chỉ nhận message từ nguồn được xác thực; không để caller tự ghi metadata nội bộ để vượt retry limit hoặc bypass idempotency.
- **Quorum/cluster:** đánh giá khả năng chịu lỗi node và tình trạng quorum của cả source/target queue; DLX không cứu được nếu không thể lưu ở đích.
- **Rate limiting:** khi retry queue TTL hết hạn hàng loạt, cần theo dõi burst redelivery và giới hạn concurrency/prefetch.
- **DLQ lifecycle:** đặt retention, alert, dashboard, quyền replay và audit; không để DLQ tràn đĩa vô thời hạn.
- **Backup/reconciliation:** lưu sự kiện gốc quan trọng trong outbox/DB nếu mất đường DLX hoặc publisher confirm UNKNOWN; đừng đặt toàn bộ trách nhiệm kinh doanh vào metadata header.

### Khuyến nghị dùng riêng queue retry và queue lỗi cuối

| Queue | Nhiệm vụ | Tác nhân | Chính sách |
| --- | --- | --- | --- |
| **work.q** | Xử lý công việc chính | Consumer ứng dụng | Manual ACK, idempotency, bounded concurrency |
| **wait.q** | Trì hoãn retry | Broker TTL/DLX, thường không có consumer | TTL, dead-letter về work, retention/limits |
| **failed.q / parking.q** | Giữ sự kiện hết retry hoặc lỗi vĩnh viễn | Operator/workflow xử lý lỗi | Durable, audit, replay có kiểm soát |

Không để một loop work ↔ wait chạy vô hạn rồi hy vọng `x-death.count` tự đổi DLX sang parking. Việc **rẽ nhánh theo retry budget** phải do application, policy/topology phù hợp hoặc tính năng broker hỗ trợ thực hiện rõ ràng.

## 32. Những sai lầm thường gặp với `x-death`

| Anti-pattern | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| Coi `x-death` là một số đơn giản | Nó là **array of tables** | Duyệt entries theo queue + reason |
| Lấy `x-death[0].count` làm total retry | Entry đầu là dead-letter gần nhất, có thể là wait/expired | Tìm đúng cặp nguồn |
| Coi `time` là dead-letter cuối | Trong AMQP 0-9-1 là lần đầu cho cặp | Dùng logs/trace nếu cần last timestamp |
| Coi `queue` trong entry là queue đích DLQ | Đó là **queue nguồn** | Đọc chính xác định nghĩa |
| Coi `reason=expired` là consumer timeout | Đó là **message TTL expired** | Phân biệt queue TTL và business deadline |
| Coi `nack(requeue=true)` là dead-letter | Không phải | Chỉ tăng `x-death` khi dead-letter thực sự |
| Coi `redelivered=true` là có `x-death` | Có thể chỉ là unacked requeue | Truy ACK/network và DLX riêng |
| Tự copy `x-death` qua `basicPublish` để tăng count | RabbitMQ 4.0+ không dùng client x-death kiểu đó | Retry metadata riêng / Spring `retry_count` |
| Giữ `expiration` cũ sau khi DLX rồi tính TTL như ban đầu | Broker có thể đã bỏ original expiration | Kiểm tra `original-expiration` và TTL queue đích |
| Không giới hạn vòng TTL/DLX | Poison message lặp vô tận | Retry cap, terminal queue, alerts |
| Cho consumer đọc `wait.q` của TTL retry | Message có thể bị delivery trước khi hết TTL | Chỉ để broker TTL xử lý trong lab |
| Không khai báo DLX/binding đích | Reject có thể làm message bị drop | Tạo và test topology trước |
| ACK khi mới publish thủ công sang DLQ mà chưa confirm | Crash có thể làm mất message | Confirm, audit, idempotency/reconciliation |
| Dùng `x-death` làm audit bất biến | Nén history và phụ thuộc workflow/version | Audit DB/tracing riêng |
| Bỏ qua quorum delivery-limit version | `basic.nack` behavior thay đổi | Kiểm thử theo phiên bản RabbitMQ |

## 33. Checklist triển khai trước production

- [ ] Xác định queue nguồn và reason cần đếm; **không dùng `x-death[0].count` tùy tiện**.
- [ ] Hiểu `x-death` là array nén theo **`(queue,reason)`**, entry gần nhất đứng trước.
- [ ] Parse `count` dạng `Number`, `time` dạng timestamp, `routing-keys` dạng array; xử lý header thiếu.
- [ ] Phân biệt `x-first-death-*` bất biến và `x-last-death-*` cập nhật.
- [ ] Biết `original-expiration` tùy chọn và khác queue `x-message-ttl`.
- [ ] Dùng DLX, routing key, bindings rõ ràng; không coi `x-death` chứng minh message đã lưu an toàn ở DLQ.
- [ ] Có retry budget, backoff và terminal policy; không có work ↔ wait loop vô hạn.
- [ ] Không republish thủ công rồi trông chờ broker giữ `x-death` như một message cũ.
- [ ] Với Spring AMQP 3.2+, đánh giá `retry_count` khi có application republish và lưu retry state bền nếu cần.
- [ ] Consumer xử lý idempotent theo `eventId` và ACK chỉ sau DB commit.
- [ ] Có chính sách cho poison message, message deadline và trường hợp không được phép bỏ.
- [ ] Đã test `rejected`, `expired`, `maxlen` và `delivery_limit` theo queue type/version đang dùng.
- [ ] Với quorum queue, đã kiểm tra behavior `x-delivery-count`/`x-acquired-count`, delivery-limit và native delayed retry theo version.
- [ ] Đã đánh giá at-most-once vs at-least-once dead-lettering, quorum của source/target và lỗi DLX.
- [ ] Có alerts cho retry queue backlog, DLQ ingress/age, dead-letter failures và poison loops.
- [ ] Có ACL/vhost/TLS, quyền replay hạn chế và log không chứa payload nhạy cảm.
- [ ] Không chạy thử fault injection, purge hay migrate queue trên dữ liệu production.

## 34. Câu hỏi và bài tập tự đánh giá

1. `x-death` được tạo khi publisher gửi message hay khi broker thực hiện dead-letter?
2. Kể tên bốn giá trị thường gặp của `reason` và điều kiện gây ra từng giá trị.
3. Một message từ `work.q` bị reject hai lần, từ `wait.q` expired hai lần. `x-death` thường có bao nhiêu entry và count của chúng?
4. Trong vòng work → wait TTL → work, khi message quay lại work, vì sao entry `x-death[0]` có thể mang `reason=expired`?
5. `time` của entry `x-death` AMQP 0-9-1 là thời điểm đầu tiên hay cuối cùng cho cặp ấy?
6. `queue` trong entry là queue **nguồn** hay queue **đích** dead-letter?
7. `original-expiration` xuất hiện khi nào? Vì sao không thể coi nó là queue `x-message-ttl`?
8. Sau lần dead-letter thứ hai, `x-first-death-reason` có thay đổi không? `x-last-death-reason` thì sao?
9. Một message bị consumer `basicNack(tag,false,true)` ba lần, chưa bị DLX. `x-death.count` có bắt buộc bằng 3 không?
10. `redelivered=true` có bảo đảm message từng đi qua DLX không?
11. Nếu consumer crash sau DB commit trước ACK, có thể có duplicate mà `x-death` không đổi không?
12. Vì sao không được đặt `attempts = x-death[0].count + 1` cho mọi topology?
13. Trong RabbitMQ 4.0+, ứng dụng copy header `x-death` sang một message tự publish lại có bảo đảm broker nối tiếp history không?
14. Spring AMQP 3.2+ có header gì hỗ trợ đếm application republish? Ai cần tăng nó?
15. `x-death.reason=delivery_limit` khác `x-delivery-count` của quorum queue như thế nào?
16. Quorum queue RabbitMQ 4.3+ có lựa chọn nào để tránh vòng retry TTL/DLX khi chỉ cần delayed redelivery?
17. Vì sao một message có `x-death` chưa chắc đã được lưu bền tại DLQ đích?
18. Nếu một queue có `x-dead-letter-exchange` nhưng binding không khớp, điều gì cần kiểm tra trước khi tiếp tục reject message?
19. Thiết kế test chứng minh `expired` khi per-message `expiration` được đặt, và so sánh với queue `x-message-ttl`.
20. Viết hàm lấy `count` theo **`queue="orders.q", reason="rejected"`** thay vì lấy phần tử đầu.
21. Hãy thiết kế runbook khi `work/rejected.count` tăng, `wait.q` backlog cao, và consumer DB liên tục timeout.

## 35. Tài liệu tham khảo

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): cấu trúc `x-death`, reason, first/last, nén lịch sử, dead-letter routing và độ an toàn khi chuyển DLX.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-message TTL, queue message TTL, queue expiration, `original-expiration` và thời điểm loại message.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): `delivery_limit`, `x-delivery-count`, native delayed retry theo phiên bản và at-least-once dead-lettering.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck`, `basicReject`, `basicNack`, publisher confirm, lost ACK.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): overflow/maxlen và giới hạn message.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): broker/client failure, duplication và xử lý kết quả không chắc chắn.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `requeue` và `multiple` semantics.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `AMQP.BasicProperties`, `Delivery`, `GetResponse`, AMQP headers.
- [Spring AMQP — Reference, Retry over Broker](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): phân biệt server DLX với application republish; `retry_count` từ Spring 3.2.
- [Spring AMQP — MessageProperties API](https://docs.spring.io/spring-amqp/docs/3.2.8/api/org/springframework/amqp/core/MessageProperties.html): `getXDeathHeader()`, `getRetryCount()`, `incrementRetryCount()`.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): xử lý fatal exception, retry và x-death theo phiên bản.

### Ghi nhớ

**`x-death` là lịch sử những lần RabbitMQ broker đã dead-letter cùng một message — không phải bộ đếm mọi lần xử lý hoặc mọi publish attempt.** Với AMQP 0-9-1, nó là **array các table**, sắp theo sự kiện gần nhất và **nén theo cặp `(queue, reason)`**. Mỗi entry có `queue` nguồn, `reason`, `count`, `time` của lần đầu trong cặp, `exchange`, `routing-keys` và có thể có `original-expiration`. Bộ `x-first-death-*` cho biết lần đầu, `x-last-death-*` cho biết lần gần nhất; hai bộ không thay thế nhau. **Requeue/redelivery không tự làm `x-death` tăng; application republish cũng không nối lịch sử broker một cách đáng tin**, đặc biệt từ RabbitMQ 4.0. Khi dùng TTL/DLX để retry, hãy lọc đúng **work queue + reason**, giới hạn số vòng, thiết kế DLQ/terminal path bền, dùng confirms, consumer ACK sau commit, idempotency và monitoring. Với quorum queue, kiểm tra chính xác phiên bản và cân nhắc native delayed retry/at-least-once dead-lettering nếu phù hợp.
