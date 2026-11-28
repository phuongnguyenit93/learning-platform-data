# Chọn loại queue và thuộc tính theo thời gian sống dữ liệu trong RabbitMQ

## 1. Thời gian sống dữ liệu là một quyết định kiến trúc

Trong hệ thống nhắn tin bất đồng bộ RabbitMQ, không phải message nào cũng cần được giữ giống nhau:

- **Thông báo ưu đãi:** sau 5 phút có thể hết giá trị; gửi thông báo quá muộn gây hiểu nhầm.
- **Lệnh xác nhận thanh toán:** phải được xử lý tin cậy, có thể chịu lỗi node, nhưng phải biết xử lý ra sao nếu lệnh đã quá hạn nghiệp vụ.
- **Phản hồi RPC tạm thời:** chỉ có ý nghĩa khi ứng dụng gọi còn đợi kết quả; queue có thể được giải phóng khi phiên gọi kết thúc.
- **Sự kiện kiểm toán:** phải cho nhiều hệ thống đọc lại lịch sử trong một khoảng lưu giữ xác định, ví dụ 7 ngày.

Chọn queue type và các thuộc tính **TTL, expiration, retention, max length, overflow, dead-letter, durability** theo vòng đời của dữ liệu giúp tránh hai cực đoan: làm mất công việc cần xử lý hoặc giữ vô hạn dữ liệu đã vô ích.

Bài này thuộc chương **Hàng đợi**, trong mô-đun RabbitMQ hướng đến xây dựng hệ thống exchange, queue, binding, routing, Java/Spring AMQP và xử lý tin cậy bằng publisher confirm, consumer acknowledgement, retry/dead-letter, quorum queue, backpressure, bảo mật và vận hành cụm.

### Kết quả học tập

1. Phân biệt **message TTL**, **queue expiration** và **stream retention**.
2. Chọn classic queue, quorum queue hoặc stream dựa trên yêu cầu xử lý, replay, bền vững và chịu lỗi.
3. Biết tác động của `x-message-ttl`, message `expiration`, `x-expires`, `auto-delete`, `x-max-length`, `overflow` và dead-letter.
4. Cấu hình và kiểm tra các lựa chọn bằng RabbitMQ Java Client, Spring AMQP, policies và Management UI.
5. Thiết kế vòng đời dữ liệu có giới hạn mà không đánh đồng TTL với retry delay, acknowledgement hoặc bảo đảm xử lý đúng một lần.

## 2. Ba “đồng hồ” độc lập

| Câu hỏi | Cơ chế RabbitMQ | Áp dụng cho | Hết thời hạn có nghĩa gì? |
|---|---|---|---|
| Một **message trong queue** còn giá trị bao lâu? | Message TTL: `x-message-ttl`, per-message `expiration`, policy `message-ttl` | Queue thường, tùy loại và tính năng hỗ trợ | Message có thể bị loại hoặc dead-letter theo cấu hình |
| Một **queue không còn được sử dụng** nên tồn tại bao lâu? | Queue expiration: `x-expires`, policy `expires` | Queue hỗ trợ expiration, thường dùng với queue tạm | **Tài nguyên queue bị xóa**, kéo theo message còn lại |
| Một **lịch sử sự kiện** được đọc lại trong bao lâu? | Stream retention: `x-max-age`, `x-max-length-bytes` | RabbitMQ stream | Các segment/record cũ được loại theo retention; việc đọc không xóa record |

**Đây không phải ba tên gọi của cùng một loại TTL.** Ví dụ:

- Queue durable với TTL 60 giây **không tự bị xóa** sau 60 giây; chỉ message hết hạn bị xử lý theo chính sách.
- Queue có `x-expires=600000` có thể bị xóa sau khoảng thời gian **không được sử dụng**, kể cả khi message trong đó vẫn chưa được consumer xử lý.
- Stream giữ dữ liệu 7 ngày **không** đợi consumer ack để xóa từng record; dữ liệu được loại theo retention, thường ở cấp segment.

```mermaid
flowchart TB
    P["Publisher"] --> X{"Exchange + routing key"}
    X --> C[("Classic / quorum queue")]
    X --> S[("Stream")]
    C --> T{"Message còn hạn<br/>và chưa bị loại?"}
    T -->|Có| W["Consumer nhận và ack"]
    T -->|Hết TTL| DLX{"Dead-letter exchange<br/>nếu được cấu hình"}
    T -->|Bị drop| DROP["Message không còn trong queue"]
    DLX --> DLQ[("DLQ phù hợp nếu route được")]
    S --> R["Readers: đọc theo offset"]
    S --> RET["Retention: tuổi/dung lượng<br/>loại record/segment cũ"]
```

Các cơ chế có thể cùng tồn tại. Một queue durable có thể vừa đặt TTL cho message, vừa có giới hạn độ dài, DLX và consumer manual ack. Khi nhiều điều kiện cùng áp dụng, **điều kiện khiến message rời queue trước sẽ quyết định kết quả**, chứ không phải broker đợi đủ tất cả điều kiện.

## 3. Chọn mô hình lưu trữ trước khi chọn các con số TTL

### 3.1. Classic queue: công việc tiêu thụ rồi kết thúc

Classic queue phù hợp với **work queue**: message được giao cho một consumer, sau khi xử lý thành công consumer ack để broker có thể loại message. Hỗ trợ các cơ chế queue truyền thống như TTL, dead-letter, auto-delete, exclusive queue và một số tính năng riêng của classic như priority.

Một **durable classic queue** lưu được định nghĩa queue qua restart. Để phục hồi message quan trọng sau restart, cần xem thêm `deliveryMode=2` (persistent), publisher confirms, storage và chính sách xử lý. Nhưng classic queue hiện đại không nên bị nhầm với classic mirrored queues cũ; nếu node chứa queue mất, queue có thể không khả dụng.

**Chọn classic** nếu tác vụ đơn giản, chấp nhận đặc tính HA của classic, hoặc cần kiểu queue tạm thời gắn với connection/consumer. Với nghiệp vụ mất message sẽ gây hậu quả nghiêm trọng, không chọn classic chỉ vì cách tạo dễ.

### 3.2. Quorum queue: công việc quan trọng, cần replication

Quorum queue duy trì semantics **queue nhận, xử lý và ack**, nhưng dữ liệu/trạng thái queue được nhân bản theo thuật toán Raft. Với nhóm replica 3 thành viên, đa số là 2. Khi còn hai thành viên hoạt động/giao tiếp được, nhóm có thể tiếp tục; nếu chỉ còn một thì không đủ quorum để duy trì những thao tác yêu cầu đồng thuận.

