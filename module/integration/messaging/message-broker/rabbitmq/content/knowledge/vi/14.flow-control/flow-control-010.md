# Giới hạn queue và lựa chọn chính sách overflow

> **Chương:** Điều tiết tải  
> **Bài học:** Giới hạn queue và lựa chọn chính sách overflow  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding, routing và cơ chế gửi nhận qua Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu học tập và bài toán thực tế

Trong hệ thống bất đồng bộ, publisher có thể gửi message nhanh hơn consumer xử lý. Ví dụ service Order phát hàng nghìn sự kiện mỗi giây, nhưng service Billing gặp sự cố database, khiến hàng đợi tích lũy message. Nếu không giới hạn và giám sát, backlog tăng có thể chiếm dung lượng lưu trữ, kéo dài độ trễ và tác động đến những workload khác.

RabbitMQ cho phép đặt **giới hạn số lượng message** (`max-length`), **tổng kích thước body message** (`max-length-bytes`), đồng thời chọn **overflow behavior** khi giới hạn bị chạm. Điểm khó không chỉ là đặt con số, mà là **quyết định điều gì phải được bảo vệ khi queue đầy**: giữ dữ liệu mới nhất, bảo vệ dữ liệu đang chờ, hay chuyển message bị loại sang một nơi xử lý riêng.

Sau bài này, người học có thể:

1. Giải thích `max-length`, `max-length-bytes`, `x-max-length`, `x-max-length-bytes` và cách theo dõi `messages_ready`/`message_bytes_ready`.
2. Phân biệt chính xác ba chính sách `drop-head`, `reject-publish`, `reject-publish-dlx`, kể cả hiệu ứng lên queue nguồn, publisher confirms và DLX.
3. Biết những khác biệt giữa **classic queue** và **quorum queue**: tính hỗ trợ các chế độ, giới hạn được đếm, overshoot, và tương tác với at-least-once dead-lettering.
4. Thiết lập giới hạn qua **RabbitMQ policy** (ưu tiên cho vận hành) và khai báo queue arguments (dùng trong lab); hiểu chính sách hiệu lực và thứ tự ưu tiên.
5. Lựa chọn overflow theo yêu cầu nghiệp vụ: telemetry có thể mất dữ liệu cũ, order/payment không được phép âm thầm mất, hệ thống có DLQ/quarantine để kiểm tra.
6. Thực hành với RabbitMQ Java Client và Spring AMQP, phân biệt **publisher confirm ACK/NACK** với **consumer acknowledgement**, **mandatory return** và các lỗi do exchange không tồn tại.
7. Đọc Management UI, CLI, HTTP API và thiết kế cảnh báo trước khi queue đầy; phối hợp giới hạn queue với prefetch, rate limiting, retry, DLX và backpressure.
8. Kiểm thử kịch bản queue đầy theo cách có kiểm soát, ghi nhận rủi ro khi thay policy trên queue đang có dữ liệu.

**Tiêu chí nghiệm thu:** trên ba queue classic lab có `max-length=2`, publish ba message tuần tự. Xác định message nào còn trong queue và message nào bị bỏ/reject/dead-letter với từng overflow policy. Trình bày vì sao **confirm ACK của publish** không đồng nghĩa “mọi message đã publish vẫn còn trong queue”, và vì sao **publisher NACK khi một queue đầy** không nhất thiết nghĩa message không tới bất kỳ queue nào.

> **Phạm vi an toàn:** mọi thí nghiệm chỉ dùng queue/exchange có tiền tố `lab.flow.010.` trên vhost test do bạn quản lý. Không đổi policy của queue production, không purge/xóa queue chung và không gửi message có dữ liệu nhạy cảm.

## 2. Khi không giới hạn queue, điều gì có thể xảy ra?

Giả sử trung bình publisher gửi `λ` message/giây, các consumer xử lý và ACK được `μ` message/giây. Nếu `λ > μ` trong thời gian đủ dài, backlog có xu hướng tăng.

Với mô hình đơn giản, không xét TTL, priority, requeue và burst:

\[
B(t) \approx \max(0, B_0 + (\lambda-\mu)t)
\]

Trong đó `B(t)` là số message đang chờ, `B_0` là backlog ban đầu. Đây là **mô hình hoạch định dung lượng**, không phải thuật toán chính xác nội bộ của RabbitMQ; số thực tế còn chịu ảnh hưởng delivery, Unacked, queue type, policies và tốc độ biến thiên.

```mermaid
flowchart LR
    P["Publisher\nđến nhanh hơn"] -->|"λ"| X{"Exchange"}
    X --> Q[("Queue\nReady tăng dần")]
    Q -->|"μ"| C["Consumer\nDB/API chậm"]
    Q -.->|"Chạm giới hạn"| O{"Overflow policy"}
    O --> D["drop-head\nloại message cũ"]
    O --> R["reject-publish\nkhông nhận publish mới"]
    O --> DL["reject-publish-dlx\nchuyển publish bị loại tới DLX\n(chỉ khi được hỗ trợ)"]
```

### 2.1 Giới hạn queue giải quyết điều gì?

- Ngăn số message **đang chờ** tăng không kiểm soát vượt ngưỡng theo cấu hình.
- Đưa ra quyết định khi hệ thống không thể giữ mọi message trong cùng một queue.
- Là một lớp bảo vệ dung lượng và thời gian chờ, giúp quan sát tắc nghẽn.
- Kết hợp được với retry, DLX và chính sách vận hành.

**Giới hạn queue không tự làm consumer nhanh hơn**, không trực tiếp giải quyết DB lock, không bảo đảm latency SLA và cũng không thay thế **rate limiting, load shedding hoặc nguồn lưu trữ bền vững phía producer**.

### 2.2 Không đồng nhất “queue đầy” với “broker hết RAM/đĩa”

Giới hạn độ dài queue là cấu hình **trên từng queue**. RabbitMQ còn có **memory alarm**, **disk free alarm**, connection blocking và internal flow control ở cấp node/broker. Một queue có `max-length=1000` chưa chắc broker có đủ dung lượng/CPU để xử lý 1.000 message lớn; ngược lại, một broker khỏe mạnh vẫn có thể reject publish vào queue nhỏ đã đạt limit.

| Tầng điều tiết | Phạm vi | Hành động điển hình |
|---|---|---|
| Queue length limit | Một queue cụ thể | Drop/dead-letter cũ hoặc reject/dead-letter message mới. |
| Consumer prefetch | Delivery Unacked của consumer | Hạn chế số message được giao trước khi ACK. |
| Producer rate limit | Ứng dụng gửi | Giảm tốc độ phát theo capacity/SLO. |
| Publisher confirm/outstanding window | Publisher/channel | Giới hạn số lần publish chưa xác nhận. |
| Broker memory/disk alarms | Node/connection | Có thể block publisher và làm tăng publish/confirm latency. |
| Durable outbox/retry | Tầng ứng dụng | Giữ công việc khi broker reject/timeout hoặc downstream chưa sẵn sàng. |

## 3. `max-length` và `max-length-bytes` được tính thế nào?

RabbitMQ cung cấp hai dạng giới hạn chính:

| Cấu hình policy | Queue argument | Đơn vị | Ý nghĩa |
|---|---|---|---|
| `max-length` | `x-max-length` | Số message | Ngưỡng số lượng message được tính cho queue. |
| `max-length-bytes` | `x-max-length-bytes` | Byte | Tổng độ dài **message body**, không gồm properties và overhead lưu trữ. |
| `overflow` | `x-overflow` | Chuỗi | Chọn cách ứng xử khi giới hạn chạm: `drop-head`, `reject-publish`, `reject-publish-dlx` khi queue type hỗ trợ. |

Có thể đặt **cả hai giới hạn**: cái nào bị chạm trước sẽ kích hoạt overflow. Dùng `max-length-bytes` khi kích thước message không đồng đều; dùng cả hai nếu muốn bảo vệ đồng thời độ dài và dung lượng payload.

### 3.1 Ready, Unacked và delayed messages

Một điểm rất dễ kiểm thử sai:

- **Classic queue:** giới hạn độ dài thông thường chỉ đếm **message ở trạng thái Ready**; message đã giao và còn **Unacked không được tính** vào max-length.
- **Quorum queue:** cũng không tính các delivery **Unacked** theo cách đo giới hạn này; nhưng còn tính một số message **delayed/pending** nội bộ, gồm delayed retries và message đang chờ **at-least-once dead-lettering**.
- `messages_ready` và `message_bytes_ready` giúp quan sát phần Ready. Với quorum queue, chỉ nhìn hai số này có thể **chưa phản ánh hết** các message delayed/retained đang tác động tới effective length limit.
- Không suy rằng `max-length=1000` giới hạn **tổng Ready + Unacked** luôn bằng 1000, cũng không suy rằng queue sử dụng đúng bằng `max-length-bytes` byte trên đĩa.

Ví dụ classic queue có `max-length=2`, `Ready=2` và `Unacked=5`: limit đã bị chạm do hai message Ready; `Total=7` không tự động vi phạm cấu hình. Nếu một consumer nhận message Ready, phần Ready có thể giảm, mở chỗ cho publish mới dù vẫn còn nhiều Unacked.

### 3.2 Body bytes khác disk bytes

`max-length-bytes=1048576` đặt ngưỡng khoảng 1 MiB **tổng kích thước body**, không phải hard cap của queue trên đĩa. Properties, index, metadata, WAL/segment file, replication, memory overhead và đặc tính queue type có thể làm disk usage cao hơn đáng kể.

Ví dụ một message body lớn hơn byte limit: với `drop-head`, broker có thể không giữ được message đó trong queue; với `reject-publish`, broker có thể từ chối thay vì cố xóa các message khác. Không thiết kế dựa trên giả định mỗi body luôn nhỏ hơn limit mà không kiểm tra giới hạn payload đầu vào.

### 3.3 Quan sát bằng chỉ số gì?

Ví dụ qua CLI (chạy trên RabbitMQ node, đúng vhost):

```bash
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged \
  messages message_bytes_ready consumers
```

