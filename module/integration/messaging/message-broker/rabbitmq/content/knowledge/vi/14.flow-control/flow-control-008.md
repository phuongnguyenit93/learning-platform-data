# Xử lý `connection.blocked` và tránh tiếp tục tích lũy dữ liệu vô hạn

Trong hệ thống bất đồng bộ, RabbitMQ thường được dùng làm nơi tách nhịp độ giữa publisher và consumer. Khi tốc độ publish vượt khả năng lưu trữ hoặc xử lý, message có thể tích lũy trong queue; broker tiêu thụ thêm RAM, disk và tài nguyên I/O. Nếu vượt các ngưỡng an toàn, RabbitMQ có thể phát **resource alarm** và **chặn các publishing connection** để bảo vệ chính broker. Ứng dụng lúc này có thể nhận sự kiện **`connection.blocked`**, gửi chậm bất thường hoặc ngừng nhận publisher confirms.

Sai lầm nguy hiểm là tiếp tục nhận mọi yêu cầu vào một `LinkedBlockingQueue` không giới hạn, hoặc tăng số luồng, connection và retry để “đẩy nhanh” lượng message đang ùn. Cách làm ấy chỉ **dời điểm nghẽn** từ RabbitMQ sang RAM/DB của ứng dụng, có thể dẫn tới OOM, quá tải database, đẩy dài thời gian shutdown và nhân bản message khi retry.

Bài thuộc chương **Điều tiết tải** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Nội dung tập trung vào ý nghĩa của `connection.blocked`, cách phản ứng trong **Java RabbitMQ client và Spring AMQP**, và kiến trúc **backpressure xuyên suốt từ producer đến broker**. Những kiến thức liên quan gồm exchange, queue, binding/routing, publisher confirms, consumer acknowledgements, retry/DLX, quorum queue, giới hạn tải, bảo mật và vận hành RabbitMQ cluster.

> **Nguyên tắc:** `connection.blocked` là **tín hiệu phải ngừng/giảm đưa thêm dữ liệu** và điều tra tình trạng tài nguyên broker, **không** phải chỉ thị mở vô hạn connection mới. Khi không thể publish, hệ thống phải chọn rõ: **từ chối yêu cầu**, **tạm dừng lấy việc**, hoặc **ghi ý định công việc vào nguồn bền vững có giới hạn và chính sách khôi phục**. Không được ACK/thông báo thành công cho dữ liệu chỉ đang nằm trong bộ đệm RAM không giới hạn.

## 1. Mô hình nguyên nhân: publisher nhanh hơn khả năng hệ thống

```mermaid
flowchart LR
    API["HTTP API / event source"] --> IN["Publisher admission<br/>rate limit + bounded buffer"]
    IN --> P["Java/Spring publisher<br/>publisher confirms"]
    P --> X["Exchange / routing"]
    X --> Q["Durable hoặc quorum queue<br/>ready + unacked"]
    Q --> C["Consumer workers<br/>prefetch + ACK"]
    C --> DB["DB / downstream service"]
    Q -. "Backlog và tài nguyên tăng" .-> AL["RabbitMQ<br/>memory / disk alarm"]
    AL -. "connection.blocked" .-> P
```

Về bản chất:

- **Tốc độ đầu vào** là số message/giây mà publisher muốn gửi.
- **Tốc độ phục vụ** là khả năng broker định tuyến/lưu và consumer hoàn tất công việc trong điều kiện thực tế.
- Nếu đầu vào liên tục cao hơn tốc độ phục vụ, backlog tăng, bất kể queue được cấu hình durable hay publisher có retry.
- Nếu broker/cluster chịu áp lực tài nguyên, publishing có thể bị điều tiết từ nhiều tầng trước khi alarm chính thức xuất hiện.

Ví dụ đơn giản: nguồn phát **1.500 message/giây**, còn downstream chỉ xử lý ổn định **600 message/giây**. Nếu không có giới hạn hay bổ sung capacity, backlog tăng khoảng **900 message/giây**. Sau 30 giây đã có thêm khoảng **27.000 message**. Giả sử payload trung bình 8 KiB, riêng phần body đã khoảng **211 MiB**, **chưa** tính metadata, index, replication, RAM, các lần retry hay overhead của ứng dụng.

Điểm then chốt: **message không biến mất khỏi nhu cầu lưu trữ chỉ vì publisher có thêm threads**. Điều tiết tải phải được thiết kế từ **nguồn sinh việc** cho tới **nơi xác nhận công việc đã hoàn tất**.

## 2. Phân biệt `connection.blocked` với các loại điều tiết tải khác

Không phải mỗi lần `basicPublish` chậm hay queue dài đều sinh ra thông báo `connection.blocked`. RabbitMQ và TCP có các tín hiệu khác nhau:

| Cơ chế | Nguyên nhân thường gặp | Điều ứng dụng quan sát | Biện pháp phù hợp |
| --- | --- | --- | --- |
| **Resource alarm / `connection.blocked`** | Memory vượt watermark, disk free thấp hơn giới hạn | Broker thông báo blocked trên publishing connection hỗ trợ capability; publish có thể bị chặn | Ngừng gửi mới, backpressure, điều tra alarm, chờ unblocked |
| **Internal flow control** | Các thành phần broker không theo kịp nhau, cần điều tiết luồng | Connection có thể có trạng thái `flow`, throughput thấp hoặc dao động | Quan sát publish rate, disk/queue/CPU; giảm tốc độ/giới hạn in-flight |
| **TCP backpressure** | Peer/kernel không đọc kịp socket hoặc network nghẽn | `basicPublish`/socket write chậm, buffer/timeout | Giới hạn buffer/threads, timeout, không spam retry |
| **Publisher confirms chậm** | Broker lưu/replicate chậm, quorum không sẵn sàng, I/O cao | Số outstanding confirms tăng; ACK đến muộn | Cửa sổ in-flight hữu hạn, timeout và `UNKNOWN` |
| **Consumer prefetch** | Giới hạn số delivery chưa ACK | `messages_unacknowledged` và tốc độ giao bị điều tiết | Chỉnh prefetch/concurrency theo tốc độ handler |
| **Queue length/overflow policy** | Queue đạt giới hạn message/byte | Reject/drop/dead-letter tùy policy | Cảnh báo, xử lý quá tải theo hợp đồng dữ liệu |
| **Network/connection failure** | Broker down, mất mạng, heartbeat lỗi | Shutdown/recovery exception, timeout | Recovery có backoff, không nhầm với `connection.unblocked` |

**`basic.qos`/prefetch** điều tiết số delivery chưa ACK ở **phía consumer**; nó **không** giới hạn số message publisher đã gửi hoặc chờ confirm. Ngược lại, `connection.blocked` là tín hiệu broker tác động tới **publishing connection**, không tự động điều khiển tốc độ sinh việc ở HTTP API, database outbox hay cron job.

### Hai trạng thái thường bị nhầm

**`blocked`**: liên quan resource alarm, RabbitMQ chặn hoạt động publish trên connection chịu ảnh hưởng. Đây là một tình trạng cần phản ứng ở lớp publisher.

**`flow`**: trạng thái do flow control nội bộ khi broker điều tiết tốc độ nhận dữ liệu; có thể thay đổi rất nhanh. Không nên chỉ đăng ký `BlockedListener` rồi tin rằng mọi dạng giảm throughput đều phát sinh `handleBlocked`.

Nếu ứng dụng chỉ nhìn log `connection.blocked`, nó có thể **bỏ sót** các trường hợp queue tăng nhanh, publisher confirms chậm hoặc consumer xử lý quá tải **trước khi** broker phát resource alarm.

## 3. Resource alarms: memory và disk

RabbitMQ có các ngưỡng bảo vệ tài nguyên. Khi một node chạm ngưỡng memory hoặc dung lượng disk trống xuống thấp, broker có thể kích hoạt **alarm** và ngăn publisher tiếp tục đưa dữ liệu làm tình trạng tệ hơn. Trong **cluster**, resource alarms có thể được truyền tới các node khác để chặn các publishing connections liên quan; không nên giả định đổi địa chỉ connection sang node khác là đủ thoát alarm.

### 3.1. Memory alarm

Khi memory consumption vượt ngưỡng watermark, RabbitMQ có thể block các publishing connections. Không phải mọi byte RAM dùng đều là **message body chưa tiêu thụ**: metadata, indexes, Erlang processes, connections/channels, queues và các cấu trúc khác cũng dùng bộ nhớ.

Hành động phù hợp:

1. Ngừng hoặc giảm nguồn publish mới thay vì tăng số connection.
2. Đo queue backlog, unacked, publish/ack rates và memory breakdown bằng công cụ vận hành.
3. Kiểm tra consumer đang chậm vì DB, external API, prefetch quá lớn, poison message hoặc retry loop.
4. Kiểm tra queue/message size, stream/quorum queue behavior, workload burst và giới hạn hạ tầng.
5. Khắc phục nguyên nhân tải, sau đó quan sát alarm biến mất và **throughput phục hồi có kiểm soát**.

Không chỉ tăng memory watermark để né alarm: việc thay đổi ngưỡng khi máy thực sự thiếu RAM có thể làm broker chịu rủi ro OOM nghiêm trọng hơn.

### 3.2. Disk alarm

Nếu lượng disk trống xuống dưới ngưỡng được cấu hình, broker có thể block publishing. Disk pressure không nhất thiết xuất hiện vì **queue ready** lớn: dữ liệu queue, quorum logs, streams, database/index files, temporary files và chính sách lưu giữ đều có thể đóng góp.

Hành động phù hợp:

- Kiểm tra disk free, filesystem, volume/PVC, dung lượng/sức khỏe node và các queue/stream giữ dữ liệu.
- Giải quyết backlog qua **consumer hoạt động đúng**, retention, TTL và cleanup theo chính sách đã được phê duyệt.
- Xem việc mở rộng disk/capacity nếu backlog hợp lệ và dự báo tăng.
- **Không xóa/purge queue production** hoặc xóa file dữ liệu broker trực tiếp để “thông disk” khi chưa có kế hoạch bảo toàn/khôi phục dữ liệu.

### 3.3. Tại sao broker chặn publisher nhưng vẫn cần consumer?

Broker cần cho dữ liệu hiện có được **tiêu thụ và ACK** để giải phóng tài nguyên. Vì vậy, trên nhiều trường hợp, **connection chỉ tiêu thụ** vẫn có thể tiếp tục nhận/ACK khi publishing bị chặn. Điều này dẫn đến một nguyên tắc kiến trúc rất quan trọng: **tách publishing connection khỏi consuming connection** khi dịch vụ vừa consume vừa publish, đặc biệt để tránh deadlock ở những workflow phụ thuộc nhau.

Chi tiết block/flow/consumer delivery tùy loại queue, trạng thái node và phiên bản; **không** hiểu rằng resource alarm bảo đảm consumer sẽ luôn chạy bình thường trong mọi tình huống disk/network lỗi.

## 4. `connection.blocked`/`connection.unblocked`: ý nghĩa giao thức

RabbitMQ hỗ trợ mở rộng AMQP 0-9-1 **connection blocked notifications**. Nếu client thỏa thuận capability phù hợp, broker có thể gửi:

```text
connection.blocked(reason)
    # Publishing connection đang bị broker block do resource alarm.

connection.unblocked
    # Alarm gây block đã được giải tỏa cho connection tương ứng.
```

`reason` là chuỗi mô tả từ broker, hỗ trợ logging/chẩn đoán; **không** nên parse chính xác câu chữ rồi dựa vào đó để thực hiện các thao tác nguy hiểm. Với Java client, dùng `BlockedListener`; với Spring AMQP, có thể quan sát các sự kiện blocked/unblocked mà ConnectionFactory phát ra theo phiên bản/framework.

### Timeline minh họa

```mermaid
sequenceDiagram
    participant API as API / scheduler
    participant PUB as Publisher
    participant MQ as RabbitMQ
    participant Q as Queue
    API->>PUB: New work evt-42
    PUB->>MQ: basic.publish(evt-42)
    MQ->>Q: Route/lưu message
    MQ-->>PUB: Publisher confirm ACK evt-42
    Note over MQ: Memory hoặc disk alarm kích hoạt
    MQ-->>PUB: connection.blocked(reason)
    PUB-->>API: Bắt đầu backpressure / tạm ngừng admission
    Note over PUB: Không mở thêm hàng đợi RAM vô hạn
    Note over Q: Consumer tiếp tục xử lý nếu khả dụng
    Q-->>MQ: ACK từ consumer giải phóng tài nguyên
    Note over MQ: Alarm được giải tỏa
    MQ-->>PUB: connection.unblocked
    PUB->>PUB: Chỉ mở lại có kiểm soát
```

