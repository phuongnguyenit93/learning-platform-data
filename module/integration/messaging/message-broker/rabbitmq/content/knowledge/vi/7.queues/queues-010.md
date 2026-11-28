# Giới hạn chiều dài, dung lượng và hành vi khi queue đầy

**Chương:** Hàng đợi  
**Module:** RabbitMQ — nhắn tin bất đồng bộ, exchange/queue/binding/routing, Java và Spring AMQP; liên hệ với publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Một queue giúp tách tốc độ **publisher gửi** khỏi tốc độ **consumer xử lý**. Khi hệ thống nhận 1.000 message mỗi giây nhưng chỉ xử lý được 700 message mỗi giây, phần chưa xử lý sẽ tích lũy. Nếu không giới hạn và giám sát, queue có thể tiêu tốn rất nhiều đĩa, làm chậm xử lý hoặc đưa broker vào tình trạng thiếu tài nguyên. Nhưng đặt giới hạn mà không chọn đúng hành vi khi đầy cũng có thể làm mất **message cũ có giá trị**, từ chối **message mới**, hoặc đưa dữ liệu vào dead-letter queue mà không có ai theo dõi.

Bài học giải thích cách RabbitMQ áp dụng **`max-length`**, **`max-length-bytes`** và **`overflow`**, cách chọn **`drop-head`**, **`reject-publish`** hoặc **`reject-publish-dlx`**, và cách kết hợp giới hạn queue với publisher confirms, consumer acknowledgements, dead-lettering và kiểm soát tải.

> **Phạm vi phiên bản:** Ví dụ dựa trên RabbitMQ 4.4 và AMQP 0.9.1. Giới hạn và các lựa chọn overflow có điểm khác nhau giữa **classic queue** và **quorum queue**; đối chiếu tài liệu đúng phiên bản trước khi áp dụng cho hệ thống thật. Những ngưỡng dung lượng trong bài đều là **giả định để thực hành**, không phải ngưỡng mặc định hoặc khuyến nghị chung cho production.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt queue depth, Ready, Unacked, số message, tổng byte của message body và dung lượng đĩa thực tế.
2. Tính tốc độ tăng backlog và ước lượng thời gian queue chạm giới hạn khi producer nhanh hơn consumer.
3. Giải thích `max-length`, `max-length-bytes`, ưu tiên giá trị giới hạn khi cấu hình qua policy và queue arguments.
4. Mô tả ba hành vi `drop-head`, `reject-publish` và `reject-publish-dlx`; biết kiểu queue nào hỗ trợ.
5. Phân biệt publisher confirm ACK/NACK, mandatory return, consumer acknowledgement, dead-letter và broker resource alarms.
6. Cấu hình giới hạn bằng RabbitMQ policy, Java client và Spring AMQP; đọc lại cấu hình **có hiệu lực**.
7. Thực hiện bài lab gửi vượt giới hạn, quan sát message còn lại và xử lý publisher NACK.
8. Đề xuất giới hạn cùng cảnh báo, prefetch, retry, DLQ và chiến lược mở rộng phù hợp với yêu cầu nghiệp vụ.

## 2. Vì sao queue cần giới hạn?

Giả sử một consumer xử lý email mất trung bình 5 ms/message khi chưa tính thời gian chờ bên ngoài. Nếu tốc độ publisher tăng cao hơn mức xử lý bền vững, các message sẽ chờ trong queue.

```mermaid
flowchart LR
    P["Publisher<br/>1.200 msg/s"] --> X{"Exchange"}
    X --> Q[("Queue<br/>backlog tăng")]
    Q --> C["Consumer<br/>800 msg/s"]
    Q -.-> OBS["Quan sát Ready, Unacked,<br/>message bytes, tuổi backlog"]
    OBS --> DEC{"Đã gần ngưỡng?"}
    DEC -->|"Có"| FLOW["Giới hạn / điều tiết tải / mở rộng xử lý"]
```

Trong ví dụ:

```text
Tốc độ message đến = 1.200 message/giây
Tốc độ xử lý       =   800 message/giây
Tốc độ tăng backlog = 400 message/giây

Sau 60 giây: 400 × 60 = 24.000 message đang tích lũy (xấp xỉ)
```

Nếu không có message bị mất, không có retry và các tốc độ giữ ổn định, thời gian để backlog từ 0 chạm **10.000 message** sẽ khoảng `10.000 / 400 = 25 giây`.

Nếu kích thước body trung bình là **2 KiB**, riêng 24.000 body đã khoảng **46,9 MiB**:

```text
24.000 × 2.048 byte = 49.152.000 byte ≈ 46,9 MiB
```

**Đây không phải dung lượng đĩa broker thực tế.** Dung lượng lưu trữ còn chịu ảnh hưởng của message properties, metadata, chỉ mục, segment log, số queue nhận cùng message, replication của quorum queue và cơ chế dọn file. Giới hạn queue là một biện pháp **quản lý backlog**, không thay thế việc đo tài nguyên.

### 2.1. Queue không phải bộ đệm vô hạn

Không nên dựa vào một giả định “broker đủ RAM/đĩa để giữ mọi message”. Một đợt tăng tải kéo dài có thể làm:

- Thời gian chờ xử lý tăng vượt SLA dù API publish trả về nhanh.
- Message hết TTL trước khi consumer kịp xử lý.
- Retry tạo thêm tải và làm backlog nặng hơn.
- Disk/memory alarms kích hoạt flow control hoặc chặn publisher.
- Cluster phải ghi/nhân bản dữ liệu lớn, đặc biệt với quorum queue.
- Khôi phục sau sự cố mất lâu nếu backlog và log tích lũy quá lớn.

Thiết kế đúng cần trả lời **giữ tối đa bao nhiêu công việc, trong bao lâu, và sẽ làm gì với công việc vượt khả năng xử lý**.

### 2.2. Phân loại message trước khi chọn overflow

Một cách chọn đúng phụ thuộc giá trị message:

| Nghiệp vụ | Message cũ có còn cần thiết? | Hướng suy nghĩ |
|---|---|---|
| Cập nhật nhiệt độ mỗi 500 ms | Có thể chỉ cần trạng thái mới nhất | Có thể chấp nhận loại dữ liệu cũ theo chính sách rõ ràng |
| Sự kiện thay đổi tồn kho/đơn hàng | Thường cần giữ đầy đủ hoặc tái tạo theo log nguồn | Tránh `drop-head` âm thầm |
| Tác vụ xuất báo cáo định kỳ | Cần kiểm soát số tác vụ tồn và quyền chờ | Từ chối yêu cầu mới hoặc điều tiết enqueue |
| Notification marketing không quan trọng | Có thể được phép bỏ sau một thời gian | TTL, quota, DLQ hoặc sampling tùy sản phẩm |
| Yêu cầu thanh toán | Mất message có thể gây sai nghiệp vụ | Bắt buộc có thiết kế độ tin cậy và khả năng gửi lại an toàn |

**Không chọn `drop-head` cho sự kiện kinh doanh quan trọng** chỉ để số Ready đẹp hơn. Khi queue quá tải, cần quyết định có thể mất message nào và cách bên gửi biết kết quả.

## 3. Hiểu đúng những chỉ số của một queue

RabbitMQ thường báo ba chỉ số quan trọng:

- **Ready (`messages_ready`):** message đang chờ được giao cho consumer.
- **Unacked (`messages_unacknowledged`):** message đã được giao nhưng chưa có consumer acknowledgement.
- **Total (`messages` trong những chỉ số tổng quát):** thường bằng Ready + Unacked tại thời điểm thống kê; số liệu có thể thay đổi giữa các lần đọc.

```text
Queue: orders.work
  Ready   = 1.000
  Unacked =    50
  Total   = 1.050

Một consumer ack 10 delivery:
  Ready   = 1.000 (nếu không có hoạt động khác)
  Unacked =    40
  Total   = 1.040
```

### 3.1. Message nào được tính vào giới hạn chiều dài?