- `messages_ready`: số message Ready.
- `message_bytes_ready`: tổng body bytes của phần Ready theo metric.
- `messages_unacknowledged`: đã giao, chưa ACK.
- `messages`: tổng tồn đọng theo snapshot.
- `type`: classic/quorum; rất quan trọng khi diễn giải giới hạn.

**Không dùng `queueDeclarePassive(...).getMessageCount()` để suy ra Total:** trường này phản ánh số Ready, không bao gồm Unacked.

## 4. Ba chính sách overflow và điều gì thật sự xảy ra?

### 4.1 `drop-head` — ưu tiên dữ liệu mới, loại message cũ

`drop-head` là hành vi mặc định **khi đã đặt length limit** mà không chỉ định overflow khác. Khi có publish mới trong lúc queue tới hạn, RabbitMQ loại message **cũ nhất ở đầu queue** để tạo chỗ; nếu có DLX phù hợp, message bị loại có thể được dead-letter.

Ví dụ queue classic test, max-length=2, không có consumer:

```text
Publish M1 → Ready [M1]
Publish M2 → Ready [M1, M2]
Publish M3 → loại M1 khỏi queue nguồn, Ready [M2, M3]
```

**Publisher confirm:** publisher có thể nhận confirm ACK cho cả M1, M2, M3; ACK xác nhận publish được broker xử lý chứ **không hứa M1 sẽ mãi ở queue**. Đó là khác biệt giữa *độ bền của việc publish* và *chính sách retention khi đầy*.

Điểm đánh đổi:

- Phù hợp với **telemetry/giá trị mới nhất**, trạng thái snapshot hay cache invalidation nếu nghiệp vụ thật sự chấp nhận mất mẫu cũ.
- Không phù hợp với công việc “mỗi đơn hàng phải xử lý một lần” nếu thiếu lưu trữ/phục hồi khác.
- Nếu DLX không được cấu hình hoặc không thể định tuyến, các message bị loại có thể **mất khỏi queue nguồn mà không lưu ở queue khác**.
- Không suy rằng `drop-head` luôn chỉ xóa đúng một message: điều kiện byte-limit và kích thước message có thể đòi loại nhiều message cũ.

### 4.2 `reject-publish` — bảo vệ backlog đang chờ, từ chối publish mới

Khi queue chạm limit, broker từ chối message mới đối với queue đó. Với **publisher confirms**, RabbitMQ phản hồi **publisher confirm NACK** cho publish bị reject.

```text
Publish M1 → Ready [M1] → confirm ACK
Publish M2 → Ready [M1, M2] → confirm ACK
Publish M3 → Queue không nhận M3 → publisher confirm NACK
```

Điểm đánh đổi:

- Giữ các message Ready đã có thay vì âm thầm loại chúng.
- Phù hợp khi dữ liệu cũ **có giá trị không thể vứt bỏ**, ví dụ nhiệm vụ đã được chấp nhận trước đó.
- Publisher **bắt buộc xử lý NACK**: giữ event trong outbox bền vững, retry có backoff hoặc đưa ra thông báo từ chối/429 cho upstream theo hợp đồng. Nếu publisher bỏ qua confirm NACK, toàn hệ thống vẫn có thể **mất việc**.
- NACK không phải broker tự làm producer chậm lại theo một giao thức request/response đồng bộ: ứng dụng tự thiết kế backpressure.

**Cảnh báo fanout/topic nhiều queue:** nếu **một** queue reject vì đầy, broker có thể gửi **NACK cho toàn lần publish**, dù **queue khác vẫn đã nhận** bản sao của message. Nếu publisher retry toàn bộ publish, queue vốn đã nhận trước đó có thể nhận **duplicate**. Vì vậy consumer ở các queue liên quan cần idempotent.

### 4.3 `reject-publish-dlx` — từ chối publish mới và dead-letter nó

Chính sách này từ chối message mới khi queue đầy, đồng thời cố gắng **dead-letter chính message bị từ chối** qua DLX được cấu hình. Khác với `drop-head`, nó không ưu tiên message mới bằng cách loại cái cũ trong queue nguồn.

```text
Source Ready [M1, M2], max-length=2
Publish M3 → bị REJECT ở source
             → publisher confirm NACK
             → M3 được dead-letter tới DLX nếu route được
Source Ready vẫn [M1, M2]
```

**Giới hạn cực kỳ quan trọng:** `reject-publish-dlx` **không được hỗ trợ cho quorum queues** theo tài liệu RabbitMQ; chỉ chọn khi queue type và phiên bản hỗ trợ (thường là classic queue). Không cố áp policy này cho quorum rồi giả định nó hoạt động.

Với **classic queue** trong lab, đây là lựa chọn có thể dùng khi yêu cầu:

- Không thay thế message cũ bằng message mới.
- Message bị từ chối có một nơi để kiểm tra, replay và cảnh báo.
- Publisher phải biết publish không được queue nguồn chấp nhận (NACK), **dù** có đường dead-letter.

**Không khẳng định có DLQ là đã đảm bảo lưu dữ liệu 100%.** DLX và target queue phải tồn tại, route đúng, quyền cho phép và broker có thể chuyển tiếp thành công. Dead-lettering có semantics/giới hạn tin cậy riêng, không phải mặc nhiên là một transaction nguyên tử với publish nguồn.

### 4.4 Ma trận hành vi

| Tiêu chí | `drop-head` | `reject-publish` | `reject-publish-dlx` |
|---|---|---|---|
| Khi đầy | Loại cũ, cố nhận mới | Reject mới | Reject mới và cố dead-letter mới |
| Message cũ trong source | Có thể bị loại | Được ưu tiên giữ | Được ưu tiên giữ |
| Message mới trong source | Thường được nhận nếu phù hợp limit | Không nhận khi đã đầy | Không nhận khi đã đầy |
| Publisher confirm | Có thể ACK message mới | NACK message bị reject | NACK message bị reject |
| Có thể tạo dead-letter | Có, nếu xóa do limit và DLX hợp lệ | Không tự dead-letter chỉ vì overflow | Có, nếu DLX hợp lệ |
| Classic queue | Hỗ trợ | Hỗ trợ | Hỗ trợ |
| Quorum queue | Hỗ trợ, lưu ý dead-letter strategy | Hỗ trợ, có thể overshoot limit | **Không hỗ trợ** |
| Trade-off chính | Mất backlog cũ nếu không có DLX | Publisher phải giữ/retry dữ liệu bị reject | DLX là thêm bước chuyển tiếp cần giám sát |

Không nên chọn theo tên nghe “an toàn” hơn; hãy chọn theo **hợp đồng dữ liệu**: bỏ dữ liệu nào được phép, ai chịu trách nhiệm dữ liệu bị từ chối và khả năng phục hồi tới đâu.

## 5. Chọn overflow cho các kiểu nghiệp vụ

| Workload | Ưu tiên | Khuyến nghị khởi đầu | Lý do |
|---|---|---|---|
| Dashboard telemetry thời gian thực, có thể bỏ mẫu cũ | Giá trị hiện tại | `drop-head` với TTL hợp lý | Dữ liệu cũ có thể không còn hữu ích; tránh backlog nhiều giờ. |
| Sensor alerts/kiểm toán phải lưu mọi sự kiện | Không âm thầm mất thông tin | `reject-publish` + durable producer outbox | Không loại message cũ; upstream giữ event tới khi broker chấp nhận. |
| Order/payment/fulfillment | Tác vụ đã chấp nhận phải được xử lý hoặc bàn giao an toàn | `reject-publish` + confirms + outbox + consumer idempotency | Giữ backlog đã nhận; reject có kiểm soát để bảo vệ tài nguyên. |
| Task phân tích có thể trì hoãn và cần điều tra dữ liệu bị vượt ngưỡng | Có nơi quarantine/replay | Classic `reject-publish-dlx` + DLX có giám sát | Giữ backlog cũ, chuyển message mới bị từ chối sang nơi xem xét. |
| Quorum queue cần dead-letter có bảo đảm at-least-once khi cấu hình phù hợp | Tránh mất dead-letter khi target sự cố | `reject-publish` + DLX + `dead-letter-strategy=at-least-once` | Quorum không hỗ trợ reject-publish-dlx; chiến lược dead-letter có yêu cầu riêng. |
| Event stream lưu dài hạn/high throughput | Retention theo thời gian/dung lượng | Đánh giá **RabbitMQ Streams** hoặc event store | Queue length overflow không thay thế kiến trúc log/retention. |

Đây là gợi ý **khởi đầu**, không phải chính sách bắt buộc. Ví dụ telemetry có cảnh báo cháy nổ không được coi là “có thể bỏ mẫu cũ” chỉ vì được gọi là telemetry. Với event quan trọng, chọn kiến trúc bảo toàn dữ liệu trước khi tối ưu queue memory.

### 5.1 Một câu hỏi quyết định hữu ích

> **Khi nguồn phát gửi M3 nhưng queue chỉ giữ được hai message, doanh nghiệp muốn giữ M1/M2 hay M3? Nếu M3 bị từ chối, ai phải chịu trách nhiệm giữ và phát lại M3?**

Câu trả lời cần đi đến **producer retries/outbox**, **consumer SLA**, **DLX/replay** và **vận hành**, không kết thúc ở một tham số `overflow`.

## 6. Tạo giới hạn bằng policy — cách được khuyến nghị cho vận hành

RabbitMQ khuyến khích dùng **policies** để cấu hình giới hạn queue: có thể áp dụng và thay đổi mà không cần nhúng tham số cố định trong mã khai báo queue. Trong lab, chọn tên **chỉ khớp queue riêng của bài**; không dùng regex rộng `.*` trên vhost có các queue khác.

### 6.1 Policy theo số message

```bash
rabbitmqctl set_policy -p / lab-flow-010-reject \
  '^lab\.flow\.010\.policy\.q$' \
  '{"max-length":2,"overflow":"reject-publish"}' \
  --apply-to queues
```

Giải thích:

- `-p /`: vhost test. Đổi theo vhost mà bạn được cấp.
- `lab-flow-010-reject`: tên policy.
- Regex chỉ khớp **một** queue được định nghĩa.
- `max-length=2`: giới hạn hai message theo queue semantics.
- `overflow=reject-publish`: khi chạm giới hạn, broker reject publish mới và có thể gửi publisher NACK.
- `--apply-to queues`: loại đối tượng policy.

Nếu policy được gán sau khi queue đã có dữ liệu, có thể tạo thay đổi retention/overflow ngay lập tức; thử trên queue lab trước, không hạ limit của queue production đang chứa event quan trọng mà chưa có phương án rollback/replay.

### 6.2 Policy theo tổng body bytes

```bash
rabbitmqctl set_policy -p / lab-flow-010-bytes \
  '^lab\.flow\.010\.bytes\.q$' \
  '{"max-length-bytes":1048576,"overflow":"reject-publish"}' \
  --apply-to queues
```

Để giới hạn **cả số message và bytes**:

```bash
rabbitmqctl set_policy -p / lab-flow-010-both \
  '^lab\.flow\.010\.bounded\.q$' \
  '{"max-length":5000,"max-length-bytes":10485760,"overflow":"reject-publish"}' \
  --apply-to queues
```

Khi một trong hai giới hạn bị chạm, overflow có thể xảy ra. Lấy mẫu kích thước body thực tế trước khi chọn byte limit; không quy đổi bằng kích thước payload trung bình duy nhất nếu có outliers rất lớn.

### 6.3 Xem policy và cấu hình hiệu lực

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_operator_policies -p /

rabbitmqctl list_queues -p / \
  name type arguments policy operator_policy \
  messages_ready message_bytes_ready
```

Management UI → **Admin / Policies** để xem policy; **Queues and Streams → chọn queue** để xem policy, operator policy, arguments và số liệu. Các trường CLI sẵn có có thể khác theo broker version, cần kiểm tra công cụ trên node tương ứng.

**Một queue thường chỉ chịu tác động của một regular policy khớp có ưu tiên cao nhất**, không phải tự hợp nhất mọi regular policies khớp regex. Khi có chính sách khác đang áp dụng, kiểm tra priority và pattern để tránh vô tình thay đổi thuộc tính unrelated (TTL, DLX, delivery-limit).

### 6.4 Operator policy — giới hạn an toàn do đội vận hành đặt

Operator policy có thể đặt guardrail về `max-length`/`max-length-bytes` và các thuộc tính được RabbitMQ cho phép:

```bash
rabbitmqctl set_operator_policy -p / lab-flow-010-guardrail \
  '^lab\.flow\.010\.' \
  '{"max-length":10000,"max-length-bytes":20971520}' \
  --apply-to queues
```

Khi regular policy và operator policy cùng đặt một ngưỡng số, RabbitMQ thường dùng **giá trị bảo thủ hơn** (ví dụ giới hạn nhỏ hơn). Với `overflow`, operator policy có thể quyết định giá trị hiệu lực theo quy tắc precedence riêng. Đừng cho rằng mọi khóa đều “giá trị nhỏ hơn thắng”; phải kiểm tra loại tham số.

**Lưu ý quyền hạn:** các lệnh `set_policy`/`set_operator_policy` yêu cầu quyền quản trị phù hợp. Chỉ chạy trên vhost lab được cho phép; không đề nghị user áp operator guardrail trên toàn production chỉ để thử bài.

### 6.5 Arguments khi declare và quy tắc precedence

Khi Java Client declare queue:

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "classic",
    "x-max-length", 2,
    "x-max-length-bytes", 1024 * 1024,
    "x-overflow", "reject-publish"
);

channel.queueDeclare(
    "lab.flow.010.argument.q",
    true, false, false, args);
```

Điều quan trọng:

- Queue arguments được **khóa theo declaration** ở nhiều thuộc tính; thay chúng trên queue đang tồn tại có thể gây lỗi `406 PRECONDITION_FAILED` vì queue attributes không tương đương.
- **Regular policy và x-arguments**: với nhiều khóa, x-arguments ưu tiên; riêng các giới hạn numeric length cùng được đặt có thể dẫn đến **ngưỡng hiệu lực nhỏ hơn**. Không ghi đè một operator policy bằng tham số ứng dụng.
- **Quorum queue** có một số precedence khác, đặc biệt `overflow` được policy ưu tiên hơn client arguments; luôn kiểm tra effective configuration thay vì áp một quy tắc chung cho mọi queue type.
- **Operator policy** có thể áp guardrail lên cấu hình của queue bất kể client x-arguments/regular policy.
- **Không dùng x-arguments để thử đổi kiểu queue tại chỗ**: classic và quorum có storage semantics khác nhau; migration cần topology/consumer plan riêng.

