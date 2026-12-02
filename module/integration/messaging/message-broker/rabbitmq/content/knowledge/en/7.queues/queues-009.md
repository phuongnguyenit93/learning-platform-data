# Xóa queue có điều kiện và purge các thông điệp đang chờ

> **Chương:** Hàng đợi  
> **Bài học:** Xóa queue có điều kiện và purge các thông điệp đang chờ  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ; sử dụng exchange, queue, binding, routing, Java/Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu và điều kiện an toàn

Sau bài này, người học có thể:

1. Phân biệt **purge queue** (xóa các message đang chờ) với **delete queue** (xóa tài nguyên queue cùng các message liên quan).
2. Hiểu ý nghĩa của hai điều kiện khi xóa queue: **`ifUnused`** và **`ifEmpty`**, bao gồm kết quả khi điều kiện không thỏa.
3. Giải thích vì sao purge thường chỉ tác động lên message ở trạng thái **Ready**, không thu hồi delivery đang **Unacked**.
4. Thực hiện thao tác bằng RabbitMQ Java Client, Management UI, CLI hoặc Management HTTP API trên **queue dành riêng cho lab**.
5. Đọc phản hồi `queue.purge-ok`, `queue.delete-ok`, lỗi `PRECONDITION_FAILED` và xác định khi nào channel đã bị đóng.
6. Xây dựng quy trình dọn dẹp an toàn trong môi trường có publisher/consumer đồng thời; biết lúc nào nên ngừng, kiểm tra, bảo toàn dữ liệu hoặc dùng DLQ thay vì xóa.
7. Liên hệ hành vi với Spring AMQP, publisher confirms, ACK/requeue, quorum queue, monitoring, phân quyền và cluster.

**Điều kiện nghiệm thu:** chứng minh được hai tình huống bằng queue test: (a) xóa có điều kiện bị từ chối khi queue chưa rỗng, rồi thành công khi không còn message và consumer; (b) purge xóa message Ready nhưng không xóa delivery đã giao mà chưa ACK. Các thao tác có tính phá hủy chỉ chạy trên tài nguyên **`lab.queue.cleanup.009.q`** do người học kiểm soát.

> **Cảnh báo:** `purge` và `delete` không có chức năng hoàn tác. Không chạy các lệnh ví dụ trên queue production, queue dùng chung, DLQ đang chờ điều tra hoặc queue có dữ liệu chưa được xử lý. Trước khi thao tác phải kiểm tra **vhost, tên queue, owner và nhu cầu lưu lại message**.

## 2. Hai thao tác dễ nhầm: purge và delete

Trong AMQP 0-9-1, queue là nơi RabbitMQ giữ các message đã được exchange định tuyến đến. Message thường ở một trong hai trạng thái:

- **Ready:** còn chờ delivery cho consumer.
- **Unacked:** đã giao đến consumer qua `basic.consume` hoặc `basic.get` trong chế độ manual acknowledgement, nhưng broker chưa nhận ACK/NACK hoàn tất.

**Purge** loại bỏ message **đang chờ** khỏi queue nhưng **giữ nguyên queue**, tên, thuộc tính và binding. **Delete** xóa chính queue, kéo theo message còn ở queue và subscription gắn với queue đó.

| Tiêu chí | `queue.purge` | `queue.delete` |
|---|---|---|
| Tài nguyên queue sau thao tác | **Vẫn tồn tại** | **Không còn tồn tại** nếu thành công |
| Message Ready | Bị xóa tại thời điểm broker xử lý purge | Không còn cùng queue |
| Message Unacked | **Không bị purge trực tiếp** | Queue bị xóa; không thể ACK để giữ delivery trong queue đã xóa |
| Consumer subscription | Vẫn đăng ký nếu channel/queue hoạt động | Không còn queue để subscribe; consumer có thể nhận server cancellation |
| Binding exchange → queue | Giữ nguyên | Bị xóa theo queue |
| Cấu hình durable, TTL, DLX, type | Giữ nguyên | Bị xóa cùng queue |
| Có thể đặt điều kiện `ifUnused`/`ifEmpty`? | **Không** theo API `queue.purge` chuẩn | **Có** theo `queue.delete` |
| Tự dead-letter các message bị xóa? | **Không** | **Không** |
| Có phải lệnh di chuyển sang DLQ? | **Không** | **Không** |
| Phù hợp cho | Làm sạch message **chưa giao** trên queue test | Gỡ tài nguyên queue không còn dùng, có guard phù hợp |

```mermaid
flowchart TB
    E["Exchange"] -->|"Binding"| Q[("Queue: lab.queue.cleanup.009.q")]
    Q --> R["Ready: 3 message"]
    Q --> U["Unacked: 1 delivery"]
    R -->|"queue.purge"| DROP["Xóa 3 Ready\nQueue vẫn tồn tại"]
    U -.->|"Purge không trực tiếp xóa"| KEEP["Delivery vẫn Unacked"]
    Q -->|"queue.delete thành công"| DEL["Queue và bindings bị xóa\nConsumer không còn subscription"]
```

Một queue đã được khai báo `durable=true` **không** được bảo vệ khỏi lệnh purge/delete của người dùng có quyền. Durability nói về khả năng tồn tại qua restart, không ngăn các thao tác quản trị có chủ đích.

### 2.1 Mô hình vòng đời liên quan

```mermaid
stateDiagram-v2
    [*] --> Ready: Publish được định tuyến
    Ready --> Unacked: Consumer nhận với manual ACK
    Unacked --> Gone: basic.ack
    Unacked --> Ready: NACK requeue=true hoặc channel/connection mất
    Ready --> Gone: queue.purge
    Ready --> Gone: queue.delete
    Unacked --> Gone: queue.delete
    Ready --> DeadLetter: TTL hoặc reject/overflow có DLX
    Unacked --> DeadLetter: NACK/Reject requeue=false và có DLX
    DeadLetter --> [*]
    Gone --> [*]
```

Sơ đồ mang tính khái niệm: dead-letter là một cơ chế riêng, tùy DLX/binding và bảo đảm chuyển tiếp. **Purge hoặc delete queue không phải một trigger để tự động chuyển toàn bộ message sang DLX.**

## 3. Xóa queue có điều kiện với `ifUnused` và `ifEmpty`

RabbitMQ AMQP 0-9-1 hỗ trợ lời gọi:

```java
channel.queueDelete(queueName, ifUnused, ifEmpty);
```

Đây là một cách **yêu cầu broker chỉ xóa khi điều kiện được kiểm tra thỏa mãn**, hữu ích khi dọn tài nguyên hoặc tránh xóa nhầm queue đang hoạt động. Cần hiểu chính xác ý nghĩa:

- **`ifUnused=true`:** chỉ xóa queue khi **không có consumer subscription** sử dụng queue tại thời điểm kiểm tra của broker. Không có consumer **không** đồng nghĩa queue không còn message, không còn publisher, hay không còn service cần queue này trong tương lai.
- **`ifEmpty=true`:** chỉ xóa queue khi **không còn message theo điều kiện queue-empty được broker kiểm tra**. Đừng coi số `Ready=0` trong UI là bằng chứng chắc chắn queue an toàn để xóa: có thể còn Unacked, số liệu trễ hoặc publisher đang gửi.
- **Cả hai cùng `true`:** yêu cầu queue không được consumer dùng và rỗng tại thời điểm xử lý lệnh. Đây là lựa chọn mặc định an toàn hơn cho **dọn queue lab**.
- **Cả hai cùng `false`:** yêu cầu xóa không có hai hàng rào trên; rất nguy hiểm với queue còn đang được sử dụng.

### 3.1 Bảng quyết định

| Queue còn message? | Có consumer subscription? | `ifUnused=true, ifEmpty=true` | Lý do |
|---|---|---|---|
| Không | Không | **Có thể xóa** | Cả hai điều kiện thỏa tại thời điểm broker xét |
| Có | Không | **Từ chối** | Không đạt `ifEmpty` |
| Không | Có | **Từ chối** | Không đạt `ifUnused` |
| Có | Có | **Từ chối** | Cả hai điều kiện không đạt |

**Vì sao viết “có thể xóa” thay vì “luôn xóa”?** Queue phải tồn tại, caller có quyền, channel còn mở và không có thay đổi đồng thời làm điều kiện thất bại. Cách broker đánh giá thông điệp đang in-flight và snapshot thống kê không nên bị suy diễn chỉ từ một giá trị `messages_ready` trên UI.

### 3.2 Lỗi khi queue không đạt điều kiện

Khi gửi `queue.delete` với guard nhưng queue không đạt `ifUnused`/`ifEmpty`, broker thường trả **channel exception** với mã AMQP `406 PRECONDITION_FAILED`. Channel đang thực hiện lệnh bị đóng; **connection có thể vẫn mở**.

```text
Client: queue.delete(name="lab.queue.cleanup.009.q",
                     ifUnused=true, ifEmpty=true)
Broker: queue còn message hoặc consumer
Broker: channel.close(406 PRECONDITION_FAILED)
Client: ShutdownSignalException / IOException liên quan
```

Tương tự, thao tác trên queue không tồn tại có thể trả `404 NOT_FOUND` và đóng channel. **Không tiếp tục dùng channel đã bị broker đóng.** Nếu cần thử lại sau khi sửa điều kiện, tạo **channel mới** (hoặc chạy một lệnh/tiến trình mới).

### 3.3 Có được gọi `queueDeclarePassive` để “khóa” điều kiện không?

Không. Lời gọi `queueDeclarePassive` giúp xác minh queue tồn tại và trả một số thông tin, nhưng **không** tạo transaction bảo vệ quá trình kiểm tra–xóa. Ví dụ:

```text
T1: Ứng dụng kiểm tra: queue Ready=0
T2: Publisher gửi message mới
T3: Ứng dụng gửi queue.delete
```

Giữa T1 và T3, trạng thái có thể đã đổi. Lệnh delete có guard để **broker đánh giá điều kiện tại lúc xử lý**, nhưng không thay thế quy trình bảo trì: dừng publisher, dừng consumer, xử lý Unacked, đối chiếu backlog và quản lý người sở hữu queue.

### 3.4 “Unused” không có nghĩa “không ai đang publish”

Publisher không nhất thiết tạo subscription trên queue. Publisher gửi vào **exchange**; exchange route đến queue qua binding. Do đó, queue có thể có **0 consumers** nhưng vẫn liên tục nhận message từ publisher. `ifUnused=true` một mình không ngăn được việc xóa queue ấy. Nếu cần an toàn, kết hợp `ifEmpty` và phối hợp dừng publisher hoặc chuyển luồng định tuyến trước khi gỡ queue.

## 4. Purge chính xác những message nào?

`channel.queuePurge(queueName)` yêu cầu broker xóa các **message chờ nhận (Ready)** còn trong queue tại thời điểm purge được xử lý.

**Không** kỳ vọng purge xóa các delivery đã được giao consumer và đang **Unacked**. Consumer có thể ACK chúng sau khi xử lý hoặc kết nối có thể đóng khiến chúng được requeue và xuất hiện lại ở Ready.

Ví dụ:

| Thời điểm | Ready | Unacked | Total | Diễn giải |
|---|---:|---:|---:|---|
| Publish 3 message, chưa có consumer | 3 | 0 | 3 | Ba message chờ |
| Consumer nhận 1, chưa ACK | 2 | 1 | 3 | Một delivery in-flight |
| Gọi purge | 0 | 1 | 1 | Hai message Ready bị xóa; một message Unacked vẫn tồn tại |
| Consumer ACK message cuối | 0 | 0 | 0 | Queue rỗng nhưng **vẫn tồn tại** |
| Hoặc consumer mất connection trước ACK | Có thể về 1 | Có thể về 0 | 1 | Delivery chưa ACK được requeue sau khi broker phát hiện connection kết thúc |

Bảng giả định không có publisher khác, TTL, overflow, hoặc consumer khác làm thay đổi queue. Management UI lấy mẫu theo chu kỳ nên có thể cập nhật chậm.

### 4.1 `PurgeOk.getMessageCount()` nói gì?

Java client nhận phản hồi `AMQP.Queue.PurgeOk`:

```java
AMQP.Queue.PurgeOk result = channel.queuePurge("lab.queue.cleanup.009.q");
System.out.println("Purged Ready messages: " + result.getMessageCount());
```

Số lượng này là **số message broker báo đã purge**, không phải số message từng publish trong lịch sử và cũng không phải tổng số đã ACK trước đó. Đó là ảnh chụp kết quả tại thời điểm broker thực thi; sau đó publisher/consumer vẫn có thể thay đổi queue.

### 4.2 Vì sao purge xong mà lại thấy Ready tăng?

Một trường hợp thường gặp:

1. Consumer A đã nhận message M và để nó **Unacked**.
2. Operator purge queue: tất cả Ready lúc đó bị xóa.
3. Connection của A bị đóng trước ACK.
4. RabbitMQ requeue M. `Ready` lại tăng.

Điều này **không có nghĩa purge thất bại**; purge không nhắm vào M lúc nó còn Unacked. Muốn bảo đảm không còn delivery cũ, phải thiết kế quy trình dừng consumer và quyết định rõ **ACK hoặc requeue** trước khi dọn queue. Không đóng consumer production một cách tùy tiện chỉ để thay đổi dashboard.

### 4.3 Purge không phải dead-letter và không bảo tồn lịch sử