Theo tài liệu giới hạn queue của RabbitMQ 4.4:

- Với **classic queue**, `max-length` và `max-length-bytes` tính các message **Ready**.
- Với **quorum queue**, ngoài các message Ready, còn tính những message đang ở trạng thái delayed (gồm delayed retry) và message **đang chờ at-least-once dead-lettering**.
- **Delivery Unacked** do consumer đã nhận không được tính vào queue length limit ở hai loại queue này.

Ví dụ classic queue có `max-length=100`, `Ready=98`, `Unacked=40`. Tổng message chưa hoàn tất nhìn từ phía ứng dụng có thể là 138, nhưng **queue chưa vượt ngưỡng max-length chỉ vì 40 Unacked**.

```mermaid
flowchart TB
    Q["Classic queue"]
    Q --> R["Ready = 98<br/>được tính vào max-length"]
    Q --> U["Unacked = 40<br/>không tính vào max-length"]
    R --> LIM{"max-length = 100"}
    U -.-> NOTE["Cần theo dõi riêng<br/>và giới hạn bằng prefetch/concurrency"]
```

Vì vậy, **giới hạn chiều dài queue không phải giới hạn tổng số công việc đang xử lý/chưa hoàn thành của toàn hệ thống**. Nếu consumer giữ hàng nghìn delivery chưa ACK, cần điều chỉnh `basic.qos`/prefetch, số consumer và thời gian xử lý.

### 3.2. Số lượng khác với số byte

Hai queue đều có 100 message nhưng dung lượng body có thể chênh lệch lớn:

| Queue | Số message | Body trung bình | Tổng body xấp xỉ |
|---|---:|---:|---:|
| `telemetry.small` | 100 | 0,5 KiB | 50 KiB |
| `report.large` | 100 | 100 KiB | 9,77 MiB |

Vì vậy RabbitMQ cho phép giới hạn cả **số message** và **tổng số byte body**. `max-length-bytes` chỉ xét **độ dài body**, không cộng message properties, metadata, replication hoặc storage overhead. Khi quan sát, dùng `message_bytes_ready` và các metric tương ứng; không lấy dung lượng ổ đĩa chia ngược để suy ra chính xác `max-length-bytes`.

## 4. Hai loại giới hạn chính: max-length và max-length-bytes

| Khóa trong **policy** | Queue argument khi **declare** | Đơn vị | Ý nghĩa |
|---|---|---|---|
| `max-length` | `x-max-length` | Message | Số lượng message tối đa được tính vào giới hạn queue |
| `max-length-bytes` | `x-max-length-bytes` | Byte | Tổng byte body của những message được tính vào giới hạn |
| `overflow` | `x-overflow` | String | Cách broker xử lý khi chạm/vượt một trong hai giới hạn |

### 4.1. max-length: giới hạn số message

Ví dụ `max-length=3` với queue trống, không có consumer:

```text
Publish A → Ready: [A]
Publish B → Ready: [A, B]
Publish C → Ready: [A, B, C]
Publish D → queue đã đầy

Kết quả lúc D phụ thuộc overflow:
  drop-head       → [B, C, D]
  reject-publish  → [A, B, C]; D bị từ chối
```

Đây là mô hình tuần tự để giải thích. Trong tải thực, nhiều publisher/consumer đồng thời và các message in-flight có thể khiến số liệu quan sát tạm thời khác, đặc biệt với quorum queue.

### 4.2. max-length-bytes: giới hạn body bytes

Ví dụ đặt `max-length-bytes=6` (6 byte để minh họa, không phải ngưỡng thực tế):

```text
Message A: body 2 byte
Message B: body 3 byte
Message C: body 4 byte

Sau A+B: 2+3 = 5 byte
Nếu publish thêm C: 2+3+4 = 9 byte > 6 byte

drop-head: bỏ A, nếu vẫn còn 7 byte > 6 thì tiếp tục bỏ B;
           giữ C với body 4 byte.
reject-publish: giữ A+B, từ chối C.
```

Trong thực hành, sử dụng threshold hợp lý như 1 MiB hoặc 10 MiB để quan sát mà không tạo quá nhiều message. **Max byte không đồng nghĩa dung lượng đĩa**; lưu trữ trên quorum queue còn có replica và log.

### 4.3. Khi khai báo cả hai giới hạn

```json
{
  "max-length": 1000,
  "max-length-bytes": 1048576,
  "overflow": "reject-publish"
}
```

Giới hạn nào được chạm trước sẽ chi phối việc xử lý message kế tiếp.

- Nếu có 1.000 message mỗi message 100 byte: giới hạn **số lượng** có thể chạm trước.
- Nếu mới có 400 message mà mỗi body 4 KiB: tổng body khoảng 1,56 MiB, giới hạn **byte** có thể chạm trước.
- Không có một quy tắc đảm bảo “cứ đủ 1.000 message thì 1 MiB” vì message body có kích thước thay đổi.

**Lưu ý về message đơn lẻ rất lớn:** một body lớn hơn ngưỡng byte của queue cũng cần được xử lý theo overflow policy và khả năng broker; đừng giả định message sẽ luôn được nhận rồi tự cắt bớt. Đặt riêng giới hạn kích thước một message ở producer, schema/validation của consumer và cấu hình broker `max_message_size` nếu yêu cầu.

## 5. Ba chính sách xử lý khi queue đầy

Giá trị `overflow` quyết định điều gì xảy ra khi queue chạm giới hạn:

| Giá trị | Message bị ảnh hưởng | Điều publisher thường quan sát | Thích hợp khi |
|---|---|---|---|
| **`drop-head` (mặc định khi có length limit)** | Loại message **cũ nhất** ở đầu queue để có chỗ cho message mới; có thể dead-letter nếu có DLX | Publish mới có thể nhận confirm ACK; không phải tín hiệu “không mất message cũ” | Dữ liệu cũ có thể bỏ theo chính sách rõ ràng |
| **`reject-publish`** | Giữ message cũ, **từ chối publish mới** vào queue đã đầy | Với confirms, broker báo **`basic.nack`** cho publish bị từ chối | Tác vụ quan trọng, muốn producer phải giảm tốc/gửi lại an toàn |
| **`reject-publish-dlx`** | Từ chối message mới và cố gắng **dead-letter message bị từ chối** | Publisher nhận `basic.nack`; theo dõi thêm đường DLX | Trường hợp **classic queue** cần thu thập message mới bị từ chối theo cơ chế broker |

Quorum queue hỗ trợ **`drop-head`** và **`reject-publish`**, nhưng **không hỗ trợ `reject-publish-dlx`**. Nếu đang thiết kế quorum queue với yêu cầu dead-letter an toàn, xem thêm Mục 10.

### 5.1. drop-head: loại message cũ

```mermaid
flowchart LR
    P["Publish D"] --> Q[("Queue đầy<br/>A, B, C")]
    Q -->|"drop-head"| OLD["Loại A"]
    Q --> NEW[("Queue sau<br/>B, C, D")]
    OLD -.->|"DLX nếu đã cấu hình<br/>và route được"| DLQ[("Dead-letter queue")]
```

Khi `max-length=3` và không có consumer, publish `A, B, C, D` thường cho kết quả `B, C, D` còn Ready. Nếu nguồn queue có dead-letter exchange và đường binding phù hợp, message cũ bị loại vì vượt queue length có thể được dead-letter.

Điều cần phân biệt:

- **Loại do overflow** là hành động **chủ động của broker theo chính sách**, kể cả khi message đã được gửi với delivery mode persistent.
- Publisher đã nhận confirm cho `A` từ trước **không nhận thêm một tín hiệu bắt buộc** rằng `A` bị loại sau này. Confirm chỉ mô tả mốc nhận/xử lý publish tương ứng.
- Nếu DLX chưa được cấu hình, hoặc không route/ghi được tới nơi nhận phù hợp, **không mặc định rằng dữ liệu đã được lưu trong DLQ**.
- Khi có nhiều consumer/ưu tiên message, “đầu queue” tuân theo cấu trúc nội bộ và các quy tắc queue type; không suy diễn rằng bạn luôn có thể khôi phục thứ tự nghiệp vụ toàn cục.