Các quy tắc policy có thể khác theo **RabbitMQ version, queue type và loại key**; tham chiếu [RabbitMQ Policies](https://www.rabbitmq.com/docs/policies) để kiểm tra trường hợp cụ thể.

## 7. Quorum queues: các ngoại lệ quan trọng

Không áp dụng máy móc hành vi của classic queue vào quorum queue.

### 7.1 Các overflow mode được hỗ trợ

Theo tài liệu RabbitMQ:

- Quorum queue hỗ trợ **`drop-head`** và **`reject-publish`**.
- Quorum queue **không hỗ trợ `reject-publish-dlx`**.
- Khi dùng `reject-publish`, quorum queue **có thể vượt giới hạn một số message** vì các publisher/channel được thông báo khi đầy trong lúc còn message đang truyền/in-flight. Không xem `max-length` như hard boundary tuyệt đối ở mọi thời điểm.

Ví dụ quorum queue đặt `max-length=1000` và `overflow=reject-publish`: nếu nhiều publisher đang gửi song song, số message chờ có thể vượt 1000 một mức nhỏ trước khi cơ chế reject ổn định. Không thiết kế capacity còn đúng 0 byte ngay tại mốc 1000.

### 7.2 Delayed retries và dead-letter pending có thể ảnh hưởng giới hạn

Quorum queue còn tính **delayed messages** và **message chờ at-least-once dead-letter transfer** vào lượng dùng để kiểm soát giới hạn, trong khi delivery Unacked của consumer không được tính theo cùng cách. Vì vậy, một quorum queue có vẻ ít Ready nhưng vẫn có thể gặp tác động của limit nếu backlog delayed/retained cao.

Khi tra cứu, xem cả queue metrics, DLX pending, delayed retry, resource alarms, chứ không dựa chỉ một trường `messages_ready`.

### 7.3 At-least-once dead-lettering cần `reject-publish`

Để quorum queue giữ message bị dead-letter cho tới khi target queue xác nhận nhận được, RabbitMQ có chiến lược `dead-letter-strategy=at-least-once`, với các điều kiện cụ thể về queue type, broker version/feature flags và topology. Một cấu hình policy minh họa:

```bash
rabbitmqctl set_policy -p / lab-flow-010-quorum-dlx \
  '^lab\.flow\.010\.quorum\.q$' \
  '{"max-length":2000,
    "overflow":"reject-publish",
    "dead-letter-exchange":"lab.flow.010.quorum.dlx",
    "dead-letter-strategy":"at-least-once"}' \
  --apply-to quorum_queues
```

**Điều kiện quan trọng:** at-least-once dead-lettering của quorum queue cần `overflow=reject-publish`. Với `drop-head`, broker có thể fallback sang `at-most-once`; đổi policy từ at-least-once sang at-most-once khi còn message dead-letter chưa được xác nhận có nguy cơ mất chúng. Phải kiểm tra chính xác yêu cầu phiên bản/feature flag và queue đích trước khi áp dụng.

**Hạn chế:** at-least-once dead-lettering tiêu thụ thêm tài nguyên, tạo retained messages khi DLQ không sẵn sàng và có thể góp phần làm source queue đạt max-length. Không dùng nó như bảo đảm “không bao giờ mất dữ liệu trong mọi lỗi cluster”. Publisher vẫn phải xử lý NACK khi queue đầy, consumer vẫn cần idempotency và vận hành vẫn phải cảnh báo.

### 7.4 Quorum delivery limit khác queue length limit

`delivery-limit` quản lý số lần message bị delivery thất bại/redeliver theo semantics phiên bản; **khác** `max-length` quản lý backlog. Một message bị loại vì vượt delivery limit có thể được dead-letter nếu cấu hình; đó không phải cùng nguyên nhân với overflow do nhiều message Ready. Khi điều tra DLQ, xem cả x-death/headers, delivery-limit, TTL và overflow.

## 8. Overflow và publisher confirms: bốn hiểu nhầm cần tránh

### 8.1 Confirm ACK không có nghĩa message sẽ còn ở queue mãi

Với `drop-head` và `max-length=2`, broker có thể ACK cả ba publish nhưng ngay sau publish thứ ba, **message đầu đã bị loại**. Publisher confirm xác nhận **publish**, không cấp bảo đảm retention vô hạn vượt queue policy.

### 8.2 Confirm NACK có thể đi kèm partial routing success

Với một topic exchange định tuyến tới queue A và B:

```text
Publish order.created
  ├── Queue A: còn chỗ → nhận message
  └── Queue B: đầy, reject-publish → không nhận message

Publisher: confirm NACK cho lần publish này
```

Nếu producer retry cùng event cho cả exchange, queue A **có thể nhận bản thứ hai**. Consumer ở A cần dedupe theo `eventId`; muốn đạt full multi-queue fanout, cần thiết kế recovery/idempotency thích hợp. Không giả định NACK nghĩa mọi queue đều không có message.

### 8.3 `basic.return(NO_ROUTE)` không giống overflow NACK

- `basic.return` với `mandatory=true` thường chỉ ra **không route vào queue nào** theo semantics routing/alternate exchange.
- `basic.nack` khi `reject-publish` có thể là **queue đích đầy**, dù exchange và binding hoàn toàn hợp lệ.
- Publish tới **exchange không tồn tại** có thể đóng channel với `404 NOT_FOUND`; đây là lỗi giao thức, không phải overflow return thông thường.
- Consumer `basic.nack` là **consumer từ chối một delivery**, không phải publisher confirm NACK.

Mỗi loại tín hiệu cần metric và nhánh xử lý riêng; không gọi mọi lỗi là “RabbitMQ full”.

### 8.4 Retry phải giữ event ID và payload ổn định

Nếu publisher nhận NACK hoặc không nhận confirm do network timeout, cách giữ dữ liệu thường là:

```text
Business DB transaction
  → ghi publisher_outbox(eventId, payload, PENDING)
  → publisher gửi
  → confirm ACK và route đạt → mark CONFIRMED
  → NACK / timeout / connection close → giữ PENDING/UNKNOWN
  → retry có backoff bằng CÙNG eventId
  → consumer dedupe eventId trong transaction nghiệp vụ
```

**Outbox không tự loại bỏ duplicate:** nếu broker đã nhận publish nhưng confirm hoặc update DB outbox thất lạc, lần retry có thể đưa cùng event vào queue một lần nữa. Đó là lý do các queue quan trọng cần consumer idempotent, bất kể policy overflow nào.

## 9. Lab Java 17: ba queue cùng giới hạn, ba kết quả khác nhau

Bài lab dùng **RabbitMQ Java Client** và **Maven** để chủ động publish vào các queue **classic** với `x-max-length=2`. Các queue có tên riêng, giúp bạn có thể quan sát từng overflow strategy mà không cần purge queue khác.

### 9.1 Topology và các chế độ chạy

```mermaid
flowchart TB
    P["Java Publisher\nPublisher confirms enabled"] -->|"default exchange"| D[("lab.flow.010.drop.q\nmax=2, drop-head")]
    P -->|"default exchange"| R[("lab.flow.010.reject.q\nmax=2, reject-publish")]
    P -->|"default exchange"| X[("lab.flow.010.reject-dlx.q\nmax=2, reject-publish-dlx")]
    D -->|"evicted head message"| DLX{"lab.flow.010.dlx"}
    X -->|"new rejected message"| DLX
    DLX --> DLQ[("lab.flow.010.dead.q")]
    P -->|"fanout multi-route test"| E{"lab.flow.010.multi"}
    E --> R
    E --> O[("lab.flow.010.other.q\nunbounded demo")]
```

| Tài nguyên | Queue type | Length limit | Overflow | DLX |
|---|---|---:|---|---|
| `lab.flow.010.drop.q` | classic | 2 | `drop-head` | `lab.flow.010.dlx` |
| `lab.flow.010.reject.q` | classic | 2 | `reject-publish` | Không cấu hình trong lab |
| `lab.flow.010.reject-dlx.q` | classic | 2 | `reject-publish-dlx` | `lab.flow.010.dlx` |
| `lab.flow.010.dead.q` | classic | Không đặt length limit trong lab | Mặc định | — |
| `lab.flow.010.other.q` | classic | Không đặt length limit trong lab | Mặc định | — |

Tất cả message là JSON giả lập. Không sử dụng dữ liệu cá nhân. Chỉ thực hành trên vhost test.

**Các lệnh:**

| Mode | Chức năng |
|---|---|
| `setup` | Declare exchange, binding, các queue. Không xóa dữ liệu đã có. |
| `demo-drop` | Publish M1/M2/M3 vào queue `drop-head`, mỗi lần đợi confirm. |
| `demo-reject` | Publish M1/M2/M3 vào queue `reject-publish`, mỗi lần đợi confirm. |
| `demo-reject-dlx` | Publish M1/M2/M3 vào queue `reject-publish-dlx`, mỗi lần đợi confirm. |
| `demo-multi` | Publish một message tới fanout exchange nối với queue reject (cần đã đầy) và queue other; minh họa partial routing success. |
| `inspect` | In Ready của từng queue và số consumer subscriptions bằng passive declaration. |
| `drain <alias>` | **Tiêu thụ/ACK** message trong đúng queue lab sau khi quan sát, để in body — chỉ dùng khi bạn chủ động nghiệm thu. |

### 9.2 Chuẩn bị môi trường

- RabbitMQ có AMQP listener tại `127.0.0.1:5672` (hoặc broker test bạn quản lý).
- Java 17+, Maven 3.9+, quyền RabbitMQ `configure/read/write` trong vhost test.
- RabbitMQ Management Plugin nếu muốn xem UI/HTTP API.
- Đảm bảo **chưa có queue cùng tên nhưng khác arguments**, tránh `406 PRECONDITION_FAILED`.
- Đảm bảo không có consumer khác đọc các queue lab trong lúc thử nghiệm; một consumer đang hoạt động có thể làm Ready giảm trước khi limit chạm.
- Không áp operator policy từ môi trường chung khiến limit hiệu lực khác x-arguments của lab; kiểm tra effective policy trước khi chạy.

**Cảnh báo:** nếu đã chạy demo một lần, queue có thể đang đầy. Chạy lại sẽ cho kết quả khác, hoàn toàn bình thường. Chỉ dùng `drain` để làm rỗng queue **do bạn sở hữu** trong lab, sau khi đã ghi nhận bằng chứng cần thiết.

### 9.3 Cấu trúc dự án Maven

```text
rabbitmq-overflow-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── QueueOverflowLab.java
```

**`pom.xml`**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-overflow-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Dependency versions là minh họa; dự án thật nên dùng phiên bản được quản lý và kiểm tra tương thích/bảo mật. Lab tạo classic queues vì `reject-publish-dlx` không được quorum queues hỗ trợ.

### 9.4 Mã `QueueOverflowLab.java` hoàn chỉnh

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QueueOverflowLab {

    private static final String PREFIX = "lab.flow.010.";
    private static final String DROP = PREFIX + "drop.q";
    private static final String REJECT = PREFIX + "reject.q";
    private static final String REJECT_DLX = PREFIX + "reject-dlx.q";
    private static final String DEAD = PREFIX + "dead.q";
    private static final String OTHER = PREFIX + "other.q";
    private static final String DLX = PREFIX + "dlx";
    private static final String MULTI = PREFIX + "multi";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static ConnectionFactory connectionFactory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));

        // Chủ động quản lý từng lần chạy lab.
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static Map<String, Object> limitedArgs(
            String overflow, boolean withDeadLetter) {

        Map<String, Object> args = new HashMap<>();
        args.put("x-queue-type", "classic");
        args.put("x-max-length", 2);
        args.put("x-overflow", overflow);

        if (withDeadLetter) {
            args.put("x-dead-letter-exchange", DLX);
            args.put("x-dead-letter-routing-key", "overflow");
        }
        return args;
    }

    private static void setup(Channel channel) throws Exception {
        channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(
                DEAD, true, false, false, null);
        channel.queueBind(DEAD, DLX, "overflow");

        channel.queueDeclare(
                DROP, true, false, false,
                limitedArgs("drop-head", true));

        channel.queueDeclare(
                REJECT, true, false, false,
                limitedArgs("reject-publish", false));

        channel.queueDeclare(
                REJECT_DLX, true, false, false,
                limitedArgs("reject-publish-dlx", true));

        channel.queueDeclare(
                OTHER, true, false, false, null);

        channel.exchangeDeclare(
                MULTI, BuiltinExchangeType.FANOUT, true);
        channel.queueBind(REJECT, MULTI, "");
        channel.queueBind(OTHER, MULTI, "");

        System.out.println("Lab topology ready.");
    }

    private static AMQP.BasicProperties properties(String messageId) {
        return new AMQP.BasicProperties.Builder()
                .deliveryMode(2)
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .messageId(messageId)
                .build();
    }

    // Chỉ gửi một publish mỗi channel để kết quả confirm
    // không bị nhầm với message khác. Không tối ưu throughput.
    private static void sendOne(
            Connection connection,
            String exchange,
            String routingKey,
            String id,
            int sequence) throws Exception {

        try (Channel channel = connection.createChannel()) {
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);

            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println("BASIC.RETURN id="
                        + message.getProperties().getMessageId()
                        + ", reason=" + message.getReplyText());
            });

            String json = """
                    {"eventId":"%s","sequence":%d}
                    """.formatted(id, sequence).trim();

            channel.basicPublish(
                    exchange,
                    routingKey,
                    true, // mandatory: nếu không route, broker trả return
                    properties(id),
                    json.getBytes(StandardCharsets.UTF_8));

            try {
                // true = các publisher confirms đã ACK;
                // false = đã có publisher NACK.
                boolean ack = channel.waitForConfirms(5_000);

                String result = ack ? "ACK" : "NACK";
                System.out.println("PUBLISH " + id
                        + " -> publisher confirm " + result
                        + ", returned=" + returned.get());

                if (!ack) {
                    System.out.println(
                            "DO NOT treat as successful publish. "
                            + "Producer must retain/retry event safely.");
                }

            } catch (TimeoutException e) {
                System.err.println("PUBLISH " + id
                        + " -> UNKNOWN, confirm timeout; "
                        + "do not assume message lost.");
            }
        }
    }

    private static String queueFor(String mode) {
        return switch (mode) {
            case "demo-drop", "drop" -> DROP;
            case "demo-reject", "reject" -> REJECT;
            case "demo-reject-dlx", "reject-dlx" -> REJECT_DLX;
            case "dead" -> DEAD;
            case "other" -> OTHER;
            default -> throw new IllegalArgumentException(
                    "Unknown queue alias: " + mode);
        };
    }

    private static void publishThree(
            Connection connection, String mode) throws Exception {

        String queueName = queueFor(mode);
        System.out.println("Publishing M1..M3 to " + queueName);

        for (int i = 1; i <= 3; i++) {
            String id = mode + "-M" + i;
            // Default exchange routes by exact queue name.
            sendOne(connection, "", queueName, id, i);
        }
    }

    private static void demoMulti(Connection connection)
            throws Exception {

        System.out.println(
                "Before demo-multi, fill REJECT with demo-reject.");
        System.out.println(
                "Fanout routes to REJECT and OTHER.");
        sendOne(connection, MULTI, "", "multi-M4", 4);

        System.out.println(
                "Inspect both queues: publisher may get NACK "
                + "even though OTHER received a copy.");
    }

    private static void inspect(Channel channel) throws Exception {
        String[] queues = {
                DROP, REJECT, REJECT_DLX, DEAD, OTHER
        };

        for (String queueName : queues) {
            // Passive declare chỉ đọc; không tự tạo queue.
            AMQP.Queue.DeclareOk info =
                    channel.queueDeclarePassive(queueName);

            System.out.printf(
                    "%s: Ready=%d, Consumers=%d%n",
                    info.getQueue(),
                    info.getMessageCount(),
                    info.getConsumerCount()
            );
        }

        System.out.println(
                "Ready is NOT Total; see UI/CLI/API for "
                + "Unacked, message_bytes_ready and policies.");
    }

    // Có tác dụng phụ: dùng ONLY với queue LAB
    // sau khi đã lưu bằng chứng và muốn kiểm tra payloads.
    private static void drainLabQueue(Channel channel, String alias)
            throws Exception {

        String queueName = queueFor(alias);

        // Guard: queueFor chỉ trả về những tên cố định PREFIX.
        if (!queueName.startsWith(PREFIX)) {
            throw new IllegalStateException("Not a lab queue");
        }

        int count = 0;
        while (count < 100) {
            GetResponse delivery = channel.basicGet(
                    queueName, false);

            if (delivery == null) {
                break;
            }

            String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);

            System.out.println("DRAIN " + queueName + " -> " + body);

            // ACK xóa delivery khỏi queue.
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            count++;
        }

        System.out.println(
                "Drained and ACKed " + count + " lab messages");
    }

    private static void usage() {
        System.out.println("""
                Usage:
                  QueueOverflowLab setup
                  QueueOverflowLab demo-drop
                  QueueOverflowLab demo-reject
                  QueueOverflowLab demo-reject-dlx
                  QueueOverflowLab demo-multi
                  QueueOverflowLab inspect
                  QueueOverflowLab drain drop|reject|reject-dlx|dead|other
                """);
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            usage();
            return;
        }

        String mode = args[0];

        if (mode.equals("drain")) {
            if (args.length != 2) {
                usage();
                return;
            }
        } else if (args.length != 1) {
            usage();
            return;
        }

        try (Connection connection =
                     connectionFactory().newConnection();
             Channel channel = connection.createChannel()) {

            switch (mode) {
                case "setup" -> setup(channel);

                case "demo-drop",
                     "demo-reject",
                     "demo-reject-dlx" ->
                        publishThree(connection, mode);

                case "demo-multi" -> demoMulti(connection);

                case "inspect" -> inspect(channel);

                case "drain" -> drainLabQueue(channel, args[1]);

                default -> usage();
            }
        }
    }
}
```

### 9.5 Phân tích mã Java

- `setup` tạo **ba queue classic** để đủ cả ba overflow strategies. Với `reject-publish-dlx` phải có DLX đích và binding để quan sát message bị dead-letter.
- `sendOne` dùng **một channel cho một publish** và `channel.confirmSelect()`, sau đó `channel.waitForConfirms(5_000)`. Cách này chậm nhưng giúp tránh nhầm sequence/correlation trong lab. Production nên dùng confirmations bất đồng bộ/batching phù hợp.
- `waitForConfirms(5_000)` trả `true` khi confirms đều ACK, `false` khi có NACK; ném `TimeoutException` nếu chưa có kết quả kịp. Timeout là **UNKNOWN**, không phải NACK chắc chắn.
- `mandatory=true` được bật để phân biệt trường hợp **unroutable** (có thể gọi `basic.return`). Trong lab default exchange và queue tồn tại nên normally không return.
- `demo-multi` publish vào **fanout exchange** có hai bindings; nếu `REJECT` đã đầy thì publish có thể bị NACK dù `OTHER` vẫn nhận message.
- `inspect` dùng passive declare, chỉ in Ready và consumer count. **Không** dùng số này làm Total hay disk usage.
- `drain` là thao tác **tiêu thụ/ACK thật** trên queue lab. Nó không chỉ đọc. Đừng gọi trước khi ghi lại kết quả cần quan sát.
- Mode `demo-drop` nhận ACK cho cả ba publish không hứa giữ M1. Mode `demo-reject` nhận NACK cho message mới vượt limit; publisher thật phải giữ event để retry, lab chỉ ghi log và giữ nguyên message giả lập ở source code.
- Các message gửi trong lab dùng delivery mode 2 và queue durable, nhưng không có publisher outbox/consumer inbox đầy đủ. Code nhằm minh họa overflow, **chưa phải publisher production chống mất message**.

### 9.6 Tại sao cần chọn queue classic ở lab?

Quorum queue không hỗ trợ `reject-publish-dlx` và có thêm retained/delayed semantics, có thể overshoot limit khi `reject-publish`. Nếu dùng quorum cho cả ba queue demo, các lệnh và kỳ vọng sẽ không tương đương. Sau khi nắm behavior classic, thực hành quorum với **queue lab khác**, chỉ chọn `drop-head` hoặc `reject-publish` và quan sát sai số giới hạn khi gửi đồng thời.

## 10. Các bước chạy lab và kết quả dự kiến

### 10.1 Khai báo môi trường

Code mặc định kết nối `127.0.0.1:5672`, vhost `/`, `guest/guest`. RabbitMQ mặc định thường chỉ cho `guest` từ loopback. Với tài khoản test riêng:

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Trong production, dùng TLS, secret manager, quyền tối thiểu theo vhost; không ghi password vào source code. Các command dưới giả định đang ở thư mục dự án chứa `pom.xml`.

### 10.2 Setup topology

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=setup
```