- Purge **không** kích hoạt DLX cho những message bị xóa.
- Purge không sao lưu nội dung message.
- Purge không xóa chính queue, exchange hoặc binding.
- Purge không ngăn publisher gửi thêm message sau thời điểm thao tác.
- Purge không phải cơ chế quản lý retry hoặc backoff.

Nếu cần điều tra message lỗi, dùng DLQ/quarantine, replay có kiểm soát hoặc trích xuất dữ liệu hợp lệ trước khi quyết định xóa. Không dùng purge để “giải quyết” nghẽn queue do consumer chậm mà không xử lý nguyên nhân.

## 5. Trình tự vận hành an toàn trước thao tác phá hủy

Đối với queue quan trọng, coi purge/delete là **thay đổi vận hành**, không phải nút dọn dẹp không ảnh hưởng hệ thống.

### 5.1 Quy trình khuyến nghị

1. **Xác định mục tiêu:** queue nào, vhost nào, ai sở hữu, tại sao phải xóa, message hiện còn cần nghiệp vụ không.
2. **Đánh giá ảnh hưởng:** dịch vụ nào publish, consume, có binding nào, queue có phải quorum, queue có DLX/TTL/retention, có consumer idempotency không.
3. **Lập kế hoạch bảo toàn:** lưu bằng chứng/backup khi cần; xác nhận queue không chứa message quan trọng; định nghĩa rollback/migration nếu phải tạo lại topology.
4. **Ngừng dòng message mới:** phối hợp ngừng publisher, thay routing hoặc cắt lưu lượng bằng cơ chế vận hành phù hợp; tránh chủ động xóa một queue trong khi producer vẫn publish.
5. **Dừng/đưa consumer về trạng thái an toàn:** chờ xử lý hoàn tất và ACK, hoặc chấp nhận việc requeue trong quá trình dừng, rồi đối chiếu `Ready`/`Unacked` và consumer count.
6. **Thao tác thử với guard:** nếu muốn xóa, ưu tiên `ifUnused=true` và `ifEmpty=true`; nếu thất bại, điều tra lý do thay vì bỏ guard ngay.
7. **Thực thi theo quyền tối thiểu và ghi log:** ghi operator, change ticket, thời gian, vhost, queue, điều kiện sử dụng và số message bị tác động.
8. **Xác minh hậu kiểm:** nếu purge, queue và binding vẫn có; nếu delete, queue không còn; kiểm tra publisher returns/connection lỗi và tính nhất quán topology dự kiến.
9. **Quan sát sau thay đổi:** backlog, DLQ, publish confirms/returns, errors, alarms và việc queue có bị tự tái tạo bởi ứng dụng hay không.

### 5.2 Những trường hợp không nên purge/delete ngay

- Queue chứa **unprocessed payment/order events** hoặc tác vụ bắt buộc hoàn tất.
- Queue đang có nhiều `Unacked` chưa rõ trạng thái giao dịch bên consumer.
- DLQ còn message chưa được phân loại nguyên nhân.
- Ứng dụng khác có thể tự khai báo queue, tạo lại sau khi delete.
- Quorum queue đang có sự cố quorum/replica, operator chưa đánh giá tác động tới HA.
- Có publisher chạy liên tục và chưa thống nhất phương án chuyển routing.
- Không biết vhost/owner, thiếu quyền phê duyệt hoặc thiếu phương án kiểm tra hậu quả.

**Quy tắc quyết định:** khi mục tiêu là “dừng consumer”, không dùng `queue.delete`; khi mục tiêu là “xử lý poison message”, không dùng `queue.purge`; khi mục tiêu là “gỡ queue hết vòng đời”, dùng delete có guard sau khi giải quyết dữ liệu và topology.

## 6. Thực hành bằng Management UI

**Môi trường lab:** RabbitMQ có Management Plugin, ví dụ UI tại `http://127.0.0.1:15672`; dùng vhost thử nghiệm `/` và queue có tên **`lab.queue.cleanup.009.q`**. Cần tài khoản được cấp quyền phù hợp. Giao diện có thể khác đôi chút theo phiên bản.

### 6.1 Chuẩn bị queue

1. Đăng nhập Management UI, chọn **Queues and Streams** hoặc **Queues**.
2. Tạo queue `lab.queue.cleanup.009.q` nếu chưa tồn tại, dùng **Classic**, **Durable**, không exclusive, không auto-delete. Tránh tạo nếu tên này trùng queue có dữ liệu cần giữ.
3. Nếu đang dùng queue lab từ trước, kiểm tra **Ready**, **Unacked**, **Consumers** và owner; không tự purge chỉ để giả định queue trống.
4. Publish ba message thông qua **default exchange** (`""`), dùng routing key bằng đúng tên queue. Payload mẫu lần lượt `M1`, `M2`, `M3`.
5. Đảm bảo không có consumer khác nhận. Sau khi thống kê cập nhật, kỳ vọng `Ready=3, Unacked=0, Total=3`.

### 6.2 Quan sát purge

1. Mở trang queue, xem mục **Purge messages** hoặc thao tác purge tương đương.
2. Kiểm tra lại tên queue và vhost trước khi xác nhận.
3. Chỉ thực hiện khi đã chắc chắn ba message là dữ liệu thử nghiệm có thể bỏ.
4. Sau purge, quan sát `Ready=0, Unacked=0, Total=0`.
5. Kiểm tra queue **vẫn còn** và binding tự động từ default exchange theo tên queue vẫn có.

### 6.3 Quan sát xóa queue

1. Tại trang queue đã rỗng, kiểm tra **Consumers=0**.
2. Nếu UI hiện các tùy chọn `if-unused`/`if-empty`, bật cả hai trước khi xóa. Nếu UI không hỗ trợ guard rõ ràng, dùng Java/CLI/HTTP API ở phần sau.
3. Xác nhận xóa queue dành riêng cho lab. Sau thao tác, queue không còn trong danh sách.
4. Gửi message vào default exchange với routing key cũ khi queue đã bị xóa là một tình huống **unroutable**, không phải message còn được giữ trong exchange để chờ tái tạo queue.

> **Không thao tác xóa trên Management UI khi vhost hoặc queue chưa được xác định rõ.** Chỉ kiểm tra bằng các lệnh có guard trong bài lab nếu bạn muốn thấy broker từ chối xóa an toàn.

## 7. Thực hành bằng RabbitMQ CLI

Chạy các lệnh sau **trên node RabbitMQ** hoặc qua `docker exec` bên trong container. Tên vhost `/` là vhost lab; với vhost khác hãy thay nhất quán.

### 7.1 Quan sát trước khi thao tác

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

