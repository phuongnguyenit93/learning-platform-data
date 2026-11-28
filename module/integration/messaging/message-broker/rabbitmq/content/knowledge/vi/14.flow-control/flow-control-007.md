# Cảnh báo bộ nhớ, dung lượng đĩa và tác động tới publisher trong RabbitMQ

## 1. Bối cảnh và mục tiêu

Order Service dùng RabbitMQ gửi hàng nghìn sự kiện `order.created` mỗi giây. Khi Inventory/Billing tiêu thụ chậm, message tích lũy trong queue. Một node RabbitMQ chạm ngưỡng RAM; node khác gần hết dung lượng đĩa. Publisher thấy `basicPublish(...)` chậm, publisher confirms đến muộn, thậm chí connection báo `blocked`.

RabbitMQ đang thực hiện **backpressure**, tức giảm hoặc tạm ngừng tốc độ nhận publication để tránh OOM hoặc đầy disk. Đây là cơ chế tự bảo vệ, không phải lỗi do exchange/routing key hay lỗi consumer ACK.

Bài thuộc chương **Điều tiết tải** của module RabbitMQ: kết hợp exchange, queue, binding, routing, Java Client hoặc Spring AMQP, publisher confirms, consumer acknowledgements, retry/DLX, quorum queues, giới hạn tải, bảo mật và vận hành cluster.

Sau bài học, bạn sẽ:

1. Phân biệt **memory alarm**, **disk alarm**, transient `flow` và `blocked`.
2. Hiểu vì sao một node thiếu tài nguyên có thể chặn publisher trên **cả cluster**.
3. Biết broker **ngừng đọc publishing connection** chứ không tự gửi NACK cho mọi message còn pending.
4. Cấu hình `vm_memory_high_watermark` và `disk_free_limit` với ngưỡng có chủ đích.
5. Theo dõi `connection.blocked`/`connection.unblocked` bằng Java Client và sự kiện Spring AMQP.
6. Đặt giới hạn publisher in-flight, xử lý timeout/UNKNOWN, giữ message trong durable outbox và chống duplicate.
7. Quan sát RabbitMQ CLI/Management UI/metrics và thực hành kích hoạt memory alarm **an toàn trên broker lab**.
8. Chẩn đoán sự cố thực tế mà không làm tình trạng cạn tài nguyên trầm trọng hơn.

> **Ý chính:** Alarm là **phanh bảo vệ broker**, không phải giải pháp tăng dung lượng. Publisher vẫn phải chịu trách nhiệm xác nhận publish, lưu sự kiện chưa gửi và kiểm soát tốc độ.

## 2. Alarm ở đâu trong đường truyền message?

~~~mermaid
flowchart LR
    APP["Publisher application"] -->|"AMQP publish"| PC["Publishing connection"]
    PC --> X["Exchange"]
    X --> Q["Queue classic / quorum"]
    Q --> CC["Consumer-only connection"]
    CC --> DB["Downstream DB / API"]
    CC -.->|"ACK delivery"| Q
    Q -.->|"publisher confirm"| APP
    RES["Broker memory/disk monitors"] -->|"Alarm: pause read"| PC
~~~

Có ba dạng kiểm soát khác nhau:

| Loại | Câu hỏi | Cơ chế |
| --- | --- | --- |
| **Resource protection** | RAM/disk broker đã tới giới hạn an toàn chưa? | Memory/disk alarms |
| **Rate adaptation** | Publisher nhanh hơn queue/replicas không? | Transient flow control |
| **Reliability** | Broker đã chịu trách nhiệm cho message nào? | Publisher confirms, mandatory returns, outbox |

Một queue có thể tồn tại và routing đúng nhưng broker vẫn không đọc thêm publication vì alarm. Ngược lại, khi không có alarm, publisher vẫn có thể gặp `flow` do một queue đích quá chậm.

## 3. Memory alarm là gì?

RabbitMQ theo dõi bộ nhớ node và kích hoạt cảnh báo khi memory footprint vượt ngưỡng `vm_memory_high_watermark`.

Theo tài liệu RabbitMQ 4.x hiện hành:

- Ngưỡng mặc định khoảng **60% lượng RAM RabbitMQ phát hiện là có sẵn** (`0.6`).
- Có thể đặt **relative** hoặc **absolute**.
- Khi alarm có hiệu lực, broker block những connections đang publish.
- Khi memory pressure giảm đủ để gỡ alarm, publisher có thể được unblock.
- Watermark **không phải hard cap**: memory footprint vẫn có thể tăng vượt ngưỡng, cần headroom cho Erlang/OS và containers.

### 3.1. Ví dụ cách tính

Nếu RabbitMQ phát hiện `8 GiB` RAM và dùng `0.6`:

\[
8 \times 0.6 = 4.8\ \text{GiB}
\]

Đây là ngưỡng alarm cho footprint của **RabbitMQ node**, không phải dung lượng còn trống của từng queue. Các quy trình ghi disk, replication, các Erlang processes và overhead OS vẫn có thể cần thêm RAM.

### 3.2. Những nguồn tăng memory

- Queue backlog, message bodies và metadata.
- Message chưa ACK, consumer prefetch cao.
- Rất nhiều connections, channels, queues, consumers.
- Quorum queues và replication metadata.
- Publisher gửi dữ liệu lớn với tốc độ cao.
- Slow consumer hoặc database downstream bị nghẽn.
- Quá nhiều retry/DLQ hoặc tạo queue động không dọn.

Ngay cả khi broker đưa messages xuống disk, runtime vẫn cần RAM để hoạt động. Không có cấu hình storage nào làm memory alarm trở nên bất khả thi.

### 3.3. Docker và Kubernetes

Khi chạy trong container, việc broker phát hiện giới hạn memory từ cgroups tùy runtime/OS/version. Tài liệu RabbitMQ khuyến nghị **absolute watermark** trong môi trường containerized để dễ dự đoán hơn.

Ví dụ một container giới hạn `2 GiB` có thể cần watermark thấp hơn giới hạn đó để chừa overhead; **không copy một tỉ lệ chung** mà không đo peak, page cache và tình trạng OOM thực tế.

## 4. Disk alarm khác memory alarm thế nào?

Disk alarm được kích hoạt khi **dung lượng trống** trên partition chứa broker data directory thấp hơn `disk_free_limit`.

| Khía cạnh | Memory alarm | Disk alarm |
| --- | --- | --- |
| So sánh ngưỡng | Memory **đã dùng** vượt high watermark | Disk **còn trống** dưới low watermark |
| Thiết lập | `vm_memory_high_watermark` | `disk_free_limit` |
| Mục đích | Giảm nguy cơ broker OOM-kill | Giảm nguy cơ disk-full và lỗi ghi |
| Phản ứng broker | Block publisher connections | Block publisher connections |
| Cách gỡ | Giảm memory pressure hoặc điều chỉnh capacity | Giải phóng/mở rộng disk, xử lý backlog |
| Phạm vi trong cluster | Cluster-wide | Cluster-wide |

Theo tài liệu RabbitMQ, **mặc định disk free limit là 50 MB**. Mức này thường quá thấp cho production nhiều message: broker có thể ghi nhanh giữa các đợt kiểm tra dung lượng và vẫn bị full disk trước khi alarm bảo vệ đủ.

### 4.1. Dự phòng theo lưu lượng ghi

Giả sử backlog có thể tăng `200 MiB/s` trong một đợt burst, và hệ thống cần tối thiểu `30 giây` để nhận cảnh báo rồi giảm tải:

\[
200\ \text{MiB/s} \times 30\ \text{s} = 6000\ \text{MiB}
\]

Số `6000 MiB` chỉ minh họa lượng burst, **chưa tính** WAL, compaction, replication, logs, OS overhead hoặc chi phí recovery. Disk free limit cần được chọn từ dữ liệu thật, không chỉ theo default.

### 4.2. Disk monitor không ngăn được mọi lỗi đầy đĩa

RabbitMQ kiểm tra disk định kỳ, tăng tần suất khi gần limit. Nhưng message có thể vẫn đang được đệm hoặc tiến trình khác còn ghi data directory. Alarm **giảm xác suất** node disk-full, không bảo đảm tuyệt đối.

Hãy quan sát **volume chứa RabbitMQ data**, không chỉ root partition trên container host. Trong Kubernetes, đó thường là PersistentVolume mount cho data directory.

### 4.3. Transient message cũng có thể chiếm disk

Không nên nghĩ message transient không bao giờ ghi xuống disk. RabbitMQ có thể paging dữ liệu trong những tình huống nhất định; vì thế broker vẫn cần disk headroom kể cả khi publisher gửi transient messages.