Kỳ vọng:

```text
Lab topology ready.
```

Nếu `406 PRECONDITION_FAILED`, có thể queue cùng tên đã tồn tại với arguments khác. Không tự động xóa queue đang có dữ liệu của người khác; kiểm tra vhost và đổi tên queue lab trong mã nếu cần.

### 10.3 Thử `drop-head` với ba publish

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=demo-drop

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=inspect
```

Nếu queue `DROP` ban đầu rỗng, không có consumer, chính sách hiệu lực đúng như code và các publish được broker xác nhận:

```text
PUBLISH demo-drop-M1 -> publisher confirm ACK
PUBLISH demo-drop-M2 -> publisher confirm ACK
PUBLISH demo-drop-M3 -> publisher confirm ACK

lab.flow.010.drop.q: Ready=2
lab.flow.010.dead.q: Ready=1  (do M1 được dead-letter)
```

Message trong source queue: **M2, M3**. Message bị evict M1 được thử dead-letter qua DLX, và trong setup bình thường sẽ đến `DEAD`.

**Cảnh báo:** nếu DLX không còn tồn tại hoặc binding bị thay đổi, M1 có thể bị mất thay vì đến DLQ. Publisher confirm ACK cho M3 **không phải** xác nhận DLQ đã lưu M1.

Để kiểm tra body, sau khi đã lưu evidence:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args="drain drop"
```

Mode drain **ACK và loại message khỏi queue lab**. Nó không phải chức năng “peek” không làm thay đổi dữ liệu.

### 10.4 Thử `reject-publish` với ba publish

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=demo-reject

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=inspect
```

Nếu `REJECT` ban đầu rỗng:

```text
PUBLISH demo-reject-M1 -> publisher confirm ACK
PUBLISH demo-reject-M2 -> publisher confirm ACK
PUBLISH demo-reject-M3 -> publisher confirm NACK

lab.flow.010.reject.q: Ready=2
```

Source queue giữ **M1 và M2**; M3 bị từ chối, không được queue nguồn nhận. Đây không phải lỗi `NO_ROUTE`: exchange và queue vẫn tồn tại. Consumer chưa hoạt động thì M1/M2 còn Ready.

Nếu publisher business không lưu M3 ở outbox hoặc không xử lý NACK, M3 sẽ **mất khỏi luồng nghiệp vụ**. Lab chỉ in kết quả để nhìn rõ; production cần durable retry/backoff.

### 10.5 Thử `reject-publish-dlx` với ba publish

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=demo-reject-dlx

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=inspect
```

Nếu `REJECT_DLX` ban đầu rỗng:

```text
PUBLISH demo-reject-dlx-M1 -> publisher confirm ACK
PUBLISH demo-reject-dlx-M2 -> publisher confirm ACK
PUBLISH demo-reject-dlx-M3 -> publisher confirm NACK

lab.flow.010.reject-dlx.q: Ready=2
lab.flow.010.dead.q: Ready tăng thêm 1 (M3)
```

Message source giữ **M1/M2**, message bị reject **M3** được dead-letter nếu DLX/binding target hoạt động. Vì `DEAD` là queue chung của demo, nếu đã chạy `drop-head` trước đó, DLQ có thể có cả **M1 của drop** và **M3 của reject-dlx**. Theo dõi **mức tăng thêm**, không yêu cầu số tuyệt đối bằng 1.

### 10.6 Tình huống một queue reject, queue khác vẫn nhận

Sau khi `demo-reject` làm `REJECT` đầy, chạy:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=demo-multi

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QueueOverflowLab \
  -Dexec.args=inspect
```

Giả định `REJECT` vẫn đầy và `OTHER` chưa có consumer xóa message:

```text
Fanout:
  lab.flow.010.reject.q: đã đầy -> không nhận multi-M4
  lab.flow.010.other.q: còn chỗ -> có thể nhận multi-M4

PUBLISH multi-M4 -> publisher confirm NACK
```

**Kết luận:** NACK ở phía publisher có thể phản ánh **một queue từ chối**, trong khi queue khác đã nhận message. Nếu publisher retry toàn bộ exchange, queue OTHER có thể nhận bản sao nữa. Đây là lý do cần idempotency ở mỗi consumer.

### 10.7 Lệnh PowerShell tương đương

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=demo-drop"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=demo-reject"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=demo-reject-dlx"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=demo-multi"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=inspect"

mvn -q compile exec:java "-Dexec.mainClass=demo.QueueOverflowLab" "-Dexec.args=drain drop"
```