Với Docker container tên `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

Khi mới publish ba message và chưa có consumer, kết quả minh họa:

```text
name                     messages_ready messages_unacknowledged messages consumers durable
lab.queue.cleanup.009.q  3              0                       3        0         true
```

### 7.2 Thử xóa có điều kiện

```bash
rabbitmqctl delete_queue -p / --if-unused --if-empty lab.queue.cleanup.009.q
```

Khi queue còn message, broker từ chối thao tác theo điều kiện; CLI trả lỗi thay vì xóa queue. Nếu phiên bản CLI của bạn có cú pháp sắp xếp tham số khác, xem trợ giúp `rabbitmqctl help delete_queue` của **chính phiên bản đang dùng** trước khi chạy.

### 7.3 Purge rồi xóa

Sau khi chắc chắn không còn consumer đang xử lý và dữ liệu Ready được phép bỏ:

```bash
rabbitmqctl purge_queue -p / lab.queue.cleanup.009.q
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
rabbitmqctl delete_queue -p / --if-unused --if-empty lab.queue.cleanup.009.q
```

**Không diễn giải sai:** purge chỉ xóa message chờ; nếu sau purge vẫn còn Unacked hoặc có consumer, lệnh delete có guard có thể thất bại. Điều này là **hàng rào an toàn hữu ích**, không phải lý do để chạy lại lệnh delete không guard.

### 7.4 Trong PowerShell/Windows

Nếu RabbitMQ chạy native Windows, sử dụng `rabbitmqctl.bat` tùy PATH, và viết lệnh trên **một dòng**; các dấu `\` nối dòng ở ví dụ Bash không dùng được như vậy trong PowerShell. Với Docker Desktop, dùng `docker exec rabbitmq-lab rabbitmqctl ...` theo một dòng.

## 8. Thực hành bằng Management HTTP API

Management Plugin cung cấp API quản trị có xác thực. Đối với vhost `/`, encode thành `%2F` trong URL. Ví dụ dưới đây mặc định cổng HTTP `15672` và tài khoản lab `lab-admin`; thay thông tin đúng môi trường.

### 8.1 Kiểm tra queue (đọc, không thay đổi dữ liệu)

```bash
curl -i --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.queue.cleanup.009.q"
```

Phản hồi JSON thành công thường chứa `name`, `vhost`, `messages_ready`, `messages_unacknowledged`, `messages`, `consumers`, `durable`, `arguments` và thông tin queue type. Mã `401`/`403` là vấn đề xác thực/quyền, không phải bằng chứng queue rỗng. `404` có thể là queue không tồn tại hoặc đường dẫn sai; xác nhận vhost/encoding trước khi kết luận.

### 8.2 Purge message đang chờ

Endpoint:

```text
DELETE /api/queues/{vhost}/{name}/contents
```

Ví dụ chỉ cho queue lab:

```bash
curl -i --user lab-admin -X DELETE \
  "http://127.0.0.1:15672/api/queues/%2F/lab.queue.cleanup.009.q/contents"
```

Đây là **lệnh phá hủy**: không gửi HTTP DELETE vào endpoint khi chưa xác minh tên queue, owner và nội dung cần giữ. Sau thao tác, gọi GET để xác nhận `Ready` giảm và queue vẫn tồn tại.

### 8.3 Xóa queue với guard

Endpoint:

```text
DELETE /api/queues/{vhost}/{name}?if-unused=true&if-empty=true
```

Ví dụ:

```bash
curl -i --user lab-admin -X DELETE \
  "http://127.0.0.1:15672/api/queues/%2F/lab.queue.cleanup.009.q?if-unused=true&if-empty=true"
```

**Bắt buộc đặt toàn bộ URL trong dấu nháy kép** để ký tự `&` không bị shell diễn giải thành chạy lệnh khác. Khi điều kiện không đạt, API có thể trả mã lỗi HTTP tương ứng; đọc response body và kiểm tra trạng thái queue thay vì xem mọi phản hồi khác 2xx là “đã xóa”.

Trên PowerShell sử dụng `curl.exe` (thay vì alias `curl` của Windows PowerShell); ví dụ:

```powershell
curl.exe -i --user lab-admin -X DELETE "http://127.0.0.1:15672/api/queues/%2F/lab.queue.cleanup.009.q?if-unused=true&if-empty=true"
```

**Lưu ý về bảo mật:** `curl --user lab-admin` sẽ yêu cầu mật khẩu tương tác nếu bạn không truyền trực tiếp password. Tránh ghi password vào URL, history hoặc log; Management API nên đặt sau HTTPS/VPN/kiểm soát IP khi dùng từ xa.

## 9. Lab Java hoàn chỉnh: purge và delete có guard

Ví dụ tiếp theo cho phép tái hiện Ready/Unacked, purge và delete bằng RabbitMQ Java Client. Các mode được tách thành **từng lần chạy độc lập** để khi `queue.delete` thất bại và broker đóng channel, chương trình không cố tiếp tục dùng channel đó.

### 9.1 Cấu trúc dự án

```text
rabbitmq-queue-cleanup/
├── pom.xml
└── src/main/java/demo/QueueCleanupLab.java
```

`pom.xml` (JDK 17+, Maven 3.9+):

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-queue-cleanup</artifactId>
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

Dùng version dependency được dự án quản lý và kiểm tra tính tương thích với broker trong triển khai thực; ví dụ minh họa Java Client 5.x.

### 9.2 `QueueCleanupLab.java`

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class QueueCleanupLab {

    // Hard-code một queue LAB để tránh truyền nhầm tên production
    // từ dòng lệnh. Nếu tên trùng tài nguyên đang dùng: KHÔNG chạy.
    private static final String QUEUE = "lab.queue.cleanup.009.q";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));
        return factory;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            usage();
            return;
        }

        String mode = args[0];
        if (!mode.equals("prepare")
                && !mode.equals("inspect")
                && !mode.equals("hold-consumer")
                && !mode.equals("purge")
                && !mode.equals("delete-guarded")) {
            usage();
            return;
        }

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            switch (mode) {
                case "prepare" -> prepare(channel);
                case "inspect" -> inspect(channel);
                case "hold-consumer" -> holdConsumer(channel);
                case "purge" -> purgeReady(channel);
                case "delete-guarded" -> deleteGuarded(channel);
                default -> throw new IllegalStateException(mode);
            }
        }
    }

    private static void usage() {
        System.out.println(
                "Usage: QueueCleanupLab " +
                "prepare|inspect|hold-consumer|purge|delete-guarded");
    }

    private static void prepare(Channel channel) throws Exception {
        // Queue durable; không exclusive; không auto-delete.
        AMQP.Queue.DeclareOk declared =
                channel.queueDeclare(QUEUE, true, false, false, null);

        // Guard bổ sung cho lab, KHÔNG phải kiểm tra atomic:
        // messageCount chỉ phản ánh thông tin sẵn có tại lúc declare.
        if (declared.getMessageCount() != 0
                || declared.getConsumerCount() != 0) {
            throw new IllegalStateException(
                    "Queue has existing Ready messages/consumers. "
                    + "Do not overwrite shared lab state.");
        }

        channel.confirmSelect();

        for (int i = 1; i <= 3; i++) {
            String body = "Lab cleanup message M" + i;
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .messageId(UUID.randomUUID().toString())
                            .build();

            channel.basicPublish(
                    "", QUEUE, props,
                    body.getBytes(StandardCharsets.UTF_8));
        }

        channel.waitForConfirmsOrDie(5000);
        System.out.println("Published 3 lab messages to " + QUEUE);
    }

    private static void inspect(Channel channel) throws IOException {
        // Passive declare chỉ để đọc; queue không tồn tại -> 404,
        // channel bị đóng. Không dùng kết quả làm khóa chống race.
        AMQP.Queue.DeclareOk info = channel.queueDeclarePassive(QUEUE);
        System.out.println("Queue: " + info.getQueue());
        System.out.println("Ready (declared message count): "
                + info.getMessageCount());
        System.out.println("Registered consumers: "
                + info.getConsumerCount());
        System.out.println("For Unacked/Total use UI, CLI, or HTTP API.");
    }

    private static void purgeReady(Channel channel) throws IOException {
        AMQP.Queue.PurgeOk result = channel.queuePurge(QUEUE);
        System.out.println(
                "Purged Ready messages: " + result.getMessageCount());
        System.out.println("Queue remains declared: " + QUEUE);
    }

    private static void deleteGuarded(Channel channel) {
        try {
            // Chỉ xóa nếu queue không còn consumer và rỗng.
            AMQP.Queue.DeleteOk result =
                    channel.queueDelete(QUEUE, true, true);
            System.out.println(
                    "Deleted queue; reported messages: "
                            + result.getMessageCount());
        } catch (IOException failure) {
            System.err.println(
                    "Guarded delete failed (expected if not empty/unused): "
                            + failure.getMessage());
            System.err.println(
                    "Channel may now be closed. Use a NEW channel/run.");
        }
    }

    private static void holdConsumer(Channel channel) throws Exception {
        channel.basicQos(1);

        // Không gửi ACK để quan sát Unacked. Bài lab duy nhất,
        // không dùng kiểu xử lý này trong production.
        String consumerTag = channel.basicConsume(
                QUEUE,
                false,
                (tag, delivery) -> {
                    String body = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);
                    System.out.println(
                            "Received but NOT ACKed: " + body);
                    System.out.println(
                            "Delivery tag: "
                                    + delivery.getEnvelope().getDeliveryTag());
                },
                tag -> System.out.println("Consumer cancelled: " + tag)
        );

        System.out.println("Consumer active: " + consumerTag);
        System.out.println(
                "Inspect Ready/Unacked. Press Enter to close connection...");
        System.in.read();

        // Không ACK: khi channel/connection đóng, broker có thể
        // requeue delivery còn Unacked.
        channel.basicCancel(consumerTag);
    }
}
```