**Các giới hạn cần nhớ:**

- Callback `blocked` **không đồng nghĩa mọi message trước đó đều thất bại**; phải kiểm publisher confirms/returns cho từng publish.
- Khi connection bị chặn, một lần publish đã phát nhưng **chưa có confirm** có trạng thái không chắc chắn; không retry vô hạn để tạo message trùng.
- `unblocked` **không** có nghĩa broker và consumers đã trở lại hoàn toàn bình thường; nên ramp-up theo ngưỡng, quan sát confirm latency, backlog và alarms.
- Nếu connection **đóng** trong lúc blocked, có thể không nhận `unblocked`; phải xử lý shutdown/recovery và đồng bộ lại trạng thái sau reconnect.
- Nếu client không hỗ trợ/không thỏa thuận capability, hoặc nguồn chậm là flow/TCP thay vì alarm, callback có thể không xuất hiện. Cần **timeout, metrics và backpressure chủ động** ngoài blocked listener.

## 5. Thiết kế phản ứng: `RUNNING → PAUSED → RECOVERING`

Một publisher có thể quản lý trạng thái như sau:

```mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> PAUSED: connection.blocked / resource alarm
    RUNNING --> DEGRADED: confirm latency, backlog quá ngưỡng
    DEGRADED --> PAUSED: Quá tải kéo dài hoặc budget hết
    PAUSED --> RECOVERING: connection.unblocked và broker sẵn sàng
    RECOVERING --> RUNNING: Confirm/queue metrics ổn định
    RECOVERING --> PAUSED: Alarm quay lại / latency quá lớn
    RUNNING --> STOPPING: SIGTERM / deploy
    PAUSED --> STOPPING: SIGTERM / deploy
    DEGRADED --> STOPPING: SIGTERM / deploy
    RECOVERING --> STOPPING: SIGTERM / deploy
    STOPPING --> STOPPED: Bảo toàn công việc và đóng kết nối
```

### Mỗi trạng thái làm gì?

| Trạng thái | Admission mới | Publish từ outbox | Tín hiệu chuyển |
| --- | --- | --- | --- |
| `RUNNING` | Nhận trong quota | Gửi theo in-flight limit | Broker healthy, capacity còn |
| `DEGRADED` | Hạn chế tốc độ/ưu tiên | Giảm batch và concurrency | Queue age, confirm latency tăng |
| `PAUSED` | Từ chối hoặc chỉ lưu bền vững trong quota còn | Dừng lấy batch mới, giữ pending/unknown | `connection.blocked`, alarm hoặc ngưỡng ứng dụng |
| `RECOVERING` | Mở giới hạn nhỏ | Thử lại theo backoff và ramp-up | Unblocked + checks đạt |
| `STOPPING` | Không nhận việc mới không có nguồn bền vững | Hoàn tất/đối soát phần đã nhận trong deadline | Lifecycle của ứng dụng |

**Không biến `unblocked` thành lệnh `drainAll()` bằng cách publish hàng triệu message ngay lập tức.** Khi broker vừa hồi phục, lượng message dồn ở outbox có thể lớn; nếu tất cả replica cùng xả hết, alarm có thể lập tức tái xuất hiện. Dùng **rate limit, concurrency cap, jitter và ramp-up**.

## 6. Backpressure phải đi ngược tới nguồn tạo công việc

Nếu `connection.blocked` chỉ được xử lý bằng việc ngừng gọi `basicPublish()` nhưng HTTP API vẫn nhận thêm vô hạn sự kiện vào RAM, publisher **chưa thực sự có backpressure**. Tắc nghẽn vẫn tăng theo thời gian, chỉ chuyển từ broker tới heap hoặc database.

### 6.1. Đường dữ liệu có giới hạn

```mermaid
flowchart LR
    API["HTTP / scheduled producer"] --> AD{"Admission gate<br/>quota + deadline"}
    AD -->|Còn capacity| O["Outbox DB<br/>bounded retention/quotas"]
    AD -->|Hết capacity| REJ["429 / 503 / defer"]
    O --> R["Outbox relay<br/>claim batch có giới hạn"]
    R --> W{"Blocked? Có permit?"}
    W -->|Có| P["Publisher<br/>in-flight limit"]
    W -->|Không| PAUSE["Không lấy thêm batch<br/>backoff + alert"]
    P --> MQ["RabbitMQ"]
    MQ -. "blocked/unblocked" .-> W
```

Mỗi điểm có **giới hạn rõ ràng**:

| Tầng | Giới hạn cần đặt | Hậu quả nếu không đặt |
| --- | --- | --- |
| HTTP/API admission | Request rate, concurrent requests, request body size | Request backlog, thread pool cạn, API timeout |
| Local publish buffer | Số item/bytes tối đa, thời gian chờ enqueue | OOM khi broker bị block |
| Outbox/database | Dung lượng/tuổi record, write throughput, storage quota, retention | Disk/DB nghẽn khi backlog kéo dài |
| Relay | Batch size, số workers, số leased records, retry rate | Nhiều record bị claim nhưng không bao giờ gửi xong |
| Publisher confirm window | Số message/bytes đang chờ confirm | Map outstanding và client memory không giới hạn |
| RabbitMQ queue | TTL, max-length/bytes, consumer capacity và policies | Resource alarm, backlog vượt SLA |
| Consumer/downstream | Prefetch, worker concurrency, DB/API rate limits | Unacked backlog, DB quá tải, retry nóng |

Nếu không thể giảm nguồn phát, **tổng dữ liệu phải nằm ở đâu đó**: broker, RAM, DB, object storage hoặc bị từ chối/loại theo chính sách. Không có cách dùng RabbitMQ nào khiến tốc độ tích lũy dương vô hạn mà vẫn giữ mọi message trong dung lượng hữu hạn.

### 6.2. Ba lựa chọn hợp lệ khi không còn capacity

**Lựa chọn A — Từ chối ngay:** trả HTTP `429 Too Many Requests` nếu khách hàng vượt quota hoặc `503 Service Unavailable` khi hạ tầng tạm không phục vụ; có thể kèm `Retry-After` theo chính sách. Chỉ được nói “yêu cầu bị từ chối” khi ứng dụng **chưa cam kết lưu bền vững** công việc đó.

**Lựa chọn B — Nhận vào nguồn bền vững có giới hạn:** ghi yêu cầu vào **transactional outbox/job store** cùng transaction nghiệp vụ, sau đó trả `202 Accepted` theo hợp đồng. Outbox vẫn phải có quota, expiry/retention và cách ngừng admission khi chạm trần. Không được dùng database như một “queue vô hạn” chỉ vì nó bền vững hơn RAM.

**Lựa chọn C — Tạm dừng lấy việc từ nguồn:** nếu công việc đến từ một queue khác, stream, scheduler hoặc file batch, có thể **pause poll**, giảm prefetch, dừng claim batch mới hoặc giảm concurrency; không ACK input trước khi bảo toàn hiệu ứng/ý định output.

Ba lựa chọn có thể được phối hợp theo ưu tiên nghiệp vụ: lệnh thanh toán quan trọng ưu tiên outbox có quota; metrics không quan trọng có thể sampling/drop theo chính sách; batch import có thể dừng lấy việc rồi tiếp tục sau.

### 6.3. Khi nào nên trả 429, 503, 202?

| Trường hợp | Phản hồi gợi ý | Điều kiện |
| --- | --- | --- |
| Client vượt quota riêng | `429 Too Many Requests` | Request chưa được tiếp nhận; client có cách retry |
| Broker bị alarm và không còn chỗ giữ bền vững | `503 Service Unavailable` | Không hứa đã nhận công việc; retry theo policy |
| DB/outbox đã commit yêu cầu bền vững | `202 Accepted` | Có ID để tra cứu và lịch xử lý lại rõ ràng |
| Đồng bộ nghiệp vụ yêu cầu hoàn tất tức thời nhưng downstream chưa xong | Không trả `200 Completed` chỉ vì đã publish | Dùng async status, timeout/correlation phù hợp |
| Sự kiện có thể mất theo thiết kế | Có thể drop/sampling có kiểm soát | Được phê duyệt rõ, có metric dropped |

**Tránh bẫy:** `202 Accepted` không phải “RabbitMQ đã xác nhận lưu và consumer xử lý”. Nó chỉ là **cam kết API đã nhận yêu cầu theo hợp đồng**, thường sau khi commit vào một nơi bền vững. Nếu ứng dụng chỉ `queue.offer()` vào heap rồi trả 202, có thể làm mất việc khi pod bị kill.

## 7. Thiết kế hàng đợi nội bộ: giới hạn theo **count và bytes**

Một hàng đợi bounded theo số message chưa chắc đủ an toàn nếu body size biến động lớn. Ví dụ 10.000 message 1 KiB khác hẳn 10.000 message 1 MiB.

### 7.1. Chọn cấu trúc bounded

Với Java:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

record OutgoingEvent(String eventId, byte[] body) {}

BlockingQueue<OutgoingEvent> buffer =
        new ArrayBlockingQueue<>(500);

// Không chờ vô hạn khi broker không thể nhận thêm dữ liệu.
boolean acceptedIntoRam = buffer.offer(event);
if (!acceptedIntoRam) {
    // Không báo accepted với request chưa lưu bền vững.
    throw new IllegalStateException("Local outbound buffer is full");
}
```

`event` là dữ liệu do ứng dụng cấp. Đoạn code chỉ chứng minh **bounded count**, không đảm bảo độ bền, và không đưa ra một API production hoàn chỉnh. Với payload lớn, cần **max body size** và giới hạn tổng memory; có thể dùng **claim-check pattern** (body ở object storage, message chỉ chứa tham chiếu) khi phù hợp.

### 7.2. Điều kiện race giữa block và enqueue

```text
T0  API kiểm tra gate=RUNNING
T1  RabbitMQ gửi connection.blocked
T2  Callback đặt gate=PAUSED
T3  API vẫn enqueue từ quyết định T0
```

Đây là race phổ biến. Không thể coi một `if (!blocked)` đơn lẻ là **transaction admission**:

- Nếu buffer đã được chấp nhận, đảm bảo event có **nơi lưu bền vững** hoặc được theo dõi để xử lý.
- Admission logic phải có **giới hạn cứng**, kể cả khi block vừa xuất hiện.
- Với yêu cầu “không nhận thêm sau khi pause”, cần coordinator/lock hoặc transaction trạng thái nhận việc; dù vậy, **cửa sổ broker block sau khi đã chọn gửi** vẫn tồn tại.
- Trong mọi trường hợp, sự cố sau admission không được làm ứng dụng **im lặng đánh rơi dữ liệu mà API đã cam kết**.

### 7.3. Bounded buffer không thay thế rate control

Một buffer 500 messages có thể đầy trong vài mili giây nếu spike quá lớn. Sau khi hết buffer phải có **policy rõ**: block request trong thời hạn nhỏ, trả 429/503, chuyển công việc tới durable store có quota, hoặc giảm upstream rate. Không mở thêm 500.000 `CompletableFuture` để “chờ sau” vì future cũng tiêu tốn memory và có thể kéo dài vô hạn.

## 8. Java client: nhận thông báo broker blocked/unblocked

RabbitMQ Java client cung cấp `BlockedListener` cho một **connection**. Đây là chỗ ứng dụng biết broker đang block publishing. **Callback chỉ cập nhật trạng thái/metric và đánh tín hiệu**, không được giữ callback thread bằng sleep, truy vấn database kéo dài hoặc thử publish liên tục.

```java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import java.util.concurrent.atomic.AtomicBoolean;

public final class BrokerBlockGate {
    private final AtomicBoolean brokerBlocked = new AtomicBoolean(false);
    private final AtomicBoolean stopping = new AtomicBoolean(false);