**Lưu ý:** tham số chứa khoảng trắng như `"-Dexec.args=drain drop"` cần được đặt trong dấu nháy kép như lệnh trên khi dùng PowerShell.

### 10.8 Bảng nghiệm thu

| Chế độ và điều kiện | Source Ready sau ba publish | Source giữ message | Publisher confirm của M3 | DLQ tăng |
|---|---:|---|---|---|
| `drop-head`, queue rỗng trước test | 2 | M2, M3 | Thường ACK | +1: M1 nếu DLX thành công |
| `reject-publish`, queue rỗng trước test | 2 | M1, M2 | NACK | +0 nếu không có flow khác |
| `reject-publish-dlx`, queue rỗng trước test | 2 | M1, M2 | NACK | +1: M3 nếu DLX thành công |
| Fanout tới REJECT đầy + OTHER có chỗ | REJECT giữ M1/M2 | OTHER có multi-M4 | NACK | Không do policy REJECT đơn thuần |

Bảng giả định classic queue, không có consumer, limit=2 theo x-arguments và không có policy khác can thiệp. Trên quorum queue, không dùng kỳ vọng của `reject-publish-dlx` và không khẳng định giới hạn tuyệt đối khi gửi concurrent.

## 11. Spring AMQP: giới hạn queue, correlated confirms và xử lý NACK

Trong ứng dụng Spring Boot, có hai cách cấu hình:

- **Production:** đội vận hành dùng RabbitMQ policies để đặt `max-length`/`overflow`, ứng dụng chỉ declare topology ổn định; cần kiểm tra hiệu lực policy và operator policy.
- **Lab:** declare queue bằng Bean `Queue` với arguments cố định để thấy rõ overflow.

### 11.1 Khai báo queue có arguments trong lab

```java
import java.util.Map;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OverflowLabTopologyConfig {

    @Bean
    Queue boundedSpringQueue() {
        return new Queue(
                "lab.flow.010.spring.reject.q",
                true,  // durable
                false, // exclusive
                false, // autoDelete
                Map.of(
                    "x-queue-type", "classic",
                    "x-max-length", 2,
                    "x-overflow", "reject-publish"
                )
        );
    }
}
```

Khi `RabbitAdmin`/`AmqpAdmin` được bật cho connection factory thích hợp, Spring có thể khai báo Bean queue theo lifecycle cấu hình. Trong dự án không tự khai báo, hãy provisioning queue trước khi chạy publisher.

**Lưu ý:** nếu queue cùng tên đã tồn tại với arguments khác, redeclare có thể gây `406 PRECONDITION_FAILED` và đóng channel. Đổi giới hạn động trên production nên dùng policy thay vì liên tục sửa x-arguments trong source code.

### 11.2 Bật correlated publisher confirms và mandatory returns

Ví dụ `application.yml`:

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    virtual-host: /
    username: lab-admin
    password: ${RABBITMQ_PASS}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`${RABBITMQ_PASS}` phải được thay bằng một cấu hình secret/env của Spring Boot; **không** commit mật khẩu thật vào repository. Trong production, dùng TLS, secret manager và least privilege.

- `publisher-confirm-type=correlated` giúp ghép ACK/NACK với logical event.
- `publisher-returns=true`, `mandatory=true` giúp theo dõi message không route được.
- Confirm ACK không phải consumer ACK và không bảo đảm message còn trong queue nếu đã bị `drop-head` evict.

### 11.3 Xử lý confirm và kết quả UNKNOWN

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class BoundedQueuePublisher {

    private final RabbitTemplate template;

    public BoundedQueuePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishFromOutbox(
            String eventId, String payloadJson) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("UTF-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                payloadJson.getBytes(StandardCharsets.UTF_8), props);

        CorrelationData correlation = new CorrelationData(eventId);

        // Default exchange, queue name là routing key.
        template.send(
                "",
                "lab.flow.010.spring.reject.q",
                message,
                correlation);

        try {
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                // Một nguyên nhân là queue đầy và reject-publish.
                // Outbox record phải còn để retry có backoff.
                throw new IllegalStateException(
                        "PUBLISH NACK: " + confirm.getReason());
            }

            if (correlation.getReturned() != null) {
                throw new IllegalStateException(
                        "UNROUTABLE: "
                        + correlation.getReturned().getReplyText());
            }

            System.out.println(
                    "Broker confirmed eventId=" + eventId);

        } catch (TimeoutException e) {
            // Timeout = chưa biết broker đã nhận hay chưa.
            // Retry cùng event ID, không tạo UUID mới.
            throw new IllegalStateException(
                    "Publish result UNKNOWN: " + eventId, e);
        }
    }
}
```

Đây là minh họa cách sử dụng `CorrelationData` ở Spring AMQP có correlated confirms. Mã không tự triển khai DB outbox, claim/lease, retry budget, xử lý connection shutdown hoặc ghi trạng thái bền vững. Đối với publisher throughput cao, cần giới hạn outstanding confirms và tránh DB I/O nặng trên callback thread.

### 11.4 Consumer prefetch khác giới hạn Ready

Cấu hình listener:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FlowListenerConfig {

    @Bean("boundedConsumerFactory")
    SimpleRabbitListenerContainerFactory boundedFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        return factory;
    }
}
```

Với `@RabbitListener(queues="lab.flow.010.spring.reject.q", containerFactory="boundedConsumerFactory")`, prefetch giới hạn delivery **Unacked** của consumer, còn `max-length` giới hạn **Ready/delayed** theo queue type. Hai thông số này không gộp thành một hard limit cho tổng message.

**Không bật autoAck** chỉ để Unacked về 0 nếu tác vụ nghiệp vụ quan trọng; Spring `AcknowledgeMode.AUTO` thường ACK sau khi listener thành công, còn Java Client `autoAck=true` nghĩa broker không đợi ứng dụng ACK. Consumer vẫn cần commit trước ACK và xử lý redelivery idempotent.

## 12. Quan sát overflow bằng Management UI, CLI và HTTP API

### 12.1 Management UI

Trong RabbitMQ Management UI (thường `http://127.0.0.1:15672`), chọn đúng vhost → **Queues and Streams** → mở queue lab.

| Thông tin | Ý nghĩa |
|---|---|
| **Queue type** | Phân biệt classic/quorum; kiểm tra các mode overflow được hỗ trợ. |
| **Arguments / regular policy / operator policy** | Xác nhận cấu hình hiệu lực của limit, overflow, DLX. |
| **Ready** | Số message chờ giao; dùng cùng limit phù hợp theo queue semantics. |
| **Unacked** | Đã giao nhưng consumer chưa ACK; không cộng trực tiếp vào Ready limit. |
| **Total** | Tổng tồn đọng snapshot; có thể lớn hơn max-length vì còn Unacked. |
| **Message bytes ready** | Tổng body bytes Ready; khác disk usage thực tế. |
| **Publish/confirm/return rates** | Biết producer đang gửi và gặp ACK/NACK/NO_ROUTE. |
| **DLQ depth** | Nhận biết lượng message bị loại/dead-letter cần xử lý. |
| **Consumer count / ack rate** | Năng lực tiêu thụ và tốc độ giảm backlog. |

Chú ý: một lần Ready giảm không tự chứng minh consumer đã xử lý. Có thể do TTL, eviction, reject/dead-letter, purge hoặc các policy khác. Hãy đối chiếu publisher logs, DLQ và business commit.

### 12.2 CLI

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_operator_policies -p /

rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged \
  messages message_bytes_ready consumers

rabbitmqctl list_queues -p / \
  name arguments policy operator_policy
```

Nếu RabbitMQ chạy trong Docker container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged \
  messages message_bytes_ready
```

Các trường/định dạng CLI có thể khác theo phiên bản; xác minh với broker test đang dùng. Không lấy queue cùng tên ở vhost khác để so sánh.

### 12.3 HTTP API

Vhost `/` URL-encode thành `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.flow.010.reject.q"
```

Ví dụ phần JSON rút gọn:

```json
{
  "name": "lab.flow.010.reject.q",
  "vhost": "/",
  "type": "classic",
  "messages_ready": 2,
  "messages_unacknowledged": 0,
  "messages": 2,
  "arguments": {
    "x-queue-type": "classic",
    "x-max-length": 2,
    "x-overflow": "reject-publish"
  }
}
```

