# Kết nối bị block do cảnh báo tài nguyên và cách phản ứng

Khi vận hành RabbitMQ, có thể xảy ra tình huống ứng dụng Java vẫn giữ được TCP connection, nhưng việc publish đột nhiên chậm, lời gọi gửi thông điệp bị treo hoặc publisher confirm không về đúng thời hạn. Trong RabbitMQ Management, connection có thể chuyển sang trạng thái liên quan đến **blocked** và node xuất hiện cảnh báo **memory** hoặc **disk**. Đây thường là cơ chế bảo vệ broker khi tài nguyên sắp cạn, không đơn thuần là lỗi đường truyền.

Đối với hệ thống nhắn tin bất đồng bộ, cần hiểu cả **nguyên nhân**, **ảnh hưởng tới publisher/consumer**, **cách phản ứng trong ứng dụng** lẫn **quy trình khôi phục an toàn**. Bài này thuộc chương *Kết nối và channel*, sử dụng kiến thức exchange, queue, binding, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue và vận hành cluster để phân tích một sự cố thực tế.

> **Phạm vi:** Chủ yếu mô tả RabbitMQ với AMQP 0-9-1, RabbitMQ Java client và Spring AMQP. Chi tiết giao diện, số liệu ngưỡng mặc định và tên tùy chọn có thể thay đổi theo phiên bản và cấu hình triển khai. Các giá trị cấu hình được dùng để minh họa, không phải khuyến nghị áp dụng nguyên xi cho production.

## 1. Vì sao RabbitMQ chủ động block connection?

Một broker phải quản lý bộ nhớ và đĩa để lưu message, queue state và các dữ liệu nội bộ. Nếu publisher liên tục gửi nhanh hơn consumer xử lý, queue có thể tăng rất lớn. Khi tài nguyên đạt ngưỡng cảnh báo, broker cần giảm lượng dữ liệu mới đi vào để tránh cạn RAM/đĩa và làm hỏng khả năng phục vụ của hệ thống.

RabbitMQ sử dụng **resource alarms** để thực hiện việc này. Hai loại phổ biến nhất:

1. **Memory alarm:** mức sử dụng bộ nhớ mà RabbitMQ giám sát đạt hoặc vượt ngưỡng *memory high watermark*.
2. **Disk alarm:** dung lượng đĩa trống của node thấp hơn ngưỡng *disk free limit*.

Khi resource alarm đang có hiệu lực, RabbitMQ có thể **block những connection thực hiện publish**, tạm thời ngừng tiếp nhận dữ liệu publish từ các connection đó. Mục tiêu là tạo cơ hội cho consumer tiếp tục xử lý, giải phóng tài nguyên và giúp broker phục hồi.

Điểm cần nhớ: **blocked là cơ chế bảo vệ, không tự động có nghĩa broker đã chết hoặc message đã mất**.

### Một kịch bản điển hình

- API tiếp nhận 6.000 yêu cầu/giây rồi publish công việc sang queue `invoice.generate`.
- Nhóm worker chỉ xử lý ổn định 3.500 công việc/giây. Backlog tăng liên tục.
- Dữ liệu và metadata tích lũy; một node đạt ngưỡng RAM hoặc thiếu đĩa.
- RabbitMQ kích hoạt resource alarm và block đường publish chịu ảnh hưởng.
- Publisher nhận tín hiệu blocked nếu client hỗ trợ, hoặc gặp thao tác publish chậm/treo, pending confirms tăng.
- Consumer vẫn có thể tiếp tục tiêu thụ bằng connection riêng; khi tài nguyên trở lại vùng an toàn, broker giải tỏa alarm và cho publisher tiếp tục.

Nếu tốc độ đến trung bình lớn hơn khả năng xử lý trong thời gian dài, **mở thêm connection hoặc tăng retry không giải quyết được nguyên nhân**.

## 2. Các trạng thái và cơ chế cần phân biệt

Không phải mọi hiện tượng publish chậm đều là resource alarm. RabbitMQ có các hình thức điều tiết và nhiều loại lỗi kết nối khác nhau.

| Hiện tượng | Dấu hiệu chính | Ý nghĩa và cách tiếp cận |
| --- | --- | --- |
| **Resource alarm: blocked** | Broker báo memory/disk alarm; publishing connections có thể bị block; `connection.blocked`/`connection.unblocked` nếu client hỗ trợ | Chẩn đoán bộ nhớ/đĩa, giảm tốc publish và khôi phục tài nguyên |
| **Flow control: flow** | Connection có thể hiển thị trạng thái `flow`, dù không có resource alarm | Broker điều tiết tốc độ do một thành phần phía sau không theo kịp; cần xem tốc độ, queue, đĩa, consumer |
| **Network timeout/connection closed** | Socket mất, heartbeat timeout, `ShutdownSignalException` hoặc log reconnect | Kiểm tra đường truyền, TLS, DNS, node availability và cơ chế reconnect |
| **Channel exception** | Một channel đóng do lỗi protocol/topology/permissions | Đọc mã lỗi; sửa khai báo exchange/queue, permission, delivery tag hoặc thao tác AMQP |
| **Publisher confirm chậm** | Confirm future chưa hoàn tất hoặc timeout | Có thể do alarm, đĩa, replication, mạng, tải broker; cần kiểm tra nhiều tín hiệu |
| **Queue backlog lớn** | `messages_ready` tăng, tuổi message dài | Dấu hiệu tải vượt sức xử lý; chưa đủ để kết luận có connection blocked |

**Flow control** có thể diễn ra khi không chạm memory/disk alarm. Ngược lại, resource alarm là ngưỡng bảo vệ tài nguyên toàn node/cluster, thường kéo dài cho tới khi điều kiện cảnh báo hết hiệu lực.