## 5. Tại sao alarm trên một node chặn cả cluster?

~~~mermaid
flowchart TD
    N1["Node A: RAM OK"] --- N2["Node B: disk alarm"]
    N2 --- N3["Node C: RAM OK"]
    N2 --> ALL["Cluster-wide resource alarm"]
    ALL --> P1["Publishers qua Node A bị chặn"]
    ALL --> P2["Publishers qua Node B bị chặn"]
    ALL --> P3["Publishers qua Node C bị chặn"]
    P1 --> C["Consumer-only connections vẫn có thể drain"]
    P2 --> C
    P3 --> C
~~~

Một RabbitMQ node có thể tham gia routing hoặc quorum queue replication ở nhiều nơi. Nếu chỉ chặn publisher kết nối trực tiếp tới node thiếu disk, các publisher có thể chuyển node và tiếp tục gây thêm áp lực lên tài nguyên chung.

Do đó **memory/disk alarms được lan truyền ở phạm vi cluster**. Khi một node vi phạm ngưỡng, publishing connections trên những node khác cũng bị ảnh hưởng.

Hệ quả:

1. Đừng “chuyển publisher sang node khác” để vượt alarm.
2. Kiểm tra resource state **tất cả nodes**, không chỉ node của connection lỗi.
3. Khi cả memory lẫn disk alarm cùng tồn tại, phải giải quyết **tất cả** trước khi publisher được unblock.
4. Cluster có ba nodes không có nghĩa ba lần dung lượng của một classic queue; queue type/replication/storage quyết định tài nguyên tiêu tốn.
5. Consumer-only connections được phép tiếp tục hoạt động để giảm backlog và giải phóng tài nguyên.

## 6. `flow`, `blocking` và `blocked` không giống nhau

RabbitMQ Management UI, HTTP API và `rabbitmqctl list_connections` có thể hiển thị:

| State | Ý nghĩa | Có nhất thiết có alarm? |
| --- | --- | --- |
| `running` | Connection hoạt động bình thường | Không |
| `flow` | Broker đang giảm tốc độ **tạm thời** do publisher gửi nhanh hơn downstream | **Không** |
| `blocking` | Alarm tồn tại, connection chưa thử publish nên chưa bị block thực sự | **Có** |
| `blocked` | Connection đã publish và đang chịu resource alarm/block | **Có** |
| `closing`/`closed` | Connection lifecycle đang kết thúc | Không tự chứng minh alarm |

### 6.1. Transient flow control

Khi queue/disk/replication không theo kịp, RabbitMQ tự động áp dụng **transient flow control**. Connection có thể thay đổi state `flow` liên tục; ở client có cảm giác “băng thông mạng thấp” dù mạng không thực sự nghẽn.

Flow control **không tự động phát `connection.blocked`** chỉ vì state là `flow`. Cần phân biệt:

- `flow`: hạn chế tốc độ do downstream pressure.
- `blocked`: publishing connection bị ngừng đọc do memory/disk alarm.

### 6.2. Các dấu hiệu dễ gây nhầm

| Triệu chứng | Không nên kết luận ngay |
| --- | --- |
| Publish latency tăng | “RabbitMQ disk alarm” — có thể là `flow`, network hoặc quorum latency |
| `flow` xuất hiện trên UI | “Memory đã vượt watermark” — chưa chắc |
| `blocked` xuất hiện | “Exchange không tồn tại” — resource alarm khác protocol error |
| `basicPublish` trả về | “Message đã được broker chấp nhận” — phải chờ confirm |
| Publisher confirm chưa tới | “Broker chắc chắn từ chối” — kết quả có thể UNKNOWN |

## 7. Broker thực sự làm gì với publishing connection?

Trong resource alarm, RabbitMQ **tạm ngừng đọc dữ liệu từ publishing connection**. Đây là TCP backpressure, không phải lệnh AMQP yêu cầu client tự động xóa message.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ broker
    participant C as Consumer-only connection
    P->>B: basic.publish trước alarm
    B-->>P: publisher confirm ACK
    Note over B: Memory/disk alarm phát sinh
    B-->>P: connection.blocked(reason)
    Note over B,P: Broker tạm dừng đọc publish bytes
    B-->>C: basic.deliver
    C->>B: basic.ack
    Note over B: Backlog/resource pressure giảm
    B-->>P: connection.unblocked
    P->>B: Resume publish có giới hạn
~~~

TCP client có thể ghi một số bytes vào buffer trước khi bắt đầu thấy block. Do vậy `basicPublish(...)` có thể **không ném lỗi** dù broker chưa xử lý publication đó.

Khi buffer đầy hoặc timeout, publisher có thể bị kẹt ghi, nhận lỗi I/O hoặc quá deadline. Với event quan trọng, chỉ **publisher confirms** mới giúp biết những messages nào đã được broker xử lý.

### 7.1. Heartbeat trong trạng thái alarm

RabbitMQ resource alarm documentation nêu broker có thể **tạm ngừng heartbeat monitoring** đối với các connections bị block để tránh đóng kết nối do chính cơ chế chặn read. Nhưng việc đó **không** bảo đảm network/application luôn sống khỏe.

Không vì thế mà bỏ các timeout của HTTP request, RabbitTemplate hoặc outbox dispatcher.

## 8. `connection.blocked` / `connection.unblocked`

RabbitMQ AMQP 0-9-1 có extension gửi thông báo khi publishing connection bị resource alarm:

- `connection.blocked(reason)`: thông báo connection bắt đầu bị chặn.
- `connection.unblocked`: thông báo connection được gỡ chặn khi các resource alarms liên quan đã hết.

Java Client và Spring AMQP có cơ chế callback/event cho tính năng này. Khi publisher đã bị block do RAM, nếu sau đó xuất hiện thêm disk alarm, broker thường **không gửi thêm một blocked notification khác**. `unblocked` chỉ tới khi không còn alarm giữ connection bị chặn.

### 8.1. Các hành động phù hợp

- Đánh dấu publisher connection là blocked và tăng metric.
- Giảm hoặc dừng tiếp nhận publish mới từ upstream.
- Giữ event mới ở **durable outbox** nếu đã cam kết tiếp nhận.
- Giới hạn pending attempts, không tích lũy message bodies vô hạn trong heap.
- Gửi cảnh báo khi blocked kéo dài hoặc lặp lại.
- Khi unblocked, tăng tốc từ từ (ramp-up), không xả toàn backlog ngay.
- Tiếp tục dùng publisher confirms; unblocked **không phải ACK** cho message trước đó.

**Không** mở vô hạn connections để né alarm, retry ngay trong callback hay thay watermark một cách tùy tiện khi chưa hiểu áp lực.

## 9. Tách publisher và consumer connections để tránh tự khóa

RabbitMQ thiết kế resource alarm nhằm chặn producer nhưng cho **consumer-only connections** tiếp tục nhận và ACK. Nếu cả producer và consumer dùng **cùng connection**, việc broker dừng đọc trên connection có thể cản cả những thao tác consumer cần gửi.

Đây là một ví dụ về rủi ro thiết kế:

~~~text
Một AMQP connection dùng chung:
  Channel 1: publisher -> broker block do disk alarm
  Channel 2: consumer -> muốn gửi basic.ack
  Broker tạm ngừng đọc connection này
  => ACK có thể bị chậm, backlog khó giảm
~~~

Nên phân tách khi kiến trúc cho phép:

~~~text
Connection A: publisher, confirms, mandatory returns, blocked listener
Connection B: consumer, basic.deliver, ACK/NACK
~~~

Một JVM hoặc một Spring application vẫn có thể sở hữu **hai connections**. Không bắt buộc phải có hai service hay hai RabbitMQ clusters.

### 9.1. Tách connection không làm consumer “bất tử”

Consumer-only connections tiếp tục được broker phục vụ **trong điều kiện broker còn hoạt động**; nếu node OOM-killed, disk-full nghiêm trọng, queue unavailable hoặc mất quorum, consumer vẫn có thể gặp lỗi. Tách connection là biện pháp giảm deadlock/backpressure coupling, không phải dự phòng thay thế cluster HA.

## 10. Publisher confirms dưới resource alarm

Ba thời điểm phải được phân biệt:

~~~text
A. App gọi channel.basicPublish(...)
B. Client ghi bytes vào socket/buffer
C. Broker xử lý publication và gửi publisher confirm
~~~

Trong alarm, A và B có thể xảy ra **trước** khi broker hoàn tất C.