Quorum queue được thiết kế durable; thay message `deliveryMode` thành 1 không biến nó thành queue RAM-only. Nó không dành cho queue exclusive/auto-delete tạm thời như classic. Các cơ chế TTL, dead-letter và giới hạn tải vẫn cần cấu hình theo tính năng hỗ trợ của phiên bản RabbitMQ. Delivery limit và xử lý poison message phải được kiểm tra kỹ khi chọn retry.

**Chọn quorum** khi dữ liệu công việc quan trọng, cần chịu lỗi node và có đủ node/replica phù hợp. Quorum queue không cho phép đọc lại một message đã ack như nhật ký sự kiện; nếu cần replay lịch sử, xem stream.

### 3.3. Stream: dữ liệu lưu theo retention để đọc lại

RabbitMQ stream là log **append-only** với offset. Reader đọc xong record **không xóa record đó**. Các reader độc lập có thể chọn vị trí bắt đầu và đọc lại nếu record còn trong retention.

Stream phù hợp cho audit, analytics, nhiều nhóm đọc cùng lịch sử, event replay hoặc lưu lượng sự kiện lớn. Retention theo tuổi/dung lượng giúp quản lý ổ đĩa; nó **không có ý nghĩa** “consumer xử lý xong là broker xóa message”. Có thể sử dụng RabbitMQ Stream Protocol và client chuyên dụng để khai thác các đặc tính này.

### 3.4. Bảng quyết định

| Nhu cầu | Khởi đầu hợp lý | Điểm quyết định |
|---|---|---|
| Job gửi thông báo có thể bỏ qua khi quá hạn | Classic queue với TTL/DLX hoặc quorum nếu cần HA | Có chịu được mất node? Hết hạn sẽ bỏ hay điều tra? |
| Lệnh thanh toán quan trọng cần chịu lỗi node | Quorum queue | Có đủ replica/quorum, confirm, ack và idempotency? |
| Reply RPC tạm, không cần giữ sau phiên gọi | Classic queue tạm, exclusive/auto-delete hoặc expiration khi phù hợp | Lifecycle theo connection hay theo khoảng thời gian không sử dụng? |
| Sự kiện audit cần phát lại trong 7 ngày | Stream với retention phù hợp | Có đủ disk/replicas, lưu offset và chính sách tuân thủ? |
| Task cần ưu tiên theo mức độ khẩn | Classic queue nếu yêu cầu priority | Queue feature và ảnh hưởng đến thứ tự xử lý ra sao? |
| Một message cần nhiều dịch vụ xử lý độc lập | Nhiều queue bind cùng exchange hoặc stream nhiều reader | Cần xử lý một lần mỗi queue hay đọc lại lịch sử? |

**Queue type không phải một basic property của message.** Không thể đổi `classic` thành `quorum` hoặc `stream` bằng cách đặt một trường trong JSON hay `MessageProperties`. Loại tài nguyên được quyết định khi **khai báo topology** và cần migration khi muốn thay đổi đối với tài nguyên đã tồn tại.

## 4. Message TTL: tuổi thọ của message trong queue

### 4.1. Queue-level `x-message-ttl`

Khai báo:

```text
queue name:       lab.notifications.q
queue type:       classic
durable:          true
arguments:
  x-message-ttl: 300000
```

`x-message-ttl=300000` là **300.000 mili giây = 5 phút**. Nó giới hạn thời gian message có thể tồn tại **trong queue** trước khi hết hạn. Nếu broker có chính sách hoặc message có expiration riêng, giá trị hiệu lực chịu tác động của các giới hạn liên quan; không giả định TTL có nghĩa message sẽ nằm đủ đúng 5 phút nếu có giới hạn khác ngắn hơn.

TTL của message bắt đầu liên quan đến thời điểm nó **vào queue**, không phải lúc người dùng tạo đơn hàng, cũng không phải thời điểm publisher gọi method trên client nếu message bị chậm trên đường đi. Nếu nghiệp vụ có thời hạn tuyệt đối như `paymentExpiresAt`, vẫn nên mang deadline trong dữ liệu nghiệp vụ và **kiểm tra tại consumer**.

Một message đã được giao cho consumer và đang xử lý **không tự động bị ngắt xử lý** khi hết TTL. TTL không thay thế timeout cho tác vụ, distributed lock hay deadline của API ngoài.

### 4.2. Per-message `expiration`

Publisher có thể truyền TTL theo message bằng basic property `expiration`, là **chuỗi biểu diễn số mili giây**, ví dụ `"15000"`:

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
    .expiration("15000")      // 15 giây, không phải int 15000
    .deliveryMode(2)
    .messageId("evt-notify-1")
    .build();
```

Giả sử queue có `x-message-ttl=60000` và message có `expiration="15000"`, message không được giữ quá giới hạn hiệu lực **ngắn hơn**. Việc dùng per-message TTL cho những message có thời hạn khác nhau có thể khiến message đã hết hạn **chưa bị loại ngay lập tức** trong một số tình huống, nhất là khi chúng chưa đến vị trí đầu queue; đừng dùng TTL như một đồng hồ phát tín hiệu chính xác đến mili giây.

| Queue-level TTL | Per-message expiration | Kỳ vọng giới hạn hiệu lực |
|---|---|---|
| 60 giây | Không đặt | Khoảng 60 giây trong queue |
| Không đặt | 15 giây | Khoảng 15 giây trong queue |
| 60 giây | 15 giây | Khoảng 15 giây |
| 60 giây | 120 giây | Khoảng 60 giây |

Các giá trị trên là **giới hạn thời gian hợp lệ**, không phải lịch chạy tác vụ chính xác. Broker có thể chỉ dọn các message hết TTL ở những thời điểm phù hợp với cách triển khai queue.

### 4.3. Message hết hạn sẽ đi đâu?

Khi message hết TTL, nó **không còn là message bình thường để consumer nhận từ queue nguồn**. Nếu queue có dead-letter exchange và routing phù hợp, broker có thể chuyển nó sang nơi khác; nếu không có đường dead-letter hợp lệ, message có thể bị loại.

```mermaid
flowchart LR
    P["Publisher"] --> X{"lab.notifications.x"}
    X --> N[("lab.notifications.q<br/>message TTL = 60s")]
    N -->|"Được xử lý trước hạn"| W["Consumer → ack"]
    N -->|"Hết TTL"| D{"lab.lifecycle.dlx"}
    D -->|"binding expired.notification"| F[("lab.notifications.expired.q")]