**Điểm đáng chú ý trong code:**

- `prepare` chỉ dùng queue lab cố định, khai báo durable và gửi 3 message persistent có publisher confirms. Điều kiện `getMessageCount()/getConsumerCount()` là **guard hỗ trợ lab**, không phải phép kiểm tra atomic trước thay đổi; đừng dựa vào nó để dọn queue production.
- `inspect` dùng `queueDeclarePassive`. Nếu queue đã bị xóa, broker có thể trả `404 NOT_FOUND` và đóng channel; chạy lệnh mới để tiếp tục.
- `purge` nhận `PurgeOk.getMessageCount()` là số message bị purge ở thời điểm xử lý.
- `delete-guarded` chỉ gọi `queueDelete(QUEUE, true, true)`. Nếu điều kiện không đạt, exception/`406` làm channel không còn dùng được.
- `hold-consumer` giữ một subscription còn hoạt động và cố ý **không ACK**. `basicQos(1)` giúp chỉ giữ một delivery chưa ACK trong tình huống minh họa. Khi chương trình đóng connection, broker có thể requeue message đó.
- Một queue có thể bị ứng dụng khác tự khai báo lại; **không** diễn giải “delete thành công” là bảo đảm queue sẽ mãi không tồn tại.

### 9.3 Cấu hình tài khoản

Ví dụ mặc định kết nối `127.0.0.1:5672`, vhost `/`, user `guest`/password `guest`. Chỉ dùng mặc định đó với broker loopback được phép; tài khoản `guest` của RabbitMQ thường bị giới hạn ở loopback interface.

Nếu dùng Docker lab có tài khoản `lab-admin`, khai báo biến môi trường tương ứng. Trên Bash:

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

Trên PowerShell:

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Trong ứng dụng thực tế, không lưu secret trong source code và nên dùng TLS/secret manager theo chính sách của môi trường.

### 9.4 Chạy kiểm tra `ifEmpty`

Chạy từ thư mục chứa `pom.xml`:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=prepare
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=inspect
```

Đọc Ready trong Management UI/CLI: kỳ vọng **3**, Unacked **0**, Consumers **0**.

Thử xóa có guard trong khi queue chưa rỗng:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=delete-guarded
```

Kỳ vọng: broker **từ chối**, queue vẫn còn. Có thể quan sát `406 PRECONDITION_FAILED`; vì channel bị đóng sau lỗi, lần chạy tiếp theo tạo connection/channel mới.

### 9.5 Purge và xóa queue khi đủ điều kiện

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=purge
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=inspect
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=delete-guarded
```

Nếu không có publisher/consumer khác:

- `purge` báo đã xóa **3 message Ready**.
- `inspect` sau purge báo Ready **0**, consumer **0**.
- `delete-guarded` thành công, queue **không còn tồn tại**.
- Nếu chạy `inspect` sau delete, passive declare thất bại do queue không tồn tại. Đây là kết quả được mong đợi, không phải dấu hiệu purge lỗi.

**PowerShell:** khi dùng Maven có `exec-maven-plugin`, quote các tham số:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueCleanupLab" "-Dexec.args=prepare"
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueCleanupLab" "-Dexec.args=delete-guarded"
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueCleanupLab" "-Dexec.args=purge"
```

### 9.6 Lab nâng cao: purge không xóa Unacked

Tái tạo queue sau khi đã xóa, rồi làm theo:

1. Chạy `prepare`: queue có 3 message Ready.
2. Ở **terminal A**, chạy `hold-consumer` và **không nhấn Enter**. Một message được giao mà chưa ACK; kỳ vọng `Ready=2, Unacked=1, Consumers=1`.
3. Ở **terminal B**, gọi `purge`. Broker xóa **2 message Ready**. Queue còn `Ready=0, Unacked=1`.
4. Ở terminal B, thử `delete-guarded`: queue vẫn có consumer nên `ifUnused` không thỏa, thao tác bị từ chối.
5. Trở lại terminal A, nhấn Enter để đóng subscription/connection. Message đang Unacked có thể được **requeue**: `Ready=1, Unacked=0, Consumers=0`.
6. Chạy `purge` lần nữa trên queue test để loại message Ready còn lại, sau đó `delete-guarded`. Nếu không có luồng message mới, queue sẽ được xóa.
7. Đối chiếu UI, CLI hoặc HTTP API để ghi lại các mốc.

```text
Sau prepare:
    Ready=3, Unacked=0, Consumers=0
Sau hold-consumer:
    Ready=2, Unacked=1, Consumers=1
Sau purge:
    Ready=0, Unacked=1, Consumers=1
Sau đóng connection consumer:
    Ready=1, Unacked=0, Consumers=0   (sau khi broker requeue)
Sau purge lần cuối:
    Ready=0, Unacked=0, Consumers=0
Sau delete-guarded:
    Queue không còn tồn tại
```

**Lưu ý:** nếu `hold-consumer` không chờ được input trong môi trường chạy Maven của bạn, hãy chạy từ terminal tương tác hỗ trợ stdin hoặc điều chỉnh mã ví dụ để dùng một cơ chế chờ phù hợp. Thời điểm broker phát hiện connection đóng và UI cập nhật có thể khác mốc lý tưởng. Không kết luận thao tác thất bại chỉ từ một lần refresh.

## 10. Spring AMQP: dùng `AmqpAdmin` đúng phạm vi

Spring AMQP có các API quản trị queue thông qua `AmqpAdmin`/`RabbitAdmin`. Ví dụ sau chỉ làm việc trên queue thử nghiệm:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.stereotype.Service;

@Service
public class LabQueueMaintenance {
    private static final String LAB_QUEUE =
            "lab.queue.cleanup.009.q";

    private final AmqpAdmin admin;

    public LabQueueMaintenance(AmqpAdmin admin) {
        this.admin = admin;
    }

    public void purgeLabReadyMessages() {
        // Cảnh báo: xóa message đang chờ, không phải DLX.
        admin.purgeQueue(LAB_QUEUE, false);
    }