Mô hình này hợp lý với **latest telemetry** có thể bỏ bản cũ, nhưng nguy hiểm với command thanh toán hoặc sự kiện thay đổi trạng thái cần xử lý đủ.

### 5.2. reject-publish: giữ message cũ, từ chối mới

```mermaid
flowchart LR
    P["Publish D"] --> Q[("Queue đầy<br/>A, B, C")]
    Q -->|"reject-publish"| N["Publisher nhận<br/>basic.nack nếu bật confirms"]
    Q --> KEEP[("Queue giữ<br/>A, B, C")]
```

Khi nhận NACK vì queue đầy, ứng dụng nên:

1. Xác định message và **nguyên nhân từ chối** qua confirm/metric/log theo khả năng quan sát.
2. Dừng hoặc giảm tốc gửi, dùng backoff/jitter, **không spin retry liên tục**.
3. Nếu cần bảo đảm không mất nghiệp vụ, giữ sự kiện trong **transactional outbox** hoặc kho bền trước khi publish, và chỉ đánh dấu đã gửi khi có tín hiệu xác nhận phù hợp.
4. Khi thử gửi lại cùng công việc, giữ `eventId`/idempotency key ổn định để downstream chống xử lý trùng.
5. Ghi metric NACK, queue depth, thời gian chờ và đưa ra cảnh báo.

**Một NACK không phải lệnh retry tự động của RabbitMQ cho publisher.** Publisher/cấp ứng dụng phải quyết định chính sách xử lý. NACK cũng có thể đến từ những nguyên nhân khác; không kết luận “queue đầy” nếu chưa kiểm tra cấu hình và trạng thái broker.

### 5.3. reject-publish-dlx: từ chối nhưng chuyển message sang DLX

Với **classic queue**, RabbitMQ hỗ trợ `reject-publish-dlx`: thay vì chỉ từ chối message mới, broker còn đưa message bị từ chối vào đường **dead-letter** nếu DLX được cấu hình và route được.

```mermaid
flowchart LR
    P["Publish D"] --> Q[("Classic queue đầy<br/>A, B, C")]
    Q -->|"reject-publish-dlx"| NO["Publisher nhận<br/>confirm NACK"]
    Q -.->|"Dead-letter D"| DX{"DLX"}
    DX --> PARK[("Overflow DLQ")]
```

Khả năng quan sát của publisher **vẫn là NACK**, nghĩa là publish vào queue đích đã bị từ chối. Message có thể xuất hiện ở một queue dead-letter khác theo cấu hình, nhưng ứng dụng không được tự suy rằng mọi NACK đã được lưu bền trong DLQ.

**Quorum queue không hỗ trợ giá trị overflow này**. Khi cần bảo đảm dữ liệu của công việc quan trọng, mô hình `reject-publish` + outbox/retry thường dễ kiểm soát nguồn sự kiện hơn, còn DLX của queue xử lý những delivery đã vào queue bị reject/TTL/delivery limit.

### 5.4. Một publish được route tới nhiều queue

Một message có thể đi qua fanout/topic exchange đến **nhiều queue**. Nếu một queue đã đầy với `reject-publish` nhưng queue khác còn chỗ, RabbitMQ có thể **NACK publisher vì ít nhất một queue từ chối**, trong khi những queue còn lại **vẫn nhận message**.

```mermaid
flowchart LR
    P["Publisher: event E"] --> X{"Fanout exchange"}
    X --> Q1[("Queue A: đầy<br/>reject-publish")]
    X --> Q2[("Queue B: còn chỗ")]
    Q1 -.-> N["Confirm NACK"]
    Q2 --> OK["E có thể đã được lưu ở B"]
```

**Không có rollback nguyên tử cho mọi queue đích của một lần publish.** Nếu publisher retry `E` vì NACK, queue B có thể nhận **bản thứ hai**. Đây là một lý do quan trọng để consumer hỗ trợ **idempotency**, nhất là trong mô hình fanout hoặc event-driven architecture.

Cũng không nhầm publish NACK do overflow với `basic.return` do `mandatory=true` không tìm được tuyến: một queue đã được định tuyến đến nhưng từ chối vì full là tình huống **capacity**, không phải lỗi “không có binding”.

## 6. Chọn policy thay vì hard-code giới hạn

RabbitMQ cho phép cấu hình giới hạn theo hai cách:

- **Policy:** do broker quản lý, match queue theo tên/loại, có thể thay đổi khi ứng dụng đang chạy; **khuyến nghị** cho các giá trị cần điều chỉnh như giới hạn và overflow.
- **Client x-arguments:** đặt khi khai báo queue, ví dụ `x-max-length`, `x-max-length-bytes`, `x-overflow`. Phù hợp cho một bài lab tự chứa, nhưng thay đổi có thể yêu cầu xử lý lại topology nếu queue đã tồn tại.

### 6.1. Ví dụ cấu hình một queue bằng policy

Giả sử vhost là `/`, queue tên `lab.limit.orders`:

```bash
rabbitmqctl set_policy lab-limit-orders '^lab\.limit\.orders$' \
  '{"max-length":1000,"max-length-bytes":1048576,"overflow":"reject-publish"}' \
  --apply-to queues --priority 10
```

Giải thích:

- `^lab\.limit\.orders$` là regex match **đúng tên** queue. Dấu chấm được escape để không match tên khác.
- `max-length:1000` giới hạn số message được tính vào length.
- `max-length-bytes:1048576` giới hạn body tổng **1 MiB**.
- `overflow:reject-publish` bảo vệ message đang nằm trong queue bằng cách từ chối publish mới.
- `--apply-to queues` áp dụng cho queue phù hợp; chính sách có phạm vi vhost.
- `--priority 10` giúp quyết định policy nào thắng khi có nhiều policy match; không giải quyết mọi xung đột với x-arguments hoặc operator policy.

Lệnh trên dùng quoting **Bash**. Trên Windows PowerShell 5.x, tham số JSON cần escaping khác; có thể cấu hình bằng **Management UI → Admin → Policies** với đúng các trường ở bảng trên, hoặc dùng ví dụ PowerShell trong tài liệu RabbitMQ chính thức.

Đọc lại:

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_queues -p / name arguments policy messages_ready message_bytes_ready messages_unacknowledged
```

Ngoài CLI, mở queue trong Management UI để xem **effective policy** và arguments. Nếu một queue không match regex hoặc policy bị ghi đè, chỉ nhìn tên policy có tồn tại là chưa đủ.

### 6.2. Cấu hình bằng x-arguments trong Java

Đối với queue mới, Java client AMQP 0.9.1 hỗ trợ:

```java
import com.rabbitmq.client.Channel;
import java.util.HashMap;
import java.util.Map;