| Tín hiệu | Điều thực sự biết | Xử lý |
| --- | --- | --- |
| `basicPublish` trả về bình thường | Client đã thực hiện lời gọi, chưa xác nhận broker receipt | Giữ attempt pending |
| Confirm ACK | Broker chấp nhận publish theo queue semantics | Kiểm tra routing outcome và mark sent |
| Confirm NACK | Broker không nhận trách nhiệm publish | Retry theo policy |
| Không có confirm trước deadline | **UNKNOWN** | Giữ outbox, reconcile hoặc idempotent retry |
| Socket write timeout/IOException | Chưa chắc broker chưa nhận | UNKNOWN nếu không chứng minh failure trước send |
| `connection.blocked` | Broker đang áp dụng resource pressure | Ngừng admission/rate limit |
| `connection.unblocked` | Connection có thể tiếp tục traffic | Resume có giới hạn, vẫn đợi confirms |
| Consumer ACK | Delivery của consumer đã được settle | Không tự hoàn tất publisher attempt |

### 10.1. Timeout không đồng nghĩa NACK

Khi publisher confirm bị chậm, có thể broker đã xử lý message nhưng ACK đang trên đường truyền hoặc connection chưa được đọc lại. Nếu lập tức publish lại với event ID **mới**, consumer có thể xử lý nghiệp vụ hai lần.

Giải pháp là dùng `UNKNOWN`, stable event ID, durable outbox và consumer idempotency. **Publisher confirms xác nhận broker, không xác nhận business transaction của consumer.**

### 10.2. Mandatory return vẫn là cơ chế riêng

Một message có thể được publisher confirm ACK nhưng bị `basic.return` vì unroutable. Trong giai đoạn blocked, đừng chỉ nhìn ACK/NACK để bỏ qua lỗi exchange/binding. Khi queue đích bắt buộc, cần mandatory returns hoặc alternate exchange monitoring.

## 11. Publisher-side backpressure: chặn trước khi broker phải phanh

Nếu ứng dụng gửi `12.000 msg/s` nhưng broker xác nhận được `5.000 msg/s` trong `30 giây`, chênh lệch số attempts có thể là:

\[
(12\,000 - 5\,000) \times 30 = 210\,000
\]

Nếu map pending giữ cả payload lớn, publisher có thể OOM trước khi broker hồi phục.

Cần kết hợp:

- `AtomicBoolean blocked` từ connection.blocked events.
- Bounded queue hoặc `Semaphore` giới hạn số publish attempts in-flight.
- Giới hạn **pending bytes** cho payload lớn.
- Token bucket/rate limiter tránh burst sau unblock.
- Confirm-latency-based adaptive throttling.
- HTTP/API 429/503 khi chưa thể tiếp nhận bền vững; hoặc nhận vào durable outbox và phản hồi trạng thái tương ứng.
- Circuit breaker có reset/backoff, tránh retry storm.

~~~mermaid
flowchart LR
    API["API / Outbox"] --> G{"Blocked hoặc inflight full?"}
    G -->|"Có"| STORE["Giữ durable outbox / phản hồi tạm thời"]
    G -->|"Không"| PUB["Publisher worker"]
    PUB -->|"publish"| BR["RabbitMQ"]
    BR -->|"ACK/NACK"| CB["Confirm callbacks"]
    CB -->|"release credit + outcome"| G
~~~

### 11.1. Không giải phóng slot hai lần

Nếu một callback ACK `multiple=true` xác nhận mười entries, cần giải phóng **mười slots** tương ứng. Timeout scanner không được đồng thời release lại cùng slots. Có thể dùng `ConcurrentSkipListMap`, atomic remove và một durable attempt state machine.

### 11.2. Map pending trong RAM không phải nguồn event gốc

Nếu JVM crash, pending map và các futures có thể mất. Durable outbox lưu business event để retry khi kết nối hồi phục. Consumer cần inbox unique key vì publication đầu có thể đã được RabbitMQ xác nhận mà callback thất lạc.

## 12. Cấu hình memory/disk thresholds

### 12.1. `rabbitmq.conf` dùng relative memory threshold

~~~ini
# Theo default tài liệu RabbitMQ 4.x.
vm_memory_high_watermark.relative = 0.6
~~~

### 12.2. Absolute memory threshold cho container

~~~ini
# Ví dụ: chỉ dùng khi đã tính resource/cgroup limit.
vm_memory_high_watermark.absolute = 1024MiB
~~~

RabbitMQ khuyến nghị absolute watermark trong Docker/Kubernetes khi cgroup limit detection có thể khác nhau giữa environments. `1024MiB` là **giá trị minh họa**, không phải default hoặc khuyến nghị cho mọi node.

### 12.3. Absolute disk limit

~~~ini
# Ví dụ: data partition của broker cần tối thiểu 4 GB trống.
disk_free_limit.absolute = 4GB
~~~

Disk alarm so sánh **free disk** với `4GB`, không phải “đã dùng quá 4GB”. Theo RabbitMQ docs, default disk threshold là **50 MB**, thường thấp cho production nhiều write.

### 12.4. Điều chỉnh runtime — không thay thế cấu hình bền vững

~~~bash
rabbitmqctl set_vm_memory_high_watermark 0.6
rabbitmqctl set_vm_memory_high_watermark absolute 1G
rabbitmqctl set_disk_free_limit 4G
~~~

Các lệnh thay đổi ngưỡng runtime của node, **không tự ghi `rabbitmq.conf`**, nên có thể mất khi restart. Nếu dùng IaC/Operator, quản lý cấu hình qua nguồn chuẩn của platform.

Với disk limit, RabbitMQ cũng có kiểu relative **so với tổng RAM**, không phải tỉ lệ dung lượng ổ đĩa. Nếu cấu hình cả absolute và relative, absolute được ưu tiên; nên chọn một kiểu có chủ đích.

### 12.5. Chọn ngưỡng theo failure budget

Đừng tăng memory watermark sát giới hạn cgroup để “hết alarm” — có thể khiến OS giết process. Đừng giảm disk limit gần 0 để “cho publish tiếp” — có thể khiến broker đầy disk trước lần kiểm tra kế tiếp.

Hãy tính margin theo peak enqueue byte rate, disk I/O/compaction, time-to-recover, quorum replication, message sizes, number of connections và hệ số an toàn phù hợp RPO/RTO.

## 13. Java Client: nghe `BlockedListener` trên publisher connection

RabbitMQ Java Client hỗ trợ `com.rabbitmq.client.BlockedListener`. Đăng ký listener trên **Connection** của publisher:

~~~java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

// Đoạn minh họa: connection đã được tạo trước đó.
AtomicBoolean publisherBlocked = new AtomicBoolean(false);

connection.addBlockedListener(new BlockedListener() {
    @Override
    public void handleBlocked(String reason) throws IOException {
        publisherBlocked.set(true);
        System.err.println("RabbitMQ BLOCKED: " + reason);
    }

    @Override
    public void handleUnblocked() throws IOException {
        publisherBlocked.set(false);
        System.out.println("RabbitMQ UNBLOCKED");
    }
});
~~~

### 13.1. Phản ứng trong publisher loop

~~~java
if (publisherBlocked.get()) {
    // Không gửi thêm event ngay.
    // Giữ event ở outbox hoặc phản hồi "tạm thời chưa thể gửi".
    return;
}

// Vẫn cần publisher confirms cho lần gửi tiếp theo.
publishWithConfirmTracking(event);
~~~

Đây là **pseudocode Java minh họa**, không phải một class độc lập: `event` và `publishWithConfirmTracking(...)` thuộc ứng dụng.

Kiểm tra flag trước khi publish **không phải atomic guarantee**. Broker có thể phát alarm ngay sau khi application thấy `blocked=false`. Do đó chương trình luôn cần timeout, confirms và nguồn event bền vững.

### 13.2. Callback nên làm rất ít việc

`handleBlocked(reason)` / `handleUnblocked()` nên cập nhật trạng thái và metrics, không:

- Gọi `basicPublish` để thử né alarm.
- Tạo vô hạn connections mới.
- Block trên một future publisher confirm đang bị broker chặn.
- Thực hiện DB/network operation kéo dài.
- Tự xóa pending map như thể broker đã NACK mọi message.

Lưu ý `reason` là text của broker để chẩn đoán, không dùng nó làm giao thức máy-đọc duy nhất cho toàn bộ cơ chế điều tiết tải.

## 14. Java Client: lab tách connection, confirm và điều tiết publisher

Ví dụ dưới đây phù hợp Java 11+ với dependency `com.rabbitmq:amqp-client` và RabbitMQ lab ở `localhost:5672`. Chương trình:

1. Tạo **publisher connection** và **consumer connection** riêng.
2. Khai báo queue durable có tên riêng cho lab.
3. Consumer nhận và manual ACK.
4. Publisher dùng `confirmSelect` + `addConfirmListener`, giữ pending map tối đa 16 entries.
5. `BlockedListener` đặt flag để publisher tạm ngừng gửi khi broker có alarm.
6. Giữ process trong khoảng 60 giây để quan sát; không chủ động tạo memory/disk pressure.