    public void deleteOnlyWhenEmptyAndUnused() {
        // Không dùng overload deleteQueue(name) không guard.
        admin.deleteQueue(LAB_QUEUE, true, true);
    }
}
```

**Các chú ý quan trọng:**

- Đọc chữ ký API theo phiên bản Spring AMQP đang dùng; với `deleteQueue(queueName, unused, empty)`, hai boolean tương ứng với điều kiện **unused** và **empty**.
- `purgeQueue` không thay việc chờ consumer xử lý hoặc xác minh dữ liệu có được phép bỏ.
- Nếu queue được định nghĩa là `@Bean Queue` và do `RabbitAdmin` tự khai báo, một sự kiện khởi động/kết nối lại có thể khiến queue được **khai báo lại**. Vì vậy thao tác delete cần đi kèm quản lý lifecycle/topology và sở hữu của ứng dụng, không chỉ một lệnh API.
- Trong `@RabbitListener`, đừng tự ý purge queue mà listener đang xử lý. Listener container quản lý ACK/retry/recovery; bảo trì queue phải được phối hợp ở tầng vận hành.
- Khi quản lý queue bằng **policy**, đừng nhầm việc cập nhật policy TTL/DLX với purge/delete; đó là các thao tác khác nhau và có hệ quả dữ liệu khác nhau.

### 10.1 Vì sao không xóa ngay khi listener gặp poison message?

Khi consumer gặp JSON sai schema hoặc lỗi nghiệp vụ:

1. Phân loại lỗi vĩnh viễn hay tạm thời.
2. Với message lỗi vĩnh viễn, có thể reject/NACK `requeue=false` để dead-letter **nếu** DLX được cấu hình và định tuyến hợp lệ.
3. Với lỗi tạm thời, dùng retry có backoff, số lần thử giới hạn và idempotency.
4. Ghi correlation/event ID, lý do xử lý lỗi, giữ dữ liệu để điều tra theo retention.
5. Không purge queue chứa nhiều message tốt chỉ vì một message xấu.

**Purge là xóa hàng loạt message Ready**, không phải một API “bỏ qua đúng một message lỗi”; **delete** còn phá luôn queue và các subscription.

## 11. Tương tác với ACK, retry, dead-letter và confirms

### 11.1 Consumer ACK và message Unacked

Với `autoAck=false`, consumer nhận delivery kèm tag:

```java
channel.basicAck(deliveryTag, false);
```

Nếu ACK được broker xử lý, delivery rời queue. Khi `basicNack(deliveryTag, false, true)`, message được đưa lại queue; khi `basicNack(deliveryTag, false, false)`, message có thể đi DLX nếu queue cấu hình phù hợp. **Purge không thực hiện bất kỳ thao tác ACK/NACK thay consumer.**

### 11.2 Khi xóa queue, delivery đang xử lý thế nào?

Xóa queue không phải một cách “xác nhận mọi message đã xử lý”. Một consumer đang giữ delivery nhưng queue bị xóa có thể bị server hủy subscription, channel/connection nhận thay đổi lifecycle, hoặc lệnh ACK tiếp theo không đạt được hiệu quả mà ứng dụng mong muốn. **Không xóa queue khi còn công việc đang xử lý** nếu mục tiêu là bảo toàn nghiệp vụ.

Vì vậy `ifUnused=true` là một hàng rào quan trọng, nhưng phải kiểm tra cả các delivery đang in-flight và lịch đóng connection; tránh giả định “consumer count=0” trong một snapshot có nghĩa mọi trạng thái đã được xử lý an toàn.

### 11.3 Publisher confirms và queue bị xóa

Publisher thường gửi vào **exchange** bằng routing key. Nếu queue từng bind nhưng đã bị xóa, publish tiếp theo có thể không còn đích định tuyến. Với `mandatory=true`, publisher có thể nhận `basic.return` nếu message không được route đến queue nào; broker vẫn có thể gửi **publisher confirm ACK** vì publish đã được xử lý.

Điều cần làm khi xóa queue:

- Chuyển publisher sang topology mới hoặc ngừng gửi trước khi xóa queue cũ.
- Dùng `mandatory`/returns và confirms phù hợp để phát hiện thông điệp không định tuyến được.
- Không coi confirm ACK là chứng minh có consumer đã nhận.
- Khi publish chưa được confirm trước lỗi kết nối, xử lý trạng thái chưa biết và retry có idempotency.

### 11.4 Dead-letter khác purge/delete

| Sự kiện | Có chuyển DLX theo cơ chế dead-letter không? |
|---|---|
| Consumer reject/NACK với `requeue=false` | Có thể, nếu DLX hợp lệ |
| Message TTL hết hạn | Có thể, nếu DLX hợp lệ |
| Queue vượt giới hạn theo hành vi hỗ trợ dead-letter | Có thể, tùy policy/queue type |
| Quorum queue vượt delivery limit | Có thể, nếu DLX hợp lệ |
| **Queue purge** | **Không** |
| **Queue delete** | **Không** |
| Consumer ACK thành công | Không, message đã được xử lý |

Nếu phải gỡ queue đang có dữ liệu nghiệp vụ, cần xây dựng **kế hoạch drain/migration** hoặc xử lý trước ở consumer; không coi purge/delete là chuyển đổi an toàn sang DLQ.

## 12. Quorum queue, clustering và thay đổi topology

Queue trong RabbitMQ có thể là classic hoặc quorum. Purge/delete đều cần được hiểu theo **queue type** và điều kiện node/cluster, nhưng **không** nên suy rằng:

- Queue durable hoặc quorum sẽ ngăn thao tác delete của người có quyền.
- Xóa queue trên một node nghĩa mọi bản sao trong cluster vẫn giữ lại đầy đủ message để khôi phục.
- Purge là thao tác nhẹ, không ảnh hưởng tải trong queue lớn.
- Chỉ cần xem trạng thái node hiện tại là biết mọi consumer/queue của cluster đã ngừng.

**Quorum queue** nhân bản dữ liệu theo consensus, có thể có leader/replicas và yêu cầu quorum để xử lý một số thao tác. Khi gỡ quorum queue phải kiểm tra tình trạng replica/quorum, recovery, backup và ownership của queue, đồng thời hiểu rằng delete là thao tác xóa **tài nguyên logical** chứ không phải chỉ xóa bộ nhớ đệm ở một node.

Trong hệ thống vận hành, topology thường được tạo từ ứng dụng, IaC hoặc deployment script. Nếu người vận hành delete thủ công nhưng ứng dụng vẫn `queueDeclare` khi reconnect, queue có thể **tái xuất hiện**. Đây là vấn đề ownership/deployment, không phải lệnh delete “không hoạt động”.

### 12.1 Tác động tới consumer group / competing consumers

Nếu một queue có 5 consumer cùng nhận message, `ifUnused=true` thông thường ngăn xóa khi subscription còn hoạt động. Nhưng một queue có **0 active consumers** vẫn có thể là queue quan trọng đang được dùng để đệm tác vụ lúc service offline. Vì vậy tiêu chí “unused” không thể thay thế kiểm tra chủ sở hữu và dữ liệu.

### 12.2 Capacity khi purge queue lớn

Purge một lượng backlog rất lớn có thể tạo tải I/O và ảnh hưởng các tác vụ khác; thời gian hoàn tất phụ thuộc queue type, tải, broker version và môi trường. Với hệ thống đang production:

- Đặt maintenance window khi cần.
- Giới hạn quyền chạy thao tác phá hủy.
- Quan sát queue metrics, memory/disk và node alarms.
- Không chạy purge lặp lại liên tục để che backlog tăng do consumer không theo kịp.
- Nếu cần retention định kỳ, cân nhắc TTL/length limits với chính sách dữ liệu rõ ràng, thay vì lịch purge mù quáng.

## 13. Quyền truy cập, audit và bảo mật

Các thao tác xem queue, purge và delete đều cần xác thực, phân quyền RabbitMQ thích hợp và có thể bị hạn chế theo vhost. Đối với người vận hành:

- Dùng tài khoản chuyên trách, quyền tối thiểu; không chia sẻ mật khẩu admin cho tất cả service.
- Hạn chế truy cập Management UI và API qua HTTPS/VPN/allowlist.
- Không đưa secret vào URL, shell history hoặc log.
- Ghi lại vhost, tên queue, thao tác, điều kiện `ifUnused`/`ifEmpty`, số message xóa, thời gian, kết quả và danh tính người thực hiện theo chính sách audit.
- Với dữ liệu cần tuân thủ pháp lý, phải bảo đảm việc xóa/retention đúng quy trình dữ liệu, không chỉ nhìn vào khả năng của API.
- Theo dõi dấu hiệu **purge/delete bất thường** trên môi trường thật; đây là thao tác có thể gây mất công việc và gián đoạn dịch vụ.

**Tối thiểu hóa dữ liệu:** trước khi sao chép payload để điều tra, xác nhận không vô tình lưu thông tin thanh toán, thông tin cá nhân, API key hoặc dữ liệu nhạy cảm vào log/report.

## 14. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Purge thành công nhưng vẫn còn message | Có Unacked, message mới được publish hoặc message requeue sau purge | Xem Ready/Unacked, consumer connections, publish rate; phối hợp drain trước khi dọn |
| Xóa có guard trả `406 PRECONDITION_FAILED` | Queue không đạt `ifEmpty` hoặc `ifUnused` | Đối chiếu consumer count/Ready/Unacked, dừng luồng đúng cách; **không bỏ guard ngay** |
| Lần gọi tiếp theo trên channel bị lỗi `AlreadyClosedException` | Channel đã bị broker đóng sau lỗi `406`/`404` | Tạo channel mới sau khi sửa nguyên nhân |
| Purge rồi consumer báo đã nhận một message cũ | Delivery Unacked có trước purge hoặc consumer đã nhận trước thời điểm lệnh chạy | Đây không nhất thiết là purge lỗi; phân biệt thời điểm delivery và purge |
| Queue bị xóa nhưng lát sau xuất hiện trở lại | Spring RabbitAdmin/IaC/ứng dụng tự khai báo lại | Kiểm tra owner topology và logic auto-declaration |
| Queue chưa có consumer nhưng vẫn không xóa được | Có message hoặc trạng thái điều kiện khác không đạt | Dùng cả Ready/Unacked và phản hồi broker; đừng suy từ Consumers=0 |
| HTTP API trả `401`/`403` | Credentials sai hoặc thiếu quyền | Kiểm tra vhost, user tags/permissions và HTTPS/proxy |
| HTTP API trả `404` | Vhost/queue sai, encoding sai hoặc queue đã bị xóa | Kiểm tra `%2F`, tên queue và trạng thái trong UI/CLI |
| Sau delete, publisher vẫn báo “đã gửi” | Publish không có route hoặc kết quả return chưa được theo dõi | Bật mandatory/return listener và confirms; kiểm tra exchange/bindings |
| Không thấy message bị xóa trong DLQ | Purge/delete không kích hoạt DLX | Dùng retry/DLX khi có nhu cầu chuyển message thay vì xóa hàng loạt |
| Purge chạy chậm hoặc broker bị tăng tải | Backlog quá lớn, I/O và hoạt động node/cluster | Lập maintenance plan, quan sát metrics và cân nhắc retention policy |
| Queue đã hết nhưng hệ thống vẫn báo xử lý dở | ACK/transaction của consumer và queue state không cùng một transaction | Đối soát nghiệp vụ, transaction log/outbox và idempotency, không phán đoán từ queue depth |

## 15. Checklist nghiệm thu và báo cáo lab

Điền kết quả **thực tế** sau khi chạy lệnh:

| Mốc | Kỳ vọng khi không có luồng cạnh tranh | PASS / FAIL |
|---|---|---|
| W1. Queue test tạo mới | Queue tồn tại, đúng vhost, thuộc tính durable, không có dữ liệu cũ | |
| W2. Sau `prepare` | Ready 3, Unacked 0, Consumers 0 | |
| W3. Thử delete có guard trên queue chưa rỗng | Broker từ chối, queue vẫn tồn tại | |
| W4. Sau `purge` | Ready 0, queue và binding vẫn tồn tại | |
| W5. Delete có `ifUnused=true` + `ifEmpty=true` | Thành công khi không consumer và rỗng | |
| W6. Tạo lại và mở `hold-consumer` | Ready 2, Unacked 1, Consumers 1 | |
| W7. Purge khi consumer còn giữ delivery | Ready 0, Unacked 1 | |
| W8. Thử delete có guard khi consumer hoạt động | Bị từ chối do queue đang được sử dụng | |
| W9. Đóng consumer rồi đối chiếu | Message Unacked có thể requeue về Ready | |
| W10. Dọn queue lab và delete lại | Queue không còn trong danh sách, không ảnh hưởng queue khác | |

Mẫu ghi biên bản:

```text
Thời điểm thực hiện:
Môi trường: Native / Docker / VM
RabbitMQ node / version:
Vhost:
Queue: lab.queue.cleanup.009.q
Owner:
Thao tác:
  Trước thao tác: Ready=..., Unacked=..., Total=..., Consumers=...
  Điều kiện: ifUnused=..., ifEmpty=...
  Lệnh/API:
  Kết quả: Success / Rejected / Error
  Purged count (nếu có):
  Sau thao tác: Ready=..., Unacked=..., Total=..., Consumers=...
  Queue còn tồn tại?: Có / Không