    public void attach(Connection connection) {
        connection.addBlockedListener(new BlockedListener() {
            @Override
            public void handleBlocked(String reason) {
                brokerBlocked.set(true);
                // Không log payload/credentials; chỉ reason và connection name.
                System.err.println("RabbitMQ publisher connection blocked: "
                        + reason);
                // Metric: blocked=1, blocked_since_timestamp, alert.
            }

            @Override
            public void handleUnblocked() {
                brokerBlocked.set(false);
                System.out.println("RabbitMQ publisher connection unblocked");
                // Đánh tín hiệu cho relay có kiểm soát, không drain ồ ạt.
            }
        });
    }

    public boolean mayStartPublishAttempt() {
        return !stopping.get() && !brokerBlocked.get();
    }

    public void stop() {
        stopping.set(true);
    }
}
```

**Ý nghĩa:**

1. Listener gắn với **connection publisher** và theo dõi trạng thái resource alarm được broker thông báo.
2. `AtomicBoolean` giúp luồng relay nhìn thấy thay đổi mà không phụ thuộc một biến thường thiếu visibility.
3. `mayStartPublishAttempt()` chỉ là **một trong nhiều gate**: ứng dụng vẫn cần **in-flight limit**, timeout và capacity check.
4. `handleUnblocked()` cho biết nguyên nhân blocked đã được broker giải tỏa cho connection, **không phải cam kết** mọi queue/disk/consumer đã khỏe hoặc có thể gửi vô hạn.
5. Nếu connection đóng trong khi blocked, một **connection mới cần được khởi tạo/tích hợp gate lại** theo lifecycle; không đợi unblocked của connection đã mất.

### Chú ý vòng đời connection

Nếu ứng dụng dùng **automatic connection recovery**, cần xác minh phiên bản Java client có duy trì listeners và theo dõi blocked/unblocked thế nào sau recovery. Kể cả có khôi phục callback, **trạng thái `brokerBlocked=false` cục bộ sau reconnect không chứng minh tài nguyên cluster đã ổn**; chỉ bắt đầu gửi theo policy với giới hạn nhỏ và xác minh confirms/alarm. Không dùng `isOpen()` hoặc `BlockedListener` làm một health check duy nhất.

## 9. Java: publisher relay chỉ thử gửi khi còn permit và còn capacity

Đây là **mẫu một luồng publish một lần**, sử dụng record từ **outbox bền vững** (không lấy từ RAM-only queue). Thứ tự quan trọng là:

1. Relay claim một record đã commit trong outbox, có lease/timeout.
2. Chỉ thử publish khi admission gate cho phép.
3. Đặt `messageId=eventId`, `deliveryMode=2`, bật confirm mode trên channel.
4. Khi confirm ACK **và routing outcome phù hợp**, ghi trạng thái broker-confirmed vào outbox.
5. Khi NACK/timeout/connection lỗi, **không xóa event**; ghi trạng thái cần retry/unknown để phục hồi.
6. Giới hạn số record in-flight, không claim hàng triệu record khi blocked.

### Khung code Java

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeoutException;

public final class SingleThreadedOutboxSender {
    public enum Outcome {
        PAUSED, BROKER_CONFIRMED, UNROUTABLE, NEEDS_RECONCILIATION
    }

    private final Channel publishChannel;
    private final BrokerBlockGate gate;
    private final Set<String> returnedIds = ConcurrentHashMap.newKeySet();

    public SingleThreadedOutboxSender(
            Channel channel, BrokerBlockGate gate) throws IOException {
        this.publishChannel = channel;
        this.gate = gate;
        publishChannel.confirmSelect();
        publishChannel.addReturnListener(
                (code, reason, exchange, key, properties, body) -> {
                    returnedIds.add(properties.getMessageId());
                });
    }

    // Chỉ MỘT luồng gọi hàm này trên channel; mỗi lần chỉ một
    // publish outstanding để dễ giải thích correlation/timeout.
    public Outcome sendOne(String eventId, byte[] jsonPayload)
            throws InterruptedException {
        if (!gate.mayStartPublishAttempt()) {
            return Outcome.PAUSED;
        }

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .deliveryMode(2)
                .contentType("application/json")
                .build();
        try {
            publishChannel.basicPublish(
                    "orders.events", "order.paid", true,
                    properties, jsonPayload);

            publishChannel.waitForConfirmsOrDie(5_000);
            if (returnedIds.remove(eventId)) {
                return Outcome.UNROUTABLE;
            }
            return Outcome.BROKER_CONFIRMED;
        } catch (IOException | TimeoutException failure) {
            // Không được coi các attempt này chắc chắn chưa tới broker.
            return Outcome.NEEDS_RECONCILIATION;
        }
    }
}
```

**Giới hạn thiết kế có chủ ý:** khung này chỉ phù hợp minh họa **một publishing channel do một thread sở hữu và tối đa một message outstanding**. `returnedIds` được dùng để tương quan với `eventId` trong phạm vi demo; phiên thật phải đảm bảo **eventId duy nhất**, xử lý late callbacks sau timeout, reset/hủy session có trạng thái chưa rõ, và không reuse channel khi outcome mơ hồ. Timeout không nhất thiết đi kèm broker NACK; ví dụ gộp vào `NEEDS_RECONCILIATION` để **không tuyên bố một false success**.

Hàm `sendOne` **không tự ghi DB**. Phần gọi phải có transaction outbox/lease và cập nhật status theo `Outcome`; nếu `BROKER_CONFIRMED` mà ghi DB thất bại thì retry có thể tạo bản sao trùng, nên consumer phải **idempotent**. Nếu `PAUSED`, relay nên **release/để nguyên lease** theo chính sách mà **không tạo thêm record trong RAM**. Không chạy sender thử gửi lại ngay trong một vòng `while(true)` không sleep/backoff.

### Vì sao vẫn cần timeout nếu đã có BlockedListener?

Một cuộc gọi bắt đầu **trước lúc** block notification tới vẫn có thể bị trì hoãn. Các trường hợp network partition, node restart, quorum unavailable hoặc flow/TCP backpressure cũng có thể **không phát blocked callback**. Chờ confirms với deadline hữu hạn và giữ nguồn bền vững để retry sau là biện pháp độc lập.

## 10. Throughput cao: giới hạn số publisher confirms đang chờ

Mẫu Java ở mục 9 gửi tuần tự nên dễ hiểu nhưng có throughput hạn chế. Trong hệ thống thực, publisher thường dùng **asynchronous publisher confirms** với nhiều message in-flight. Cách này **phải có cửa sổ hữu hạn**, nếu không broker blocked sẽ làm map outstanding/futures tăng mãi.

### 10.1. Mô hình cửa sổ in-flight

```text
Outbox relay (đã có durable records)
     |
     v
Semaphore(200 permits)  -> Hết permit: không claim thêm/gửi thêm
     |
     v
publish(seqNo,eventId)  -> pending[seqNo] = eventId
     |
     +--- Broker basic.ack/nack(seqNo, multiple)
     |      |
     |      +--> Ghi outcome vào durable outbox
     |      +--> Giải phóng đúng permit của event tương ứng
     |
     +--- Timeout / channel close
            |
            +--> Đánh dấu UNKNOWN, đối soát phiên/generation
            +--> Không gửi lại hàng loạt trong callback
```

Ví dụ, giới hạn **200 message đang chờ confirm** không có nghĩa broker chỉ chứa 200 message; nó chỉ hạn chế những publish đã phát nhưng **chưa có kết quả** từ phía client. Nếu mỗi payload rất lớn, nên giới hạn **tổng bytes outstanding** ngoài giới hạn số lượng.

### 10.2. Cẩn thận với `multiple`

RabbitMQ có thể xác nhận nhiều publish bằng một confirm ACK/NACK có `multiple=true`. Nếu map sequence là:

```text
pending:
  seq=101 -> evt-a
  seq=102 -> evt-b
  seq=103 -> evt-c
  seq=104 -> evt-d

basic.ack(deliveryTag=103, multiple=true)
```

Ứng dụng phải giải quyết **các sequence outstanding <= 103** trong cùng publishing channel, không chỉ event `103`. Cần **giải phóng permit đúng một lần cho mỗi item**; không giải phóng thêm permit khi callback tới trễ, channel reconnect hoặc cùng item bị xử lý hai lần.

### 10.3. Giới hạn không phải chỉ là biến `inFlightCount`

Một triển khai production cần kiểm soát:

- **Atomic admission:** không có nhiều publishing threads cùng vượt ngưỡng permit trước khi tăng counter.
- **Channel ownership:** không tùy tiện chia sẻ một `Channel` giữa nhiều threads; nếu dùng nhiều channel thì mỗi channel có sequence/map/generation riêng.
- **Kết quả durable:** trước khi loại bỏ event khỏi nguồn outbox, cần trạng thái confirm/return đủ điều kiện và xử lý lỗi ghi DB.
- **Late confirms:** callback đến sau timeout không được giải phóng permit hai lần hoặc cập nhật sai một event đã được retry trên channel thế hệ mới.
- **Connection lost:** outstanding từ channel cũ phải được phân loại `UNKNOWN`/reconciliation; không đem sequence cũ sang channel mới.
- **Callback non-blocking:** không làm DB I/O kéo dài ngay trong callback AMQP; đưa việc cập nhật DB qua executor/queue kết quả **cũng có giới hạn** và có phương án phục hồi nếu kết quả chưa được persist.

**Publisher confirm ACK không chứng minh consumer xử lý thành công**; nếu một queue có backlog lớn, broker vẫn có thể xác nhận publish hợp lệ trong khi API downstream đã không theo kịp. Vì vậy, điều tiết theo **confirm latency** là cần thiết nhưng chưa đủ: cần xem **message age, backlog và business completion lag**.

## 11. Spring AMQP: theo dõi blocked/unblocked và điều tiết `RabbitTemplate`

Trong Spring AMQP, publisher thường dùng `RabbitTemplate` với `CachingConnectionFactory`. Có thể theo dõi **connection blocked/unblocked application events** được phát bởi phần kết nối hỗ trợ tính năng này.

### 11.1. Ví dụ nhận sự kiện Spring

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.amqp.rabbit.connection.ConnectionBlockedEvent;
import org.springframework.amqp.rabbit.connection.ConnectionUnblockedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public final class RabbitPublishAlarmState {
    private final AtomicBoolean blocked = new AtomicBoolean(false);

    @EventListener
    public void onBlocked(ConnectionBlockedEvent event) {
        blocked.set(true);
        // Cập nhật metric và đánh tín hiệu pause cho outbox relay.
        System.err.println("RabbitMQ publishing connection BLOCKED");
    }

    @EventListener
    public void onUnblocked(ConnectionUnblockedEvent event) {
        blocked.set(false);
        // Ramp-up sau khi xác minh connectivity/metrics; không drain vô hạn.
        System.out.println("RabbitMQ publishing connection UNBLOCKED");
    }

    public boolean brokerBlocked() {
        return blocked.get();
    }
}
```

Các class/event và cơ chế phát phụ thuộc **phiên bản Spring AMQP, ConnectionFactory thực tế và cấu hình connection**; cần kiểm tra dependency của dự án. Đoạn mã nêu cách dùng `@EventListener`, **không** cam kết mọi sự cố flow control, network hoặc mọi connection khác nhau luôn tạo cùng một event.

Nếu ứng dụng có **nhiều ConnectionFactory**, một `AtomicBoolean` toàn cục có thể không đủ để biết **connection publisher nào** bị blocked. Hãy gắn **identity của connection/factory**, theo dõi trạng thái theo đúng đường gửi và tránh việc `unblocked` của connection A làm ứng dụng bỏ qua `blocked` còn tồn tại trên connection B.

### 11.2. Cấu hình confirms và returns

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Ví dụ trên chỉ thể hiện **publisher confirm/return**, **không tự bật backpressure ở API hoặc outbox relay**. Những thuộc tính cần kiểm tra với phiên bản Spring Boot/Spring AMQP hiện hành của dự án, đặc biệt khi dùng ConnectionFactory tự tạo và nhiều connection.

### 11.3. `RabbitTemplate` gửi có correlation

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate template;
    private final RabbitPublishAlarmState alarmState;
    private final OutboxRepository outbox; // Interface nghiệp vụ tự cài đặt.

    public OrdersPublisher(
            RabbitTemplate template,
            RabbitPublishAlarmState alarmState,
            OutboxRepository outbox) {
        this.template = template;
        this.alarmState = alarmState;
        this.outbox = outbox;
    }

    public void trySendFromOutbox(String eventId, Object event) {
        // Record phải đã được ghi bền vững trước khi tới đây.
        if (alarmState.brokerBlocked()) {
            outbox.defer(eventId, "rabbitmq-blocked");
            return;
        }

        CorrelationData cd = new CorrelationData(eventId);
        try {
            template.convertAndSend(
                    "orders.events",
                    "order.paid",
                    event,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    cd);
        } catch (RuntimeException ex) {
            outbox.markUnknown(eventId, ex);
            return;
        }

        cd.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                outbox.markUnknown(eventId, error);
            } else if (!confirm.isAck()) {
                outbox.markRetryable(eventId, "publisher-nack");
            } else if (cd.getReturned() != null) {
                outbox.markRoutingFailed(eventId);
            } else {
                outbox.markBrokerConfirmed(eventId);
            }
        });
    }
}
```