### 14.1. Chương trình đầy đủ

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ResourceAlarmPublisherLab {
    private static final String QUEUE = "lab.flow.orders";
    private static final int MAX_PENDING = 16;

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        AtomicBoolean blocked = new AtomicBoolean(false);
        ConcurrentNavigableMap<Long, String> pending =
            new ConcurrentSkipListMap<>();

        try (Connection publisherConn =
                 factory.newConnection("lab-alarm-publisher");
             Connection consumerConn =
                 factory.newConnection("lab-alarm-consumer");
             Channel pub = publisherConn.createChannel();
             Channel con = consumerConn.createChannel()) {

            // Chỉ dùng queue lab, không động chạm production.
            pub.queueDeclare(QUEUE, true, false, false, null);

            con.basicQos(4);
            con.basicConsume(
                QUEUE, false,
                (consumerTag, delivery) -> {
                    // Lab chỉ ACK, không mô phỏng side effect.
                    con.basicAck(
                        delivery.getEnvelope().getDeliveryTag(),
                        false);
                },
                tag -> System.err.println(
                    "Unexpected consumer cancellation: " + tag)
            );

            publisherConn.addBlockedListener(new BlockedListener() {
                @Override
                public void handleBlocked(String reason)
                        throws IOException {
                    blocked.set(true);
                    System.err.println(
                        "PUBLISHER BLOCKED: " + reason);
                }

                @Override
                public void handleUnblocked() throws IOException {
                    blocked.set(false);
                    System.out.println("PUBLISHER UNBLOCKED");
                }
            });

            pub.confirmSelect();
            pub.addConfirmListener(
                (seq, multiple) ->
                    settle(pending, seq, multiple, "ACK"),
                (seq, multiple) ->
                    settle(pending, seq, multiple, "NACK")
            );

            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .deliveryMode(2)
                    .contentType("text/plain")
                    .build();

            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(60);
            int eventNo = 0;

            while (System.nanoTime() < deadline) {
                if (blocked.get()
                        || pending.size() >= MAX_PENDING) {
                    Thread.sleep(200);
                    continue;
                }

                String eventId = "flow-event-" + (++eventNo);
                long seq = pub.getNextPublishSeqNo();
                pending.put(seq, eventId); // Trước publish.

                try {
                    pub.basicPublish(
                        "", QUEUE, true, props,
                        eventId.getBytes(StandardCharsets.UTF_8)
                    );
                } catch (IOException uncertainSend) {
                    System.err.println(
                        "UNKNOWN attempt seq=" + seq
                        + " eventId=" + eventId);
                    // Lab dừng vòng gửi. Production: outbox.
                    break;
                }

                // Tốc độ thấp; không stress broker.
                Thread.sleep(300);
            }

            System.out.println(
                "Pending confirmations=" + pending.size());
        }
    }

    private static void settle(
            ConcurrentNavigableMap<Long, String> pending,
            long seq, boolean multiple, String outcome) {

        if (multiple) {
            for (Map.Entry<Long, String> entry
                    : new ArrayList<>(
                        pending.headMap(seq, true).entrySet())) {
                if (pending.remove(
                        entry.getKey(), entry.getValue())) {
                    System.out.println(
                        outcome + " seq=" + entry.getKey()
                        + " event=" + entry.getValue());
                }
            }
        } else {
            String eventId = pending.remove(seq);
            if (eventId != null) {
                System.out.println(
                    outcome + " seq=" + seq
                    + " event=" + eventId);
            }
        }
    }
}
~~~

### 14.2. Kết quả dự kiến

Trong giai đoạn bình thường:

~~~text
ACK seq=1 event=flow-event-1
ACK seq=2 event=flow-event-2
ACK seq=3 event=flow-event-3
...
~~~

Nếu broker phát alarm khi chương trình đang kết nối:

~~~text
PUBLISHER BLOCKED: low on memory
# Các publication mới được tạm ngừng tại application gate.
PUBLISHER UNBLOCKED
ACK seq=... event=...
~~~

Thông điệp reason thực tế phụ thuộc broker/version. `blocked` và `unblocked` có thể không xuất hiện nếu lab không kích hoạt alarm, hoặc nếu alarm được kích hoạt sau khi chương trình đã thoát.

### 14.3. Giới hạn của chương trình

- `pending` là map **trong RAM**; crash sẽ mất các event metadata. Production cần durable outbox và một cơ chế UNKNOWN/retry.
- `MAX_PENDING` ngăn map phình quá nhanh cho **một publisher thread**, không phải semaphore an toàn cho nhiều publisher threads.
- `pub.basicPublish` vẫn có thể bị TCP backpressure trong khoảng race giữa flag check và broker alarm.
- Callback chỉ in log; không thực hiện retry hay I/O blocking lâu.
- Chương trình không tự tạo disk/memory pressure, không cần cấp quyền quản trị RabbitMQ.
- Consumer code chỉ ACK cho lab. Production phải commit transaction/idempotency **trước ACK**.
- Không có timeout scanner hay handling hoàn chỉnh của channel recovery; pending sau connection loss phải được xem là UNKNOWN.
- Queue durable còn lại sau chương trình; dọn lab có chủ đích, không purge queue có message quan trọng.

## 15. Spring AMQP: `ConnectionBlockedEvent` và `ConnectionUnblockedEvent`

Spring AMQP hỗ trợ application events từ `CachingConnectionFactory`. Các event này giúp một Spring service theo dõi broker pressure mà không tự quản lý raw Java Client channels.

~~~java
import org.springframework.amqp.rabbit.connection.ConnectionBlockedEvent;
import org.springframework.amqp.rabbit.connection.ConnectionUnblockedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicBoolean;

@Component
public class BrokerPressureMonitor {
    private final AtomicBoolean blocked = new AtomicBoolean();

    @EventListener
    public void onBlocked(ConnectionBlockedEvent event) {
        blocked.set(true);
        System.err.println(
            "RabbitMQ publisher blocked: " + event.getReason());
        // Record metric and pause outbox dispatcher.
    }

    @EventListener
    public void onUnblocked(ConnectionUnblockedEvent event) {
        blocked.set(false);
        System.out.println("RabbitMQ publisher unblocked");
        // Resume gradually. Do not flush all backlog at once.
    }

    public boolean isBlocked() {
        return blocked.get();
    }
}
~~~

### 15.1. Cần chú ý nhiều connection trong Spring

Ví dụ dùng một `AtomicBoolean` **chỉ minh họa** cho một publishing connection được quan sát. Nếu Spring app tạo nhiều factories/connections, một event `unblocked` từ connection A không chứng minh B cũng đã unblocked.

Production có thể cần theo dõi theo `event.getConnection()` hoặc một state map riêng cho từng publishing connection. Kết hợp metrics broker alarms cluster-wide để không bỏ sót connection nào.

### 15.2. Vì sao một `CachingConnectionFactory` có thể gây bế tắc?

Spring AMQP docs cảnh báo: nếu publisher và consumer cùng dùng một `CachingConnectionFactory`/connection bị blocked, consumer có thể không tiếp tục ACK đủ để giải phóng queue pressure.

Khi hợp lý, cấu hình một connection riêng cho publisher và một cho listener containers. Spring `RabbitTemplate` có cơ chế sử dụng **publisher connection** riêng ở các phiên bản hỗ trợ; cần kiểm tra cấu hình thực tế của `CachingConnectionFactory` và tránh dùng chung một connection cho cả hai vai trò.

Ngoại lệ cần cân nhắc là **transactional publisher** chạy trên consumer thread có yêu cầu dùng lại channel của transaction; không tách connection một cách cơ học làm phá semantics transaction.

## 16. Spring Boot: publisher confirms, returns và admission control

Ví dụ cấu hình Spring Boot:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: lab-password-change
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
~~~

Đây là credentials **chỉ dành cho môi trường lab**; production cần secrets, TLS và vhost permissions.

| Cấu hình | Mục đích |
| --- | --- |
| `publisher-confirm-type: correlated` | Theo dõi publisher confirms theo attempt |
| `publisher-returns: true` | Nhận unroutable mandatory returns |
| `template.mandatory: true` | Yêu cầu return khi không route được theo điều kiện phù hợp |
| `acknowledge-mode: auto` | Spring listener ACK theo kết quả xử lý (khác AMQP autoAck=true) |
| `prefetch: 5` | Giới hạn số delivery unacked theo consumer |