Từ “block” cũng không có nghĩa tất cả lệnh AMQP đều lỗi ngay lập tức. Khi broker tạm ngừng đọc dữ liệu từ connection publish, dữ liệu có thể tích lại trong buffer phía client hoặc hệ điều hành, khiến ứng dụng nhìn thấy triệu chứng chậm hoặc đứng. Bởi vậy, nên dùng **sự kiện connection blocked** và **metric broker** để chẩn đoán thay vì đoán từ một lời gọi `basicPublish()`.

## 3. Cảnh báo bộ nhớ (memory alarm)

RabbitMQ giám sát bộ nhớ mà node dùng theo cơ chế đo lường tương ứng với phiên bản và môi trường (bare metal, VM, container). Khi vượt *VM memory high watermark*, broker kích hoạt cảnh báo.

Các nguyên nhân thường gặp:

- Queue tích lũy số message lớn hoặc message quá lớn.
- Nhiều message chưa ack (`messages_unacknowledged`) do consumer xử lý chậm, prefetch quá cao hoặc downstream bị tắc.
- Quá nhiều queue, channel, connection hoặc consumer cùng chiếm bộ nhớ.
- Cấu hình giới hạn RAM không khớp môi trường container, hoặc quy mô node không đáp ứng tải.
- Tải tăng đột biến cùng với quá nhiều publish in-flight.

Không nên cho rằng tất cả message trong queue đều nằm trọn trong RAM: RabbitMQ có thể sử dụng đĩa và các cơ chế lưu trữ khác nhau. Nhưng backlog, metadata, connection và lượng việc chưa hoàn tất vẫn tạo áp lực tài nguyên thực sự.

### Memory alarm khác lỗi OOM như thế nào?

Memory alarm nhằm kích hoạt **trước khi** node cạn bộ nhớ. OOM (out-of-memory) có thể khiến runtime hoặc hệ điều hành/container kết thúc tiến trình; đó là tình huống nghiêm trọng hơn, làm rớt connection và cần phục hồi. Việc tăng memory watermark vượt năng lực thực tế có thể khiến hệ thống mất lớp bảo vệ.

Các thông số cần nắm:

- `vm_memory_high_watermark`: ngưỡng sử dụng bộ nhớ RabbitMQ dùng để cảnh báo (có thể biểu diễn tương đối hoặc tuyệt đối theo cấu hình).
- Giới hạn bộ nhớ container/host: ảnh hưởng ngân sách thực tế và cách xác định RAM khả dụng.
- RAM dành cho hệ điều hành, Erlang VM, page cache và các thành phần khác: cần chừa khoảng an toàn.

**Giảm memory alarm** thường cần khôi phục tốc độ tiêu thụ, giảm dữ liệu chờ, giảm tải publish, tối ưu payload hoặc cấp thêm tài nguyên. Điều chỉnh watermark chỉ nên thực hiện sau khi hiểu nguyên nhân và giới hạn vật lý của node.

## 4. Cảnh báo đĩa (disk alarm)

Disk alarm được kích hoạt khi dung lượng trống mà RabbitMQ giám sát xuống dưới ngưỡng **`disk_free_limit`**. Điều này đặc biệt quan trọng với message persistent, quorum queue, stream và những hệ thống có nhiều backlog hoặc dead-letter.

Nguyên nhân thường gặp:

- Publisher tạo backlog nhanh hơn khả năng consume.
- Queue chứa message persistent hoặc replicated log cần dung lượng đĩa.
- DLQ và retry queue tăng mà không có quy trình xử lý/lưu trữ.
- Ổ đĩa chứa dữ liệu RabbitMQ gần đầy bởi log, dữ liệu broker hoặc các tác vụ khác.
- Dung lượng ổ đĩa không tương ứng với thời gian hệ thống cần chịu được tình trạng downstream ngừng hoạt động.

RabbitMQ dùng ngưỡng đĩa để bảo vệ khả năng ghi. **Disk alarm không nhất thiết đồng nghĩa đã hết sạch đĩa**; ngưỡng được đặt để còn dung lượng phục hồi an toàn. Nếu cứ tăng ngưỡng hoặc xóa dữ liệu tùy tiện, nguy cơ mất message và giảm tính ổn định sẽ tăng.

### Chỉ số cần theo dõi

| Chỉ số | Cách đọc |
| --- | --- |
| Disk free của **từng node** | Tìm node đang tiến sát hoặc dưới `disk_free_limit` |
| Phân vùng/volume chứa dữ liệu RabbitMQ | Phải xác định đúng volume của broker, không chỉ nhìn ổ hệ điều hành |
| `messages_ready` | Công việc đang đợi consumer |
| `messages_unacknowledged` | Delivery đã giao nhưng chưa được consumer xác nhận |
| Số lượng và tốc độ tăng DLQ | Phát hiện lỗi xử lý kéo dài hoặc poison messages |
| Publish / deliver / ack rates | Biết lưu lượng tới có vượt tốc độ tiêu thụ bền vững hay không |
| Quorum/stream storage và replication | Đánh giá thêm phần lưu trữ replicated log/retention phù hợp loại queue |

Không được giả định `messages_ready = 0` nghĩa là đĩa đã an toàn: dữ liệu log/segment, dữ liệu chưa được reclaim và những file khác vẫn có thể chiếm chỗ. Kiểm tra disk usage và chính sách lưu trữ của loại queue đang dùng.

## 5. Phạm vi ảnh hưởng trong một RabbitMQ cluster

Với RabbitMQ cluster, **một node phát sinh resource alarm có thể khiến các node khác trong cùng cluster chặn publishing connections**. Điều đó tránh việc một ứng dụng nối vào node còn nhiều RAM/đĩa rồi tiếp tục gửi message đến queue hoặc thành phần đang chịu áp lực ở node khác.

Ví dụ:

```mermaid
flowchart TD
    P1[Publisher API] --> A["Node A<br/>Connection ingress"]
    P2[Publisher worker] --> C["Node C<br/>Connection ingress"]
    A -->|Publish qua cluster| B["Node B<br/>Queue leader<br/>Disk thấp"]
    C -->|Publish qua cluster| B
    B -.->|Disk alarm lan trong cluster| A
    B -.->|Disk alarm lan trong cluster| C
    A -.->|Block publisher connections| P1
    C -.->|Block publisher connections| P2
    D[Consumer riêng] -->|Nhận và ack khi được| B
```