```

**Dead-letter không bảo đảm message được lưu vĩnh viễn**: DLQ cũng có thể có TTL, max length, policy hoặc bị quản trị viên xóa. Nếu không có DLX hoặc binding phù hợp, đừng coi message đã được cất an toàn ở nơi khác.

### 4.4. TTL có thể được cấu hình bằng policy

Thay vì hardcode `x-message-ttl` vào queue declaration, RabbitMQ hỗ trợ **policy** với khóa `message-ttl` cho queue phù hợp. Policy cho phép người vận hành điều chỉnh một số giới hạn mà không cần sửa khai báo trong từng ứng dụng, tùy quy tắc ưu tiên giữa client arguments, user policy và operator policy.

Ví dụ **minh họa nội dung policy** (không phải arguments truyền thẳng vào `queueDeclare`):

```json
{
  "message-ttl": 300000
}
```

Không lẫn tên **`x-message-ttl` trong queue arguments** với **`message-ttl` trong policy**. Trong thiết kế production, ưu tiên policy phù hợp khi cần quản lý TTL theo môi trường; song không mặc định rằng policy có thể thay đổi mọi queue type/argument bất biến mà không cần migration.

## 5. Queue expiration: tuổi thọ của chính tài nguyên queue

### 5.1. `x-expires` dành cho queue không còn được sử dụng

`x-expires` giới hạn thời gian queue có thể **không được sử dụng** trước khi broker xóa **queue**. Giá trị là mili giây; ví dụ `x-expires=600000` tương ứng khoảng 10 phút.

Điều kiện “không được sử dụng” cần hiểu đúng: queue có consumer, được khai báo lại hoặc có thao tác dùng queue theo quy tắc broker có thể làm thời gian không sử dụng được đặt lại. Việc queue vẫn còn message **không phải** bằng chứng rằng nó sẽ không hết hạn. Đây là cơ chế dành cho **tài nguyên tạm**, không phải cách lưu trữ dữ liệu nghiệp vụ với SLA dài hạn.

```text
Queue:               lab.rpc.reply.temp.q
durable:             false
autoDelete:          false
arguments:
  x-expires:         600000    # khoảng 10 phút không dùng
```

Khi queue hết hạn, broker xóa queue **và message vẫn còn trong queue**. Đừng đặt `x-expires` cho queue đơn hàng quan trọng chỉ vì muốn xóa những message đã cũ; nếu mục đích là TTL của message, hãy dùng `x-message-ttl`/policy.

### 5.2. `auto-delete` và `exclusive` không phải `x-expires`

| Cấu hình | Sự kiện làm queue biến mất | Ứng dụng điển hình |
|---|---|---|
| `x-expires` | Queue không được sử dụng trong khoảng thời gian được cấu hình | Queue reply tạm có thể bị bỏ quên |
| `autoDelete=true` | Queue đã có consumer rồi consumer cuối cùng ngừng sử dụng, theo semantics auto-delete | Subscription tạm, không cần giữ queue sau phiên nghe |
| `exclusive=true` | Queue thuộc về một connection và bị xóa khi connection đó đóng/mất theo semantics exclusive | Reply queue hoặc queue phiên riêng |
| `durable=true` | **Không phải** cơ chế tự xóa; giữ định nghĩa qua restart | Work queue cần tồn tại lâu dài |

`auto-delete` và `exclusive` thường được dùng kết hợp cho queue tạm, nhưng đừng nhầm rằng `auto-delete` xóa queue chỉ vì nó chưa từng có consumer: điều kiện tự xóa liên quan tới **consumer đã từng đăng ký và consumer cuối rời đi**. `exclusive` ràng buộc vòng đời queue với connection; vì thế không phù hợp nếu nhiều service cần cùng truy cập queue đó.

### 5.3. Vòng đời reply queue trong RPC

```mermaid
sequenceDiagram
    participant A as Client RPC
    participant B as RabbitMQ
    participant S as RPC Server
    A->>B: Mở connection, tạo reply queue tạm
    A->>B: Publish request, replyTo + correlationId
    B->>S: Giao request
    S->>B: Publish response tới replyTo
    B->>A: Deliver response
    A->>A: Ghép correlationId, hoàn tất request
    A->>B: Đóng connection/consumer
    Note over B: Reply queue exclusive/auto-delete có thể được xóa
```

Trong RPC, **timeout phía client** vẫn cần thiết để tránh đợi vô hạn. Xóa reply queue **không hủy transaction** của backend và không chứng minh request chưa được xử lý; phản hồi đến quá muộn có thể không còn queue nhận.

## 6. Giới hạn dung lượng: `x-max-length`, `x-max-length-bytes`, `overflow`

TTL là giới hạn theo **thời gian**, nhưng một đợt publish rất lớn vẫn có thể làm đầy queue trước khi các message đủ tuổi hết hạn. Cần xem xét **giới hạn số message, số byte và kiểm soát tốc độ phát**.

### 6.1. `x-max-length` và `x-max-length-bytes` cho queue

```text
x-max-length:        1000        # giới hạn số message Ready
x-max-length-bytes:  50000000    # giới hạn dung lượng payload Ready theo semantics queue
```

Đối với queue, các giới hạn này tập trung vào những message **Ready** đang chờ được giao; message đã giao nhưng **Unacked** không nên được hiểu là “đã được tính đủ vào max length” theo cùng quy tắc. Tổng tài nguyên broker thực tế còn gồm memory, metadata, unacked deliveries và overhead.

### 6.2. Overflow policy quyết định điều gì xảy ra khi queue đầy

| `overflow` | Hành vi khái quát | Hệ quả vận hành |
|---|---|---|
| `drop-head` | Có thể loại message cũ ở đầu queue để dành chỗ cho message mới | Không phù hợp nếu mỗi message cũ là một giao dịch bắt buộc |
| `reject-publish` | Từ chối message mới khi đạt giới hạn theo semantics queue | Publisher phải xử lý xác nhận âm/lỗi phù hợp thay vì giả định đã nhận |

Tập lựa chọn và chi tiết áp dụng phụ thuộc queue type và phiên bản broker. Với publisher confirms, việc bị từ chối do overflow cần được xử lý như một tình huống lỗi publish, có retry/backoff và giới hạn tải; **không coi mọi retry sẽ thành công** nếu queue tiếp tục đầy.

`max-length` là **van an toàn**, không phải bộ điều tiết lưu lượng hoàn chỉnh: giới hạn có thể khiến message bị drop hoặc publish bị từ chối. Cần phối hợp giới hạn số publish chưa confirm, consumer concurrency/prefetch, autoscaling có kiểm soát, đánh giá năng lực downstream và cảnh báo.

### 6.3. TTL + overflow + DLX cần một chính sách nhất quán

Ví dụ một hệ thống thông báo đặt:

```text
Queue:                lab.notifications.q
Message TTL:          5 phút
Max length:           1.000 Ready messages
Overflow:             reject-publish
Dead-letter exchange: lab.lifecycle.dlx
```

Khi message hết TTL, nó có thể được dead-letter. Khi queue đạt giới hạn và lựa chọn `reject-publish`, **publisher có thể phải xử lý publish bị từ chối**, không được mặc định DLX sẽ chứa message mới không được chấp nhận. Chọn đúng nguyên nhân và đường xử lý cho từng trường hợp: **expired**, **rejected**, **overflow** hay **consumer failure** không tự đồng nghĩa.

Đối với quorum queue, nếu yêu cầu **at-least-once dead-lettering** có các cấu hình/phụ thuộc cụ thể (ví dụ dead-letter strategy và overflow phù hợp), hãy kiểm tra hỗ trợ đúng phiên bản RabbitMQ trước khi triển khai. Chỉ cấu hình `x-dead-letter-exchange` không phải lời hứa dead-letter luôn bền vững trong mọi sự cố.

## 7. Stream retention: giới hạn lịch sử thay vì xóa khi ack

Stream không hoạt động như queue truyền thống. Consumer đọc record tại offset rồi có thể cập nhật checkpoint; **record không bị loại chỉ vì consumer đã đọc**.

Hai tham số thường dùng:

| Stream argument | Ví dụ | Ý nghĩa |
|---|---|---|
| `x-max-age` | `"7D"` | Giới hạn giữ dữ liệu theo tuổi |
| `x-max-length-bytes` | `1000000000` | Giới hạn dung lượng lưu trữ dữ liệu stream theo cơ chế retention |

Trong stream, broker thường quản lý dữ liệu thành **segment**. Vì vậy retention theo thời gian/dung lượng có thể được thực thi bằng việc loại những segment đủ điều kiện, không phải chính xác xóa từng record ở thời điểm đủ tuổi. Dung lượng và thời gian quan sát thực tế có thể lệch khỏi con số cấu hình vì kích thước segment và điều kiện cleanup.

```mermaid
flowchart LR
    P["Producer"] --> S[("Stream<br/>offset 0 ... N")]
    S --> A["Analytics reader<br/>offset riêng"]
    S --> U["Audit reader<br/>offset riêng"]
    S --> RE["Replay reader<br/>từ offset cũ"]
    S --> RET["Retention theo tuổi/dung lượng<br/>dọn segment cũ"]