**Các giới hạn phải bổ sung trước production:**

1. `OutboxRepository` và các phương thức `defer/mark...` là **hợp đồng chưa có implementation**; ví dụ này **không** phải class tự chạy. Thao tác cập nhật DB phải bền vững, có retry, xử lý lỗi và không chặn thread callback quá lâu.
2. Chỉ thử gửi khi **còn permit/in-flight budget** và record outbox được claim hợp lệ. Ví dụ chưa có semaphore, lease hoặc durable result executor.
3. `RabbitTemplate.convertAndSend` trả về bình thường **không chứng minh broker đã xác nhận**; chỉ `CorrelationData`/confirm callback mới phản ánh chặng ấy.
4. `ConnectionBlockedEvent` có thể xảy ra **sau bước kiểm gate**. Nếu broker chặn giữa lúc gửi, outbox record phải giữ trạng thái cần retry/unknown theo deadline.
5. Callback confirm/return có thể đến muộn hoặc không đến trước shutdown; không bỏ record outbox khi future chưa có outcome.
6. Nếu nhiều lần gửi lại cùng `eventId` chạy đồng thời, phải quản lý attempts/generation để một callback cũ không ghi đè kết quả mới. Dùng `eventId` cho business identity và attempt ID cho correlation nếu cần.
7. `event` cần converter/schema phù hợp; không log nguyên payload nhạy cảm.

### 11.4. Listener container và ACK không phải publisher confirm

`@RabbitListener` phía consumer có **ACK mode và prefetch** riêng. `AcknowledgeMode.AUTO` trong Spring thường ACK sau khi listener xử lý thành công; nó **khác** AMQP `autoAck=true`. Nếu consumer không xử lý kịp, tăng publisher threads không làm tăng tốc độ hoàn tất nghiệp vụ.

Khi ứng dụng vừa nhận message vừa publish sự kiện mới:

```text
RabbitMQ input queue → Spring @RabbitListener → DB transaction
                                         |
                                         +→ outbox → RabbitTemplate → output exchange
```

Nếu connection dùng để publish bị blocked, việc **dùng cùng physical connection cho consumer và publisher** có thể khiến thao tác ACK/response của consumer cũng bị ảnh hưởng, tạo nguy cơ vòng chờ lẫn nhau. Cân nhắc **publisher connection riêng** với consumer connection theo khả năng cấu hình của `CachingConnectionFactory`/framework; kiểm thử thực tế trên phiên bản đang triển khai.

Đặc biệt, không ACK message đầu vào **chỉ vì đã enqueue output vào RAM**. Nếu việc tạo event output là một phần của nghiệp vụ, nên commit **DB change + outbox intent** trước khi ACK input, sau đó relay tiếp tục gửi khi broker unblocked.

## 12. Tách publishing connection khỏi consuming connection

Đây là một kiến trúc giảm nguy cơ deadlock quan trọng:

```mermaid
flowchart TB
    APP["Service vừa consume vừa publish"] --> CC["Consumer connection riêng"]
    APP --> PC["Publisher connection riêng"]
    CC <-->|"deliver / consumer ACK"| IQ["Input queue"]
    PC -->|"publish + publisher confirms"| EX["Output exchange"]
    EX --> OQ["Output queue"]
    RM["Resource alarm"] -. "connection.blocked" .-> PC
```

**Tình huống nguy hiểm nếu dùng chung connection:**

1. Consumer nhận `job-A` từ queue vào.
2. Handler phải publish `result-A` trước khi ACK `job-A`.
3. RabbitMQ phát resource alarm và block connection cũng đang publish.
4. Publisher không lấy được confirm; handler tiếp tục chờ.
5. Consumer chưa ACK `job-A`, nên message còn unacked, tài nguyên có thể không được giải phóng như mong đợi.

Tách connection **không tự giải quyết** mọi dạng deadlock nghiệp vụ, nhưng giúp thao tác consumer ACK có đường vận hành độc lập hơn với blocked publisher. Giải pháp tốt hơn cho hiệu ứng output quan trọng là **durable outbox**: handler commit business result + outbox, ACK input, rồi relay publish output sau khi resource alarm giải tỏa.

**Không mở một connection mới mỗi khi nhận `connection.blocked`.** Connection mới vẫn có thể bị block vì alarm cluster-wide, đồng thời làm tăng sockets, Erlang processes, memory và tải broker. Tách **theo vai trò từ thiết kế**, không phải luân phiên kết nối để né hạn chế bảo vệ tài nguyên.

## 13. Transactional outbox: nguồn công việc bền vững, **không phải nơi tích lũy vô hạn**

Khi sự kiện xuất phát từ một **database transaction**, cách giảm nguy cơ mất message là ghi **business change + outbox event** trong cùng transaction. Một relay khác gửi record từ outbox sang RabbitMQ. Nếu broker blocked, relay tạm ngừng, còn record đã commit vẫn nằm trong DB để gửi sau.

```mermaid
sequenceDiagram
    participant API as HTTP API
    participant DB as Orders DB + outbox
    participant RELAY as Outbox relay
    participant MQ as RabbitMQ
    API->>DB: Transaction: ghi order + event evt-42
    DB-->>API: Commit OK
    API-->>API: Trả ACCEPTED theo hợp đồng
    RELAY->>DB: Claim batch nhỏ, có lease
    MQ-->>RELAY: connection.blocked
    RELAY->>RELAY: Tạm ngừng gửi/claim batch mới
    Note over DB: evt-42 vẫn là record cần gửi
    MQ-->>RELAY: connection.unblocked
    RELAY->>RELAY: Ramp-up, lấy permit
    RELAY->>MQ: basic.publish(evt-42)
    MQ-->>RELAY: publisher confirm ACK
    RELAY->>DB: Đánh dấu broker-confirmed
```

### 13.1. Trạng thái outbox đề xuất

| State | Ý nghĩa | Khi broker blocked |
| --- | --- | --- |
| `PENDING` | Ý định publish đã commit | Giữ nguyên, chưa claim thêm nếu gate đóng |
| `LEASED`/`IN_FLIGHT` | Một relay đã claim và đang chuẩn bị/gửi | Lease hữu hạn; chờ trong budget |
| `BROKER_CONFIRMED` | Confirm ACK + routing outcome đạt hợp đồng | Có thể không retry, chờ business processing riêng |
| `RETRYABLE` | Cần thử lại theo policy | Backoff, không retry nóng khi broker blocked |
| `UNKNOWN` | Timeout/mất connection, không rõ đã được broker nhận chưa | Reconcile hoặc retry cùng eventId với consumer idempotent |
| `ROUTING_FAILED` | Return/no route theo hợp đồng | Cảnh báo topology, không spam gửi lại ngay |
| `FAILED_FINAL` | Lỗi validation/business contract cần can thiệp | Không tự tái gửi vô hạn |

Các trạng thái trên là **thiết kế của ứng dụng**, không phải trạng thái RabbitMQ tự cung cấp. Nếu nhiều replicas relay, cần lease/claim atomically và deadline để tránh xử lý một record cùng lúc ngoài ý muốn. Một relay crash có thể để lại `LEASED` nhưng không gửi; lease expiry/recovery phải cho phép phiên mới nhận lại record.

### 13.2. Outbox cũng phải giới hạn dung lượng

Một outbox không giới hạn có thể làm đầy database khi broker bị blocked nhiều giờ. Cần đặt:

- **Ngưỡng dung lượng tổng** cho table/partition, theo số record và tổng bytes.
- **Quotas theo tenant, workload hoặc priority**, tránh một client làm tất cả công việc khác kẹt.
- **Tuổi outbox pending tối đa theo SLA**, kèm alert sớm, *không chỉ tự xóa* record nghiệp vụ quan trọng khi hết SLA.
- **Backpressure ở thời điểm transaction/admission**, nếu không còn dung lượng bền vững để nhận thêm yêu cầu.
- **Retention cho record confirmed** có kế hoạch, đồng thời giữ đủ dữ liệu để đối soát/replay theo chính sách.
- **Batch claim nhỏ và hữu hạn**, có lease timeout, job visibility và retry backoff.
- **Phân lớp bảo mật/PII**, tránh lưu body nhạy cảm lâu hơn cần thiết; có thể lưu tham chiếu object storage thay vì nhúng payload lớn.

### 13.3. Tình huống tưởng là an toàn nhưng không an toàn

```text
HTTP 200 OK
   |
   +-- đã thêm event vào ConcurrentLinkedQueue trong heap
   |
   +-- RabbitMQ connection.blocked
   |
   +-- Pod bị SIGKILL / OOM
   |
   +-- Toàn bộ event còn ở heap biến mất
```

Không được đồng nhất **“đã queue trong Java”** với **“đã lưu bền vững”**. Nếu API đã hứa tiếp nhận công việc quan trọng, nó phải có cơ chế ghi vào DB/durable job store trước khi trả thành công; nếu quota đã đầy và không thể ghi thì phải từ chối minh bạch.

### 13.4. RabbitMQ bị blocked trong lúc relay xử lý batch

Không nên đánh dấu toàn bộ batch là `FAILED` chỉ vì blocked event. Có thể một số message đã được broker nhận và confirm, số khác chưa được gửi hoặc chưa có kết quả. Cần phân biệt:

1. **Chưa gọi publish:** record vẫn pending/leased, dễ thử lại.
2. **Đã publish, nhận confirm ACK:** ghi confirmed theo ID.
3. **Đã publish, nhận confirm NACK/return:** xử lý theo loại lỗi, không tuyên bố confirmed.
4. **Đã publish, confirm chưa tới vì blocked/connection down:** ghi `UNKNOWN` nếu quá thời hạn; retry idempotent, tránh kết luận broker chưa nhận.

Nếu message được publish **hai lần** trong quá trình recover, một queue có thể nhận **hai bản sao từ hai publish attempts**. Consumer cần chống trùng bằng `eventId`/business key; publisher confirms **không** cung cấp exactly-once end-to-end.

## 14. Tính toán capacity và thời gian được phép tích lũy

Để tránh hệ thống đầy dần mà không biết, cần xác định **tốc độ tăng tồn kho công việc** và **ngân sách dung lượng**.

### 14.1. Công thức tốc độ backlog

Trong một khoảng có tốc độ tương đối ổn định:

\[
\Delta Q \approx (\lambda_{\mathrm{in}}-\lambda_{\mathrm{out}})\times T
\]

Trong đó:

- \(\lambda_{\mathrm{in}}\): tốc độ nhận công việc, message/giây.
- \(\lambda_{\mathrm{out}}\): tốc độ công việc được xử lý/loại khỏi backlog hợp lệ, message/giây.
- \(T\): thời gian trạng thái này kéo dài, giây.
- Nếu \(\lambda_{\mathrm{in}}\le\lambda_{\mathrm{out}}\), backlog có thể không tăng trong điều kiện giả định; nếu broker **đang blocked**, tốc độ publish tới broker có thể gần 0 và backlog chuyển sang tầng outbox/upstream.

Ví dụ:

```text
Tốc độ nguồn:              1.500 event/s
Tốc độ relay xử lý được:     600 event/s
Tốc độ tăng backlog:         900 event/s
Trong 30 giây:             27.000 event
Payload trung bình:         8 KiB/event
Chỉ riêng body:            ~211 MiB
```