Đây là ví dụ, không phải response đầy đủ. Tương tự có thể xem policy:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/policies/%2F"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/operator-policies/%2F"
```

Lỗi HTTP `401/403` thường liên quan quyền truy cập Management API, không chứng minh queue đã overflow.

### 12.4 Bốn lớp bằng chứng bắt buộc khi kiểm thử

1. **Cấu hình hiệu lực:** queue type, max-length/max-length-bytes, overflow, DLX và policy.
2. **Broker state:** Ready, Unacked, Total, bytes ready, DLQ depth.
3. **Publisher outcome:** ACK/NACK, mandatory return, timeout/UNKNOWN, attempts và event ID.
4. **Business/downstream:** consumer xử lý/dedupe, trạng thái transaction, outbox pending và SLA.

**Queue Ready=0 không chứng minh tất cả message đã xử lý nghiệp vụ.** Consumer có thể đã nhận vào Unacked, hoặc message bị drop/TTL, hoặc đã ACK sau khi bàn giao bền vững vào outbox.

## 13. Capacity planning: chọn giới hạn theo tốc độ, byte và SLA

### 13.1 Không đo bằng “số message trung bình mỗi ngày”

Các thông số nên đo trước khi chọn limit:

- `λ_peak`: publish rate đỉnh và dạng burst.
- `μ_sustained`: throughput consumer **đã ACK sau nghiệp vụ**, không chỉ tốc độ gọi `basic.consume`.
- `T_burst`: thời gian chịu tải khi `λ > μ`.
- `T_recovery`: thời gian cần để DB/service downstream khôi phục.
- `S_body`: kích thước body p50/p95/p99, outliers lớn nhất.
- `RPO/RTO/SLO`: chấp nhận mất dữ liệu không, thời gian xử lý chậm nhất có thể chấp nhận.
- **Queue type:** classic/quorum, replication, retained dead-letter messages và disk headroom.

Mô hình ước lượng:

\[
B_{\mathrm{growth}}
\approx \max(0,\lambda_{\mathrm{peak}}-\mu_{\mathrm{sustained}})
 \times T_{\mathrm{burst}}
\]

Đây là công cụ **sizing sơ bộ**, không phải lời hứa RabbitMQ sẽ giữ đúng số message này. Với byte limit, cần dùng phân phối size thay vì nhân một kích thước trung bình cố định; disk footprint luôn có metadata/overhead/replication ngoài body bytes.

Khi chọn `max-length` và `max-length-bytes`, hãy có **headroom** cho burst, retry, failover và thời gian khôi phục. Trong quorum, `reject-publish` có thể overshoot một mức nhỏ khi nhiều publish in flight.

### 13.2 Các mốc cảnh báo tham khảo

| Cấp độ | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Quan sát sớm | Ready tiến gần khoảng 70% limit, backlog age tăng | Kiểm tra consumer ACK rate, DB/API latency, publish rate và outbox. |
| Cảnh báo quan trọng | Ready hoặc body bytes đạt khoảng 85% limit | Hạn chế upstream, kiểm tra prefetch/concurrency, capacity, DLQ. |
| Khẩn cấp | Tiệm cận khoảng 95%, publisher NACK hoặc dead-letter surge | Backpressure/circuit breaker, durable retry, phân công xử lý sự cố. |
| Hồi phục | Ready giảm nhưng outbox retry/duplicate tăng | Đối soát event IDs, consumer idempotency, SLA và message loss. |

70/85/95% là **ngưỡng minh họa**, không phải giá trị mặc định RabbitMQ. Độ dốc tăng backlog và thời gian còn lại trước khi đầy thường quan trọng hơn tỷ lệ đơn thuần.

### 13.3 Giới hạn queue chỉ là lớp bảo vệ cuối

```mermaid
flowchart TD
    A["Producer API"] --> G{"Capacity gate / rate limit"}
    G -->|"Accepted"| O[("Durable publisher outbox")]
    O --> P["Publish worker\nbounded in-flight confirms"]
    P --> Q[("RabbitMQ\nbounded queue")]
    Q --> C["Consumer\nprefetch + concurrency"]
    C --> D["Database / downstream"]
    G -->|"Over budget"| L["429 / 503 / defer\nRetry-After theo contract"]
    Q -.->|"Overflow NACK"| B["Keep outbox\nretry backoff + jitter"]
    B --> P
```

Điều tiết chủ động nên bắt đầu **trước khi queue đầy**:

1. API ingress dùng token bucket/capacity gate khi business cho phép từ chối hoặc hoãn.
2. Publisher giới hạn **outstanding confirms** và số batch gửi đồng thời.
3. Outbox giữ event chưa confirmed khi NACK/timeout/connection loss.
4. Consumer prefetch chỉ đủ giữ worker bận, không chiếm hàng nghìn Unacked khi DB chậm.
5. Retry có **exponential backoff + jitter** để không tạo retry storm.
6. DLQ/replay có quota riêng; không chuyển tất cả message lỗi trở lại queue nguồn cùng lúc.

**Không dùng đoạn code sau làm producer production:**

```java
while (true) {
    channel.basicPublish(exchange, routingKey, properties, body);
    // Không chờ confirm, không giới hạn in-flight, không backoff.
}
```

Nó có thể làm broker/connection quá tải và không bảo đảm biết kết quả từng publish.

## 14. Thay policy và rollout an toàn

### 14.1 Checklist trước khi sửa

- [ ] Biết **vhost, queue name, type** và regex policy chính xác.
- [ ] Xác nhận policy/operator policy đang hiệu lực và các x-arguments client.
- [ ] Chụp số liệu Ready/Unacked/Total, message bytes, DLQ, publish/confirm/ACK rates.
- [ ] Biết loại dữ liệu nào được phép drop; có durable retry/replay nếu dữ liệu bắt buộc giữ.
- [ ] Producer **thật sự xử lý publisher NACK** trước khi bật `reject-publish`.
- [ ] Queue DLX đích có binding, quyền, retention và monitoring đúng nếu cần dead-letter.
- [ ] Đánh giá tác động của lowering max-length lên backlog đã có, nhất là với `drop-head`.
- [ ] Với quorum, kiểm tra at-least-once DLX, overflow tương thích và message dead-letter pending.
- [ ] Thử trên staging với queue type và broker version tương đương, gồm burst và sự cố downstream.
- [ ] Có rollback plan, change window và người phê duyệt của domain sở hữu dữ liệu.

### 14.2 Thay đổi từng bước

**Ưu tiên policy hẹp** và chỉ áp dụng sau khi đã xác minh match regex. Khi chuyển từ `drop-head` sang `reject-publish`, producer chưa có outbox/backoff có thể gây mất công việc mới; phải nâng cấp producer trước hoặc đồng thời theo kế hoạch.

Giảm limit mạnh khi queue đang chứa message **có thể kích hoạt eviction hoặc rejection ngay**, tùy mode và timing. Không nên đặt limit nhỏ hơn Ready hiện có trên queue production mà chưa biết dữ liệu nào sẽ bị ảnh hưởng. Không dùng purge như thao tác xử lý mặc định.

Đối với quorum queue đang dùng `dead-letter-strategy=at-least-once`, thay sang `drop-head`/`at-most-once` có thể làm message đang chờ xác nhận ở DLQ bị xóa theo semantics chuyển chiến lược. Cần kiểm tra kỹ trước khi đổi.

### 14.3 Theo dõi sau khi rollout

| Hiện tượng | Cần kiểm tra |
|---|---|
| Publish NACK tăng mạnh | Queue đã đầy, consumer chậm, publisher retry quá nhanh. |
| Drop-head làm DLQ tăng đột biến | Dữ liệu cũ bị loại do overload; xem business loss budget. |
| DLQ không tăng dù đang reject-publish | `reject-publish` không tự dead-letter; khác `reject-publish-dlx`. |
| Queue Ready thấp nhưng publisher vẫn NACK (quorum) | Delayed/at-least-once DLX pending, effective policy, in-flight overshoot. |
| Message ở DLQ không xử lý | DLQ retention, manual redrive, dead-letter routing, cảnh báo và quyền truy cập. |
| Disk/memory alarm dù max-length thấp | Body limit không tính toàn bộ broker overhead/replication/log. |
| Outbox retry pending tăng | Publisher đang giữ event bị reject nhưng downstream chưa khôi phục. |
| Subscriber xử lý event hai lần | Partial routing + publisher retry hoặc redelivery; xem unique event ID/inbox. |

## 15. Các lỗi thường gặp và cách chẩn đoán

| Sai lầm/triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| “`max-length=100` thì Total không thể trên 100.” | Unacked không tính cùng Ready limit; quorum có delayed/pending riêng. | Xem Ready, Unacked, queue type và các message retained. |
| “`max-length-bytes` là giới hạn disk usage.” | Chỉ đo body bytes, không tính mọi metadata/replication. | Theo dõi disk usage và broker alarms riêng. |
| “Drop-head và confirm ACK bảo đảm không mất event.” | ACK publish không hứa giữ event vượt policy. | Chỉ dùng cho dữ liệu mất được, hoặc có DLX/replay đã xác minh. |
| “Reject-publish tự chặn producer.” | Broker có thể NACK, ứng dụng phải xử lý. | Durable outbox, rate limit, backoff, metrics. |
| “NACK nghĩa không queue nào đã nhận.” | Một queue reject nhưng queue khác vẫn nhận bản sao. | Consumer idempotency từng queue, event ID ổn định. |
| “`basic.return` là tín hiệu queue đầy.” | Return thường là unroutable; overflow NACK là khác. | Phân loại return, NACK, channel close. |
| “Quorum hỗ trợ reject-publish-dlx như classic.” | Mode đó không được hỗ trợ. | Dùng drop-head/reject-publish; DLX/quorum strategy phù hợp. |
| “Queue limit luôn được thực thi chính xác trên quorum.” | Có in-flight overshoot khi reject-publish. | Capacity headroom, producer backpressure. |
| “Có DLX thì chắc chắn không mất message.” | Dead-letter transfer có giới hạn tin cậy và phụ thuộc target. | Kiểm tra DLX/binding, target availability, at-least-once quorum khi phù hợp. |
| “Đổi `x-max-length` trong code rồi redeclare là xong.” | Queue arguments có thể không tương đương. | Dùng policy hoặc migration có kiểm soát, xử lý 406. |
| “Regular policy của tôi đã thắng tất cả.” | Có operator policy/client args và precedence theo key. | Inspect effective arguments/policy/operator policy. |
| “Tăng consumer prefetch sẽ làm queue limit lớn hơn.” | Prefetch chỉ giới hạn Unacked, không phải queue Ready budget. | Sizing concurrency và queue limit riêng. |
| “Quorum queue ít Ready nên chắc chắn chưa đầy.” | Delayed retry/dead-letter pending cũng có thể tính. | Xem thêm retained/delayed metrics và DLX availability. |
| “Queue trống nghĩa mọi sự kiện đã xử lý.” | Có thể drop/TTL/ACK early/outbox pending. | Đối chiếu business DB, outbox và DLQ. |
| “Retry cùng event phải tạo UUID mới.” | Duplicate khó dedupe khi có partial routing success. | Dùng stable event ID + consumer inbox. |
| “Khi đầy chỉ cần purge.” | Xóa dữ liệu Ready, không sửa nguyên nhân load/throughput. | Chẩn đoán capacity, backpressure, policy, có audit và phê duyệt. |

## 16. Bài tập vận dụng và tiêu chí nghiệm thu

### Bài tập A — Chọn chính sách phù hợp

Cho ba workload:

1. Nhiệt độ của cảm biến hiển thị realtime, dữ liệu cũ hết giá trị nhanh và đã có hệ lưu trữ khác.
2. Sự kiện đơn hàng phải được Fulfillment xử lý hoặc có bằng chứng bàn giao bền vững.
3. Công việc phân tích có thể delay và cần kiểm tra message bị reject trong một queue riêng.

Hãy chọn overflow mode, producer confirm/retry policy, DLX và cách giám sát cho từng workload. Giải thích vì sao không chọn `drop-head` cho đơn hàng mà không có cơ chế bù.

**PASS:** giải thích được dữ liệu được phép drop, nguồn lưu bền vững và cách xử lý NACK/DLQ.

### Bài tập B — Thực nghiệm cả ba mode

1. `setup` tạo các queue lab.
2. Chạy `demo-drop`, ghi Ready/confirm và message nào xuất hiện trong DLQ.
3. Chạy `demo-reject`, ghi ACK/NACK và message còn ở source.
4. Chạy `demo-reject-dlx`, ghi publisher NACK và DLQ tăng thêm.
5. Dùng `inspect`/Management UI để đối chiếu queue type, arguments và body bytes.
6. Sau khi ghi evidence, dùng `drain` trên queue lab để kiểm tra payload cuối.

**PASS:** bảng quan sát đúng `drop-head = M2/M3`, `reject = M1/M2`, `reject-dlx = M1/M2 và M3 ở DLQ` trong điều kiện lab nêu tại mục 10.

### Bài tập C — Partial routing success

1. Đảm bảo `lab.flow.010.reject.q` đang đầy.
2. Publish `demo-multi`.
3. Quan sát confirm NACK.
4. Kiểm tra `lab.flow.010.other.q` có thể nhận message dù queue reject không nhận.
5. Giải thích vì sao retry cùng event ID có thể làm OTHER nhận duplicate và consumer cần unique key.

**PASS:** không suy NACK toàn publish nghĩa mọi queue đều không có message.

### Bài tập D — Thay policy bằng giới hạn bytes

Trên một **queue lab khác**, đặt:

```bash
rabbitmqctl set_policy -p / lab-flow-010-payload-budget \
  '^lab\.flow\.010\.bytes\.q$' \
  '{"max-length-bytes":1048576,"overflow":"reject-publish"}' \
  --apply-to queues