### 16.1. Publisher dùng pressure monitor

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class OutboxPublisher {
    private final RabbitTemplate rabbit;
    private final BrokerPressureMonitor pressure;

    public OutboxPublisher(
            RabbitTemplate rabbit,
            BrokerPressureMonitor pressure) {
        this.rabbit = rabbit;
        this.pressure = pressure;
    }

    public void tryDispatch(String eventId, String json) {
        // Event phải tồn tại bền vững trong DB outbox
        // trước khi vào method này.
        if (pressure.isBlocked()) {
            // Giữ nguyên outbox row để retry sau.
            return;
        }

        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation =
            new CorrelationData(attemptId);

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                System.err.println("UNKNOWN " + eventId);
            } else if (!confirm.isAck()) {
                System.err.println("NACK " + eventId);
            } else if (correlation.getReturn() != null) {
                System.err.println("RETURNED+ACK " + eventId);
            } else {
                System.out.println("ACK " + eventId);
            }
            // Production: giao kết quả sang outbox coordinator
            // với durable state transition và idempotency.
        });

        // Dùng eventId ổn định trong payload/headers.
        // Đoạn này chỉ là skeleton kết nối Spring.
        rabbit.convertAndSend(
            "orders.events", "order.created",
            json, correlation);
    }
}
~~~

### 16.2. Giới hạn của ví dụ Spring

- `tryDispatch` chỉ **gửi hoặc bỏ qua tạm thời**, không tự đánh dấu outbox SENT.
- Future ACK/NACK được xử lý bất đồng bộ; `convertAndSend` trả về **không phải xác nhận broker**.
- Khi connection blocked **sau** flag check, send vẫn có thể block/timeout; outbox giữ quyền phục hồi.
- Ví dụ không có bounded executor hay byte budget. Production cần thêm giới hạn in-flight và retry có backoff.
- `CorrelationData.getReturn()` cho biết returned message nếu có; null không chứng minh subscriber đã xử lý.
- Với nhiều connections, pressure monitor cần theo dõi đúng publisher connection thay vì boolean chung một cách mù quáng.
- Nếu publish thất bại do exception trước khi future hoàn tất, cần lưu attempt outcome UNKNOWN khi không chắc broker đã nhận chưa.
- Không thực hiện DB transaction dài trực tiếp trong future callback, tránh tắc threads điều phối của framework.

## 17. Tại sao `basic.cancel` không sửa resource alarm?

Khi broker cảnh báo RAM/disk, một số người chọn hủy consumer hoặc xóa queue để “giảm tải” nhanh. Phải phân biệt:

- `basic.cancel(consumerTag)` **ngừng consumer subscription**, nhưng có thể làm backlog tăng nếu publisher vẫn còn nguồn gửi.
- `basic.ack(deliveryTag)` xác nhận delivery đã xử lý, giúp broker có thể giải phóng dữ liệu theo lifecycle.
- `basic.nack(..., requeue=true)` đưa message vào queue, có thể tăng áp lực thay vì giải quyết.
- `basic.nack(..., requeue=false)` dead-letter nếu có DLX, hoặc có thể loại message nếu không có DLX.
- Purge/delete queue **xóa dữ liệu**, không phải một giải pháp vận hành bình thường cho alarm.

Khi broker resource-constrained, tốt hơn là giữ consumer khỏe, kiểm tra downstream capacity, dừng intake publisher và xử lý backlog có kiểm soát.

### 17.1. Prefetch và unacked

Consumer prefetch quá cao có thể khiến message bị giữ unacked trên connection, tăng RAM/latency. Nhưng tăng prefetch không đảm bảo consumer nhanh hơn; nếu database/API là bottleneck, có thể chỉ tăng số task đang chờ.

Hãy đo consumer ACK throughput, worker concurrency, handler p95/p99, queue Ready/Unacked và memory trước khi điều chỉnh.

## 18. Quorum queue: disk replication và memory pressure

Quorum queue tăng độ an toàn nhờ replication nhưng cũng có chi phí:

- Message log/replica storage trên nhiều nodes.
- Network traffic giữa leader và followers.
- Disk I/O trên từng replica.
- Metadata/heap overhead.
- Recovery/catch-up khi node quay lại.

Một quorum replica thiếu disk có thể kích hoạt cluster-wide disk alarm, ảnh hưởng publisher ngay cả khi publisher kết nối một node khỏe.

### 18.1. Đừng giải quyết bằng cách bỏ replication mù quáng

Giảm số replica hoặc đổi queue type chỉ để giảm disk footprint có thể phá yêu cầu chịu lỗi của nghiệp vụ. Cần:

1. Đánh giá queue backlog và message age.
2. Tối ưu consumer/downstream và thời gian giữ dữ liệu.
3. Mở rộng volume/disk IOPS có kế hoạch.
4. Tối ưu message size hoặc dùng claim-check nếu payload lớn.
5. Giám sát quorum leader/replica health và disk alerts.
6. Thiết kế DLQ/TTL/retention phù hợp, không drop công việc chưa xử lý.

### 18.2. Publisher confirms có thể chậm ngay cả khi chưa alarm

Với quorum queue, confirm latency phản ánh việc broker đạt điều kiện quorum acceptance. Khi disk hoặc network chậm, ACK có thể bị kéo dài trước khi memory/disk alarm được kích hoạt. Đặt threshold application để giảm tải từ trước, nhưng **không coi timeout là chắc chắn NACK**.

## 19. Retry, DLX và duplicate dưới áp lực tài nguyên

Một publisher có thể bị block, nhận timeout rồi retry từ outbox. Trong lúc đó publication đầu có thể đã được broker chấp nhận. Consumer có khả năng nhận **hai bản logic** của cùng event.

### 19.1. Cần event ID ổn định

~~~text
eventId=evt-1001         # logical event ID, giữ nguyên qua retry
attemptId=try-001        # publish lần đầu, UNKNOWN
attemptId=try-002        # publish lại sau unblocked
~~~

Consumer dedupe theo `eventId`, không theo attempt ID, delivery tag hoặc cờ `redelivered`.

### 19.2. Transactional inbox

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Trong cùng database transaction, consumer insert unique inbox key và business update, commit, rồi ACK RabbitMQ. Nếu một attempt khác mang cùng `eventId` tới sau, không lặp side effect.

### 19.3. Retry không được làm broker nghẹt hơn

- Retry có exponential backoff/jitter.
- Giới hạn số attempts/in-flight cùng lúc.
- Không requeue nóng `basicNack(..., true)` cho poison message vô hạn.
- Dùng DLX/DLQ với queue retention được tính toán.
- Kiểm tra DLQ cũng tiêu thụ **disk**, có thể làm disk alarm kéo dài.
- Không republish trực tiếp từ confirm/blocked callback trên chính connection đang bị block.

## 20. Transactional outbox: buffer bền vững ngoài broker

Khi broker bị resource alarm, publisher cần nơi giữ sự kiện gốc mà không phải tích lũy vô hạn trong RAM. Transactional outbox là một lựa chọn:

~~~text
HTTP request:
    BEGIN DB TRANSACTION
      UPDATE orders ...
      INSERT outbox(evt-1001, NEW, payload...)
    COMMIT

Dispatcher:
    đọc outbox NEW/RETRYABLE đến hạn
    nếu broker blocked hoặc inflight đầy: chờ có giới hạn
    publish persistent vào durable topology
    theo dõi confirm và mandatory return
    ACK + routing policy hợp lệ -> mark SENT
    NACK/UNKNOWN -> retry/backoff/reconcile
~~~

### 20.1. Broker blocked không có nghĩa hủy event

Nếu đã cam kết với API caller “đơn hàng đã được tiếp nhận”, xóa event khỏi memory queue vì RabbitMQ blocked có thể làm mất trách nhiệm nghiệp vụ. Outbox giúp tách thời điểm **DB transaction committed** khỏi thời điểm **broker đã nhận publish**.

Nhưng outbox không phải bộ đệm vô hạn: nó cũng cần capacity/retention và alerts cho số rows, oldest age, retry attempts, disk space của database.

### 20.2. Hai cửa sổ không chắc chắn

| Cửa sổ | Hậu quả có thể | Bảo vệ |
| --- | --- | --- |
| Broker đã nhận publish, confirm thất lạc | Publisher retry tạo duplicate logical event | Stable event ID + inbox |
| Consumer commit nghiệp vụ, consumer ACK thất lạc | Broker redeliver delivery | Idempotency + manual ACK |

Chính sách backpressure tại publisher **không thay thế** những bảo đảm giao nhận này.

## 21. Monitoring: đo cả broker lẫn ứng dụng