Con số trên **không phải dung lượng thực tế cần cấp** vì còn index, properties, retention, replication, overhead, retries, DB pages, WAL, compression và biến động payload. Cần đo **p95/p99 payload size**, burst traffic và recovery throughput khi chọn ngưỡng.

### 14.2. Tốc độ phục hồi sau khi broker unblocked

Giả sử nguồn trở lại mức **500 event/s**, relay có thể an toàn đẩy **1.000 event/s** và consumer/downstream cũng chịu được. Tốc độ **drain backlog ròng** chỉ khoảng **500 event/s**; để giảm 27.000 event về 0 sẽ cần ít nhất khoảng **54 giây** trong mô hình lý tưởng, chưa kể retry hay bottleneck khác.

Nếu nguồn vẫn phát **1.500 event/s** nhưng capacity thực chỉ **1.000 event/s**, backlog **không bao giờ giảm** chỉ vì `connection.unblocked`. Phải **giảm admission, tăng năng lực xử lý end-to-end, điều chỉnh retention/quota có chủ đích** hoặc thay đổi mô hình nghiệp vụ.

### 14.3. Các ngưỡng thiết kế nên có

| Thông số | Câu hỏi cần trả lời |
| --- | --- |
| `maxInFlightMessages` | Broker confirm chậm bao lâu thì map/futures bị đầy? |
| `maxInFlightBytes` | Nếu có một message 10 MiB, count limit còn đủ an toàn không? |
| `maxOutboxBytes` | Nếu broker bị block 15 phút, database còn bao nhiêu dung lượng? |
| `maxOutboxAge` | Sau bao lâu yêu cầu bị coi là vi phạm SLA? |
| `maxHttpRequestWait` | API có được chờ broker unblocked không, hay trả 429/503/202? |
| `maxPublishConfirmWait` | Khi nào chuyển state thành `UNKNOWN`? |
| `maxDrainRateAfterUnblocked` | Có tránh tạo alarm lần thứ hai không? |
| `maxRetriesAndBackoff` | Có bảo vệ broker khi tiếp tục lỗi không? |

Không lựa chọn những con số này theo mặc định thiếu căn cứ. Cần **load test trên môi trường tương đương production**, đo khả năng xử lý của **slowest downstream**, và có khoảng dự phòng cho rolling deployment, node failover hoặc maintenance.

### 14.4. Ưu tiên theo nghiệp vụ

Không phải message nào cũng có cùng chính sách:

- **Thanh toán/đơn hàng:** ưu tiên lưu ý định vào outbox bền vững, có quota và cảnh báo, không drop âm thầm.
- **Thông báo không quan trọng:** có thể chấp nhận sampling/coalescing khi tải cao nếu hợp đồng cho phép.
- **Telemetry:** có thể tổng hợp, giới hạn kích thước hoặc bỏ mẫu theo policy, nhưng phải đo **dropped_count**.
- **Batch import:** tạm dừng nguồn lấy job và resume sau, tránh phát hàng triệu tác vụ vào broker đang blocked.

Quyết định mất/bảo toàn dữ liệu là **chính sách nghiệp vụ**, không nên để `ArrayBlockingQueue.offer()` hoặc RabbitMQ queue overflow tự quyết định khi lập trình viên chưa định nghĩa hậu quả.

## 15. RabbitMQ queue limits, retry và dead-letter **không** thay admission control

RabbitMQ có thể áp dụng queue length/byte limits, overflow behavior, TTL và dead-letter exchange. Chúng giúp đặt **ranh giới tài nguyên** ở tầng broker nhưng **không giảm lượng công việc mà API đã hứa nhận**.

### 15.1. Queue max-length/overflow

| Policy | Điều cần hiểu | Hệ quả nghiệp vụ cần kiểm tra |
| --- | --- | --- |
| `max-length`, `max-length-bytes` | Giới hạn số message hoặc dung lượng queue theo cơ chế tương ứng | Queue có thể giữ ít hơn số event đã publish trong lịch sử |
| `drop-head` | Loại các message cũ theo policy khi vượt giới hạn | Có thể mất công việc quan trọng nếu không có thiết kế thay thế |
| `reject-publish` | Từ chối publish vượt giới hạn theo semantics queue | Publisher phải xử lý confirms/NACK và retry có kiểm soát |
| TTL | Message có thể hết hạn trước khi consumer nhận | Có thể không còn message dù publisher đã nhận ACK |
| DLX/DLQ | Định tuyến message khi có điều kiện dead-letter được hỗ trợ | Không tự bảo đảm đường dead-letter nhận được mọi message |

**Không tăng queue max-length để “chữa” `connection.blocked`** nếu broker đang thiếu disk/memory; làm vậy có thể gia tăng mức sử dụng tài nguyên. Khi cần tăng capacity, phải đo dung lượng, tốc độ tiêu thụ, loại queue, replication và nguồn dữ liệu được phép lưu.

### 15.2. Retry có thể làm tình trạng tệ hơn

Một vòng lặp sau sẽ tạo **retry storm**:

```text
connection.blocked
   -> publisher timeout
   -> retry ngay cùng message
   -> mở connection/channel mới
   -> timeout tiếp
   -> spawn 10 threads để thử lại
   -> pending requests và RAM tăng mãi
```

Phản ứng đúng:

1. **Ngừng claim dữ liệu mới** từ outbox/queue nguồn khi broker chưa sẵn sàng.
2. Giữ record bền vững và **retry sau backoff có jitter**.
3. Giới hạn số attempts đồng thời, tránh tất cả replicas cùng retry một lúc.
4. Theo dõi `UNKNOWN`: message có thể đã tới broker trước timeout; consumer idempotent để chịu duplicate.
5. Nếu lỗi kéo dài, **escalate/alert**, không tự tăng số threads và connection vô hạn.

### 15.3. DLQ phải được quan sát và vận hành

Một DLQ durable có thể giữ message lỗi, nhưng nếu không ai xử lý, **DLQ cũng tăng backlog và tiêu thụ disk**. Đặt retention/giới hạn theo mục tiêu nghiệp vụ, alert dựa vào **oldest message age** và số lượng, và có runbook triage/re-drive.

Re-drive một event lỗi từ DLQ vào exchange gốc có thể khiến **các queue đã xử lý thành công nhận lại event**. Dùng idempotency hoặc tuyến retry riêng theo consumer group; không coi queue-level DLQ là một cơ chế xóa duplicate.

## 16. Monitoring và alert trước khi broker phải block

**Không chờ đến `connection.blocked` mới phát hiện quá tải.** Tín hiệu đó thường xuất hiện khi broker đã chạm một ngưỡng bảo vệ. Tốt hơn là theo dõi **tốc độ tăng tồn kho, độ trễ confirm, tiêu thụ tài nguyên và kết quả nghiệp vụ** để giảm tải từ trước.

### 16.1. Bộ metric tối thiểu

| Tầng | Tín hiệu | Diễn giải / điều kiện cần chú ý |
| --- | --- | --- |
| Connection | `publisher_connection_blocked` theo connection | Connection đang bị broker chặn publish |
| Connection | Thời gian blocked liên tục, số lần blocked/unblocked | Alarm kéo dài hoặc lặp nhiều lần |
| Broker node | Memory used/watermark, disk free/disk limit, active alarms | Broker đang gần hoặc vượt ngưỡng bảo vệ |
| Broker node | Connections, channels, Erlang processes, CPU và I/O | Churn hoặc thiếu tài nguyên |
| Exchange/queue | Publish rate, deliver rate, ACK rate | Đầu vào có cao hơn throughput xử lý không |
| Queue | `messages_ready`, `messages_unacknowledged`, oldest message age | Backlog và độ trễ công việc |
| Quorum queue | Leader/members availability, quorum health, confirms latency | Replication và khả năng chấp nhận publish |
| Publisher | In-flight confirms count/bytes, oldest unconfirmed age | Cửa sổ outstanding đang bị kẹt |
| Publisher | Confirm ACK/NACK rates, return count, timeout count | Phân loại kết quả publish |
| API/relay | Admission rejected/deferred, in-memory buffer count/bytes | Backpressure có thực sự chặn upstream không |
| Outbox | Pending count/bytes, oldest pending age, leased/unknown records | Việc đang tích lũy ở DB hay không |
| Retry | Retry attempts, next retry delay, retry storms | Có bị lặp nóng khi broker lỗi không |
| Consumer | Actual consumer count, prefetch/unacked, handler latency/error rate | Có bottleneck downstream không |
| Nghiệp vụ | End-to-end latency, SLA breach, pending business tasks | Broker đã khỏe nhưng nghiệp vụ đã xong chưa |

Lấy metric từ **RabbitMQ Management/Prometheus exporter, application instrumentation và database/outbox** theo hạ tầng đang dùng. Tên metric cụ thể có thể khác giữa các plugin/phiên bản; bảng này ghi **khái niệm cần đo**, không khẳng định mọi tên đều được RabbitMQ xuất trực tiếp.

### 16.2. Ví dụ metric và log ở phía ứng dụng

```text
INFO publish-accepted eventId=evt-42 source=http outboxStatus=PENDING
WARN rabbitmq-blocked connection=orders-publisher-3
     reason="resource alarm" outboxPending=12400 inFlight=180
INFO publisher-gate-changed state=PAUSED maxInFlight=200
WARN admission-rejected source=http reason=outbox-quota-full
     statusCode=503 rejectedCount=320
INFO rabbitmq-unblocked connection=orders-publisher-3
INFO publisher-gate-changed state=RECOVERING rateLimit=100msgPerSec
INFO publish-confirm eventId=evt-42 outcome=ACK latencyMs=112
INFO publisher-gate-changed state=RUNNING rateLimit=500msgPerSec
```

Các số và chuỗi log là **minh họa**; ứng dụng phải log **ID/correlation và số liệu tổng**, không ghi raw payment payload, token, password hoặc dữ liệu cá nhân. Với hệ thống nhiều tenants, tránh đưa `eventId` hoặc `userId` làm label có cardinality không giới hạn trong Prometheus.

### 16.3. Thiết kế alert theo tiến độ xử lý, không chỉ số lượng

Một số nguyên tắc:

- Cảnh báo **disk free/memory usage** trước khi chạm alarm, dựa trên tốc độ sử dụng và khoảng dự phòng.
- Cảnh báo nếu blocked **kéo dài** hơn ngưỡng cho phép, có số lần blocked/unblocked liên tục bất thường.
- Cảnh báo khi `oldest_outbox_age` hoặc `oldest_queue_message_age` vượt SLO; backlog 5.000 message có thể bình thường với throughput cao nhưng nguy hiểm nếu oldest age quá lớn.
- Cảnh báo khi tốc độ nguồn **liên tục** vượt tốc độ xử lý và dung lượng dự kiến sắp cạn.
- Cảnh báo khi consumer count = 0 ở queue bắt buộc có người xử lý, hoặc ACK rate giảm trong khi ready age tăng.
- Cảnh báo trên **business-completion lag**, vì broker confirm ACK không đồng nghĩa tác vụ hoàn tất.

Đừng tạo automation làm hệ thống tự purge queue hay restart hàng loạt pod khi một alert nổ. Automation hữu ích thường là **giảm admission, pause relay, tăng mức cảnh báo và cung cấp runbook**, còn thao tác có nguy cơ mất dữ liệu phải được kiểm soát.

## 17. Runbook xử lý `connection.blocked` trong production

Khi nhận tín hiệu blocked, mục tiêu là **ổn định hệ thống trước**, bảo vệ dữ liệu đã được tiếp nhận, chẩn đoán alarm và phục hồi có giới hạn.

### Bước 1 — Xác định nguồn và phạm vi

Thu thập:

- Thời điểm blocked, broker node, application/pod/instance, client-provided connection name.
- Publishing connection nào bị block? Có bao nhiêu ConnectionFactory/vhost/workloads bị ảnh hưởng?
- Publisher confirms đang chờ bao nhiêu, có NACK/return/timeout không?
- RAM buffer, outbox pending bytes, oldest pending age, API 429/503 rate.
- RabbitMQ memory/disk alarms trên **tất cả node liên quan** và các queue có backlog tăng.
- Consumer count, ACK throughput, DB/downstream latency, retry/DLQ.

**Đừng chẩn đoán chỉ từ chuỗi `reason` trong blocked callback.** Lấy thêm metrics và thông tin node để phân biệt memory alarm, disk alarm, queue/consumer bottleneck và cluster-wide effect.