**Hệ quả vận hành:** chuyển publisher từ A sang C không làm biến mất nguyên nhân nếu B vẫn báo alarm. Tăng số pod publisher hoặc tái kết nối liên tục có thể làm tải broker nghiêm trọng hơn.

Cần phân biệt:

1. **Connection ingress:** node mà publisher đang mở TCP connection đến.
2. **Queue leader/host:** node điều phối queue đích.
3. **Node có alarm:** node đang gặp áp lực tài nguyên; có thể trùng hoặc khác hai vai trò trên.

Khi cluster có quorum queue, leader và follower đều tiêu tốn tài nguyên để ghi và đồng thuận. Không chỉ xem một node leader; phải kiểm tra tình trạng **tất cả member** và khả năng duy trì quorum. Một node còn sống và nhận TCP connection được không chứng minh toàn bộ queue có thể publish thành công.

## 6. Chính xác những hoạt động nào bị ảnh hưởng?

Resource alarms chủ yếu nhằm **ngăn các connection publish tiếp tục làm tăng áp lực**. Những consumer chỉ nhận và ack message thông qua các connection riêng thường vẫn có thể tiếp tục, nhờ đó hệ thống tiêu thụ backlog và giải phóng tài nguyên.

Tuy nhiên, nếu **publisher và consumer dùng chung connection**, connection đó có thể bị block vì hoạt động publish. Việc đọc/ghi frame trên cùng connection bị ảnh hưởng có thể khiến consumer không gửi acknowledgement kịp, và hệ thống mất khả năng tự giải tỏa backlog.

**Khuyến nghị thực hành:** với hệ thống có tải và yêu cầu sẵn sàng cao, xem xét **tách connection publish khỏi connection consume** để cơ chế block publisher ít làm gián đoạn việc consumer ack. Trong Spring AMQP, điều này phải được phản ánh ở **physical connections/ConnectionFactory thực tế**; tạo hai channel trên cùng TCP connection không giải quyết được rủi ro.

| Thành phần | Khi alarm đang active | Cần lưu ý |
| --- | --- | --- |
| Publisher trên connection bị block | Publish mới có thể dừng tiến triển hoặc chậm do socket backpressure | Không coi timeout là chắc chắn message thất bại |
| Publisher confirm | Có thể chậm, chưa về hoặc không rõ trạng thái nếu connection đứt | Không dùng confirm timeout để suy ra message chưa đến broker |
| Consumer trên connection riêng chỉ consume | Có thể tiếp tục nhận và ack nếu queue/network còn hoạt động | Kiểm tra idempotency và khả năng downstream |
| Consumer dùng chung connection với publisher | Có nguy cơ bị ảnh hưởng bởi block cùng connection | Tách physical connections khi cần |
| Exchange/binding | Vẫn tồn tại trong topology | Alarm không tự thay đổi routing rules |
| Quorum queue | Tiếp tục chịu giới hạn tài nguyên và yêu cầu quorum | Không tăng publish chỉ vì còn replica |
| Management/monitoring | Có thể vẫn hiển thị node/connection/queue | Đọc alarm từ nhiều node để tìm nguyên nhân gốc |

### Hai loại acknowledgement không được đánh đồng

- **Publisher confirm (`basic.ack` trên publisher channel)** thông báo kết quả tiếp nhận publish theo bảo đảm của broker. Khi bị block, publisher có thể phải chờ lâu trước khi nhận confirm.
- **Consumer acknowledgement (`basic.ack` trên consumer channel)** thông báo một delivery đã được xử lý theo hợp đồng ứng dụng. Nó giúp broker hoàn tất vòng đời delivery và có thể giảm backlog, nhưng **không tự giải quyết các nguyên nhân RAM/đĩa ngoài queue**.

Nếu một publisher không nhận confirm sau timeout, cần đánh dấu message có **kết quả chưa xác định**. Việc gửi lại tạo ra khả năng trùng; dùng `eventId`, idempotent consumer và transactional outbox khi gắn publish với transaction dữ liệu.

## 7. Sự kiện `connection.blocked` và `connection.unblocked`

RabbitMQ mở rộng AMQP 0-9-1 với thông báo **Connection Blocked Notifications**, cho phép client hỗ trợ tính năng này biết rằng broker đang tạm ngừng khả năng publish trên connection vì resource alarm.

- **`connection.blocked`**: broker thông báo connection đã bị block, kèm lý do dạng chuỗi (thường liên quan alarm tài nguyên). Sự kiện có thể đến khi broker phát hiện connection đang chịu ảnh hưởng.
- **`connection.unblocked`**: broker thông báo connection được bỏ block sau khi các điều kiện alarm liên quan đã được giải tỏa.

Đây là **thông báo ở mức connection**, không phải per-message hay per-channel. Client phải hỗ trợ và quảng bá capability liên quan. RabbitMQ Java client cung cấp `BlockedListener` để ứng dụng nhận hai sự kiện.

```mermaid
sequenceDiagram
    participant Pub as Java publisher
    participant MQ as RabbitMQ cluster
    participant W as Consumer riêng
    Pub->>MQ: basic.publish(job-101)
    MQ-->>Pub: Publisher confirm (khi chấp nhận)
    Note over MQ: Memory / disk alarm được kích hoạt
    MQ-->>Pub: connection.blocked(reason)
    Note over Pub: Chuyển sang chế độ giảm tải/đợi an toàn
    Pub->>MQ: Publish mới có thể bị chặn tiến triển
    MQ-->>W: Delivery các message đã ở queue
    W->>MQ: basic.ack khi xử lý thành công
    Note over MQ: Tài nguyên phục hồi, alarm được xóa
    MQ-->>Pub: connection.unblocked
    Pub->>MQ: Tiếp tục publish có giới hạn
```