public final class LimitedQueueDeclaration {
    public static void declare(Channel channel) throws Exception {
        Map<String, Object> args = new HashMap<>();
        args.put("x-max-length", 1000);
        args.put("x-max-length-bytes", 1_048_576);
        args.put("x-overflow", "reject-publish");

        channel.queueDeclare(
                "lab.limit.orders", true, false, false, args);
    }
}
```

**Không khai báo thêm cùng một queue trong ứng dụng khác với arguments khác biệt** rồi hy vọng policy làm chúng “tự đồng bộ”. Thay đổi x-arguments có thể gây `406 PRECONDITION_FAILED` và đóng channel vì thuộc tính queue không tương đương. Trong production, ưu tiên dùng policy cho thông số có thể thay đổi, và đặt queue arguments cố định chỉ khi thực sự cần.

### 6.3. Giá trị nào có hiệu lực khi cấu hình trùng?

RabbitMQ có **regular policy**, **operator policy** và **client arguments**. Với giới hạn `max-length`/`max-length-bytes`, khi cùng key được định nghĩa ở nhiều nguồn, tài liệu Queue Length Limit mô tả **giá trị nhỏ hơn** giữa policy và arguments được dùng; operator policy có thể áp thêm mức bảo vệ chặt hơn.

Ví dụ:

| Cấu hình | Kết quả minh họa |
|---|---|
| Policy `max-length=1000`, argument `x-max-length=200` | **200** |
| Policy `max-length=1000`, argument `x-max-length=2000` | **1000** |
| Policy `max-length=1000`, operator policy giới hạn `500` | **500** (nếu không có giới hạn thấp hơn) |
| Chỉ policy `max-length=1000`, không có argument | **1000** |

**Không áp quy tắc “giá trị nhỏ nhất” cho mọi loại argument**. Với `overflow` (chuỗi), cơ chế ưu tiên phụ thuộc nguồn cấu hình và queue type: operator policy có thể định hướng hành vi, và quorum queue có quy tắc ưu tiên riêng cho `x-overflow`. Để tránh nhập nhằng, chỉ cấu hình overflow ở **một nơi đã thống nhất**, rồi kiểm tra effective policy/arguments trực tiếp.

### 6.4. Operator policy dùng khi nào?

**Operator policy** là biện pháp bảo vệ tài nguyên ở cấp vận hành. Ví dụ đội platform đặt trần một số queue để ứng dụng không thể tạo backlog quá lớn bằng x-arguments. Điều này hữu ích khi nhiều đội triển khai chung broker.

Tuy nhiên, **operator policy không giải quyết mục tiêu nghiệp vụ**. Nếu application yêu cầu không mất message, người phát triển phải biết giới hạn để thiết kế retry, idempotency, backpressure và phản hồi khi broker từ chối. Cấu hình bảo vệ broker mà không thông báo tới bên gửi có thể biến lỗi vận hành thành lỗi mất dữ liệu.

## 7. Ba câu hỏi phải đặt trước khi chọn hành vi overflow

### 7.1. Message nào được phép bỏ?

Nếu dữ liệu là **snapshot trạng thái mới nhất**, bỏ message cũ có thể phù hợp khi có cơ chế cập nhật sau. Nếu mỗi message là một **lệnh nghiệp vụ không thể tái tạo**, nên tránh drop-head.

### 7.2. Ai chịu trách nhiệm khi message mới bị từ chối?

Với `reject-publish`, publisher cần nhận **negative confirm** và giữ lại sự kiện để thử lại theo chính sách. Nếu hệ thống HTTP đã trả “đã nhận thành công” trước khi sự kiện được lưu bền ở đâu đó, có nguy cơ mất yêu cầu.

**Transactional outbox** là một giải pháp cho sự kiện quan trọng: lưu bản ghi nghiệp vụ và outbox trong cùng giao dịch DB, publish qua relay nền, chỉ đánh dấu đã gửi khi xác minh kết quả publish. Outbox và consumer idempotency phải đi cùng nhau khi cần at-least-once.

### 7.3. Giới hạn có thể gây ảnh hưởng dây chuyền không?

Trong kiến trúc fanout, một queue đầy có thể tạo NACK publisher dù các queue khác đã nhận. Trong luồng retry/DLQ, queue retry hoặc DLQ cũng có giới hạn; khi chúng đầy, hệ thống có thể mất đường xử lý lỗi. Vì thế phải thiết kế **giới hạn cho toàn chuỗi queue**, không chỉ queue đầu tiên.

## 8. Lab thực hành: so sánh drop-head và reject-publish

**Yêu cầu:** RabbitMQ AMQP 0.9.1 chạy trong một môi trường **lab riêng**, Java/JDK phù hợp, và quyền khai báo queue. Không chạy các thử nghiệm xóa/thay policy trên queue nghiệp vụ thật. Mọi ví dụ ở đây giả định queue classic và **không có consumer** khi quan sát Ready.

### 8.1. Chuẩn bị RabbitMQ

Nếu chưa có RabbitMQ lab, có thể chạy image có Management UI trên máy riêng:

```bash
docker run -d --name rabbitmq-queue-limit-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Kiểm tra:

```bash
docker exec rabbitmq-queue-limit-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-queue-limit-lab rabbitmq-diagnostics -q server_version
```

Management UI: `http://127.0.0.1:15672` với `labuser`/`labpass`.

Nếu các cổng đã có dịch vụ khác, thay **host port** và cập nhật client. Ví dụ dùng password mặc định đơn giản chỉ phù hợp máy lab cô lập; production cần secret, phân quyền tối thiểu và TLS khi thích hợp.

### 8.2. Khai báo hai queue và policy

Tạo hai queue **classic**, **durable**, không có consumer:

- `lab.limit.drop`
- `lab.limit.reject`

Trong Management UI có thể tạo bằng giao diện Queues and Streams, hoặc code Java ở Mục 8.3 sẽ tạo khi chạy. **Không đặt các x-arguments giới hạn trên queue trong ví dụ này**, vì ta muốn học chính sách qua policy.

Tạo policy qua CLI trong container. Để tránh trục trặc trích dẫn JSON khi gọi `docker exec` từ nhiều loại shell, có thể nhập các lệnh bằng **shell ở trong container** hoặc tạo policy trực tiếp bằng Management UI. Cú pháp gốc trên Linux/Bash:

```bash
rabbitmqctl set_policy lab-limit-drop '^lab\.limit\.drop$' \
  '{"max-length":3,"overflow":"drop-head"}' \
  --apply-to queues --priority 10

rabbitmqctl set_policy lab-limit-reject '^lab\.limit\.reject$' \
  '{"max-length":3,"overflow":"reject-publish"}' \
  --apply-to queues --priority 10
```

Hai policy có tên và regex riêng, nên không giao nhau. Kiểm tra trên UI hoặc:

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_queues -p / name policy arguments messages_ready
```

### 8.3. Java publisher có confirm cho từng message

Với Maven dự án Java thuần:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Chương trình sau publish bốn message vào từng queue bằng **default exchange**. Khi không có consumer, queue sẽ giữ message Ready để so sánh. Mỗi lần publish đều chờ publisher confirm để phát hiện NACK thay vì chỉ tin `basicPublish(...)` không ném lỗi.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public final class QueueLimitOverflowLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        try (Connection connection =
                     factory.newConnection("queue-limit-lab");
             Channel channel = connection.createChannel()) {

            // Lab dùng policy: không cố định max-length trong arguments.
            channel.queueDeclare("lab.limit.drop",
                    true, false, false, null);
            channel.queueDeclare("lab.limit.reject",
                    true, false, false, null);

            channel.confirmSelect();

            sendFour(channel, "lab.limit.drop");
            sendFour(channel, "lab.limit.reject");
        }
    }

    private static void sendFour(Channel channel, String queue)
            throws Exception {
        for (int i = 1; i <= 4; i++) {
            String body = queue + "/message-" + i;

            channel.basicPublish(
                    "", queue,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body.getBytes(StandardCharsets.UTF_8));

            try {
                channel.waitForConfirmsOrDie(5000);
                System.out.println("CONFIRMED: " + body);
            } catch (Exception notConfirmed) {
                // Không suy từ NACK/timeout rằng broker chắc chắn
                // chưa nhận message ở mọi trường hợp.
                System.out.println("NOT CONFIRMED: " + body
                        + " - " + notConfirmed.getClass().getSimpleName());
            }
        }
    }
}
```

**Quan trọng khi chạy lại:** dùng **lab/vhost mới hoặc queue trống** để đối chiếu chính xác bốn message. Nếu các queue còn message Ready từ lần trước, phép đo sẽ khác. Không purge queue của người khác. Với publisher gửi đồng thời trên nhiều channel, kết quả có thể không khớp thứ tự đơn giản của ví dụ.

**Điểm giản lược của code:** `waitForConfirmsOrDie` chỉ cho biết trạng thái confirm/nack/timeout ở phạm vi channel; nhánh catch đang **quan sát** chứ chưa lưu lại message chưa confirm. Ứng dụng production phải phân loại lỗi, giữ bản ghi nguồn, retry có backoff và idempotency. Không dùng một message body có PII trong câu lệnh/log minh họa.