### Bước 2 — Giảm áp lực ngay tại nguồn

1. Chuyển publishing gate sang `PAUSED` hoặc `DEGRADED` theo policy.
2. Ngừng claim outbox batch mới; tránh phát triển map outstanding.
3. Với API mới, **giảm admission** hoặc ghi vào outbox còn quota; khi hết quota thì trả **429/503 minh bạch**.
4. Tạm dừng batch/scheduler hoặc giảm rate của các sự kiện ít ưu tiên.
5. Giữ những event đã nhận trong nguồn bền vững; **không xóa pending vì confirm chậm**.
6. Không mở ồ ạt connection/channel/threads hoặc bật retry nóng.

### Bước 3 — Kiểm tra broker bằng lệnh đọc

Ví dụ các lệnh kiểm tra theo phiên bản RabbitMQ, dành cho người vận hành được cấp quyền:

```bash
# Hiện trạng và alarms của node/cluster.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms

# Kiểm tra connections có trạng thái blocked/flow và vhost.
rabbitmqctl list_connections name state user vhost

# Queue backlog và consumers trong vhost /orders.
rabbitmqctl list_queues -p /orders \
  name type consumers messages_ready messages_unacknowledged

# Kiểm tra channels và consumers theo khả năng của phiên bản.
rabbitmqctl list_channels connection number consumer_count
```

Dấu `\` nối dòng dành cho POSIX shell; trên PowerShell đặt mỗi lệnh trên một dòng. Tên trường CLI có thể khác theo RabbitMQ version và quyền; kiểm tra `rabbitmqctl help` trên broker đang vận hành. Các lệnh trên **chỉ đọc**, không sửa queue/message.

### Bước 4 — Kiểm tra Management UI và HTTP API

Trong RabbitMQ Management UI:

1. Vào **Overview/Nodes** để kiểm memory/disk alarms và tài nguyên từng node.
2. Vào **Connections** để xem connection state (`blocked`/`flow`/`running` theo thông tin phiên bản).
3. Vào **Queues and Streams** để xác định queue nào có oldest-message age/backlog/unacked cao.
4. Kiểm tra **Consumers/Channels** và hiệu suất xử lý, không chỉ queue depth.
5. Đối chiếu **publish/confirm/return** logs từ ứng dụng với broker metrics.

Các endpoint HTTP Management API đọc metadata ví dụ:

```http
GET /api/nodes
GET /api/connections
GET /api/queues/%2Forders
GET /api/queues/%2Forders/billing.jobs
```

`%2Forders` là vhost `/orders` đã URL-encode. HTTP API cần tài khoản có quyền, TLS và chính sách bảo mật; không để credential trực tiếp trong command history. **Không sử dụng các API purge/delete trong runbook chẩn đoán**.

### Bước 5 — Sửa nguyên nhân theo nhóm

| Bằng chứng | Nguyên nhân thường gặp | Biện pháp có kiểm soát |
| --- | --- | --- |
| Memory alarm, queue backlog lớn | Consumer chậm, burst, message lớn, retention không phù hợp | Giảm nguồn, tăng capacity tiêu thụ an toàn, tối ưu payload |
| Disk alarm, disk free thấp | Quorum/stream logs, queue backlog, disk sizing | Kiểm tra/ mở rộng storage hoặc xử lý retention được duyệt |
| Consumer count = 0 | Consumer offline, queue missing, lỗi quyền/channel | Khôi phục listener/topology theo owner; tránh auto-delete nhầm |
| `messages_unacknowledged` cao | Handler chậm, prefetch quá lớn, DB/API downstream lỗi | Kiểm DB/API, timeout, ACK placement, prefetch |
| Publisher confirms chậm nhưng chưa alarm | Disk I/O, queue throughput, quorum latency, flow control | Giảm in-flight/rate, xem I/O/leader/quorum |
| Nhiều replica cùng retry nóng | Không có backoff/jitter/circuit breaker | Đóng admission, tắt retry storm, giới hạn attempts |
| Connection blocked nhưng consumer ACK cũng kẹt | Connection chia sẻ publishing/consuming, dependency deadlock | Tách connection theo vai trò, dùng outbox, drain input hợp lệ |
| Alarm cluster-wide | Một node gặp resource pressure ảnh hưởng connections toàn cluster | Điều tra **mọi node**, không chuyển connection để né alarm |

Không sửa “disk full” bằng cách trực tiếp xóa dữ liệu RabbitMQ storage files: có thể làm hỏng queue/quorum state. Không tăng watermarks bất chấp memory/volume thực. Khi mở rộng tài nguyên, cần thẩm định loại queue, dung lượng replication, dự phòng và kế hoạch bảo trì.

### Bước 6 — Phục hồi và ramp-up sau `connection.unblocked`

1. Xác minh alarm thực sự đã clear trên các node liên quan và connection đang khả dụng.
2. Đo tình trạng **confirm latency, in-flight, queue ready/unacked, consumer ACK rate**.
3. Mở relay với **rate thấp ban đầu**, sử dụng semaphore/byte budget.
4. Tăng rate theo từng mức nếu broker/consumer/downstream ổn định; dùng hysteresis/cooldown khi blocked tái phát.
5. Theo dõi outbox age/backlog **giảm thực sự**, không chỉ publisher throughput tăng.
6. Duy trì API quota để tránh backlog mới tích lũy nhanh hơn tốc độ drain.
7. Đối soát `UNKNOWN` records; consumer idempotent khi replay, không giả định chưa gửi.

**Không dùng `unblocked` như một tín hiệu duy nhất để khởi động lại vô hạn publishers**. Nếu disk vừa được giải phóng nhưng consumer vẫn chậm, burst phục hồi có thể đẩy broker trở lại alarm ngay sau đó.

### Bước 7 — Tổng kết incident

Ghi rõ **nguyên nhân gốc** (memory/disk, message size, thiếu consumer, retries, bug, missing quorum...), khoảng thời gian blocked, số API bị từ chối, số event pending/unknown, thời gian drain, tác động nghiệp vụ và cách ngăn tái diễn. Một incident chỉ nên đóng khi **độ trễ công việc và business processing** phục hồi trong SLA, không chỉ khi icon connection trở lại xanh.

## 18. Kubernetes, rolling deploy và shutdown khi publisher đang bị block

Trong Kubernetes, Pod có thể nhận `SIGTERM` ngay khi RabbitMQ đang blocked. Nếu ứng dụng shutdown bằng cách chờ mọi publisher confirm vô hạn, Pod có thể vượt `terminationGracePeriodSeconds` và bị force-kill. Ngược lại, đóng connection ngay lập tức có thể khiến các publish chưa confirm mang trạng thái không rõ.

### 18.1. Quy trình dừng có thời hạn

```mermaid
flowchart TD
    A["SIGTERM / rolling deploy"] --> B["Set state STOPPING, readiness=false"]
    B --> C["Dừng nhận HTTP/job và đừng claim outbox mới"]
    C --> D["Cho handler đang chạy commit DB/outbox"]
    D --> E["Chờ confirms in-flight trong deadline còn lại"]
    E --> F{"Tất cả đã có kết quả?"}
    F -->|Có| G["Lưu ACK/NACK/returns"]
    F -->|Không, hết deadline| H["Giữ records UNKNOWN/PENDING trong outbox"]
    G --> I["Đóng publisher channel/connection"]
    H --> I
    I --> J["Đóng consumer connection/nguồn lực theo lifecycle"]
```

**Không đồng nhất** “đóng connection thành công” với “mọi message đã được broker lưu bền vững”. Điều quyết định là đã **có confirm outcome** hoặc **giữ nguồn công việc bền vững** để phục hồi. Khi `connection.blocked` kéo dài, shutdown thành công có thể đơn giản là **dừng intake, lưu toàn bộ pending vào outbox rồi thoát** trong deadline.

### 18.2. Grace period là ngân sách tổng

Ví dụ:

```yaml
# Trích đoạn PodSpec trong Deployment, không phải manifest đầy đủ.
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders-api
          image: example/orders-api:stable
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

`45` giây là **ngân sách minh họa** bao gồm giảm traffic, request drain, relay shutdown, chờ confirms, close resources và khoảng dự phòng. Nếu broker blocked suốt quá trình, không thể giả định có confirm trước hạn; **outbox và idempotency** trở thành cơ chế phục hồi quan trọng.

Nếu dùng `preStop` hook, thời gian hook **tiêu tốn cùng grace period**. Tránh chờ/sleep lâu trong `preStop` rồi để Java chỉ còn vài giây xử lý. Với ứng dụng có cả consumer và publisher, ngừng lấy delivery mới, cho handler **commit output intent vào outbox**, ACK input hợp lệ, sau đó dừng publisher relay; không đóng publisher trước khi handler đang chạy bảo toàn output.

### 18.3. Readiness và liveness phải có ý nghĩa khác nhau

| Tín hiệu | Khi RabbitMQ bị blocked | Mục đích |
| --- | --- | --- |
| Liveness | Không nhất thiết fail nếu process và supervisor vẫn hoạt động | Tránh restart storm khi broker đang thiếu tài nguyên |
| Readiness | Có thể fail/giảm chức năng nhận việc khi không còn capacity | Tránh tiếp nhận thêm tải không xử lý được |
| Business readiness | Dựa trên outbox lag, queue age và SLA | Không báo mọi thứ bình thường chỉ vì TCP còn mở |

**Restart Pod không giải quyết resource alarm của broker**; nếu nhiều Pod cùng restart, chúng có thể tạo thêm connection churn, khởi tạo recovery đồng thời và làm sự cố khó chẩn đoán hơn.

## 19. Ma trận tình huống: phải giữ gì, dừng gì và phục hồi ra sao?

| Tình huống | Phản ứng với việc gửi mới | Trạng thái các publish đang dở | Điều kiện phục hồi |
| --- | --- | --- | --- |
| Nhận `connection.blocked` do disk alarm | Pause relay; API 503 hoặc outbox còn quota | Chờ confirm trong deadline; lưu `UNKNOWN` khi cần | Disk alarm clear, ramp-up |
| Nhận `connection.blocked` do memory alarm | Giảm upstream; không tạo thêm connection | Phân loại từng confirm/return | Memory an toàn, consumer throughput ổn |
| Connection có trạng thái `flow` nhưng không blocked | Throttle dựa trên latency/backlog | Có thể confirm chậm, cần limit | Throughput và latency ổn định |
| TCP/network nghẽn không có callback | Cửa sổ in-flight/timeout hữu hạn | Có thể UNKNOWN | Kết nối phục hồi, retry idempotent |
| Publisher NACK | Không retry nóng | Event liên quan không có confirm ACK | Backoff, điều tra queue/alarm |
| Publisher confirm timeout | Chặn tăng pending | **Không rõ broker nhận hay chưa** | Reconcile/replay cùng eventId |
| Broker unblocked nhưng outbox rất lớn | Mở relay với rate thấp, không drain ồ ạt | Tiếp tục từng batch có permit | Outbox age giảm, consumer ổn |
| Consumer offline, broker chưa alarm | Điều tiết chủ động theo backlog/SLA | Confirms có thể vẫn ACK | Consumer phục hồi, backlog drain |
| Queue đạt max-length/overflow | Không coi ACK là business completion | Có thể reject/drop theo policy | Sửa capacity/policy, replay nếu hợp đồng cần |
| Một node cluster alarm, publishers kết nối node khác | Không mở connection để lách | Phụ thuộc alarm toàn cluster | Giải quyết node gốc |
| Quorum queue thiếu quorum | Pause/rate limit, không phá queue | Confirm có thể chậm/timeout | Quorum/leader availability trở lại |
| Pod `SIGTERM` khi broker blocked | Chặn admission, dừng claim batch | Lưu outstanding UNKNOWN/PENDING bền vững | Replica sau restart tiếp tục theo lease/retry |
| API vẫn nhận việc vào RAM vô hạn | **Chặn ngay và sửa admission** | RAM buffer có thể mất khi process chết | Bounded queue + durable outbox/429/503 |
| Consumer vừa nhận input vừa phải publish output | Dừng input mới; commit DB + output outbox | Output chờ broker | Separate connections + relay |