Sơ đồ biểu diễn **trình tự khái niệm**. Ở thời điểm alarm, có thể tồn tại message chưa confirm; thời điểm unblock và lượng backlog được giải phóng phụ thuộc trạng thái cluster, loại queue và consumer. Ứng dụng không nên coi `connection.unblocked` là tín hiệu “toàn hệ thống đã hoàn toàn khỏe”; vẫn cần health check và quan sát latency.

### Cách ứng dụng nên phản ứng với hai sự kiện

1. Đánh dấu **publisher bị giới hạn khả năng gửi**, cập nhật metric và ghi log nguyên nhân.
2. **Không spin/retry liên tục** mỗi vài mili giây; dùng bộ đệm *có giới hạn* hoặc từ chối/hoãn yêu cầu theo hợp đồng nghiệp vụ.
3. Giữ trạng thái message chưa confirm để đối soát; không mặc định message đó đã mất.
4. Cho consumer trên connection riêng tiếp tục drain backlog nếu downstream hoạt động và nghiệp vụ cho phép.
5. Khi nhận unblocked, mở lại khả năng publish **từng bước**, giới hạn concurrency/in-flight để tránh alarm tái diễn.
6. Nếu connection bị đóng hoặc reconnect, xử lý theo luồng lỗi kết nối độc lập; listener không thay thế reconnect logic.

Không nên thực hiện thao tác chậm, truy cập DB đồng bộ hoặc sleep dài **ngay trong callback** blocked/unblocked. Callback nên cập nhật trạng thái và gửi tín hiệu đến thành phần điều phối; xử lý nghiệp vụ diễn ra ở luồng/worker được quản lý riêng.

## 8. Ví dụ Java client: phát hiện và phản ứng với blocked connection

Ví dụ minh họa dùng thư viện `com.rabbitmq.client` với một connection dài hạn. Ứng dụng đặt tên connection để dễ tra cứu trong RabbitMQ Management và đăng ký `BlockedListener` ngay sau khi mở connection.

```java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.concurrent.atomic.AtomicBoolean;

public class ResourceAlarmObserver {
    private static final AtomicBoolean PUBLISH_BLOCKED =
            new AtomicBoolean(false);

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbitmq.internal");
        factory.setPort(5672);
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        // Trong ứng dụng thực, giữ connection sống theo vòng đời ứng dụng.
        try (Connection connection = factory.newConnection(
                    "invoice-api/prod/instance-01/publisher");
             Channel channel = connection.createChannel()) {

            connection.addBlockedListener(new BlockedListener() {
                @Override
                public void handleBlocked(String reason) {
                    PUBLISH_BLOCKED.set(true);
                    System.err.println("RabbitMQ publisher blocked: " + reason);
                    // Thông báo hệ thống admission control và metric.
                }

                @Override
                public void handleUnblocked() {
                    PUBLISH_BLOCKED.set(false);
                    System.out.println("RabbitMQ publisher unblocked");
                    // Cho phép tiếp tục có kiểm soát, không xả backlog ồ ạt.
                }
            });

            // Publisher confirms là cơ chế riêng, cần xử lý trong ứng dụng.
            channel.confirmSelect();

            // Giữ chương trình minh họa sống qua vòng đời ứng dụng thực.
            // Khi gửi: kiểm tra trạng thái PUBLISH_BLOCKED trước khi enqueue.
            // Không tạo vòng lặp publish vô hạn trong callback.
        }
    }
}
```

**Giới hạn của ví dụ:** `AtomicBoolean` chỉ biểu diễn **tín hiệu quan sát tại một thời điểm**, không bảo đảm message tiếp theo sẽ được broker nhận. Alarm có thể xuất hiện **giữa** lần kiểm tra và publish; ngược lại callback có thể đến muộn hơn trạng thái broker. Phải có **bounded queue**, timeout, publisher confirms, xử lý publish không rõ kết quả và cơ chế backpressure cấp ứng dụng. Nếu triển khai nhiều publisher instance, trạng thái tại một connection không thay thế health/metric toàn cluster.

Ngoài ra, `try-with-resources` ở ví dụ chỉ cho thấy việc đăng ký listener; chương trình thật phải giữ connection hoạt động để nhận sự kiện. `Channel` của RabbitMQ Java client **không được chia sẻ tùy tiện giữa nhiều luồng publish**; chọn một mô hình quản lý channel an toàn phù hợp ứng dụng.

### Phân biệt ba kết quả publish

```text
Đã gửi qua API client
   ├─ Nhận publisher confirm ACK  → broker xác nhận publish theo cơ chế queue
   ├─ Nhận publisher confirm NACK → broker báo không chấp nhận publish đó
   └─ Hết timeout / mất connection → chưa biết chắc publish đã đến broker chưa
```

`connection.blocked` không phải `basic.nack`; bị block cũng không tự động xác định kết quả của từng message. Khi định tuyến nhiều queue, confirm vẫn khác với việc từng consumer xử lý nghiệp vụ thành công.

## 9. Tách publisher và consumer connection với Spring AMQP

Trong Spring Boot, `RabbitTemplate` và `@RabbitListener` có thể dùng chung một `CachingConnectionFactory`. Tùy cấu hình, nhiều channel sẽ cùng chia sẻ một **physical connection**. Nếu connection đó bị block vì nó publish, các consumer trên cùng connection có nguy cơ khó gửi acknowledgement và không giúp giảm backlog hiệu quả.

Mẫu cấu hình mục tiêu:

```mermaid
flowchart LR
    API[Spring application] --> P["Publisher ConnectionFactory<br/>Connection P"]
    API --> C["Consumer ConnectionFactory<br/>Connection C"]
    P -->|publish và confirm| MQ[RabbitMQ]
    MQ -->|deliver| C
    C -->|ack / nack| MQ
```