| Nhóm | Metric/tín hiệu | Ý nghĩa |
| --- | --- | --- |
| Broker node | Memory used / memory limit | Tiến gần memory watermark? |
| Broker node | Disk free / disk free limit | Còn bao nhiêu headroom? |
| Cluster | Alarm flags theo node | Có một node đang làm cả cluster block? |
| Connections | `running`, `flow`, `blocking`, `blocked` | Tình trạng điều tiết |
| Queues | `messages_ready`, `messages_unacknowledged` | Backlog và delivery chưa ACK |
| Queues | Message ingress/egress/ACK rates | Publisher nhanh hơn consumer bao nhiêu? |
| Queues | Oldest message age, TTL/DLQ | Retention, SLO, message lỗi |
| Publisher app | `publisher_blocked_seconds` | Thời gian không thể publish |
| Publisher app | Confirm ACK/NACK/UNKNOWN count | Tỉ lệ publish outcome |
| Publisher app | Confirm latency histogram | p95/p99 broker acceptance |
| Publisher app | Pending count/bytes | Heap/backpressure |
| Outbox | Oldest unpublished age / rows | Có đang giữ event quá lâu? |
| Consumer | ACK rate / processing latency | Khả năng drain backlog |
| OS/storage | Disk IOPS/latency, PVC free/usage | Bottleneck bên dưới RabbitMQ |

Một số tên metric ở đây là **gợi ý ứng dụng**, không phải toàn bộ là metric native của RabbitMQ. Nên dùng Prometheus/Grafana hoặc hệ thống monitoring tương đương để theo dõi thời gian dài; Management UI phù hợp quan sát tương tác trong lab.

### 21.1. Thiết kế cảnh báo nhiều tầng

- **Warning** khi memory/disk tiến gần ngưỡng nhưng broker chưa blocked.
- **Critical** khi memory/disk alarm thực sự phát sinh hoặc publisher blocked kéo dài.
- Alert khi confirm latency p99 tăng, kể cả chưa alarm.
- Alert khi outbox oldest age vi phạm SLO.
- Alert khi Ready và Unacked tăng liên tục, consumer ACK giảm.
- Alert khi free disk giảm nhanh (time-to-full thấp), không chỉ theo phần trăm hiện tại.

Cần có **thời gian chờ/hysteresis** trong hệ thống cảnh báo để tránh paging liên tục khi resource usage dao động quanh watermark.

## 22. CLI và Management UI: kiểm tra đúng nguyên nhân

### 22.1. Các lệnh chẩn đoán

Với Docker Compose service tên `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics status
docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
docker compose exec rabbitmq rabbitmq-diagnostics memory_breakdown
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged
~~~

Giải thích:

| Lệnh | Xem gì? |
| --- | --- |
| `rabbitmq-diagnostics status` | Node status, resource info, thresholds |
| `rabbitmq-diagnostics alarms` | Resource alarms trên node/cluster |
| `rabbitmq-diagnostics memory_breakdown` | Phân bố memory usage theo nhóm |
| `rabbitmqctl list_connections name state channels` | Connections bị `blocked`/`blocking`/`flow` |
| `rabbitmqctl list_queues ...` | Ready và Unacked backlog |
| `rabbitmq-diagnostics check_local_alarms` | Health check cho local alarms |
| `rabbitmq-diagnostics check_alarms` | Health check cho cluster alarms |

Tập cột/lệnh có thể khác tùy phiên bản RabbitMQ, xem `rabbitmqctl ... --help` hoặc `rabbitmq-diagnostics help` nếu cần.

### 22.2. Management UI

Nếu RabbitMQ Management Plugin hoạt động tại `http://localhost:15672`:

1. Mở trang **Overview** hoặc node tương ứng để quan sát RAM/disk và alarms.
2. Chọn **Connections**; xem connection name và trạng thái `blocked`/`blocking`/`flow`.
3. Chọn **Queues and Streams**; xem Ready, Unacked, incoming/outgoing rates và queue type.
4. So sánh node có disk alarm với node mà publisher đang kết nối.
5. Xem **Channels** và ứng dụng nào đang publish/consume trên cùng connection.
6. Kiểm tra DLQ/retry queues và các queue chứa nhiều message lớn.
7. Đối chiếu timestamp alarm với confirm latency và outbox backlog của ứng dụng.

Không dùng nút **Purge Queue** hoặc **Delete Queue** để “xử lý alarm” nếu chưa có quyết định về data loss. Các thao tác đó khác hoàn toàn với giảm publisher rate hoặc tăng disk capacity.

### 22.3. Kiểm tra nguyên nhân disk thật sự

Ngoài số liệu RabbitMQ:

- Kiểm tra filesystem/PVC chứa data directory.
- Xem tốc độ disk usage tăng và available bytes.
- Xem IO wait, disk latency và failed writes.
- Kiểm tra logs, backups hoặc ứng dụng khác dùng cùng mount.
- Kiểm tra DLQ tăng do poison message hoặc retry storm.
- Đối chiếu with queue persistence/quorum retention/policies.

Nếu disk alarm ở node B khiến publisher qua node A blocked, **không chỉ quan sát filesystem A** rồi kết luận broker thông báo sai.

## 23. Runbook khi production publisher bị blocked

Đây là quy trình chẩn đoán ưu tiên **an toàn dữ liệu**.

### Bước 1 — Xác định mức độ ảnh hưởng

- Có bao nhiêu nodes alarm? Memory hay disk? Cả hai?
- Có publishers nào blocked lâu? SLA publish bị ảnh hưởng thế nào?
- Pending confirms/outbox oldest age đang tăng tới mức nào?
- Consumers ở connections độc lập còn ACK được không?
- Có dấu hiệu OOM, disk-full, quorum unavailable hoặc network failure khác không?

### Bước 2 — Giảm tải ngay tại nguồn

- Tạm dừng outbox dispatcher hoặc giảm token-bucket rate.
- Ngừng tạo thêm retry attempts từ UNKNOWN.
- Giới hạn in-flight count/bytes, không cache toàn bộ payload lớn.
- Nếu API chưa có durable outbox, trả lỗi tạm thời theo hợp đồng thay vì âm thầm drop message.
- Không mở thêm hàng loạt connections; cluster-wide alarm sẽ ảnh hưởng cả chúng.

### Bước 3 — Giải phóng hoặc bổ sung tài nguyên

**Với memory alarm:**

- Kiểm tra memory breakdown để phân biệt queue backlog/connection/metadata.
- Đảm bảo consumers có thể ACK và giảm backlog; kiểm tra slow downstream.
- Kiểm tra số queue/channels/connections tăng bất thường.
- Tối ưu payload/pre-fetch/concurrency theo đo đạc.
- Tăng RAM node hoặc scale workload khi đã đánh giá resource budget.

**Với disk alarm:**

- Kiểm tra volume/partition thật chứa data directory.
- Đánh giá có thể tăng capacity/IOPS/PVC hay không.
- Kiểm tra TTL/retention/DLX đang hoạt động đúng policy.
- Chỉ xóa dữ liệu khi đã có quy trình retention/replay và quyết định phê duyệt.
- Không chỉ hạ ngưỡng disk_free_limit để che nguồn dữ liệu tăng quá nhanh.

### Bước 4 — Khôi phục publisher có kiểm soát

- Chờ tất cả resource alarms liên quan được gỡ.
- Quan sát `connection.unblocked` hoặc broker metrics.
- Cho publisher resume **từng phần**, giữ max in-flight.
- Theo dõi confirm ACK/NACK/UNKNOWN và returned messages.
- Retry outbox bằng stable event IDs và backoff/jitter.
- Đối soát metrics publishers với consumer inbox, không chỉ Ready count.

### Bước 5 — Ngăn tái diễn

- Tính lại capacity/retention theo burst rate, message size, quorum replicas.
- Đặt alert **trước** broker watermark.
- Đo time-to-full, confirm p99 và oldest outbox age.
- Kiểm thử resource alarm trong lab.
- Phân tách publisher/consumer connections khi phù hợp.
- Viết postmortem gắn với timeline AMQP, broker và downstream.

## 24. Bài lab A: kích hoạt memory alarm mà không làm đầy RAM

**Chỉ sử dụng một RabbitMQ node hoặc cluster lab hoàn toàn độc lập và có thể dừng/restart, không có message nghiệp vụ thật.**

### 24.1. Chuẩn bị

1. Khởi động RabbitMQ local Docker/Compose.
2. Bật Management Plugin nếu cần xem UI.
3. Tạo `RABBITMQ_USER` và `RABBITMQ_PASSWORD` tương ứng với lab user.
4. Chạy chương trình `ResourceAlarmPublisherLab` ở mục 14.
5. Chờ xuất hiện vài dòng publisher ACK trước khi kích hoạt alarm.
6. Ghi lại **watermark hiện tại** từ `rabbitmq-diagnostics status` hoặc cấu hình của node.