**Nguyên tắc chung:** không ai có thể khôi phục một event chỉ tồn tại trong RAM đã bị OOM mà không có bản lưu nào khác. Một kiến trúc tin cậy phải xác định **điểm cam kết tiếp nhận** trước khi API báo thành công.

## 20. Bộ bài thực hành kiểm chứng backpressure

**Phạm vi an toàn:** mọi bài tập dùng **RabbitMQ development/test hoặc broker container độc lập có quota**, vhost test và dữ liệu giả. Không cố tình làm đầy disk, ép RAM hoặc tắt quorum trên broker/cluster production. Nếu không có broker lab an toàn để tạo resource alarm, có thể **giả lập blocked/unblocked tại coordinator** để kiểm logic admission/backpressure, rồi kiểm tra trên môi trường tích hợp được phép.

### Bài 1 — Quan sát `BlockedListener`

1. Dùng Java client tạo một **publishing connection** với tên rõ ràng, đăng ký `BlockedListener` trước khi phát traffic.
2. Bật publisher confirms và giám sát in-flight/confirm latency.
3. Trong broker lab cô lập, gây một resource alarm theo quy trình test đã được phép **mà không làm cạn tài nguyên dùng chung**.
4. Quan sát `handleBlocked(reason)` và việc gate chuyển sang `PAUSED`.
5. Cố yêu cầu gửi một event mới: relay phải **không phát batch mới**, không tạo thêm job trong RAM vô hạn.
6. Giải tỏa alarm trong lab, quan sát `handleUnblocked()`.
7. Xác minh relay trở lại bằng **rate limit nhỏ**, không xả backlog ồ ạt.

**PASS:** blocked listener được ghi nhận, nguồn gửi mới bị giảm/tạm dừng, số in-flight/bytes không vượt trần, relay ramp-up sau unblocked.

### Bài 2 — Bounded queue khi downstream không tiến triển

1. Tạo `ArrayBlockingQueue` dung lượng 50 và một publisher worker mô phỏng broker blocked bằng gate test.
2. Đưa 200 yêu cầu thử vào admission.
3. Đo số **accepted/rejected**; không dùng unbounded `LinkedBlockingQueue`.
4. Kiểm tra heap không tăng theo số yêu cầu mới sau khi chạm 50 item.
5. Thêm giới hạn kích thước body và tổng bytes để xử lý trường hợp payload lớn.
6. Định nghĩa khi nào trả 429/503 và khi nào được phép trả 202.

**PASS:** số item và tổng bytes nằm trong budget; yêu cầu bị từ chối rõ ràng hoặc đã được ghi bền vững. Không báo “accepted” chỉ vì `offer()` vào heap.

### Bài 3 — Outbox giữ công việc khi RabbitMQ bị block

1. Tạo database thử có bảng outbox và record `evt-1` đến `evt-100`.
2. Cho relay claim batch size 10, với lease timeout.
3. Khi blocked gate bật, relay phải dừng claim batch mới; records còn `PENDING`/`LEASED` hợp lệ.
4. Mô phỏng relay process chết trong thời gian blocked.
5. Khởi động relay khác sau khi lease hết hạn; cho broker unblocked và tiếp tục publish.
6. Đối chiếu ID được publisher-confirmed với các record DB và kết quả nghiệp vụ.

**PASS:** không mất event đã commit; retries dùng cùng event ID; consumer idempotent nếu một publish đã tới broker trước khi relay crash.

### Bài 4 — Mất publisher confirm không giống broker NACK

1. Publish một message persistent vào durable queue test, có `eventId` cố định.
2. Mô phỏng connection close hoặc timeout trước khi client thấy confirm.
3. Ghi outbox state `UNKNOWN`, không đánh dấu chắc chắn `FAILED`.
4. Sau reconnect, retry với backoff và kiểm tra ID ở consumer.
5. Đối chiếu các lần publish và chứng minh duplicate business effects được chống bằng idempotency.

**PASS:** không có vòng retry nóng và không xóa record khi confirm không rõ; kết quả cuối được kiểm chứng riêng ở consumer.

### Bài 5 — Flow control/TCP chậm nhưng không có blocked callback

1. Trong test, làm chậm downstream có kiểm soát và phát một batch có giới hạn.
2. Quan sát confirm latency, in-flight size, queue age và `flow` state nếu broker cung cấp.
3. Không ép buộc phải thấy `connection.blocked`; nếu **không** có callback, controller vẫn phải giảm tải khi chỉ số vượt ngưỡng.
4. Tắt tạm tính năng giảm tải dựa trên metrics trong môi trường mô phỏng để so sánh memory/in-flight growth.
5. Phục hồi metric-based gate và kiểm tra hệ thống ổn định.

**PASS:** backpressure chủ động hoạt động **kể cả khi không có** `BlockedListener` event.

### Bài 6 — Shared connection và nguy cơ deadlock

1. Tạo một service lab vừa consume `input.jobs` vừa publish `output.events`.
2. Handler giả lập cần tạo output trước khi ACK input.
3. Thử shared connection dưới tình huống publisher blocked mô phỏng, đo handler có bị chờ confirm và số unacked không.
4. Chuyển sang **publisher và consumer connections riêng**.
5. Thiết kế `DB change + output outbox` rồi ACK input; relay gửi output sau khi broker unblocked.
6. So sánh kết quả shutdown, ACK và backlog.

**PASS:** handler không phụ thuộc vô thời hạn vào khả năng gửi output tại đúng thời điểm broker blocked; dữ liệu output được bảo toàn trong outbox.

### Bài 7 — Spring AMQP `ConnectionBlockedEvent`

1. Tạo Spring Boot test với `RabbitTemplate`, correlated confirms và `RabbitPublishAlarmState`.
2. Kiểm tra `@EventListener` nhận blocked/unblocked khi connection/factory hỗ trợ trên broker lab, hoặc test logic gate bằng ứng dụng phát event thử với nguồn được kiểm soát.
3. Khi blocked, `OrdersPublisher.trySendFromOutbox` không gửi batch mới.
4. Chạy thử với nhiều ConnectionFactory; xem một boolean global có phản ánh đúng connection publish đang dùng không.
5. Khi unblocked, chỉ cho outbox relay chạy với quota/rate limit.

**PASS:** blocked event đúng scope và lifecycle, không tạo publisher mới vô hạn, correlation futures luôn được theo dõi với timeout.

### Bài 8 — Queue overflow và retry policy

1. Tạo queue test với max-length/overflow policy hợp lệ, consumer tạm dừng.
2. Publish message có event ID và publisher confirms.
3. Quan sát behavior theo policy: reject/drop/dead-letter tùy queue type và cấu hình.
4. Kiểm tra DLQ/bindings/retention thực tế.
5. Không retry tất cả message bị từ chối cùng lúc; đặt backoff và giảm admission khi queue age tăng.
6. So sánh với trường hợp tăng queue capacity mà không tăng consumer throughput.

**PASS:** ứng dụng hiểu chính sách overflow, không nói “broker ACK là business completed” và không tích lũy vô hạn ở client.

### Bài 9 — Quota outbox và HTTP semantics

1. Trong DB test, giới hạn capacity outbox ở một ngưỡng nhỏ có thể tái hiện.
2. Khi broker blocked và outbox còn chỗ, API có thể commit và trả `202 Accepted` với ID tra cứu.
3. Khi outbox đạt quota, API trả `429` hoặc `503` theo nguyên nhân và policy.
4. Kiểm tra các request bị từ chối **không** xuất hiện dưới trạng thái `ACCEPTED`.
5. Mô phỏng Pod restart, bảo đảm các request đã commit vẫn được retry.

**PASS:** không có “success giả” khi buffer RAM hoặc DB đã hết chỗ; mọi accepted event có nguồn bền vững để phục hồi.

### Bài 10 — Ramp-up sau khi alarm giải tỏa

1. Tạo 5.000 records trong outbox test với event ID riêng.
2. Giả lập blocked lâu để có backlog, sau đó phát unblocked.
3. Dùng rate limiter mở từ 50 → 100 → 200 message/giây nếu confirm latency và consumer lag đạt SLO.
4. Khi latency vượt ngưỡng, giảm rate hoặc quay `DEGRADED/PAUSED`.
5. Đo thời gian oldest pending age giảm và số event được xử lý nghiệp vụ.
6. Thử nhiều replica relay với jitter/capacity share, tránh chúng cùng tăng tốc đồng loạt.

**PASS:** backlog giảm theo khả năng hệ thống, không xuất hiện vòng blocked–unblocked lặp lại do burst khôi phục, số permit không vượt trần.

### Bảng kiểm chứng sau test

| Tiêu chí | Cách xác minh |
| --- | --- |
| Blocked được quan sát đúng | Java callback/Spring event, node alarm metric |
| Không chấp nhận RAM vô hạn | Queue count/bytes và heap ổn định tại limit |
| Không báo accepted sai | HTTP response khớp DB/outbox commit |
| Không claim/gửi khi paused | Outbox lease/publish attempt metrics |
| In-flight confirms hữu hạn | Map size, permits, oldest unconfirmed |
| Timeout được phân loại đúng | `UNKNOWN`/reconciliation thay vì “chắc chắn thất bại” |
| Không gây retry storm | Backoff/jitter và attempt rate |
| Business output không mất | Outbox replay + idempotent consumer |
| Unblocked có ramp-up | Publish rate tăng dần, queue age/lag giảm |
| Shutdown không vượt budget | Deadline đo được, pending records còn bền vững |

## 21. Bảo mật, phân quyền và ranh giới vận hành khi broker quá tải

Resource alarm là một **cơ chế bảo vệ broker**, không phải lỗi mà ứng dụng được quyền lách. Việc tự tăng watermarks, xóa queue hoặc mở nhiều publishing connections có thể ảnh hưởng **những service khác cùng cluster**.

### 21.1. Quyền tối thiểu

- Publisher cần quyền **write** phù hợp đối với exchange đích, quyền kết nối và vhost tương ứng; không cấp quyền **configure/delete** diện rộng chỉ để publish.
- Consumer cần quyền **read** queue phù hợp; nếu không phải topology owner, không tự tạo/xóa queue trong vòng recovery.
- Service quản trị topology và tài khoản vận hành có quyền cấu hình cần được quản lý riêng, audit được thay đổi.
- API/debug dashboard cần bảo vệ bằng TLS, authentication/authorization và không công khai toàn bộ connection names, payload, header chứa token hoặc thông tin riêng tư.
- Với RabbitMQ cluster dùng chung, định nghĩa **quota/priority theo tenant/workload** ở lớp ứng dụng và chính sách tài nguyên để một workload không thể liên tục làm mọi publisher khác bị block.

### 21.2. Đừng chữa disk alarm bằng cách xóa dữ liệu tùy tiện

Khi disk đầy, có thể hấp dẫn nếu xóa DLQ, purge ready messages hoặc xóa trực tiếp các file queue. Nhưng:

1. DLQ có thể chứa công việc nghiệp vụ chưa được giải quyết.
2. Quorum queue có log/replication metadata cần được broker quản lý nhất quán.
3. Xóa file ở filesystem có thể làm hỏng dữ liệu và khiến broker không khôi phục được.
4. Dữ liệu từng được publisher confirmed có thể vẫn cần để giải quyết incident.

Nếu bắt buộc cleanup/retention, phải qua **topology/data owner**, có thống kê dữ liệu bị ảnh hưởng, thời gian giữ, backup/replay và kế hoạch khôi phục. Không để một `connection.blocked` event tự động kích hoạt purge hoặc delete.

### 21.3. Giảm dữ liệu nhạy cảm khi backlog dài

Khi RabbitMQ bị blocked lâu, outbox có thể giữ dữ liệu lâu hơn bình thường. Đừng lưu access token hoặc thông tin thanh toán nhạy cảm trực tiếp trong message body khi có thể dùng **reference/tokenization** phù hợp. Xác định rõ retention, mã hóa tại nơi lưu, quyền đọc, privacy rules và cách xóa dữ liệu hết hạn theo hợp đồng.

Giải pháp claim-check (payload lớn lưu object storage, message chỉ chứa reference) giúp giảm áp lực **message size**, nhưng nó tạo thêm yêu cầu về **lifetime, bảo mật reference, quyền truy cập, consistency, retry và cleanup**. Nó không tự thay admission control hoặc quota.

## 22. Những sai lầm thường gặp khi xử lý `connection.blocked`