Bằng chứng từ UI/CLI/API:
Ảnh hưởng tới publisher/consumer:
Kết luận: PASS / FAIL
Ghi chú:
```

**Điều kiện đạt bài:** mô tả được chính xác khác biệt purge/delete, giải thích hai guards, quan sát phản hồi broker khi điều kiện không đạt, chứng minh Unacked không bị purge trực tiếp, và chỉ sử dụng queue test độc lập.

## 16. Câu hỏi tự kiểm tra

1. Purge xóa những message nào và queue có còn tồn tại không?
2. Message đã được giao nhưng chưa ACK có bị purge trực tiếp không? Nếu consumer bị đóng sau purge thì sao?
3. Hai tham số của `channel.queueDelete(queue, true, true)` nghĩa là gì?
4. `ifUnused=true` có ngăn được xóa queue đang liên tục nhận publish nhưng không có consumer không?
5. Khi delete có điều kiện bị từ chối với `406`, có thể tiếp tục dùng channel cũ không?
6. Vì sao `messages_ready=0` trong UI không đủ để kết luận queue an toàn để xóa?
7. `queuePurge` có phát message sang dead-letter exchange không?
8. Xóa queue khác gì với `basicReject(requeue=false)` ở mặt xử lý message?
9. Vì sao queue có thể xuất hiện trở lại sau khi operator đã delete thành công?
10. Với 3 Ready và 1 Unacked, sau purge theo ví dụ đơn giản còn bao nhiêu Ready/Unacked?
11. Nếu publisher gửi tiếp message sau purge, điều gì xảy ra?
12. Tại sao không nên bỏ hai guard chỉ vì lần xóa đầu tiên thất bại?
13. HTTP API nào dùng để purge và API nào dùng để delete có điều kiện?
14. Tại sao nên dùng queue lab riêng thay vì thử trên DLQ thật?
15. Trong Spring AMQP, tầng nào nên chịu trách nhiệm vòng đời của queue khi có `@RabbitListener` và RabbitAdmin?
16. Khi vận hành quorum queue trong cluster, vì sao delete không thể coi là xóa dữ liệu đệm tạm thời của một node?

**Đáp án gợi ý:** (1) Ready, queue vẫn có. (2) Không; sau khi consumer mất connection, delivery có thể requeue. (3) Chỉ xóa nếu không có consumer và queue rỗng. (4) Không; publisher không phải consumer. (5) Không, channel đã bị broker đóng. (6) Có Unacked, số liệu trễ và race với publisher/consumer. (7) Không. (8) Reject có thể kích hoạt DLX; delete phá tài nguyên queue. (9) Auto-declaration/topology owner. (10) 0 Ready, 1 Unacked. (11) Queue còn thì vẫn có thể nhận message mới. (12) Guards phát hiện trạng thái chưa an toàn. (13) DELETE `/contents` và DELETE queue với query `if-unused`/`if-empty`. (14) Tránh mất dữ liệu chưa điều tra. (15) Quy trình quản trị topology phối hợp với listener container. (16) Queue logical có replication/quorum và dữ liệu có giá trị nghiệp vụ, không phải cache riêng của một node.

## 17. Tài liệu tham khảo

- [RabbitMQ Queues](https://www.rabbitmq.com/docs/queues) — queue lifecycle, purge/delete và thuộc tính queue.
- [RabbitMQ AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — exchange, queue, binding và routing.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `Channel.queuePurge`, `queueDelete`, publisher/consumer và lifecycle channel.
- [RabbitMQ HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference) — API đọc queue, purge và delete có điều kiện.
- [RabbitMQ CLI — rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8) — `list_queues`, `purge_queue` và `delete_queue`.
- [RabbitMQ Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — Ready/Unacked, ACK, requeue và publish confirms.
- [RabbitMQ Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — các trường hợp dead-letter thực sự và cấu hình DLX.
- [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — durability, replication, leader/quorum và giới hạn delivery.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `AmqpAdmin`, RabbitAdmin, topology declaration và listener containers.

> **Ghi nhớ:** **`purge` xóa các message Ready nhưng giữ queue**; **`delete` xóa tài nguyên queue**. Hai tùy chọn **`ifUnused`** và **`ifEmpty`** là hàng rào bảo vệ khi delete, không thay thế kiểm tra dữ liệu, phối hợp publisher/consumer và quyền sở hữu topology. Nếu mục tiêu là bảo toàn hoặc xử lý message lỗi, hãy dùng drain/retry/DLX và đối soát, **không** dùng purge/delete như một cơ chế xử lý nghiệp vụ.