### 24.2. Kích hoạt có kiểm soát

Trong **một terminal khác**, chỉ trên broker lab:

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics status

# Cố ý kích hoạt memory alarm (chặn mọi publisher):
docker compose exec rabbitmq rabbitmqctl set_vm_memory_high_watermark 0

docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
~~~

Theo tài liệu RabbitMQ, đặt memory watermark về `0` làm alarm kích hoạt gần như ngay lập tức và **chặn tất cả publishing connections**. Đây là cách demo backpressure **không cấp thêm payload để làm broker OOM**.

### 24.3. Khôi phục ngay

Nếu giá trị ban đầu là default `0.6`:

~~~bash
docker compose exec rabbitmq rabbitmqctl set_vm_memory_high_watermark 0.6
docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
~~~

Nếu trước lab watermark là **absolute** hoặc một fraction khác, phải **khôi phục đúng giá trị gốc**. Hãy chuẩn bị sẵn câu lệnh rollback từ trước khi kích hoạt; không để node bị block rồi bỏ dở lab.

### 24.4. Ghi nhận

| Thời điểm | Alarm state | Publisher connection state | Java blocked flag | Pending confirms | Consumer ACK |
| --- | --- | --- | --- | ---: | ---: |
| Trước khi đổi watermark | … | … | … | … | … |
| Khi watermark=0 | … | … | … | … | … |
| Sau khi khôi phục | … | … | … | … | … |

Kỳ vọng: publisher bị block, consumer-only vẫn có thể nhận/ACK, sau gỡ alarm publisher có thể resume. Không đảm bảo một lượng pending hay độ trễ cố định vì phụ thuộc timing của callbacks và resource state.

**Tuyệt đối không chạy lệnh watermark=0 trên cluster dùng chung.** Lệnh này tạo gián đoạn publish trên toàn cluster; không phải một phương pháp tuning thông thường.

## 25. Bài lab B: disk alarm an toàn bằng ngưỡng tạm thời

**Không cần và không nên cố ghi đầy ổ đĩa để tái hiện disk alarm.** Thay vào đó, trên một broker lab disposable:

1. Đọc `disk_free_limit` đang hiệu lực và mức free disk thực tế trên data directory.
2. Chọn một **temporary disk_free_limit** cao hơn free disk đo được, để broker kích hoạt alarm mà không cần tiêu tốn thật dung lượng.
3. Ghi sẵn **câu lệnh rollback về đúng ngưỡng ban đầu** trước khi thay đổi.
4. Thực hiện với `rabbitmqctl set_disk_free_limit <mức-đã-chọn>` trên node lab.
5. Quan sát `rabbitmq-diagnostics alarms`, connection state và app BlockedListener.
6. Khôi phục ngưỡng ban đầu ngay sau khi xác minh.
7. Xác minh `alarms` đã clear và publishing connection được unblocked.

Ví dụ cấu trúc lệnh (**thay giá trị sau khi đã đo free space, không chạy mù**):

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics status

# Chỉ trên lab: dùng giá trị lớn hơn free disk hiện tại.
# Ví dụ <LAB_LIMIT> là placeholder, không copy nguyên vào shell.
# docker compose exec rabbitmq rabbitmqctl set_disk_free_limit <LAB_LIMIT>

docker compose exec rabbitmq rabbitmq-diagnostics -q alarms

# Restore bằng ngưỡng GỐC đã ghi nhận, không mặc định 50 MB.
# docker compose exec rabbitmq rabbitmqctl set_disk_free_limit <ORIGINAL_LIMIT>
~~~

Đây là **hướng dẫn quy trình**, không là đoạn lệnh hoàn chỉnh có thể copy-run do các ngưỡng được lựa chọn theo hệ thống. Mục tiêu là kiểm chứng cơ chế cảnh báo chứ không phá storage.

### 25.1. Những gì phải nhìn

- Disk alarm triggered khi free disk thấp hơn threshold mới.
- Publishing connection chuyển sang `blocked`/`blocking` theo trạng thái thực.
- Consumer-only connection vẫn có cơ hội xử lý message.
- Publisher không tự được confirm tất cả pending chỉ vì alarm vừa clear.
- `connection.unblocked` chỉ xuất hiện sau khi toàn bộ resource alarms đã được giải quyết.

Không cần thử “disk full thật”, vì có thể làm hỏng broker metadata, quorum logs và làm kéo dài recovery.

## 26. Bài lab C: phân biệt transient `flow` với resource alarm

Trong môi trường lab riêng, bạn có thể tạo publisher gửi nhanh hơn consumer/queue xử lý bằng workload có giới hạn và theo dõi:

1. Connection chuyển sang `flow` khi broker tự hạn tốc độ.
2. `rabbitmq-diagnostics alarms` **có thể rỗng** trong lúc connection ở `flow`.
3. Publisher confirm latency có thể tăng dù chưa tới RAM/disk alarm.
4. Sau khi giảm publisher rate hoặc tăng consumer throughput, state `flow` có thể biến mất.

Không cần cố flood broker tới OOM. Hãy đặt **giới hạn số messages, thời gian và bytes** trước khi bắt đầu, cùng lệnh dừng workload.

| Hiện tượng | `flow` | Resource `blocked` |
| --- | --- | --- |
| Broker có alarm bắt buộc? | Không | Có |
| Có `connection.blocked` event? | Không mặc định | Có với compatible publisher |
| Cơ chế | Điều tiết tốc độ liên tục | Tạm dừng đọc publishing connection |
| Cách xử lý | Tuning throughput/backpressure | Giải quyết resource limit + backpressure |
| Producer cần confirms? | Có | Có |
| Có thể kéo dài confirm latency? | Có | Có |

## 27. Bài lab D: publisher timeout, UNKNOWN và xử lý duplicate

1. Dùng durable queue có tên lab riêng, persistent messages và publisher confirms.
2. Tạo một logical event với `eventId=evt-alarm-1`, lưu ở outbox test.
3. Trong lúc node bị block, thử một attempt có deadline hữu hạn; nếu không có confirm, đánh dấu **UNKNOWN**.
4. Gỡ alarm và tạo một attempt mới **với cùng eventId**.
5. Consumer dùng unique inbox key `(consumer_name, event_id)` để không lặp business effect.
6. Đọc log publisher confirms, consumer deliveries và inbox conflict count.
7. Không coi `redelivered=false` là bằng chứng event chưa xử lý: publication mới có thể có flag false.
8. Ghi nhận sự khác nhau giữa “broker đã xác nhận attempt” và “business event đã hoàn tất”.

Một lần thử có thể không tái hiện timeout chính xác do timing. Nếu cần test xác định, mock publisher confirms/connection events của outbox state machine, thay vì cố cắt socket đúng mili giây.

### 27.1. Phiếu ghi kết quả

| Kịch bản | Blocked event | Confirm | Outbox outcome | Consumer duplicate? | Hành động |
| --- | --- | --- | --- | --- | --- |
| Bình thường | Không | ACK | SENT sau routing check | Không | Tiếp tục |
| Memory alarm | Có | Pending/UNKNOWN | Chờ/reconcile | Có thể | Rate limit |
| Disk alarm | Có | Pending/UNKNOWN | Chờ/reconcile | Có thể | Restore capacity |
| Flow control | Không bắt buộc | ACK chậm | PENDING | Không nhất thiết | Tuning throughput |
| Confirm thất lạc | Có/không | UNKNOWN | Retry giữ eventId | Có thể | Inbox idempotency |

## 28. Troubleshooting theo triệu chứng

| Triệu chứng | Khả năng | Chẩn đoán |
| --- | --- | --- |
| Mọi publishers trong cluster cùng chậm | Memory/disk alarm ở một node | `rabbitmq-diagnostics alarms` trên cluster |
| Publisher qua node A blocked nhưng A còn RAM/disk | Node B gây cluster-wide alarm | Xem toàn bộ nodes |
| Connection state `flow`, không có alarms | Transient flow control | Queue/replica/disk I/O rates |
| `connection.blocked` được gửi một lần dù có hai alarms | Protocol chỉ notify lần block đầu | Kiểm tra memory và disk riêng |
| Gỡ memory alarm nhưng chưa unblocked | Disk alarm vẫn tồn tại | `alarms`, free disk |
| `basicPublish` trả về nhưng confirm không tới | TCP buffer/backpressure/connection issue | Pending, channel health, timeout |
| Consumer ACK bị kẹt khi publisher blocked | Dùng cùng connection cho publish/consume | Tách connections |
| App JVM OOM khi broker blocked | Pending map/outbound queue không bounded | Pending bytes/count, heap |
| Publisher retry storm sau unblocked | Xả backlog quá nhanh | Token bucket/backoff/ramp-up |
| Disk alarm liên tục tái phát | DLQ/backlog/retention, PVC thiếu capacity | Disk growth, queue Ready/DLQ |
| Memory alarm dù queue ít message | Quá nhiều connections/queues, metadata, runtime overhead | `memory_breakdown` |
| Broker OOM-killed dù watermark đặt | Watermark không phải hard cap, cgroup limit quá thấp | OS/cgroup limit, memory headroom |
| Consumer xử lý trùng sau outage | Lost confirms hoặc lost consumer ACK | Outbox/inbox/eventId |
| Spring events không phản ánh mọi connections | Monitor chỉ có một global boolean | Theo dõi per-connection |