```

Giả sử dữ liệu được giữ khoảng 7 ngày:

- Consumer analytics đọc record từ hôm qua; consumer audit có thể đọc cùng record nếu vẫn còn trong stream.
- Hôm nay một consumer mới có thể bắt đầu từ offset cũ khi dữ liệu còn tồn tại.
- Một consumer ngừng hoạt động quá lâu có thể **không còn tìm được những record cũ nhất** sau khi retention dọn dữ liệu.
- Nếu yêu cầu lưu bằng chứng 7 năm theo quy định, retention 7 ngày trên RabbitMQ stream **không đáp ứng** yêu cầu đó; cần thiết kế lưu trữ/backup tuân thủ ở tầng phù hợp.

### 7.1. Ước lượng dung lượng stream

Một công thức **thô** để tính dữ liệu logic:

```text
bytes_logic = events_per_second * avg_bytes_per_event * retention_seconds
```

Ví dụ 200 event/giây, mỗi event trung bình 2 KiB, giữ 24 giờ:

```text
200 * 2048 * 86400 = 35,389,440,000 bytes (~33 GiB dữ liệu logic)
```

Với 3 replica, dung lượng vật lý cần cấp phát có thể cao hơn nhiều lần, chưa kể metadata, index, segment, overhead và hệ số an toàn. Không lấy `x-max-length-bytes` của một stream làm giới hạn cứng tuyệt đối cho toàn cluster tại mọi mili giây.

### 7.2. Stream không dùng TTL queue để giả lập replay

Một classic/quorum queue có `x-message-ttl=7 ngày` **không phải** stream 7 ngày: consumer ack sẽ loại message trước hạn và người khác không đọc lại được. Nếu yêu cầu replay, cần chọn log/stream ngay từ thiết kế, hoặc lưu sự kiện vào cơ sở dữ liệu/object storage phù hợp.

## 8. Phân biệt TTL với thời hạn nghiệp vụ và retry delay

### 8.1. TTL không phải deadline nghiệp vụ tuyệt đối

Một lệnh `CapturePayment` chỉ hợp lệ trước 12:00 không nên dựa **duy nhất** vào queue TTL 5 phút. Message có thể bị chậm trước khi vào queue, consumer có thể đã nhận và xử lý kéo dài, hoặc đồng hồ nghiệp vụ cần đối chiếu trạng thái đơn hàng.

Một payload tốt nên có thông tin như:

```json
{
  "eventId": "evt-pay-210",
  "command": "CapturePayment",
  "orderId": "ORD-210",
  "expiresAt": "2026-11-28T05:00:00Z"
}
```

Consumer phải kiểm tra `expiresAt`, trạng thái đơn hàng và idempotency trước khi gọi hệ thống thanh toán; còn TTL ở queue giúp **giảm công việc lỗi thời đang chờ**, không thay thế validation nghiệp vụ.

### 8.2. TTL + DLX không phải bộ hẹn giờ chính xác

Một kỹ thuật retry phổ biến là dùng **retry queue có TTL** và DLX trỏ trở lại exchange/queue xử lý. Tuy nhiên:

- TTL queue có thể giúp tạo **độ trễ xấp xỉ**, không bảo đảm chính xác thời điểm đến hạn.
- Per-message expiration khác nhau trên cùng queue có thể gây tác động **head-of-line**: message hết hạn chưa chắc được dead-letter ngay nếu chưa đến vị trí được broker dọn.
- Vòng lặp retry không giới hạn dễ gây tải nóng hoặc khiến lỗi nghiệp vụ bị che giấu.
- Cần giới hạn attempts, backoff, phân loại lỗi tạm thời/vĩnh viễn, DLQ cuối cùng và quan sát số lần gửi lại.

Khi cần lịch trình có SLA thời gian chặt hoặc hành vi hẹn giờ nâng cao, hãy đánh giá cơ chế scheduler phù hợp thay vì coi message TTL là scheduler chính xác.

## 9. RabbitMQ Java Client: khai báo các vòng đời khác nhau

Ví dụ dưới đây dùng RabbitMQ Java Client (`com.rabbitmq:amqp-client`), Java 17+ và broker lab có Management UI. Tài khoản trong biến `RABBITMQ_URI` cần quyền khai báo topology trên vhost đã chọn. Các queue dùng tên riêng để tránh xung đột định nghĩa đang có.

### 9.1. Durable classic queue có TTL và DLX

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class DeclareMessageLifecycles {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "lab.lifecycle.x", BuiltinExchangeType.DIRECT, true
            );
            channel.exchangeDeclare(
                "lab.lifecycle.dlx", BuiltinExchangeType.DIRECT, true
            );

            channel.queueDeclare(
                "lab.notifications.expired.q",
                true, false, false,
                Map.of("x-queue-type", "classic")
            );
            channel.queueBind(
                "lab.notifications.expired.q",
                "lab.lifecycle.dlx",
                "expired.notification"
            );

            channel.queueDeclare(
                "lab.notifications.q",
                true, false, false,
                Map.of(
                    "x-queue-type", "classic",
                    "x-message-ttl", 60_000,
                    "x-dead-letter-exchange", "lab.lifecycle.dlx",
                    "x-dead-letter-routing-key", "expired.notification",
                    "x-max-length", 1_000,
                    "x-overflow", "reject-publish"
                )
            );
            channel.queueBind(
                "lab.notifications.q",
                "lab.lifecycle.x",
                "notification.created"
            );

            // Reply queue tạm: x-expires áp dụng cho TÀI NGUYÊN
            // khi queue không được sử dụng trong khoảng cấu hình.
            channel.queueDeclare(
                "lab.rpc.reply.temp.q",
                false, false, false,
                Map.of("x-expires", 600_000)
            );

            // Stream: retention theo tuổi/dung lượng,
            // không xóa record theo consumer acknowledgement.
            channel.queueDeclare(
                "lab.audit.events.stream",
                true, false, false,
                Map.of(
                    "x-queue-type", "stream",
                    "x-max-age", "7D",
                    "x-max-length-bytes", 1_000_000_000L
                )
            );
            channel.queueBind(
                "lab.audit.events.stream",
                "lab.lifecycle.x",
                "audit.recorded"
            );

            System.out.println("Đã khai báo topology lifecycle lab");
        }
    }
}
```