| Sai lầm | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| Thấy `blocked` thì mở connection sang node khác | Cluster alarm có thể áp dụng rộng; thêm connection làm tăng overhead | Xử lý alarm gốc và giảm tải |
| Dùng `while(blocked) Thread.sleep(...)` ngay trong callback | Chặn callback thread, cản sự kiện khác | Callback chỉ cập nhật state/metric |
| Ngừng publish nhưng vẫn nhận request vào queue RAM vô hạn | Dời backlog từ broker sang heap, gây OOM | Admission quota, bounded queue, durable outbox |
| Không có giới hạn số `CompletableFuture` chờ confirm | Futures/map tăng không giới hạn khi broker chậm | In-flight permits và byte budget |
| Retry mọi timeout lập tức | Confirm có thể thất lạc trong khi broker đã nhận | `UNKNOWN`, backoff, idempotent retry |
| Cho rằng `unblocked` nghĩa đã có vô hạn capacity | Consumer, disk, quorum có thể vẫn là bottleneck | Ramp-up dựa trên confirm lag + queue age |
| Chỉ theo dõi blocked events | Bỏ sót flow/TCP và bottleneck trước alarm | Theo dõi latency, backlog, DB, broker metrics |
| Chỉ tăng watermark để hết blocked | Tăng nguy cơ OOM hoặc hết disk | Đo memory/disk, xử lý tải và capacity thật |
| Chia cùng connection cho consume và publish rồi chờ output confirm trước ACK input | Có nguy cơ vòng chờ khi publishing blocked | Separate connections và transactional outbox |
| Coi publisher ACK là business completed | Consumer còn có thể offline hoặc xử lý lỗi | Business completion event/status |
| Sử dụng `autoAck=true` để queue giảm nhanh | Broker mất khả năng redeliver nếu handler crash | ACK sau xử lý hoặc durable handoff |
| Purge/delete queue khi disk alarm | Mất message chưa xử lý và ảnh hưởng dịch vụ khác | Owner approval, retention/backup/replay |
| Set outbox retention vô hạn vì “DB đủ lớn” | Database có thể cạn disk/WAL, ảnh hưởng mọi transaction | Quota, alert, backpressure upstream |
| Không đặt TTL cho lease relay | Record bị giữ `IN_FLIGHT` mãi sau crash | Lease expiry + recovery |
| Dùng `eventId` làm metric label | Cardinality bùng nổ, tốn memory monitoring | Log correlation và aggregate metrics |
| Thấy readiness fail là restart tất cả pod | Restart storm, broker càng chịu nhiều connection churn | Cảnh báo, rate control, xử lý broker trước |
| `SIGTERM` rồi chờ confirms vô hạn | Bị force-kill và mất trạng thái in-flight trong RAM | Bounded drain + durable `UNKNOWN`/outbox |
| Không giới hạn body size | Một vài message lớn chiếm hết budget | Body size limits, byte budget, claim-check |
| Dùng message max-length làm chính sách nhận việc | Đã hứa accepted có thể bị drop trong queue | Ràng buộc admission và chính sách dữ liệu rõ |
| Không phân biệt broker block và auth failure | Có thể retry mãi khi sai vhost/permission | Phân loại resource/network/protocol/configuration |

## 23. Câu hỏi ôn tập

1. **`connection.blocked` là gì?** Broker thường gửi sự kiện này khi gặp loại vấn đề tài nguyên nào? Nó có chứng minh mọi publish trước đó đều thất bại không?
2. **`connection.unblocked` có đồng nghĩa “được publish vô hạn” không?** Tại sao nên ramp-up thay vì drain mọi outbox record cùng lúc?
3. Phân biệt **resource alarm**, **internal flow control**, **TCP backpressure** và **consumer prefetch** theo hướng tác động.
4. Một dịch vụ chỉ ngừng `basicPublish` khi blocked nhưng vẫn nhận 50.000 request/giây vào `LinkedBlockingQueue` không giới hạn. Tại sao đây **chưa phải backpressure**?
5. Với tốc độ sinh 1.500 event/s, xử lý 600 event/s và 30 giây quá tải, backlog tăng bao nhiêu? Vì sao số body bytes không đủ để tính tổng memory/disk?
6. Một outbox còn capacity 1.000 records, nhưng RabbitMQ bị blocked một giờ. API có nên tiếp tục trả `202 Accepted` sau khi outbox đầy không?
7. Publisher bật confirms, connection bị blocked và một `basicPublish` đã phát trước đó chưa có ACK/NACK. Có thể đánh dấu event chắc chắn thất bại không?
8. Vì sao tách physical publishing connection và consuming connection có thể giảm deadlock khi một handler vừa consume vừa publish?
9. Một consumer đã commit DB nhưng mất ACK input trước khi broker nhận. Vì sao cần idempotency? Liên quan gì tới resource alarm?
10. Java `BlockedListener.handleBlocked` có nên sleep/retry mở thêm connection hoặc query DB trong callback không?
11. Trong Spring AMQP, `ConnectionBlockedEvent` đã đủ để biết mọi loại chậm publish chưa? Cần theo dõi thêm những metric nào?
12. Vì sao cần giới hạn **số** và **bytes** message đang chờ confirm? `Semaphore(200)` đã đủ nếu payload rất lớn chưa?
13. Khi một node trong cluster bị disk alarm nhưng publisher kết nối qua node khác, có thể né alarm bằng DNS/connection rotation không?
14. Một queue durable có TTL và max-length, publisher nhận confirm ACK. Tại sao message vẫn có thể không được xử lý nghiệp vụ?
15. Outbox record trạng thái `UNKNOWN` khác `PENDING` ở điểm nào? Khi replay, cần giữ ID nào ổn định?
16. Nếu `connection.unblocked` đến sau một network flap, có được dùng callback ấy để xác nhận các publisher confirms còn outstanding không?
17. Khi Pod nhận `SIGTERM` giữa thời gian blocked, làm sao kết thúc trong grace period mà không bỏ những công việc đã nhận bền vững?
18. Một DLQ nhận message lỗi liên tục và không có consumer xử lý. Nó có thể tự trở thành nguồn disk alarm không? Cần metric/retention gì?
19. Tại sao `messages_ready=0` không đủ chứng minh broker/consumer đã khỏe sau unblocked?
20. Khi incident kết thúc, tiêu chí **nghiệp vụ** nào cần đạt ngoài “connection đã running” và “alarm đã clear”?

**Gợi ý trả lời:** (1) resource alarm memory/disk, không kết luận các publish cũ; (2) không, ramp-up theo capacity; (3) block publisher, điều tiết nội bộ/TCP và consumer outstanding; (4) heap vẫn tăng không giới hạn; (5) 27.000 event, còn overhead/replication; (6) không, phải reject/defer theo policy; (7) không, outcome `UNKNOWN`; (8) tránh ACK cùng connection bị block và dùng outbox; (9) redelivery có thể tạo hiệu ứng trùng; (10) không, callback nên ngắn; (11) không, cần confirms/queue age/resource metrics; (12) còn max bytes/payload limit; (13) không đáng tin; (14) retention/overflow/ACK quá sớm; (15) đã phát nhưng không rõ broker nhận, giữ `eventId`; (16) không, confirms vẫn cần đối soát; (17) bounded drain và outbox; (18) có, cần DLQ backlog/oldest age; (19) có thể unacked/TTL/DLQ/ACK lỗi; (20) backlog/oldest age và business completion SLO phục hồi.

## 24. Checklist triển khai production

| Câu hỏi | Điều kiện nghiệm thu |
| --- | --- |
| Có phân biệt resource alarm, flow, TCP và confirm slow? | Có metrics và phản ứng riêng |
| Java client/Spring có quan sát blocked/unblocked? | Có listener/events ở đúng publishing connection |
| Callback blocked có ngắn và không làm I/O nặng? | Có, chỉ cập nhật state/metric/signal |
| Admission có chặn nguồn sinh công việc khi hết capacity? | Có, 429/503 hoặc durable outbox có quota |
| Bộ đệm RAM có giới hạn **count và bytes**? | Có, không unbounded queue/future list |
| Outbox có quota, tuổi tối đa và cảnh báo? | Có, không làm DB cạn tài nguyên |
| `202 Accepted` có dựa trên durable commit? | Có, không chỉ enqueue RAM |
| Relay có lease, batch size và retry backoff? | Có, recovery được sau crash |
| Publisher confirms có in-flight cap và timeout? | Có, cả số messages và bytes |
| Có phân biệt ACK, NACK, RETURN, UNKNOWN? | Có, không coi timeout là chắc chắn chưa gửi |
| Consumer có idempotency theo event ID? | Có, chịu được retry/duplicate |
| Có tách publish/consume connections khi cùng service? | Có hoặc đã kiểm chứng không gây deadlock |
| Có metric memory/disk/alarms trên các node? | Có, cảnh báo sớm |
| Có metric queue age, ready/unacked và consumer ACK rate? | Có, không chờ alarm mới giảm tải |
| Quorum queue leader/members health được theo dõi? | Có, giới hạn theo khả năng quorum |
| Queue overflow/TTL/DLQ được phê duyệt theo nghiệp vụ? | Có, không drop message quan trọng bất ngờ |
| Unblocked có rate ramp-up/hysteresis? | Có, không restart flood |
| `SIGTERM` có bounded drain và giữ pending bền vững? | Có, thử dưới tải và trong blocked state |
| Không tự purge/delete để giải resource alarm? | Có runbook và phân quyền rõ |
| Đã kiểm thử blocked, flow without callback, confirm timeout? | Có trên môi trường test độc lập |
| Có SLO **business completion**, không chỉ publish rate? | Có, theo dõi được backlog end-to-end |

## 25. Tổng kết

**`connection.blocked` là tín hiệu RabbitMQ đang bảo vệ tài nguyên bằng cách chặn publishing connection**, thường liên quan memory/disk alarm. Nó khác flow control nội bộ, TCP backpressure, publisher confirm timeout và consumer prefetch. Đăng ký `BlockedListener` trong Java hoặc theo dõi các blocked/unblocked events trong Spring AMQP giúp ứng dụng phản ứng nhanh, nhưng **không thay thế cơ chế giới hạn tải chủ động**.

Để tránh tiếp tục tích lũy dữ liệu vô hạn, cần phối hợp **admission gate, bounded buffer theo count/bytes, outbox bền vững có quota, in-flight confirms limit, timeout, backoff/jitter, separate publisher/consumer connections, metrics và cảnh báo backlog theo tuổi**. Khi blocked, giảm/đóng đầu vào và bảo toàn công việc đã nhận; khi unblocked, **ramp-up theo khả năng xử lý thực**, không dồn backlog ồ ạt. Trong cả hai trường hợp, giữ `eventId` bền vững và consumer idempotent để xử lý những publish có trạng thái chưa rõ.

Mục tiêu cuối cùng không phải “làm biến mất log `connection.blocked`”, mà là **bảo vệ broker, ứng dụng và database trước quá tải**, không hứa nhận dữ liệu vượt khả năng giữ, và khôi phục được công việc nghiệp vụ mà không gây duplicate/loss không kiểm soát.

### Tài liệu tham khảo

- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms và ảnh hưởng tới publishing connections.
- [RabbitMQ – Flow Control](https://www.rabbitmq.com/docs/flow-control): backpressure nội bộ, connection `flow` và các tầng điều tiết.
- [RabbitMQ – Connection Blocked Notifications](https://www.rabbitmq.com/docs/connection-blocked): `connection.blocked` / `connection.unblocked`.
- [RabbitMQ – Connections](https://www.rabbitmq.com/docs/connections): connection lifecycle, blocked state và connection management.
- [RabbitMQ – Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): ACK/NACK hai chặng và giới hạn của publisher confirms.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, quorum availability và publish confirms.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue capacity, ready/unacked và vòng đời queue.
- [RabbitMQ – Time-to-Live](https://www.rabbitmq.com/docs/ttl): expiration và retention.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing và failure handling.
- [RabbitMQ – Monitoring](https://www.rabbitmq.com/docs/monitoring): monitoring và quan sát brokers/queues.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java channel/connection, listeners và confirms.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing template và correlated confirms/returns.
- [Spring AMQP – Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection factories và publish/consume resources.
- [Kubernetes – Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination grace period và vòng đời Pod.