```

Publish các body có kích thước khác nhau; ghi `message_bytes_ready` và mốc bắt đầu reject. Giải thích tại sao body bytes không phải disk bytes và tại sao một message lớn có thể làm queue đầy dù số message thấp.

**PASS:** đo body bytes, policy hiệu lực, không dựa vào số message đơn thuần.

### Bài tập E — Quorum queue khác classic ra sao?

1. Liệt kê overflow mode được quorum queue hỗ trợ.
2. Giải thích vì sao `reject-publish-dlx` không dùng được cho quorum.
3. Tại sao `reject-publish` trên quorum có thể overshoot một ít?
4. Nêu các message delayed/at-least-once DLX pending có thể ảnh hưởng quota.
5. Mô tả rủi ro khi đổi quorum dead-letter strategy lúc còn message chờ transfer.

**PASS:** không áp classic semantics một cách máy móc cho quorum.

### Bài tập F — Capacity + SLA

Cho một service có các đợt publish vượt consumer throughput, kích thước payload có outliers và DLQ cần retention. Thiết kế bảng quyết định gồm:

- Max-length và max-length-bytes từ workload measurements.
- Queue type, overflow, DLX, publisher confirms/returns.
- Producer max outstanding + retry backoff.
- Consumer prefetch/concurrency và transaction throughput.
- Alert theo ngưỡng, oldest age, NACK, DLQ depth và outbox backlog.
- Kế hoạch ứng phó khi broker node/quorum leader thay đổi.

**PASS:** không giới hạn chỉ bằng một con số Ready mà bỏ qua độ trễ nghiệp vụ và kênh retry.

### Mẫu biên bản lab

```text
Ngày giờ:
RabbitMQ version / node / vhost:
Queue type:
Queue name:
Arguments:
Regular policy / operator policy:
Effective max-length:
Effective max-length-bytes:
Effective overflow:
DLX + target queue:
Trước publish: Ready=..., Unacked=..., Total=..., bodyBytesReady=...
Message ID / sequence đã publish:
Publisher confirm từng publish:
basic.return nếu có:
Sau publish: Ready=..., Unacked=..., Total=..., bodyBytesReady=...
Source giữ message nào:
DLQ tăng thêm bao nhiêu, message nào:
Có partial routing success?:
Consumer có thể duplicate?:
Mục tiêu business SLA:
Nguồn dữ liệu bền vững cho retry:
Bằng chứng UI/CLI/API/log:
Kết luận PASS/FAIL:
```

## 17. Tự kiểm tra kiến thức

1. `max-length` và `max-length-bytes` giới hạn hai đại lượng gì?
2. `max-length-bytes` có tính AMQP properties và mọi disk overhead không?
3. Nếu đặt cả hai giới hạn, cái nào kích hoạt overflow?
4. Classic queue tính Unacked vào max-length không?
5. Quorum queue có tính delayed retry và retained at-least-once dead-letter messages không?
6. Overflow mặc định khi queue đã có length limit nhưng chưa chọn mode là gì?
7. Với drop-head max-length=2, gửi M1/M2/M3, message nào còn lại nếu queue không có consumer?
8. Tại sao publisher có thể nhận ACK cho M1 dù sau đó M1 bị drop-head evict?
9. Khi reject-publish, publisher có thể nhận tín hiệu nào nếu confirms được bật?
10. Nếu producer bỏ qua NACK, nguy cơ nào xuất hiện?
11. `reject-publish` có tự chuyển message bị từ chối sang DLX không?
12. `reject-publish-dlx` khác `reject-publish` ở đâu?
13. Quorum queue có hỗ trợ `reject-publish-dlx` không?
14. Vì sao quorum `reject-publish` có thể vượt limit trong thời gian ngắn?
15. Khi một publish route tới hai queue và một queue đầy, publisher có thể NACK trong khi queue kia vẫn nhận không?
16. Vì sao consumer cần idempotency khi publisher retry sau partial routing success?
17. `basic.return(NO_ROUTE)` khác confirm NACK do overflow thế nào?
18. Missing exchange thường gây lỗi gì?
19. Tại sao policy được khuyến nghị hơn hardcoded x-arguments khi vận hành?
20. Operator policy có thể đặt giới hạn bảo vệ tài nguyên không?
21. Với cả operator policy, regular policy và x-arguments, có thể đoán hiệu lực chỉ từ một trường không?
22. Vì sao giảm max-length trên queue đang có backlog có rủi ro?
23. Prefetch quản lý Ready hay Unacked?
24. Queue Total=0 có đủ chứng minh nghiệp vụ đã hoàn tất không?
25. Khi có DLX, có thể khẳng định mọi message bị loại đều luôn tới DLQ không?
26. Quorum at-least-once dead-lettering yêu cầu overflow mode nào?
27. Publisher confirm timeout có nghĩa message chắc chắn bị mất không?
28. Có nên tạo `eventId` mới cho mỗi lần retry cùng event không?
29. Những metric nào giúp cảnh báo trước khi queue đầy?
30. Với event thanh toán không được mất, `drop-head` có phải lựa chọn mặc định an toàn không?

**Đáp án gợi ý:** (1) Số message và tổng body bytes. (2) Không. (3) Giới hạn chạm trước. (4) Không; Ready là phần chính được tính. (5) Có. (6) `drop-head`. (7) M2/M3. (8) Confirm xác nhận publish, không hứa retention vô hạn. (9) Publisher confirm NACK. (10) Mất event mới nếu không có durable retry. (11) Không. (12) Cố dead-letter message bị reject. (13) Không. (14) Message in-flight khi publisher channels được thông báo. (15) Có. (16) Queue còn chỗ có thể nhận bản thứ hai. (17) No-route khác queue full/reject. (18) Channel `404 NOT_FOUND`. (19) Dễ thay đổi mà không redeclare. (20) Có. (21) Không, precedence theo loại key/queue type. (22) Có thể làm evict/drop dữ liệu cũ. (23) Unacked in-flight. (24) Không. (25) Không, DLX transfer cũng có thể lỗi. (26) `reject-publish` cùng cấu hình khác thích hợp. (27) Không, UNKNOWN. (28) Không, giữ ID ổn định. (29) Ready ratio, body bytes ratio, rates, pending age, NACK, DLQ, outbox. (30) Không, cần chính sách giữ dữ liệu và retry idempotent.

## 18. Tài liệu tham khảo

- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength) — `max-length`, `max-length-bytes`, Ready, ba overflow modes, quorum caveats và ví dụ policy/x-arguments.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies) — regular/operator policies, precedence, điều kiện áp dụng theo queue type.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — `reject-publish` overshoot, không hỗ trợ `reject-publish-dlx`, at-least-once dead-lettering, delivery limit.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — overflow/TTL/reject dead-letter, DLX configuration và giới hạn độ tin cậy.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — publisher ACK/NACK, consumer ACK/NACK và semantics xác nhận.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue metrics, node/connection state, resource alarms.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms) — broker-wide memory/disk alarms và block publisher.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — queue declare, confirms, returns và consumer APIs.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — số delivery Unacked được giao cho consumer.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `RabbitTemplate`, `CorrelationData`, confirms/returns và queue declaration.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — durable producer retry khi broker chưa xác nhận.

> **Ghi nhớ:** **max-length/max-length-bytes** bảo vệ backlog của một queue, còn **overflow policy** quyết định mất dữ liệu nào hoặc ai phải retry. `drop-head` ưu tiên dữ liệu mới, `reject-publish` bảo vệ backlog cũ và yêu cầu producer xử lý NACK, `reject-publish-dlx` còn dead-letter message mới bị reject nhưng **không hỗ trợ trên quorum**. Kết hợp với **publisher confirms, transactional outbox, consumer idempotency, DLQ, prefetch và backpressure**; không dùng một queue limit để thay thế thiết kế độ tin cậy end-to-end.