**Giải thích:**

- `lab.notifications.q` là classic queue durable với TTL 60 giây cho message chờ trong queue; nếu message hết hạn và DLX được định tuyến thành công, nó có thể đi đến `lab.notifications.expired.q`.
- `lab.notifications.expired.q` là queue đích riêng; ví dụ **không đặt TTL ở DLQ** để thuận tiện kiểm tra trong lab. Trong môi trường thật, cần chính sách giữ và xóa dữ liệu DLQ.
- `x-max-length=1000` kết hợp `reject-publish` yêu cầu publisher xử lý trường hợp queue đầy, không tự động chuyển message mới sang DLQ.
- `lab.rpc.reply.temp.q` là queue không durable với `x-expires=600000`. Nó có thể bị xóa khi không được sử dụng đủ lâu, **dù còn message**; không dùng làm queue thanh toán bền vững.
- `lab.audit.events.stream` giữ record theo retention; việc một reader xử lý xong **không làm record biến mất**.

Lưu ý: `x-queue-type` có thể chịu cấu hình mặc định của vhost/policy; các lập luận trong ví dụ giả định broker cho phép các loại đã chọn. Stream cần phiên bản RabbitMQ hỗ trợ và môi trường đủ điều kiện. Việc khai báo lại tài nguyên đang có với loại/arguments không tương đương có thể gây `PRECONDITION_FAILED`; đừng xóa dữ liệu thật để “sửa nhanh”.

### 9.2. Gửi một message có TTL riêng và đợi confirm

Đoạn sau nằm trong phạm vi một `Channel` đã kết nối và topology trên đã được tạo:

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

channel.confirmSelect();
AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
    .messageId("evt-notification-201")
    .contentType("application/json")
    .deliveryMode(2)
    .expiration("15000") // 15 giây; ngắn hơn TTL queue 60 giây
    .build();

byte[] body = """
    {"eventId":"evt-notification-201","type":"NotificationCreated"}
    """.getBytes(StandardCharsets.UTF_8);

channel.basicPublish(
    "lab.lifecycle.x",
    "notification.created",
    true,  // mandatory
    properties,
    body
);
channel.waitForConfirmsOrDie(5_000);
```

Điều cần hiểu là publisher confirms xác nhận broker đã nhận trách nhiệm cho publish theo semantics tương ứng; nó **không** chứng minh message sẽ còn trong queue sau 15 giây, được consumer xử lý, hay đã đến đúng queue nếu không kiểm tra `basic.return`. Khi dùng `mandatory=true`, hãy đăng ký return listener để phát hiện message không được route; với nhiều message bất đồng bộ cần ghép callback với từng lượt publish.

Nếu consumer chưa chạy, message có thể hết hạn và được chuyển sang DLQ trước khi người học kiểm tra số Ready của queue chính. Với expiry ngắn, hãy đối chiếu **cả queue chính và DLQ**.

### 9.3. Quorum queue cho lệnh xử lý quan trọng

```java
channel.queueDeclare(
    "lab.payments.quorum.q",
    true, false, false,
    Map.of(
        "x-queue-type", "quorum",
        "x-message-ttl", 600_000
    )
);
channel.queueBind(
    "lab.payments.quorum.q", "lab.lifecycle.x", "payment.capture"
);
```

Đây là ví dụ minh họa **queue lệnh có TTL** và loại quorum. Việc queue hỗ trợ lưu bền theo Raft không có nghĩa một lệnh thanh toán hết hạn nên bị bỏ **mà không để lại dấu vết**. Nghiệp vụ có thể cần DLX, thông báo tình trạng hết hạn, kiểm tra deadline trong consumer hoặc đối soát với payment provider.

Nếu broker chỉ có một node thì queue loại quorum **không tự chịu lỗi node**. Cần thiết kế số replica, health của quorum và cơ chế phục hồi cùng publisher confirms/manual consumer ack.

## 10. Spring AMQP: QueueBuilder, RabbitTemplate và expiration

### 10.1. Cấu hình topology bằng Declarables

Spring AMQP có thể khai báo các queue với queue arguments tương đương. Ví dụ dưới đây dùng `QueueBuilder` và `Declarables`:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LifecycleTopologyConfig {

    @Bean
    public Declarables lifecycleTopology() {
        DirectExchange events = new DirectExchange(
            "lab.lifecycle.x", true, false
        );
        DirectExchange deadLetters = new DirectExchange(
            "lab.lifecycle.dlx", true, false
        );

        Queue notifications = QueueBuilder
            .durable("lab.notifications.q")
            .withArgument("x-queue-type", "classic")
            .withArgument("x-message-ttl", 60_000)
            .withArgument("x-dead-letter-exchange", "lab.lifecycle.dlx")
            .withArgument("x-dead-letter-routing-key", "expired.notification")
            .withArgument("x-max-length", 1_000)
            .withArgument("x-overflow", "reject-publish")
            .build();

        Queue expired = QueueBuilder
            .durable("lab.notifications.expired.q")
            .withArgument("x-queue-type", "classic")
            .build();

        Queue auditStream = QueueBuilder
            .durable("lab.audit.events.stream")
            .withArgument("x-queue-type", "stream")
            .withArgument("x-max-age", "7D")
            .withArgument("x-max-length-bytes", 1_000_000_000L)
            .build();

        return new Declarables(
            events, deadLetters, notifications, expired, auditStream,
            BindingBuilder.bind(notifications).to(events)
                .with("notification.created"),
            BindingBuilder.bind(expired).to(deadLetters)
                .with("expired.notification"),
            BindingBuilder.bind(auditStream).to(events)
                .with("audit.recorded")
        );
    }
}
```