### 8.4. Kết quả dự kiến

| Queue | Limit | Overflow | Các publish được confirm | Message Ready sau bài thử |
|---|---:|---|---|---|
| `lab.limit.drop` | 3 | `drop-head` | Thường cả 4 nhận confirm ACK | `message-2`, `message-3`, `message-4` |
| `lab.limit.reject` | 3 | `reject-publish` | 3 đầu ACK; publish thứ 4 nhận NACK | `message-1`, `message-2`, `message-3` |

Lưu ý `drop-head` giữ ba message **gần đây nhất**, còn `reject-publish` giữ ba message **đã vào queue trước**. Đây là điểm phân biệt quan trọng nhất của hai hành vi.

Đọc lại:

```bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged message_bytes_ready policy arguments
```

Nếu queue bị consumer đọc trong lúc thử, Ready có thể giảm. Nếu policy không được apply, cả bốn message có thể ở queue. Nếu có queue arguments xung đột, phải kiểm tra giá trị có hiệu lực trước khi kết luận.

### 8.5. Thử dead-letter khi vượt giới hạn

**Thực hành nâng cao riêng cho classic queue:**

1. Tạo direct exchange `lab.limit.dlx` và durable queue `lab.limit.overflow.dlq`.
2. Bind queue DLQ vào exchange `lab.limit.dlx` với key `overflow`.
3. Với một queue nguồn classic **riêng** như `lab.limit.reject.dlx`, cấu hình policy:
   - `max-length = 3`
   - `overflow = reject-publish-dlx`
   - `dead-letter-exchange = lab.limit.dlx`
   - `dead-letter-routing-key = overflow`
4. Không chạy consumer, publish bốn message với confirms.
5. Kiểm tra queue nguồn giữ ba message đầu và queue DLQ nhận message thứ tư nếu DLX/binding hoạt động; publisher vẫn quan sát NACK cho publish bị từ chối.

Ví dụ policy (chỉ chạy trong lab):

```bash
rabbitmqctl set_policy lab-limit-overflow-dlx '^lab\.limit\.reject\.dlx$' \
  '{"max-length":3,"overflow":"reject-publish-dlx","dead-letter-exchange":"lab.limit.dlx","dead-letter-routing-key":"overflow"}' \
  --apply-to classic_queues --priority 10
```

Ở đây, `--apply-to classic_queues` cố ý giới hạn phạm vi vì quorum queue **không hỗ trợ `reject-publish-dlx`**. Kết quả dead-letter phụ thuộc queue DLQ, topology và tình trạng tài nguyên; **không mặc định mọi message sẽ luôn tới DLQ trong mọi loại lỗi**.

### 8.6. So sánh hành vi với một message đã giao nhưng chưa ACK

Thí nghiệm riêng trên queue mới:

1. Đặt `max-length=3`, publish ba message.
2. Chạy một consumer manual acknowledgement, gọi nhận một message nhưng **chưa ACK**.
3. Quan sát Ready giảm, Unacked tăng.
4. Publish thêm một message và xem Ready/Unacked.
5. Tắt consumer trước ACK rồi quan sát redelivery/requeue.

**Kết luận:** Unacked không được tính trực tiếp trong giới hạn queue length. Tùy thời điểm redelivery, queue có thể có thêm message quay lại; cần quan sát Ready, Unacked, số ACK và trạng thái consumer. **Không dùng max-length làm giới hạn số delivery đang được xử lý**.

## 9. Ví dụ tích hợp Spring AMQP

Với Spring, `RabbitTemplate` publish và `@RabbitListener` consume; khai báo queue có thể quản lý qua bean `Queue`/`RabbitAdmin`. Ví dụ dưới giữ giới hạn ở **broker policy** để có thể điều chỉnh mà không cần thay Java.

### 9.1. Khai báo queue theo tên

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QueueCapacityConfig {

    @Bean
    Queue boundedOrderQueue() {
        // Giới hạn length/overflow do RabbitMQ policy quyết định.
        return QueueBuilder.durable("orders.work").build();
    }
}
```

Đội vận hành có thể áp policy lên `^orders\.work$`. Không khai báo `x-max-length` trong Java nếu muốn thay đổi limit động qua policy, tránh cấu hình chồng lấn.

**Lưu ý version:** dependency AMQP 0.9.1 phải phù hợp Spring Boot. Dòng Boot 3.x thường dùng `spring-boot-starter-amqp`; với Boot 4.2, starter dành cho Spring Rabbit AMQP 0.9.1 là `spring-boot-starter-rabbitmq`. Dùng parent/BOM tương ứng để quản lý version.

### 9.2. Cấu hình gửi có publisher confirm

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Nạp password qua biến môi trường SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

- `publisher-confirm-type: correlated` cho phép nhận phản hồi publish ACK/NACK theo correlation.
- `publisher-returns` và `mandatory` giúp phát hiện **unroutable** cuối cùng; **không thay cho confirm NACK vì queue đầy**.
- `prefetch` và `concurrency` giới hạn số delivery/in-flight ở consumer; chúng **không tăng `max-length`**.
- Password chỉ nên lấy từ secret/environment; không commit credentials production.

### 9.3. Publisher nhận negative confirm

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class OrderWorkPublisher {
    private final RabbitTemplate template;

    public OrderWorkPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData enqueue(String payload) {
        String id = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(id);

        template.convertAndSend(
                "", "orders.work", payload, correlation);

        // CorrelationData cho phép caller theo dõi confirm bất đồng bộ;
        // ví dụ không có nghĩa đã lưu bền hoặc xử lý nghiệp vụ xong.
        return correlation;
    }
}
```

Cần xử lý kết quả `CorrelationData`/`ConfirmCallback` tương ứng với version Spring AMQP đang dùng; trong ứng dụng thực tế, liên kết confirm với **outbox event ID** để cập nhật trạng thái và retry những bản ghi chưa gửi. Nếu dùng `ConfirmCallback`, cấu hình tập trung trên `RabbitTemplate` thay vì nhiều component ghi đè callback nhau.

Với queue đầy và overflow `reject-publish`, RabbitMQ trả **publisher confirm NACK** cho message bị từ chối; xử lý NACK theo chính sách retry/backoff. Nếu một message đã route tới nhiều queue và chỉ một queue từ chối, những queue khác có thể đã giữ bản copy; consumer phải idempotent.