### 28.1. Những anti-pattern cần tránh

- Tăng memory watermark sát memory limit chỉ để “cho publish tiếp”.
- Hạ disk_free_limit tới gần 0 trên production.
- Chuyển publisher từ node này sang node khác để né cluster-wide alarm.
- Purge/delete queue hoặc DLQ khi chưa được phê duyệt data loss.
- Vừa thấy `unblocked` là xả toàn bộ outbox cùng lúc.
- Retry mọi timeout bằng event ID **mới**, không có idempotency.
- Giữ payload lớn trong pending map và không giới hạn queue trong JVM.
- Tắt publisher confirms để giảm latency khi broker đang có alarm.
- Dùng cùng connection cho producer và consumer mà bỏ qua nguy cơ ACK bị block.
- Coi RabbitMQ management UI “không còn alarm” là bằng chứng mọi business message đã được xử lý.

## 29. Câu hỏi tự kiểm tra

1. Memory alarm được kích hoạt khi memory usage cao hơn hay thấp hơn high watermark?
2. Disk alarm so sánh disk space **đã dùng** hay **còn trống** với giới hạn?
3. RabbitMQ 4.x dùng default memory threshold khoảng bao nhiêu phần RAM được phát hiện?
4. Vì sao disk limit mặc định 50 MB có thể không đủ cho production?
5. Watermark có phải hard cap ngăn RabbitMQ dùng quá giới hạn RAM không?
6. Tại sao một node thiếu disk có thể làm publisher qua node khác blocked?
7. State `flow` khác `blocked` thế nào?
8. Ý nghĩa của `blocking` là gì?
9. Broker làm gì với TCP read của publishing connection khi alarm?
10. Connection chỉ consume có được tiếp tục hoạt động trong resource alarm không?
11. Vì sao nên tách producer và consumer connections?
12. `connection.blocked` và `connection.unblocked` có được gửi một cặp riêng cho từng resource alarm không?
13. Nếu memory alarm hết mà disk alarm vẫn còn, khi nào publisher được unblock?
14. `basicPublish` không exception có chứng minh broker đã nhận message chưa?
15. Nếu pending confirm timeout trong lúc alarm, trạng thái chính xác là NACK hay UNKNOWN?
16. Vì sao retry sau UNKNOWN cần stable event ID và consumer inbox?
17. Publisher-side pending map cần giới hạn số lượng hay bytes hay cả hai?
18. Trong Spring AMQP, bắt broker blocked/unblocked qua các ApplicationEvent nào?
19. Vì sao một `AtomicBoolean` có thể không đủ khi app có nhiều publishing connections?
20. RabbitMQ quorum replicas tiêu tốn disk/memory và ảnh hưởng alarm như thế nào?
21. Vì sao `basic.cancel` consumer có thể làm backlog nặng thêm?
22. Dùng cách nào để kích hoạt memory alarm trong lab mà không gây OOM?
23. Có nên làm đầy disk thật để test disk alarm không? Vì sao?
24. Mức free disk phải được kiểm tra ở filesystem nào?
25. Khi publisher unblocked, nên resume ngay với toàn bộ outbox hay tăng tốc dần?
26. Nếu Management UI không còn alarms nhưng outbox vẫn `UNKNOWN`, cần làm gì?
27. Làm sao phân biệt thiếu disk thật, IO chậm và flow control transient?
28. Những metrics nào cần để cảnh báo **trước** khi broker phát resource alarm?

## 30. Checklist trước production

- [ ] Đã xác định RabbitMQ version và hiểu tài liệu memory/disk alarms của version đó.
- [ ] Đã chọn memory watermark relative/absolute phù hợp container/cgroups.
- [ ] Đã tính disk free headroom theo peak bytes/s, PVC/IOPS và thời gian xử lý sự cố.
- [ ] Không phụ thuộc default 50 MB khi workload lớn.
- [ ] Có giám sát memory usage/limit và disk free/limit cho **mọi node**.
- [ ] Có cảnh báo cluster-wide alarms, blocked connection duration và `flow`.
- [ ] Có đo publisher confirm ACK/NACK/UNKNOWN, latency p95/p99.
- [ ] Có giới hạn publisher in-flight message count **và bytes**.
- [ ] Có backoff, jitter, gradual resume sau `unblocked`.
- [ ] Publisher không đánh dấu SENT chỉ vì `basicPublish` trả về hoặc connection unblocked.
- [ ] Có durable outbox cho event đã cam kết với nghiệp vụ.
- [ ] Consumer có manual ACK/Spring AUTO đúng semantics và inbox/idempotency.
- [ ] Tách producer/consumer connections khi kiến trúc cho phép.
- [ ] Spring monitor block/unblock theo đúng connection/factory, không bỏ sót connections.
- [ ] Không retry trực tiếp trong BlockedListener hoặc confirm callback.
- [ ] Có giám sát Ready, Unacked, DLQ depth, consumer ACK throughput.
- [ ] Có giới hạn retry loops, TTL/retention, message size và disk budget của DLQ.
- [ ] Quorum replica health, quorum availability và disk usage được kiểm tra.
- [ ] Không tăng watermark hoặc hạ disk limit mù quáng khi alarm.
- [ ] Có runbook cấp cứu, quyền quản trị tối thiểu và audit thay đổi settings.
- [ ] Đã kiểm thử memory alarm bằng watermark=0 **trên broker lab độc lập**.
- [ ] Nếu test disk alarm, dùng thay đổi threshold tạm thời, không fill disk thật.
- [ ] Có quy trình rollback về đúng threshold ban đầu sau lab.
- [ ] Không log payload chứa PII, tokens, secrets ở callbacks/metrics.
- [ ] Đã xác định alert SLO cho outbox age và tỉ lệ publication UNKNOWN.

## 31. Tổng kết

**Cảnh báo RAM và disk là cơ chế tự bảo vệ quan trọng của RabbitMQ**, đặc biệt khi producer chạy nhanh hơn consumer/queue/replicas.

1. **Memory alarm**: memory usage vượt `vm_memory_high_watermark`; ngưỡng mặc định RabbitMQ 4.x khoảng 60% RAM được phát hiện.
2. **Disk alarm**: free disk xuống dưới `disk_free_limit`; mặc định tài liệu khoảng 50 MB, thường cần đặt lớn hơn cho production.
3. **Cluster-wide**: một node phát alarm có thể chặn publisher trên mọi node.
4. **Blocked vs flow**: `blocked`/`blocking` thuộc resource alarms; `flow` thường là điều tiết tốc độ tạm thời, chưa chắc có alarm.
5. **Kết nối publisher**: broker tạm dừng đọc, TCP backpressure làm publish chậm/timeout; `connection.blocked`/`unblocked` giúp ứng dụng quan sát.
6. **Kết nối consumer**: nên tách riêng để consumer tiếp tục nhận/ACK, giúp broker giải phóng tài nguyên.
7. **Độ tin cậy**: pending confirms timeout có trạng thái **UNKNOWN**; lưu event trong outbox, retry có backoff và dùng consumer idempotency.
8. **Vận hành**: cần monitoring trước ngưỡng, capacity planning, quorum/disk health và bài lab an toàn; không nên che alarm bằng cách xóa bỏ ranh giới bảo vệ.

Một hệ thống RabbitMQ vận hành tốt không chỉ chịu được tải lúc bình thường mà còn **giảm tốc có kiểm soát khi tài nguyên cạn**, không làm mất event nghiệp vụ và có khả năng khôi phục mà không tạo retry storm hoặc side effect trùng.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Memory Alarm Threshold](https://www.rabbitmq.com/docs/memory)
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Blocked Connection Notifications](https://www.rabbitmq.com/docs/connection-blocked)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Monitoring and Health Checks](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — rabbitmqctl CLI Reference](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — rabbitmq-diagnostics CLI Reference](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — RabbitTemplate and Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html)