Khi dùng Spring Boot, việc tự khai báo các bean cần `RabbitAdmin`/connection factory phù hợp. Nếu cluster có policies quản lý TTL, nên tránh để ứng dụng và policy tranh chấp cùng một thuộc tính mà không xác định quy tắc ưu tiên. Các `x-arguments` trong code **không thể được chỉnh sửa tùy tiện trên queue hiện có** nếu broker xem là không tương đương.

### 10.2. Gửi message với expiration riêng

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class NotificationPublisher {
    private final RabbitTemplate rabbitTemplate;

    public NotificationPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String json, String eventId) {
        rabbitTemplate.convertAndSend(
            "lab.lifecycle.x", "notification.created", json,
            message -> {
                var props = message.getMessageProperties();
                props.setMessageId(eventId);
                props.setContentType("application/json");
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                props.setExpiration("15000"); // milliseconds as text
                return message;
            }
        );
    }
}
```

Trong Spring AMQP, `MessageProperties.setExpiration` nhận **chuỗi**, không phải `Duration`. `RabbitTemplate` không cần biết queue đích, chỉ cần exchange và routing key đúng. Nếu muốn biết message đã đến broker hoặc không route được, bật publisher confirm/return và xử lý các kết quả; không coi `convertAndSend` hoàn tất là đã xử lý xong nghiệp vụ.

Ví dụ cấu hình Spring Boot để bật callback:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

Các cờ này không tự cài confirm/return callback, cũng không bật `mandatory` cho mọi trường hợp. Ứng dụng phải chủ động ghép kết quả với `eventId`/correlation khi cần xử lý retry đáng tin cậy.

### 10.3. Consumer phải xử lý hạn sử dụng nghiệp vụ

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationConsumer {
    @RabbitListener(queues = "lab.notifications.q")
    public void handle(String json) {
        // 1. Parse/validate JSON, schema và eventId.
        // 2. Kiểm tra deadline nghiệp vụ trước khi gọi API ngoài.
        // 3. Thực hiện side effect idempotent, commit nếu cần.
        // 4. Trả về thành công để container ack theo cấu hình.
        System.out.println("Received notification: " + json);
    }
}
```

Ở chế độ `AcknowledgeMode.AUTO` phổ biến, Spring listener container ack sau khi method kết thúc thành công theo quy tắc của framework; **khác AMQP `autoAck=true`**. Đoạn code chỉ minh họa nơi xử lý deadline, không phải một chương trình gửi thông báo production. Lỗi xử lý cần có retry/DLQ rõ ràng để tránh requeue nóng.

## 11. Thực hành trên RabbitMQ Management UI

**Phạm vi an toàn:** chỉ thao tác trên broker/vhost lab riêng; không xóa queue, restart broker hoặc dùng TTL quá ngắn cho queue sản xuất. Management UI thường ở `http://localhost:15672` trên máy đã bật management plugin. User cần quyền `configure`, `write`, `read` phù hợp.

### Bài A — TTL chỉ loại message, không xóa queue

1. Trong **Exchanges**, tạo `lab.lifecycle.x` loại **direct**, durable.
2. Tạo `lab.lifecycle.dlx` loại **direct**, durable.
3. Trong **Queues and Streams / Queues**, tạo `lab.notifications.q`: classic, durable, `x-message-ttl=15000` (15 giây) và `x-dead-letter-exchange=lab.lifecycle.dlx`, `x-dead-letter-routing-key=expired.notification`.
4. Tạo `lab.notifications.expired.q`: durable. Trên `lab.lifecycle.dlx`, bind queue này với key `expired.notification`.
5. Bind `lab.notifications.q` tới `lab.lifecycle.x` với key `notification.created`.
6. **Không chạy consumer**, publish một message vào `lab.lifecycle.x`, routing key `notification.created`, payload JSON có `eventId` duy nhất.
7. Ngay sau publish, kiểm tra `Ready` ở queue chính; sau khi message đủ thời gian hết TTL và broker thực hiện cleanup, kiểm tra queue chính và DLQ.

Payload mẫu:

```json
{
  "eventId": "evt-lab-ttl-01",
  "eventType": "NotificationCreated",
  "notificationId": "NTF-101"
}
```

Kết quả cần giải thích: message có thể chuyển từ queue chính sang DLQ khi hết TTL, **nhưng queue `lab.notifications.q` vẫn tồn tại**. Thời điểm số `Ready` thay đổi không nhất thiết chính xác từng mili giây; với per-message expiration và thứ tự queue, cơ chế loại bỏ có thể có độ trễ.

Nếu không thấy message ở DLQ, kiểm tra vhost, exchange, binding `expired.notification`, policy/TTL, có consumer nào ack message trước không và thao tác Get messages trên UI có tiêu thụ message hay không.

### Bài B — Queue hết hạn khác message hết hạn

1. Tạo queue tên riêng `lab.expiring.reply.q`, non-durable, non-exclusive, `auto-delete=false`, đặt `x-expires=30000`.
2. Không tạo consumer, không dùng `basic.get` hoặc khai báo lại queue trong thời gian thử nghiệm.
3. Theo dõi queue trên Management UI. Sau một khoảng không sử dụng đáp ứng điều kiện broker, queue **có thể bị xóa**.
4. Đối chiếu với `lab.notifications.q` ở bài A: queue chính không bị xóa chỉ vì message đã quá hạn.

**Chú ý:** mở trang UI, polling/kiểm tra chi tiết hoặc các hoạt động khai báo/sử dụng queue trong một số tình huống có thể ảnh hưởng đến phép thử. Nếu queue không tự biến mất đúng 30 giây theo đồng hồ, kiểm tra tiêu chí “unused” và chu kỳ cleanup thay vì kết luận `x-expires` không hoạt động.

### Bài C — Stream retention khác queue TTL