### 9.4. Consumer giới hạn số delivery đang xử lý

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorkConsumer {
    private final OrderService orderService;

    public OrderWorkConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.work")
    public void onOrderWork(String payload) {
        orderService.processOnce(payload);
        // Listener thành công: container AUTO ack theo cấu hình tương ứng.
        // Logic processOnce phải ghi dữ liệu và chống xử lý lặp.
    }
}
```

`OrderService` và `processOnce(...)` là phần nghiệp vụ do ứng dụng triển khai. Listener ví dụ cho thấy mối quan hệ giữa **độ đồng thời**, **prefetch**, **thời gian xử lý** và **backlog**, không phải một hệ thống retry hoàn chỉnh. Khi listener lỗi, hành vi requeue/DLQ còn phụ thuộc cấu hình error handler và container.

## 10. Khác biệt khi dùng quorum queue

Quorum queue được thiết kế để lưu/nhân bản dữ liệu bền vững theo cơ chế đồng thuận Raft. Quorum queue vẫn có các key `max-length`, `max-length-bytes` và overflow, nhưng phải lưu ý:

| Khía cạnh | Classic queue | Quorum queue |
|---|---|---|
| `max-length` | Có | Có |
| `max-length-bytes` | Có | Có |
| `drop-head` | Có | Có |
| `reject-publish` | Có | Có |
| `reject-publish-dlx` | **Có** | **Không hỗ trợ** |
| Message tính vào length | Ready | Ready **và** delayed message/at-least-once DLX pending theo quy tắc quorum |
| Unacked từ consumer | Không tính | Không tính |
| Độ chính xác khi chạm `reject-publish` | Cần xét concurrency/routing | **Có thể vượt ngưỡng tạm thời** do message in-flight, không là hard cap tuyệt đối |
| At-least-once dead-lettering | Không theo mô hình quorum | Có khi cấu hình đúng, cần `reject-publish` |

### 10.1. Vì sao reject-publish có thể vượt ngưỡng trên quorum queue?

Quorum queue phải thông báo tới các publishing channel rằng queue đã chạm ngưỡng. Trong thời gian thông báo, message có thể đang bay trên mạng hoặc được xử lý đồng thời; số lượng thực tế có thể vượt `max-length` một ít trước khi mọi publisher nhận phản hồi.

**Không dùng `max-length=1000` làm lời hứa toán học rằng quorum queue không bao giờ có 1001 message.** Nếu yêu cầu chính xác tuyệt đối về quota, cần thêm cơ chế giới hạn ở đầu vào ứng dụng hoặc kiểm soát tài nguyên ở tầng nghiệp vụ.

### 10.2. At-least-once dead-lettering và overflow

Với quorum queue, RabbitMQ hỗ trợ chế độ **at-least-once dead-lettering** khi được cấu hình đúng. Một điều kiện quan trọng là **`overflow=reject-publish`**; `drop-head` không tương thích với bảo đảm đó và có thể khiến dead-letter strategy giảm về at-most-once.

Khi ở chế độ at-least-once, message đang chờ chuyển sang DLX/queue đích an toàn có thể vẫn được giữ ở source quorum queue và **tính vào giới hạn queue**. Nếu DLX không tồn tại, không route được hoặc queue đích không confirm, message pending có thể tích lũy và khiến source **từ chối publish mới**.

```mermaid
flowchart LR
    P["Publisher"] --> Q[("Quorum queue nguồn")]
    Q -->|"Cần dead-letter"| DLX{"DLX"}
    DLX --> DEST[("DLQ đích")]
    DEST -.->|"Chưa confirm/không sẵn sàng"| HOLD["Source vẫn giữ message pending<br/>và tính vào queue limit"]
    HOLD -.-> REJECT["Có thể chạm max-length<br/>→ reject-publish"]
```

Đây là một **đánh đổi có chủ ý** giữa độ an toàn dữ liệu và khả năng nhận thêm tải. Đừng đổi từ `reject-publish` sang `drop-head` trên source quorum queue đang có pending at-least-once dead-lettering nếu chưa đánh giá khả năng mất message pending.

**Cần phân biệt:** `reject-publish-dlx` là một overflow mode của classic queue; **at-least-once dead-lettering** là cơ chế an toàn chuyển message dead-letter của quorum queue. Chúng không phải hai tên gọi của cùng một tính năng.

### 10.3. Chọn quorum hay classic vì tiêu chí nào?

Không chọn quorum chỉ vì muốn giới hạn queue. Cả hai đều hỗ trợ length limits cơ bản. Quorum phù hợp khi message có yêu cầu độ bền/replication cao và chấp nhận chi phí lưu trữ, network, khả năng chờ quorum; classic có thể phù hợp cho lab đơn giản, workload không cần replication hoặc đặc tính đặc thù.

Một **single-node lab** chưa chứng minh tính sẵn sàng cao của quorum queue. Để kiểm thử khả năng chịu lỗi node, cần cluster nhiều node, cấu hình thành viên và bài test node failure đúng quy trình.

## 11. Giới hạn queue khác gì TTL, max_message_size và disk alarms?

Những cơ chế này **không thay thế nhau**:

| Cơ chế | Giới hạn cái gì? | Khi nào ảnh hưởng? |
|---|---|---|
| **`max-length`** | Số message được tính vào độ dài queue | Khi queue backlog đạt ngưỡng |
| **`max-length-bytes`** | Tổng byte **body** của message được tính vào queue | Khi backlog body lớn |
| **Message TTL (`message-ttl` hoặc `expiration`)** | Thời gian message được phép tồn tại/chờ trong queue theo semantics tương ứng | Khi message hết hạn; có thể dead-letter nếu cấu hình |
| **Queue TTL (`expires`)** | Thời gian queue không được dùng theo quy tắc broker trước khi tự xóa | Không phải giới hạn message |
| **`max_message_size` của broker** | Kích thước **một** message được phép publish | Message quá lớn có thể bị từ chối trước khi vào queue |
| **`prefetch`** | Delivery chưa ACK được giao cho consumer | Giới hạn in-flight đến consumer |
| **Disk/memory alarms** | Tài nguyên broker/node | Có thể chặn hoặc điều tiết publisher toàn cục, không chỉ một queue |
| **Application rate limit / admission control** | Tốc độ yêu cầu hoặc số job được nhận | Chặn/quản lý tải trước khi tới broker |

Ví dụ message tồn 3 giờ nhưng TTL chỉ 30 phút: có thể hết hạn trước khi queue chạm length limit. Ngược lại, queue có `max-length=100` nhưng mỗi message có body 10 MiB vẫn rất lớn nếu không có giới hạn byte.

### 11.1. Backpressure không xuất hiện chỉ vì đã đặt max-length

Nếu overflow là `drop-head`, publisher có thể vẫn nhận confirm ACK và tiếp tục gửi, trong khi message cũ bị loại. Hệ thống **không tự giảm tốc**.

Nếu overflow là `reject-publish`, publisher có tín hiệu NACK, nhưng cần **code xử lý NACK** mới có hiệu quả điều tiết. Nếu publisher bỏ qua NACK, đây có thể trở thành sự cố mất công việc.

Disk/memory flow control của broker là cơ chế bảo vệ rộng hơn, có thể làm chậm nhiều publisher. Không nhầm hiện tượng “connection blocked” với NACK do một queue đầy.

### 11.2. Giới hạn body không là ngân sách disk

Một message đi vào ba queue có thể tiêu tốn dung lượng ở **ba queue khác nhau**, và quorum queue còn nhân bản log giữa các node. Queue bị giới hạn 1 MiB body không đồng nghĩa đĩa dành cho queue chỉ tối đa 1 MiB. Metrics cần theo dõi thêm disk usage, WAL/segment, bộ nhớ, replication overhead và số message unacked/delayed.

## 12. Quan sát và cảnh báo

Một hệ thống cần tối thiểu:

| Metric/tín hiệu | Câu hỏi cần trả lời |
|---|---|
| `messages_ready` | Backlog đang chờ xử lý có tăng không? |
| `messages_unacknowledged` | Consumer có giữ quá nhiều delivery/chưa ACK không? |
| `message_bytes_ready` | Body backlog đã gần giới hạn byte chưa? |
| `publish rate` và `ack/deliver rate` | Tốc độ vào có vượt tốc độ xử lý lâu dài không? |
| `publisher confirm nack/timeout rate` | Publisher có bị từ chối hoặc mất kết quả publish không? |
| `dead-letter rate`, DLQ Ready, DLQ age | Có message bị loại/chuyển lỗi không? |
| `queue policy/arguments` | Giới hạn có thực sự áp đúng queue và đúng loại queue không? |
| `disk_free, memory alarm, connection flow` | Broker có bị tải tài nguyên chung không? |
| `consumer count, processing latency, prefetch` | Consumer có đủ năng lực, bị kẹt downstream hay đang nhận quá nhiều? |
| **Oldest message age / end-to-end latency** | Công việc có vượt SLA, dù queue depth chưa lớn không? |

Để quan sát một queue:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged message_bytes_ready \
  consumers arguments policy
```

Nếu RabbitMQ chạy trong container:

```bash
docker exec rabbitmq-queue-limit-lab \
  rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged message_bytes_ready \
  consumers arguments policy
```