Về mặt cấu hình, có thể tạo **hai `CachingConnectionFactory` độc lập**, dùng factory của publisher cho `RabbitTemplate` và factory của consumer cho listener container. Đoạn mã minh họa phần đấu nối:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitRoleWiring {

    // Hai bean ConnectionFactory riêng phải được cấu hình/tạo trước đó.
    @Bean
    RabbitTemplate rabbitTemplate(
            @Qualifier("publisherConnectionFactory")
            ConnectionFactory publisherConnectionFactory) {
        return new RabbitTemplate(publisherConnectionFactory);
    }

    @Bean("rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            @Qualifier("consumerConnectionFactory")
            ConnectionFactory consumerConnectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(consumerConnectionFactory);
        factory.setPrefetchCount(20);
        return factory;
    }
}
```

Đây là **mẫu cấu hình thành phần**, chưa phải ứng dụng chạy độc lập: cần khai báo hai bean `publisherConnectionFactory` và `consumerConnectionFactory` với host, credentials, vhost, TLS, tên connection, retry/reconnect phù hợp. Với Spring Boot, nếu tự định nghĩa nhiều `ConnectionFactory`, phải kiểm tra auto-configuration và `@Qualifier` để bảo đảm template/listener thực sự sử dụng đúng bean.

Mỗi factory có thể được đặt tên connection rõ ràng để quan sát:

```java
publisherConnectionFactory.setConnectionNameStrategy(
        factory -> "invoice-api/prod/pod-17/publisher");

consumerConnectionFactory.setConnectionNameStrategy(
        factory -> "invoice-api/prod/pod-17/consumer");
```

Hai dòng trên giả định các biến là **hai đối tượng `CachingConnectionFactory` khác nhau**. Tên không tạo ra kết nối riêng; chính việc tách physical connection/factory mới tạo ranh giới cần thiết.

### Điều gì cần thiết kế thêm cho publisher Spring AMQP?

- Bật **publisher confirms**, thường qua cấu hình tương ứng với phiên bản Spring Boot/Spring AMQP, và kiểm tra callback hoặc future của `CorrelationData`.
- Bật **publisher returns/mandatory** nếu cần phát hiện message không định tuyến được.
- Đặt giới hạn số message **in-flight chưa confirm** và độ dài bộ đệm gửi.
- Thiết kế timeout, retry có backoff, idempotency và transactional outbox khi cần gắn event với giao dịch dữ liệu.
- Đo số connection blocked, confirm latency, confirm timeout và tuổi thông điệp chưa phát.

Ví dụ cấu hình cơ bản khi dùng **Spring Boot auto-configured connection factory**:

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5672,rabbit-b.internal:5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Lưu ý: khi tự tạo **hai** `CachingConnectionFactory`, các thuộc tính trên **không chắc tự áp dụng** cho tất cả bean tùy chỉnh. Phải cấu hình xác nhận và returns ở **factory dùng cho publisher** rồi xác minh bằng kiểm thử thực tế.

### Có nên tự động reconnect ngay khi nhận `connection.blocked`?

Thông thường **không**. Resource alarm là tình trạng broker/cluster đang bảo vệ tài nguyên; tạo connection mới sang node khác trong cùng cluster không khắc phục alarm. Reconnect phù hợp khi connection thật sự bị đóng hoặc không thể sử dụng do lỗi mạng/node. Đối với blocked, ưu tiên giảm inflow, quan sát alarm và chờ khôi phục, đồng thời áp dụng chính sách API/service-level tương ứng.

## 10. Quy trình phản ứng khi connection bị blocked

Khi phát hiện publisher blocked, cần ưu tiên **ngăn áp lực tiếp tục tăng, giữ message không bị mất và giúp consumer còn khả năng giải phóng backlog**. Sau đó tìm và xử lý nguyên nhân RAM/đĩa.

### Bước 1 – Xác minh đây là resource alarm

Thu thập ít nhất:

- Timestamp lần đầu thấy `connection.blocked`, tên connection, service và instance.
- Tình trạng node nhận connection, queue leader và các member khác trong cluster.
- Node nào đang báo **memory alarm** hoặc **disk alarm**, giá trị RAM/đĩa hiện tại, cấu hình watermark/limit tương ứng.
- Tốc độ publish, deliver, ack; số `ready` và `unacked`; DLQ và retry queue.
- Số publisher confirm chưa trả lời, timeout publish và trạng thái reconnect.

RabbitMQ Management UI thường có thông tin tổng quan về alarm/tài nguyên của node và trạng thái connection. Có thể dùng CLI từ máy hoặc container có quyền quản trị:

```bash
# Kiểm tra cảnh báo trên node đang truy cập.
rabbitmq-diagnostics alarms

# Thông tin tổng quan tài nguyên và tình trạng broker.
rabbitmq-diagnostics status

# Phân tích thành phần sử dụng bộ nhớ (khi CLI hỗ trợ).
rabbitmq-diagnostics memory_breakdown

# Xem trạng thái connection và số dữ liệu chờ gửi, tùy phiên bản.
rabbitmqctl list_connections name user vhost state send_pend