1. Tạo một stream lab riêng, ví dụ `lab.audit.retention.stream`, với `x-max-age="1H"` và giới hạn byte phù hợp dung lượng lab.
2. Publish vài record `AuditEvent` qua exchange/binding thích hợp hoặc client stream phù hợp.
3. Dùng stream consumer đọc từ offset đầu. Sau đó mở reader mới cũng đọc từ đầu và đối chiếu dữ liệu đã đọc lại.
4. Kiểm tra rằng **đọc xong không làm record biến mất**. Việc dữ liệu cũ bị dọn liên quan đến retention/segment, không phải ack.
5. Không cố dùng retention vài giây rồi yêu cầu dữ liệu biến mất ngay tức thì: stream thường xóa ở cấp segment và có điều kiện cleanup riêng.

Nếu môi trường lab chưa hỗ trợ stream type hoặc stream client, chỉ thực hiện bài A/B và phân tích bài C bằng sơ đồ; không ép broker production nâng cấp hoặc thay queue type để chạy thí nghiệm.

### Bài D — Giới hạn max length

Tạo một **queue riêng cho thử nghiệm**, có `x-max-length=3` và overflow policy thích hợp. Publish lần lượt 5 message mang `eventId` khác nhau, không có consumer. Quan sát:

- Với `drop-head`, có thể mất những message cũ để nhường chỗ cho message mới.
- Với `reject-publish`, publish mới có thể bị từ chối khi queue đầy; dùng Java publisher confirms/callback để quan sát kết quả.
- Nếu cấu hình DLX, hãy kiểm tra chính xác loại nguyên nhân dẫn đến dead-letter thay vì coi mọi message không còn trong queue chính đều phải có trong DLQ.

Đừng dùng message giao dịch thật trong bài thử vì cả overflow lẫn thao tác Get/Purge đều có nguy cơ loại dữ liệu có chủ đích.

## 12. Quan sát, chẩn đoán và vận hành

### 12.1. Một checklist ngắn cho từng loại

| Tài nguyên | Chỉ số/cấu hình quan sát | Câu hỏi cần trả lời |
|---|---|---|
| Classic queue | Queue type, durable, `Ready`, `Unacked`, TTL, DLX, max length, overflow | Message bị tiêu thụ, hết hạn, bị drop hay không route? |
| Quorum queue | Leader, replica/quorum health, confirm, delivery-limit, DLX, `Ready`/`Unacked` | Queue còn majority, có poison message và retry loop không? |
| Stream | Disk usage, segment/retention, earliest/latest offsets, consumer lag, replica health | Consumer có theo kịp trước khi lịch sử bị loại không? |
| Publisher | Confirm ack/nack, return, timeout, pending confirm, retry | Broker đã chấp nhận message hay kết quả chưa biết? |
| Consumer | Ack/nack/redelivery rate, prefetch, xử lý lỗi và latency | Tác vụ có hoàn tất trước deadline nghiệp vụ không? |

### 12.2. Triệu chứng và cách tìm nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| Queue còn nhưng message biến mất | Message TTL, consumer đã ack, queue limit overflow, purge, nack không requeue | Xem TTL, DLX, consumer/ack rate, policy và lịch sử thao tác |
| Queue tự biến mất dù chưa hết message TTL | `x-expires`, `auto-delete`, `exclusive`, xóa thủ công | Kiểm tra thuộc tính **queue lifecycle** và connection/consumer |
| Message vừa publish đã vào DLQ | TTL rất ngắn/0, nack/reject, queue policy hoặc logic khác | Xem dead-letter reason/headers khi có, TTL hiệu lực và đường routing |
| Message hết hạn nhưng chưa thấy ở DLQ | Thiếu DLX/binding, broker chưa dọn message hết TTL, DLQ không khả dụng | Xác minh routing và các điều kiện cleanup |
| Stream record đã đọc vẫn còn | Hành vi bình thường của stream | Xem retention/offset thay vì đòi ack xóa record |
| Reader stream bị thiếu dữ liệu cũ | Retention đã xóa segment/offset cần đọc | Kiểm tra earliest available offset và consumer lag; cân nhắc tăng retention |
| Publish bị từ chối khi queue đầy | `reject-publish` hoặc giới hạn/tình trạng broker | Xử lý negative confirm/retry có giới hạn; giảm tốc publish |
| RAM/disk tăng dù message TTL ngắn | Backlog lớn, message Unacked, cleanup/segment chưa diễn ra, replica hoặc DLQ tích tụ | Theo dõi toàn bộ queues, DLQ, stream, disk/memory alarms |
| `PRECONDITION_FAILED` sau khi sửa TTL/type | Client arguments/queue type mới không tương đương với tài nguyên hiện có | Dùng policy khi phù hợp hoặc migration có kế hoạch |

### 12.3. Đặc biệt lưu ý khi thay đổi policy

Trong môi trường production, đội vận hành có thể đặt policy giới hạn TTL, queue length, DLX hoặc retention. Tuy nhiên, **trước khi sửa**, cần:

1. Xác định queue pattern, vhost và chính sách nào đang áp dụng.
2. Đối chiếu client `x-arguments` với user/operator policies và quy tắc ưu tiên hiệu lực.
3. Đánh giá số message còn tồn, TTL mới có khiến dữ liệu cũ bị hết hạn hay không.
4. Kiểm tra đường DLX/DLQ, cảnh báo và consumer capacity.
5. Triển khai có quan sát, rollback hợp lý và quy trình phối hợp với chủ sở hữu nghiệp vụ.

Đừng đổi đột ngột TTL dài xuống vài giây cho queue thanh toán có backlog thật. Một thay đổi chính sách tuổi dữ liệu có thể là **quyết định loại dữ liệu**, không chỉ là tối ưu kỹ thuật.

## 13. Thiết kế theo SLA và vòng đời dữ liệu

### 13.1. Ma trận quyết định theo nghiệp vụ

| Dữ liệu | Khi nào không còn giá trị? | Loại tài nguyên đề xuất | Thuộc tính/cơ chế cần xem |
|---|---|---|---|
| Mã xác thực thông báo | Khi mã hết hạn theo nghiệp vụ | Classic/quorum tùy mức HA | Queue TTL ngắn, kiểm tra deadline ở consumer, DLX nếu cần audit |
| Email thông báo thay đổi trạng thái | Có thể hữu ích nhiều giờ, sau đó stale | Classic hoặc quorum | TTL theo SLA, DLQ, max length, publisher confirm |
| Payment command | Khi trạng thái đơn không còn cho phép, nhưng cần truy vết | Quorum queue | Confirm, ack sau commit, business deadline, idempotency, xử lý hết hạn có dấu vết |
| RPC reply | Khi client ngừng chờ hoặc connection đóng | Classic queue tạm | Exclusive/auto-delete hoặc `x-expires`, correlation ID |
| Audit event log | Theo thời hạn lưu và replay được | Stream | Retention tuổi/dung lượng, offset tracking, replica và lưu trữ bổ sung nếu cần |
| Retry task | Sau một khoảng backoff, tối đa N lần | Queue retry/DLX hoặc scheduler phù hợp | TTL có giới hạn, delivery count, DLQ cuối, không tạo vòng lặp |