Các lệnh dùng cú pháp tiếp dòng Bash; trong PowerShell nên viết trên một dòng. Đối chiếu CLI với Management UI hoặc metric exporter. Vì số liệu thay đổi theo thời gian, **đừng suy luận một publish đã biến mất chỉ từ một snapshot Ready**: consumer có thể đã nhận/ACK hoặc message có thể đã bị TTL/DLX/overflow xử lý.

### 12.1. Ví dụ quy tắc cảnh báo

Giả sử chính sách nghiệp vụ chấp nhận backlog tối đa 10.000 Ready và thời gian chờ dưới 2 phút. Một bộ cảnh báo **minh họa**:

- **Warning:** Ready đạt 70–80% ngưỡng trong vài phút, hoặc độ tuổi message tăng liên tục.
- **Critical:** Ready tiến gần ngưỡng tối đa, NACK tăng, hoặc thời gian chờ vượt SLA.
- **Incident:** DLQ tăng nhanh, publisher retries không thành công, disk alarm, hoặc consumer mất kết nối.
- **Recovery:** Ready và tuổi message giảm, publisher confirms ổn định, không còn lỗi overflow mới.

Ngưỡng cuối cùng phải dựa trên payload thực, throughput, khả năng recovery và SLO của sản phẩm. Một queue có 1.000 Ready nhưng mỗi message xử lý 10 giây có thể tệ hơn queue 10.000 Ready với mỗi message xử lý 1 ms.

## 13. Thiết kế capacity và vận hành cụm

### 13.1. Ước lượng backlog và thời gian chạm giới hạn

Ký hiệu:

- `λ_in`: tốc độ vào (message/giây).
- `λ_out`: tốc độ xử lý/ACK bền vững (message/giây).
- `B_0`: backlog Ready ban đầu.
- `L`: giới hạn số message theo policy.

Nếu tốc độ ổn định, không retry/TTL/drop, và `λ_in > λ_out`:

```text
Backlog sau t giây ≈ B0 + (λ_in - λ_out) × t

Thời gian gần đúng chạm L:
t_full ≈ (L - B0) / (λ_in - λ_out)
```

Ví dụ `B0=2.000`, `L=10.000`, `λ_in=900/s` và `λ_out=500/s`:

```text
Tốc độ tăng = 400/s
Khoảng trống = 8.000 message
t_full ≈ 8.000 / 400 = 20 giây
```

**Đây là phép tính planning**, không phải công thức mô tả chính xác từng publish do message in-flight, unacked, delayed retry, bytes limit, quorum overshoot và tốc độ động. Khi planning, cần đặt safety margin.

Nếu tốc độ publish giảm xuống 200/s trong khi consumer tiếp tục xử lý 500/s, backlog giảm ròng khoảng 300/s. Thời gian drain backlog `B` xấp xỉ `B/300`, nhưng những message mới, retry và DLQ có thể làm thay đổi kết quả.

### 13.2. Thứ tự các giải pháp khi queue thường xuyên đầy

1. **Xác định bottleneck:** consumer đang lỗi, chậm vì DB/HTTP, thiếu CPU hay bị prefetch/lock?
2. **Kiểm tra lỗi phát:** publisher sai vòng lặp, burst hợp lệ, retry storm, thiếu rate limit?
3. **Giữ dữ liệu quan trọng:** outbox/publisher confirm/idempotency trước khi thay overflow.
4. **Điều tiết nguồn:** bounded ingress, queue admission, rate limit, backoff/jitter và circuit breaker phù hợp.
5. **Tăng năng lực tiêu thụ:** thêm consumer khi downstream có thể chịu tải; điều chỉnh prefetch theo phép đo.
6. **Điều chỉnh giới hạn:** đặt max-length và max-length-bytes dựa trên mức backlog chịu được, không dùng tăng limit để che giấu consumer lỗi kéo dài.
7. **Giám sát DLQ và replay:** không để queue lỗi tiếp tục đầy và gây vòng lặp hoặc mất bằng chứng.

### 13.3. Cluster và quorum

Trong cluster:

- Quorum queue dùng replication nên backlog lớn ảnh hưởng nhiều node hơn.
- Thêm node không tự động khiến **một queue cụ thể** tăng throughput tuyến tính; thiết kế consumer/queue partition và workload mới quyết định.
- Disk alarms, flow control và limit của một queue có thể tạo hiệu ứng tới nhiều producer.
- Rolling upgrade, thay policy và thay loại queue phải theo tài liệu hỗ trợ; không suy rằng có thể biến classic queue thành quorum queue bằng cách đổi policy.

**Không xoá queue hoặc volume để giải quyết backlog production** khi chưa có quy trình mất dữ liệu/backup rõ ràng.

## 14. Các lỗi cấu hình và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
|---|---|---|
| Queue vẫn có hơn ngưỡng Ready dự kiến | Policy chưa match, đang đọc sai queue/vhost, quota quorum có độ trễ/overshoot | Đọc effective policy/arguments, queue type, số Ready |
| Nhiều message bị mất dù confirm ACK | Overflow `drop-head` loại message cũ sau mốc confirm; hoặc TTL/logic consumer | Kiểm tra overflow, DLQ, delivery rates, audit nghiệp vụ |
| Publisher nhận NACK khi queue đầy | `reject-publish` hoặc `reject-publish-dlx` đã hoạt động | Đọc policy, depth, broker logs và confirms |
| Publisher nhận NACK nhưng một consumer vẫn xử lý event | Message route tới **nhiều queue**, chỉ một queue từ chối | Kiểm tra binding graph và idempotency |
| Bật `reject-publish-dlx` trên quorum không hoạt động | Overflow này không được quorum hỗ trợ | Kiểm tra queue type; chuyển sang `reject-publish` và thiết kế retry/DLX phù hợp |
| Đổi policy mà hành vi không như kỳ vọng | Trùng x-arguments/operator policy hoặc queue không match | Inspect arguments, policy, operator policy và effective values |
| Cập nhật `x-max-length` gây `PRECONDITION_FAILED` | Queue đã tồn tại với arguments không tương đương | Giữ topology, đổi bằng policy hoặc migration có kiểm soát |
| Queue Ready thấp nhưng Unacked rất cao | Consumer giữ delivery chưa ack; length limit không tính Unacked | Kiểm tra prefetch, consumer count, processing time |
| DLQ không nhận message overflow | DLX/binding sai, không đủ quyền hoặc đích lỗi/đầy | Kiểm tra DLX, routing key, source/target queue và logs |
| Broker blocked dù từng queue chưa đầy | Disk/memory alarms hoặc flow control cấp node/connection | Kiểm tra tài nguyên, alarm, tốc độ vào/ra |
| Quorum source bị đầy vì DLX đích không sẵn sàng | Pending at-least-once dead-lettered messages vẫn tính vào limit | Kiểm tra cấu hình strategy, DLX target confirms và pending |
| Dùng `max-length-bytes=1048576` nhưng disk vượt 1 MiB | Limit chỉ tính body, không tính metadata, replica, segment | Đo actual disk/queue storage và replication |

### 14.1. Phân biệt “reject” của publisher và “reject” của consumer

- `reject-publish`: **queue từ chối bản publish mới** vì overflow; publisher nhận confirm NACK nếu đang dùng confirms.
- `basic.reject`/`basic.nack(requeue=false)`: **consumer từ chối một delivery đã nhận**, có thể dẫn tới dead-letter theo queue policy.

Tên gần nhau nhưng **giai đoạn khác nhau**. Không nên gọi `basic.reject` trên consumer để “báo publisher rằng queue đầy”; publisher đã nhận thông tin qua confirms và đường telemetry riêng.

### 14.2. Không nhầm với mandatory returns

`mandatory=true` dùng để yêu cầu trả message khi **không có queue đích sau định tuyến**. Nếu một queue được route đến nhưng đã đầy và từ chối bằng overflow, cần quan sát **confirm NACK**. Đừng coi việc không có `basic.return` là bằng chứng mọi queue đã nhận thành công.

## 15. Bài tập thực hành cuối bài

### Bài tập 1 — Chọn overflow theo nghiệp vụ