# Kiểm tra backlog ở vhost tương ứng.
rabbitmqctl list_queues -p /orders-prod name messages_ready messages_unacknowledged consumers
```

Các lệnh trên là **đọc trạng thái**, không sửa broker. Cú pháp và trường CLI có thể khác giữa phiên bản; xem help của bản RabbitMQ đang chạy. Trong cluster, phải đối chiếu **nhiều node**; chạy diagnostics trên một node không phải lúc nào cũng cho biết đầy đủ tình trạng từng volume ở node khác.

Nếu không có memory/disk alarm, nhưng connection ở trạng thái `flow`, tập trung vào luồng dữ liệu và khả năng xử lý downstream; đừng vội thay đổi watermark.

### Bước 2 – Giảm tốc độ đưa dữ liệu mới vào

Tùy hợp đồng API và tính quan trọng của message:

1. **Rate limit/admission control** ở producer, giảm concurrency hoặc tạm dừng các job không khẩn cấp.
2. Với yêu cầu có thể trì hoãn, ghi yêu cầu vào **nguồn lưu bền vững được thiết kế trước**, ví dụ outbox của database, rồi phát lại sau khi broker khôi phục.
3. Nếu không thể nhận thêm yêu cầu an toàn, trả phản hồi tải cao có khả năng retry, chẳng hạn HTTP `503 Service Unavailable` cùng chính sách retry/backoff thích hợp. Không trả “đã hoàn thành” nếu chỉ mới cố gắng publish.
4. Với message không còn giá trị khi quá hạn, dùng TTL hoặc chính sách bỏ tải **đã được nghiệp vụ cho phép**; tránh tự động drop dữ liệu bắt buộc xử lý.

Không tạo bộ đệm RAM không giới hạn trong publisher để “vượt qua” thời gian block. Nếu broker đang thiếu RAM hoặc đĩa, việc chuyển backlog vào heap của service có thể đẩy lỗi từ broker sang ứng dụng.

### Bước 3 – Đảm bảo consumer còn đường xử lý và ack

Kiểm tra consumer có dùng connection riêng và queue vẫn khả dụng hay không:

- Nếu consumer đang chạy nhưng downstream DB/API quá chậm, giải quyết bottleneck hoặc giảm lượng công việc in-flight để tránh tăng `unacked`.
- Nếu consumer bị lỗi triển khai, khôi phục phiên bản ổn định hoặc sửa lỗi, rồi xử lý backlog có kiểm soát.
- Nếu message liên tục thất bại, thiết kế **retry giới hạn** và **dead-letter**. Cần xác định DLQ có đang làm đầy đĩa hay không.
- Nếu tăng số consumer, kiểm tra giới hạn của database, API bên thứ ba, CPU/IO và quorum queue. Tăng worker chỉ hiệu quả khi downstream đủ năng lực.

Không tăng prefetch một cách mù quáng: giá trị quá cao có thể giữ nhiều delivery chưa ack ở consumer, tăng memory pressure và làm việc phân phối kém công bằng.

### Bước 4 – Khắc phục tài nguyên gốc

**Nếu là memory alarm:** kiểm tra memory breakdown, payload, số connection/channel, `unacked`, backlog và limits của container. Có thể cần giảm tốc producer, điều chỉnh concurrency/prefetch, tối ưu payload, phân bố tải hoặc bổ sung bộ nhớ. Chỉ thay đổi memory watermark sau khi xác định giới hạn thực và thử nghiệm.

**Nếu là disk alarm:** xác định đúng filesystem/volume chứa dữ liệu RabbitMQ; kiểm tra dung lượng và mức tăng queue/DLQ. Bổ sung dung lượng/IO khi cần, khắc phục tốc độ tiêu thụ, rà soát retention với stream hoặc chính sách lưu message. Không tự ý xóa file dữ liệu RabbitMQ, xóa quorum log, purge queue hay DLQ khi chưa có quy trình nghiệp vụ xác nhận dữ liệu được phép mất.

**Nếu cả memory và disk alarm:** phải xử lý tất cả điều kiện đang kích hoạt; việc khắc phục RAM nhưng đĩa vẫn dưới ngưỡng không đảm bảo connection được unblock.

### Bước 5 – Xác nhận unblock và khôi phục nhịp gửi

Theo dõi `connection.unblocked`, trạng thái broker và các alarms. Sau đó:

1. Chỉ mở lại một lượng nhỏ publisher traffic; đặt giới hạn số publish in-flight.
2. Kiểm tra publisher confirms và returned messages, đồng thời xử lý những yêu cầu chưa rõ trạng thái.
3. Kiểm tra consumer tiếp tục ack, không tạo retry vòng lặp hoặc DLQ tăng đột biến.
4. Theo dõi queue age, disk free, RAM, xác suất alarm tái phát, độ trễ end-to-end.
5. Khi ổn định, tăng dần tốc độ tới ngưỡng phù hợp SLO và năng lực tiêu thụ.

Nếu sự cố tái diễn ngay sau khi bỏ block, khả năng cao **tốc độ đến vẫn vượt tốc độ xử lý bền vững** hoặc có nguyên nhân tài nguyên chưa được giải quyết.

### Bước 6 – Rút kinh nghiệm và ngăn tái diễn

Ghi nhận thời điểm alarm bắt đầu/kết thúc, node kích hoạt, queue gây áp lực, backlog cao nhất, tác động tới API, số message cần đối soát và thời gian hồi phục. Sau đó cập nhật cảnh báo, quy tắc giới hạn tải, dự trù dung lượng, runbook và kiểm thử khả năng khôi phục.

## 11. Ước lượng backlog và dung lượng để phòng ngừa

Một phép ước lượng đơn giản có thể giúp hiểu tại sao queue tăng và disk alarm xuất hiện:

Giả sử:

- Tốc độ publish đến: **900 message/giây**.
- Tổng tốc độ consume/ack bền vững: **500 message/giây**.
- Đợt tải kéo dài: **5 phút = 300 giây**.
- Payload trung bình: **8 KB/message** (giả sử KB thập phân để tính nhẩm).

Nếu không giới hạn hoặc bỏ tải, backlog tăng xấp xỉ:

\[
\Delta N = (900-500)\times 300 = 120\,000\text{ message}
\]

Chỉ riêng payload thô của lượng backlog tăng thêm:

\[
120\,000\times8\text{ KB}\approx960\text{ MB}
\]

Nếu queue dùng **quorum queue ba member**, phần dữ liệu lưu/replication trên toàn cụm có thể lớn hơn đáng kể so với một bản payload; mức chiếm đĩa thực tế **không đơn giản luôn bằng đúng ba lần payload**, vì còn encoding, metadata, log, segment, compression nếu có và hành vi reclaim. Cần đo bằng metrics trên từng node.

Điều rút ra: để broker phục hồi backlog sau đợt tăng tải, **tốc độ xử lý phải lớn hơn tốc độ message mới vào** trong một khoảng thời gian. Nếu tốc độ đến tiếp tục 900/s còn khả năng xử lý 500/s mãi, queue sẽ không tự nhỏ lại sau khi bỏ alarm.

### Ngưỡng memory và disk không thay thế giới hạn queue

Ví dụ cú pháp trong `rabbitmq.conf`:

```ini
# Chỉ minh họa cách biểu diễn, KHÔNG phải giá trị khuyến nghị chung.
vm_memory_high_watermark.relative = 0.4
disk_free_limit.absolute = 8GB
```

Ngưỡng memory/disk là **cơ chế bảo vệ của broker**, thường phạm vi rộng hơn một queue. Giới hạn queue length/byte, TTL, retention, max message size và rate limiting cần được quyết định theo nghiệp vụ, loại queue và phiên bản broker. Không nên giảm \`disk_free_limit\` xuống gần 0 chỉ để “tắt” disk alarm: điều đó làm tăng nguy cơ đĩa cạn hoàn toàn.

Với Kubernetes, cần phối hợp:

- CPU/memory limits và requests phù hợp.
- Persistent volumes được cấp đủ dung lượng và IOPS; theo dõi từng pod/node.
- Đặc điểm quorum queue/replica placement và mức tăng dung lượng khi tải cao.
- Lịch backup/restore topology, kiểm tra tính sẵn sàng của quorum, chính sách nâng cấp và thay thế node.

Việc tăng disk hoặc RAM tạm thời có thể giải tỏa alarm, nhưng vẫn phải xử lý backlog/rate mismatch để không chạm trần mới.

## 12. Thiết kế giám sát và cảnh báo chủ động

| Nhóm metric | Cảnh báo sớm nên xét | Hành động |
| --- | --- | --- |
| Memory used / memory limit / memory alarm theo node | Tăng liên tục hoặc gần watermark | Xem queue, channels, unacked và memory breakdown |
| Disk free / disk limit / disk alarm theo node | Free space tiến sát limit hoặc giảm nhanh | Kiểm tra volume, growth rate và chi phí replication |
| Publishing connections blocked | Có connection blocked trong khoảng thời gian đáng kể | Điều tiết producer, phân tích resource alarm |
| Publisher confirms | Confirm latency tăng, in-flight quá lớn, timeout | Đối chiếu alarm, disk IO, quorum và publish retry |
| Queue `ready` / message age | Tồn đọng tăng và SLO chờ bị vượt | Nâng khả năng xử lý đúng chỗ hoặc điều tiết traffic |
| Queue `unacked` | Tăng đột biến/không giảm | Kiểm tra prefetch, consumer logic và downstream |
| DLQ, retry queues | Tăng bền vững, thông điệp già đi | Sửa lỗi consumer, hạn chế retry loop, lên lịch xử lý DLQ |
| Cluster/queue availability | Mất node, leader election, thiếu quorum | Phục hồi member, kiểm tra partition/network |
| Kết quả nghiệp vụ | Tỷ lệ hoàn tất giảm, tác vụ `PENDING` quá hạn | Xử lý sự cố theo ảnh hưởng tới người dùng |

Ngưỡng cảnh báo nên phụ thuộc **SLO, tải thực, dung lượng node và thời gian phục hồi dự kiến**. Ví dụ “disk còn 10 GB” không tự mang ý nghĩa tốt/xấu nếu tốc độ ghi là 100 MB/phút hay 10 GB/phút. Nên theo dõi cả **giá trị hiện tại** lẫn **tốc độ tiến tới giới hạn**.

### Một bảng điều khiển tối thiểu

Sắp xếp bốn nhóm tín hiệu cạnh nhau:

```text
RABBITMQ CLUSTER
  Nodes: memory alarm | disk alarm | disk free | RAM used
  Connections: blocked | flow | reconnects | channel count
  Queues: ready | unacked | publish/deliver/ack rate | DLQ depth
  Business: publish success/unknown | job latency | job completed / failed