### 13.2. Sizing dựa trên lượng dữ liệu thực

Đối với queue, nếu publish rate cao hơn successful processing rate, backlog có thể tăng theo:

```text
backlog_growth_messages_per_sec
    ~= publish_messages_per_sec - processed_messages_per_sec
```

Ví dụ publish 100 message/giây, consumer xử lý 80 message/giây, backlog tăng khoảng 20 message/giây. Trong 10 phút có thể tích lũy khoảng 12.000 message (chưa xét TTL, queue limits hay burst). Nếu queue có max length 1.000, phải biết rõ chính sách sẽ **reject publish hay drop-head**, không kỳ vọng broker cứ giữ tất cả.

Đối với stream, dung lượng liên quan đến event rate, kích thước record, retention và số replica. Cần dự trù mức tăng theo đợt, disk alarms, network I/O và metadata/segment overhead.

### 13.3. Độ tin cậy không đến từ một cờ TTL

```mermaid
flowchart LR
    DB[("Application DB")] --> O["Outbox publisher"]
    O -->|"persistent publish<br/>+ confirm"| Q[("Queue phù hợp<br/>+ TTL / limits")]
    Q -->|"delivery"| C["Consumer"]
    C -->|"validate deadline<br/>+ idempotent commit"| B[("Business DB")]
    C -.->|"ack sau commit"| Q
    Q -->|"expired / rejected<br/>nếu configured"| D[("DLQ")]
```

Để không mất công việc quan trọng chỉ vì timeout/mất mạng:

- Publisher quản lý message chưa confirm và retry theo chính sách; giữ `eventId` ổn định để chịu bản trùng.
- Consumer ack sau khi nghiệp vụ hoàn tất, có dedup/inbox khi cần; không ack trước commit.
- Retry có giới hạn; DLQ phải có nơi nhận, quan sát, quyền truy cập và chính sách giữ dữ liệu.
- Quorum queue cần replica/quorum thực, không chỉ một node chạy queue type quorum.
- TTL được đặt theo giá trị nghiệp vụ; stream retention theo yêu cầu truy xuất/đọc lại, không chỉ để giảm ổ đĩa.

### 13.4. Bảo mật và giới hạn ảnh hưởng

TTL/retention không phải cơ chế bảo mật hay xóa dữ liệu nhạy cảm trên mọi bản sao/backup. Không coi message hết hạn là bằng chứng dữ liệu đã bị xóa khỏi log, backup hoặc hệ thống downstream. Cần chính sách bảo vệ dữ liệu phù hợp.

Phân quyền RabbitMQ theo vhost và các quyền `configure`, `write`, `read`; dùng TLS, không để secret trong URI/log; tách tài khoản publisher và consumer khi có yêu cầu. Trong cluster, kiểm tra node, quorum, stream replicas, memory/disk alarms trước khi cho phép tăng retention hoặc backlog.

## 14. Câu hỏi tự đánh giá

**Tình huống A.** Một queue durable có `x-message-ttl=60000`. Publisher gửi message rồi không ai consume. Sau 60 giây, queue tự bị xóa?

**Đáp:** Không. TTL áp dụng cho **message trong queue**, không phải định nghĩa queue. Queue có thể còn tồn tại ngay cả khi hết mọi message.

**Tình huống B.** Một reply queue có `x-expires=30000`. Sau một khoảng không sử dụng, queue bị xóa dù còn message. Đây có phải lỗi?

**Đáp:** Không nhất thiết. `x-expires` là hạn của **tài nguyên queue không sử dụng**; có thể xóa cả message chưa xử lý.

**Tình huống C.** Một consumer stream đã đọc record offset 500. Nhóm audit muốn đọc lại record này ngày mai thì có được không?

**Đáp:** Có thể, **nếu record còn trong retention** và client/offset policy cho phép đọc lại. Việc reader trước đã đọc không làm record biến mất.

**Tình huống D.** Queue giới hạn 1.000 message và dùng `reject-publish`. Publisher tiếp tục gửi thêm khi đầy; có phải message mới tự động chuyển DLQ?

**Đáp:** Không. Publisher phải xử lý trường hợp publish bị từ chối/negative confirm. DLX xử lý các nguyên nhân dead-letter phù hợp chứ không tự nhận mọi publish chưa được queue chấp nhận.

**Tình huống E.** Nghiệp vụ thanh toán hết hạn lúc 12:00. Queue TTL 5 phút đã đủ để ngăn xử lý sau 12:00?

**Đáp:** Chưa đủ. TTL đo tuổi message trong queue; cần kiểm tra deadline nghiệp vụ khi consumer xử lý, tình trạng payment và idempotency.

**Tình huống F.** Đổi queue `payments.q` từ `classic` sang `quorum` chỉ bằng sửa `x-queue-type` rồi redeploy có được không?

**Đáp:** Không nên và thường không được. Queue type là thuộc tính topology; cần kế hoạch migration sang tài nguyên mới, chuyển publisher/consumer/binding và đối soát dữ liệu.

### Checklist cuối bài

- [ ] Đã xác định message cần sống bao lâu **theo nghiệp vụ**, ngoài TTL ở broker.
- [ ] Đã chọn classic, quorum hoặc stream theo xử lý một lần, HA hoặc replay.
- [ ] Không nhầm `x-message-ttl` với `x-expires`, hay cả hai với stream retention.
- [ ] Biết hành vi overflow khi queue đạt giới hạn và cách publisher xử lý.
- [ ] Có dead-letter topology và chính sách giữ DLQ nếu cần bảo toàn bằng chứng lỗi.
- [ ] Có publisher confirms, consumer ack/idempotency và xử lý timeout/retry đúng.
- [ ] Đã đo backlog, disk usage, consumer lag và cấu hình TLS/quyền trên vhost.
- [ ] Không đổi queue type hoặc TTL ảnh hưởng dữ liệu thật khi chưa có kế hoạch rollout.

**Ghi nhớ:** **Chọn loại queue trước, đặt thời gian sống sau.** Classic queue và quorum queue dành cho công việc tiêu thụ rồi ack; stream dành cho lịch sử sự kiện được đọc lại theo offset. `x-message-ttl` giới hạn tuổi message **trong queue**; `x-expires` giới hạn tuổi **queue không sử dụng**; stream retention giới hạn **dữ liệu lịch sử** theo tuổi/dung lượng. Sử dụng kết hợp publisher confirms, consumer acknowledgements, DLX, giới hạn tải và giám sát để vòng đời dữ liệu đáp ứng đúng SLA mà không tạo rủi ro mất dữ liệu ngoài ý muốn.