Với mỗi loại message, hãy chọn overflow, nguồn dữ liệu cần giữ và cách xử lý khi đầy:

| Tình huống | Gợi ý hướng thiết kế |
|---|---|
| Snapshot cảm biến phát 20 lần/giây, chỉ cần giá trị mới nhất | `drop-head` có thể phù hợp nếu định nghĩa rõ khả năng bỏ message cũ |
| Mỗi message là lệnh trừ tiền/giữ hàng | `reject-publish` + publisher confirm + outbox/idempotency, không bỏ message cũ âm thầm |
| Log debug khối lượng lớn, ít quan trọng | Giới hạn theo bytes/TTL, sampling và chính sách bỏ dữ liệu được công bố |
| Message sai cấu trúc cần điều tra | DLQ/quarantine có quota và quy trình triage; không dùng overflow như bộ xử lý lỗi schema |
| Quorum queue có at-least-once DLX | Dùng `reject-publish`, giám sát pending dead-letters và DLX đích |

### Bài tập 2 — Dự đoán khi giới hạn được chạm

Một classic queue không có consumer, `max-length=3`; publish `A, B, C, D, E`.

1. Với `drop-head`, queue cuối cùng còn những message nào? Publisher confirm có tự nói message cũ đã mất không?
2. Với `reject-publish`, queue cuối cùng còn những message nào? Publisher xử lý D/E ra sao?
3. Với `reject-publish-dlx` và DLX hợp lệ, queue nguồn và DLQ cuối cùng dự kiến chứa gì?
4. Nếu exchange fanout đưa D đến hai queue, trong đó chỉ một queue đầy với reject-publish, publisher có thể nhận NACK mà queue còn lại đã giữ D hay không?
5. Nếu consumer giữ hai message Unacked, chúng có tính vào classic max-length không?

**Gợi ý:** `drop-head` giữ ba message mới nhất; `reject-publish` giữ ba message được nhận đầu tiên; `reject-publish-dlx` chỉ có ở classic queue và cần quan sát DLX riêng.

### Bài tập 3 — Đặt ngưỡng dung lượng

Một queue nhận 600 message/s, consumer xử lý 450 message/s, mỗi body trung bình 1 KiB. Tính:

1. Tốc độ tăng backlog.
2. Số message và byte body tích lũy sau 2 phút.
3. Thời gian gần đúng để chạm `max-length=9000` khi bắt đầu từ queue trống.
4. Nếu đặt `max-length-bytes=4 MiB` song song, giới hạn nào có thể chạm trước với giả định body cố định 1 KiB?
5. Bạn sẽ cảnh báo ở ngưỡng nào để có thời gian giảm tốc trước khi publisher nhận NACK?

**Đáp án kiểm tra gần đúng:** tăng `150 message/s`; sau 120 giây tăng `18.000 message`, body `17,58 MiB`; chạm 9.000 message khoảng `60 giây`. Giới hạn 4 MiB body tương ứng khoảng `4096 message × 1 KiB`, nên có thể chạm trước khoảng `27,3 giây`. Kết quả thực tế phải đo vì payload biến thiên, consumer có in-flight và limit có tính theo loại queue.

### Bài tập 4 — Kịch bản lỗi production

Trong 10 phút, số Ready tăng từ 1.000 lên 80.000; NACK bắt đầu xuất hiện, trong khi một DLQ cũng gần đầy.

Hãy lập kế hoạch gồm:

1. Xác định có bao nhiêu consumer hoạt động, thời gian xử lý, DB pool và lỗi downstream.
2. Kiểm tra nguồn publish/retry có thay đổi sau release không.
3. Đọc effective limit, queue type, overflow và các policy/operator policy đang áp dụng.
4. Ngăn retry storm nhưng giữ khả năng xử lý lại dữ liệu cần thiết.
5. Duy trì khả năng quan sát, triage DLQ và thông báo trạng thái nghiệp vụ.
6. Đo backlog giảm và thời gian xử lý trở lại SLA.

Đừng “xử lý nhanh” bằng cách chuyển một queue giao dịch sang `drop-head` mà chưa đánh giá hậu quả.

## 16. Checklist áp dụng trong hệ thống thật

- [ ] Phân loại message nào được phép bỏ và message nào bắt buộc giữ/gửi lại.
- [ ] Đo tốc độ publish, ack, backlog Ready/Unacked và body bytes.
- [ ] Chọn `max-length` và `max-length-bytes` dựa trên khả năng xử lý và ngân sách lưu trữ.
- [ ] Chọn `overflow` phù hợp nghiệp vụ và **queue type** (classic/quorum).
- [ ] Dùng policy cho các giới hạn cần điều chỉnh; hiểu sự tương tác với x-arguments/operator policies.
- [ ] Đọc lại effective policy/arguments sau triển khai.
- [ ] Publisher bật confirms; phân loại ACK, NACK, timeout và mandatory returns.
- [ ] Với NACK, có retry/backoff/jitter, outbox hoặc nguồn dữ liệu bền và idempotency.
- [ ] Với `drop-head`, đã chấp nhận rõ điều kiện mất message cũ và giám sát dead-letter nếu cần.
- [ ] Với `reject-publish-dlx`, chỉ dùng trên classic queue và kiểm thử đích DLX.
- [ ] Với quorum at-least-once dead-lettering, đã cấu hình `reject-publish` và giám sát pending.
- [ ] Consumer có prefetch/concurrency hợp lý, không giữ Unacked vô hạn.
- [ ] Có cảnh báo queue gần đầy, NACK tăng, disk/memory alarms và DLQ.
- [ ] Đã diễn tập broker restart, queue full, dead-letter target lỗi và publisher retry trùng.
- [ ] Quyền vhost/policy, TLS và secret được quản lý phù hợp; không thử xóa dữ liệu trên production.

## 17. Tổng kết và tài liệu chính thức

**Những ý quan trọng:**

- `max-length` giới hạn **số message**, `max-length-bytes` giới hạn **tổng body bytes** của những message được tính vào queue length; không suy chúng là tổng dung lượng đĩa hoặc số Unacked.
- **`drop-head`** bỏ message cũ để nhận message mới; **`reject-publish`** giữ message cũ và NACK publish mới; **`reject-publish-dlx`** còn đưa message mới bị từ chối qua DLX nhưng **chỉ hỗ trợ classic queue**.
- Một publish có thể được nhận ở queue này và bị từ chối ở queue khác, nên publisher NACK **không bảo đảm mọi queue đều chưa nhận**. Idempotency vẫn cần khi retry.
- **Queue limits không thay thế backpressure, outbox, confirm, consumer ack, prefetch, DLQ và capacity planning.**
- Với quorum queue, giới hạn có thể bị vượt nhẹ do in-flight publishes và pending at-least-once dead letters phải được tính vào ngân sách.

Tài liệu nên đối chiếu theo đúng release đang dùng:

1. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): max-length, max-length-bytes, overflow, policy, x-arguments, ready/unacked.
2. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): giới hạn, các overflow được hỗ trợ, overshoot, at-least-once dead-lettering.
3. [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): policy và operator policy, priority, phạm vi và quy tắc xung đột.
4. [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): max message size, queue limits và các giới hạn cấp node.
5. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): những tình huống message bị dead-letter và yêu cầu routing.
6. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, publisher confirms và giới hạn đảm bảo.
7. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): flow control, mandatory returns và hành vi khi publish.
8. [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue metrics và cảnh báo.
9. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): publish, confirms, quản lý channel.
10. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `@RabbitListener`, publisher confirms và quản lý connection.

Thiết kế queue có giới hạn đúng nghĩa là **quy định trước điều xảy ra khi sức xử lý không theo kịp tải**. Khi message quan trọng, hệ thống phải có cách nhận biết lần gửi bị từ chối, giữ thông điệp ở một nguồn đáng tin cậy và xử lý lại an toàn; khi message có thể bỏ, chính sách mất dữ liệu phải được nêu rõ và quan sát được.