```

Khi metric broker báo bình thường nhưng người dùng vẫn chờ tác vụ lâu, hãy xem **trạng thái nghiệp vụ và consumer**. Ngược lại, khi API báo thành công nhưng publisher confirms tăng timeout, cần kiểm tra xem API có đang trả success trước khi chắc chắn ghi nhận yêu cầu hay không.

## 13. Các sai lầm thường gặp

### Sai lầm 1 – Reconnect vào node khác khi thấy blocked

**Vì sao sai:** alarm có thể áp dụng toàn cluster, nên reconnect tạo thêm socket và TLS/AMQP handshake trong lúc broker đang thiếu tài nguyên. Chỉ reconnect khi connection thật sự bị đóng hoặc có lỗi đường truyền cần phục hồi; khi bị blocked, nên giảm publish và xử lý tài nguyên.

### Sai lầm 2 – Tăng timeout rồi coi như đã sửa lỗi

**Vì sao sai:** tăng timeout có thể giảm số lần báo lỗi giả khi đợt block ngắn, nhưng không làm backlog nhỏ đi. Phải giải quyết nguyên nhân và phân biệt **kết quả publish chưa rõ** với publish chắc chắn thất bại.

### Sai lầm 3 – Tăng prefetch hoặc thêm worker không kiểm tra downstream

**Vì sao sai:** consumer có thể giữ thêm message `unacked` rồi kẹt tại DB hoặc API bên thứ ba, khiến RAM và thời gian xử lý xấu hơn. Cần đo throughput hoàn tất, latency, concurrency và khả năng chịu tải của downstream.

### Sai lầm 4 – Dùng chung một TCP connection cho publish và consume quan trọng

**Vì sao sai:** block do publisher có thể ảnh hưởng luồng acknowledgement của consumer cùng connection, khiến queue khó được giải phóng. Tách connection vật lý khi phù hợp.

### Sai lầm 5 – Xóa queue hoặc DLQ để vượt disk alarm

**Vì sao sai:** có thể mất message quan trọng, dữ liệu cần đối soát hoặc khả năng retry. Chỉ purge/delete sau khi xác định dữ liệu được phép loại bỏ, có phương án lưu trữ/khôi phục và được chủ sở hữu nghiệp vụ chấp thuận.

### Sai lầm 6 – Hạ disk limit hoặc nâng memory watermark để tắt cảnh báo

**Vì sao sai:** chỉ di chuyển ngưỡng bảo vệ và có thể khiến broker chạm giới hạn vật lý. Điều chỉnh ngưỡng cần dựa trên ngân sách tài nguyên, hành vi workload và phép thử chịu tải.

### Sai lầm 7 – Coi `connection.unblocked` là “mọi message đã xử lý xong”

**Vì sao sai:** unblocked chỉ nói connection không còn bị chặn bởi alarm tại thời điểm đó. Message có thể vẫn đang ở queue, đang xử lý, chờ retry hoặc bị dead-letter; phải kiểm tra publisher confirm, consumer ack và trạng thái nghiệp vụ.

## 14. Bài thực hành trong môi trường kiểm thử

**Mục tiêu:** quan sát được resource alarm và cách ứng dụng xử lý, đồng thời không tạo sự cố cho production.

Chuẩn bị một RabbitMQ cluster hoặc broker **dành riêng cho thử nghiệm**, bật Management UI, một publisher Java/Spring AMQP có `BlockedListener`, một consumer trên **connection riêng**, queue durable và metric xuất ra dashboard.

Thực hiện theo thứ tự:

1. Khởi chạy publisher với client-provided name `alarm-demo/local/publisher`; consumer dùng tên `alarm-demo/local/consumer`.
2. Publish một lượng nhỏ message, xác minh bình thường có publisher confirm và consumer ack.
3. Tạo tình huống thử có kiểm soát khiến broker bật **memory hoặc disk alarm** bằng cấu hình thử nghiệm được chuẩn bị trước. Giới hạn số message, dung lượng, thời gian; không lấp đầy ổ đĩa dùng chung hoặc điều chỉnh ngưỡng trên production.
4. Quan sát alarm trong Management UI/CLI, trạng thái connection và log của `handleBlocked(reason)`.
5. Kiểm tra publisher **tạm giảm/ngừng nhận công việc mới** thay vì gửi retry liên tục; consumer vẫn xử lý các message sẵn có khi có thể.
6. Khôi phục ngưỡng/tài nguyên của môi trường thử, kiểm tra `handleUnblocked()`, publisher confirms và sự giảm dần của queue backlog.
7. Thử đóng publisher connection khi còn message chưa confirm; xác minh ứng dụng ghi nhận trạng thái chưa xác định và có chiến lược retry/idempotency.
8. Ghi lại latency publish, số message in-flight, tốc độ ack và thời gian hồi phục. Sau thử nghiệm, khôi phục toàn bộ cấu hình test về ban đầu.

**Tiêu chí đạt:** ứng dụng nhận diện được alarm, không tạo vòng lặp reconnect/retry, không tạo queue RAM vô hạn, không tuyên bố thành công cho tác vụ chưa được ghi nhận và có đường khôi phục sau unblock.

### Câu hỏi tự kiểm tra

1. Một node trong cluster thiếu đĩa nhưng publisher đang kết nối node khác. Vì sao publisher vẫn có thể bị block?
2. RabbitMQ Management hiển thị connection `flow` nhưng không có alarm RAM/đĩa. Có nên tăng `disk_free_limit` không? Cần kiểm tra gì trước?
3. Khi nhận `connection.blocked`, publisher nên trả `SUCCESS`, retry tức thì không giới hạn hay áp dụng backpressure? Vì sao?
4. Tại sao consumer đang ở cùng connection với publisher có thể khiến resource alarm lâu được giải tỏa hơn?
5. Message được publish, connection đứt trước confirm. Cần thiết kế gì để tránh **mất** và **xử lý trùng**?
6. Queue ready đã giảm nhưng disk alarm vẫn active. Liệt kê những nguyên nhân còn phải kiểm tra.

**Gợi ý đáp án:** (1) alarm có thể lan phạm vi cluster; (2) `flow` là cơ chế điều tiết riêng, xem throughput/queue/downstream; (3) backpressure kèm hợp đồng API và lưu bền vững nếu cần; (4) ack cùng connection bị ảnh hưởng; (5) event ID, confirms, retry thận trọng, outbox và idempotent consumer; (6) log/segment chưa reclaim, DLQ, volume khác, data của queue khác, disk limit và các member khác.

## 15. Kết luận

RabbitMQ block publishing connections khi **memory/disk resource alarm** nhằm bảo vệ broker khỏi cạn tài nguyên. Connection bị block **không đồng nghĩa đã đóng**, cũng không đồng nghĩa message được xác nhận hay bị mất. Ứng dụng nên nhận `connection.blocked`/`connection.unblocked`, thực hiện backpressure, giới hạn dữ liệu chờ, phân biệt publish chưa rõ kết quả và bảo đảm idempotency.

Khi vận hành, phải kiểm tra **cả cluster**, xác định đúng node và tài nguyên gây alarm, giữ cho consumer có đường nhận/ack trên connection riêng, xử lý backlog hoặc cấp thêm tài nguyên một cách có kiểm soát. **Không dùng reconnect liên tục, purge tùy tiện hay thay đổi ngưỡng để che nguyên nhân gốc.** Khôi phục an toàn đòi hỏi quan sát cả broker, publisher confirms, consumer acknowledgements và trạng thái hoàn tất nghiệp vụ.

### Tài liệu tham khảo để đào sâu

- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): nguyên lý resource alarms và phạm vi ảnh hưởng.
- [RabbitMQ – Flow Control](https://www.rabbitmq.com/docs/flow-control): phân biệt điều tiết luồng với cảnh báo tài nguyên.
- [RabbitMQ – Memory Use](https://www.rabbitmq.com/docs/memory): theo dõi bộ nhớ và cấu hình watermark.
- [RabbitMQ – Disk Alarms](https://www.rabbitmq.com/docs/disk-alarms): ngưỡng đĩa và cách theo dõi.
- [RabbitMQ – Publisher Confirms](https://www.rabbitmq.com/docs/confirms): phân biệt publisher confirms và consumer acknowledgements.
