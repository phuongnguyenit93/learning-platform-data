# Tham số multiple và rủi ro xác nhận gộp khi xử lý song song

Giả sử `Order Consumer` nhận bốn delivery trên một RabbitMQ channel: tag 1 mất 3 giây để ghi database, trong khi tag 2, 3 và 4 chỉ mất vài mili giây. Khi worker xử lý xong tag 4, một lập trình viên gọi `channel.basicAck(4, true)` để “ack nhanh cả lô”. **Broker có thể coi cả tag 1 là đã xử lý**, mặc dù giao dịch của tag 1 chưa kết thúc. Nếu worker tag 1 sau đó lỗi, không còn delivery chưa ack để RabbitMQ tự giao lại công việc đó.

Bài học thuộc chương **Xác nhận xử lý** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Chủ đề trực tiếp là **tham số `multiple` và rủi ro xác nhận gộp khi xử lý song song** trong AMQP 0-9-1. Ta sẽ phân tích cơ chế `basicAck`/`basicNack`, thời điểm ack, `deliveryTag`, channel, prefetch, worker pool, rồi triển khai ví dụ an toàn bằng **RabbitMQ Java Client** và **Spring AMQP**. Kiến thức này kết nối với publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác `multiple=false` và `multiple=true` trên `basicAck`.
2. Dự đoán **những delivery nào** sẽ được ack khi truyền một delivery tag với `multiple=true`.
3. Nhận diện **ack quá sớm**, **double-ack** và lỗi **`PRECONDITION_FAILED - unknown delivery tag`** trong hệ thống đa luồng.
4. Phân biệt tag của consumer, sequence number của publisher confirm và ID sự kiện nghiệp vụ.
5. Áp dụng `basicAck(tag, false)` cho các công việc hoàn tất không theo thứ tự.
6. Biết điều kiện tiên quyết của một **ack coordinator** muốn dùng cumulative ACK an toàn.
7. Kiểm chứng bằng lab và giám sát `messages_unacknowledged`, redelivery, retry/DLQ.

## 2. Nhắc lại: consumer ack xác nhận cái gì?

Trong **manual acknowledgement** (`autoAck=false`), RabbitMQ giao message từ queue cho consumer và gán một **`deliveryTag`** trên consuming channel. Khi consumer gửi `basicAck` hợp lệ và broker xử lý lệnh, delivery được xem là đã xác nhận. Broker không còn cần giữ delivery đó để chờ ack từ consumer, và không tự kiểm tra xem database hoặc hệ thống downstream đã hoàn tất công việc hay chưa.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ broker
    participant C as Consumer / Channel A
    participant DB as Database
    B->>C: basic.deliver(tag=1)
    B->>C: basic.deliver(tag=2)
    C->>DB: Xử lý tag=1, tag=2
    DB-->>C: Kết quả nghiệp vụ
    C->>B: basic.ack(deliveryTag, multiple)
    Note over B: Xử lý ACK trong phạm vi Channel A
~~~

**ACK không phải publisher confirm.** Publisher confirm đi theo chiều **broker → publisher** để báo kết quả publish. Consumer ACK đi theo chiều **consumer → broker** để kết thúc delivery. Không cơ chế nào tự bảo đảm nghiệp vụ được thực hiện đúng một lần.

### Cú pháp AMQP Java Client

~~~java
channel.basicAck(long deliveryTag, boolean multiple);
channel.basicNack(long deliveryTag, boolean multiple, boolean requeue);
channel.basicReject(long deliveryTag, boolean requeue);
~~~

`basicReject` chỉ áp dụng một delivery; `basicNack` hỗ trợ `multiple` nhưng còn yêu cầu quyết định `requeue`. Không được nhầm **gộp ACK** với **gộp NACK**.

## 3. `multiple=false` và `multiple=true`: quy tắc chính xác

Trên **cùng một consuming channel**:

- `basicAck(tag, false)`: xác nhận **một delivery chưa ack** có đúng `deliveryTag=tag`.
- `basicAck(tag, true)`: xác nhận **mọi delivery còn chưa ack có deliveryTag nhỏ hơn hoặc bằng `tag`** trên channel đó.

Nghĩa của `multiple=true` là **cumulative acknowledgement**: một lệnh có thể xác nhận một khoảng tag đã giao trước đó, **không kiểm tra** liệu các worker có thật sự hoàn thành các tác vụ ấy.

| Delivery chưa ack trên Channel A | Lệnh | Delivery được xác nhận | Còn chưa ack |
| --- | --- | --- | --- |
| 1, 2, 3, 4 | `basicAck(3, false)` | 3 | 1, 2, 4 |
| 1, 2, 3, 4 | `basicAck(3, true)` | **1, 2, 3** | 4 |
| 1, 2, 3, 4 | `basicAck(4, true)` | **1, 2, 3, 4** | Không còn |
| 1, 2, 3, 4 | `basicAck(2, false)` rồi `basicAck(4, true)` | Lần đầu: 2; lần sau: **1, 3, 4** | Không còn |

Các hàng mô phỏng **những tình huống độc lập**, bắt đầu từ cùng trạng thái 1–4 chưa ack. Dòng cuối minh họa rằng một cumulative ACK **không cần ack lại tag 2 đã được xác nhận**, nhưng vẫn có thể xác nhận các tag cũ còn outstanding như tag 1.

~~~mermaid
flowchart LR
    subgraph A["Channel A: trước basicAck(3, true)"]
        T1["Tag 1<br/>UNACKED"]
        T2["Tag 2<br/>UNACKED"]
        T3["Tag 3<br/>UNACKED"]
        T4["Tag 4<br/>UNACKED"]
    end
    T1 -->|"≤ 3"| ACK["Được ACK"]
    T2 -->|"≤ 3"| ACK
    T3 -->|"≤ 3"| ACK
    T4 -->|"> 3"| WAIT["Vẫn UNACKED"]
~~~

### `multiple` không có nghĩa gì?

`multiple=true` **không** có nghĩa “ack nhiều message đang chờ trong cùng queue bất kể channel”, cũng **không** có nghĩa “ack những message đã được các worker xử lý xong”. RabbitMQ chỉ nhìn các **delivery tags outstanding của channel**, không thấy trạng thái transaction trong chương trình Java.

Một consumer khác dùng **Channel B** có thể cũng đang giữ `deliveryTag=1`; `basicAck(3,true)` trên Channel A **không tác động** đến delivery trên Channel B.

## 4. Delivery tag thuộc channel, không thuộc message nghiệp vụ

Một queue có thể được nhiều consumer đọc. RabbitMQ gán tag theo **từng channel giao message**, và tag tăng theo trình tự delivery trên channel đó. Đây là định danh để ack/nack **một lần giao**, không phải ID lâu dài của message.

~~~mermaid
flowchart LR
    Q[("payments.q")] -->|"deliveryTag=1"| A["Channel A / Worker A"]
    Q -->|"deliveryTag=1"| B["Channel B / Worker B"]
    A -.->|"basicAck(1,false)"| BR["RabbitMQ broker"]
    B -.->|"basicAck(1,false)"| BR
~~~

| Định danh | Phạm vi | Dùng để làm gì? |
| --- | --- | --- |
| **Consumer delivery tag** | Một consuming channel | `basicAck`, `basicNack`, `basicReject` |
| **Publisher confirm sequence number** | Một publishing channel khi bật confirm mode | Ghép ACK/NACK của broker với lần publish |
| **AMQP `messageId`** | Property do publisher/ứng dụng cung cấp | Truy vết message nếu có quy ước |
| **`eventId` nghiệp vụ** | Theo hợp đồng sự kiện, có thể giữ nguyên qua retry | Idempotency và audit |
| **Consumer tag** | Đăng ký consumer/subscription trên channel | Nhận diện consumer, không dùng thay delivery tag |

**Không lưu delivery tag trong database để ack ở lần khởi động sau.** Khi channel cũ đóng, message chưa ack có thể được giao lại với **tag mới thuộc channel mới**. Consumer chỉ được ack tag thực sự nhận trên channel hiện hành.

### Khi ack nhầm channel hoặc ack lại tag

RabbitMQ có thể trả lỗi giao thức **`PRECONDITION_FAILED - unknown delivery tag`**, đóng channel liên quan và khiến những delivery chưa ack còn lại được đưa lại để giao. Nếu đang dùng worker pool, hậu quả không chỉ nằm ở một tác vụ mà có thể làm nhiều message bị redeliver.

## 5. Rủi ro số 1: hoàn thành không theo thứ tự nhưng ACK gộp

Giả sử broker giao bốn message theo thứ tự tag 1 → 2 → 3 → 4 trên Channel A. Consumer chuyển chúng vào bốn worker chạy song song.

| Delivery tag | Tác vụ | Thời gian giả định | Thứ tự hoàn tất |
| --- | --- | --- | --- |
| 1 | Cập nhật payment trong DB | 3.000 ms | **Cuối cùng** |
| 2 | Ghi audit | 50 ms | Đầu tiên |
| 3 | Chuẩn hóa dữ liệu | 120 ms | Thứ hai |
| 4 | Tạo notification job | 150 ms | Thứ ba |

~~~mermaid
flowchart LR
    A["Channel A giao tag 1, 2, 3, 4"] --> W1["Worker 1<br/>DB vẫn đang xử lý"]
    A --> W2["Worker 2<br/>Đã hoàn tất"]
    A --> W3["Worker 3<br/>Đã hoàn tất"]
    A --> W4["Worker 4<br/>Đã hoàn tất"]
    W1 -.-> N["Tag 1 chưa đủ điều kiện ACK"]
    W2 --> C["Thứ tự hoàn tất: 2 → 3 → 4 → 1"]
    W3 --> C
    W4 --> C
~~~

Khi worker xử lý tag 4 xong, **tag 1 vẫn chưa xong**. Nếu code gọi:

~~~java
channel.basicAck(4, true); // NGUY HIỂM nếu tag 1 còn đang chạy.
~~~

RabbitMQ có thể coi **tag 1, 2, 3, 4 đều đã được ack** trên channel, bất kể worker tag 1 chưa commit database. Nếu tag 1 bị lỗi sau đó, broker **không còn lý do giao lại** delivery đã được ack, làm mất công việc.

### Đối chiếu hai cách ACK

| Thời điểm | Cách sai: `multiple=true` theo tag vừa xong | Cách an toàn: `multiple=false` |
| --- | --- | --- |
| Tag 2 xong, tag 1 đang chạy | `basicAck(2,true)` có thể ACK cả 1 | `basicAck(2,false)` chỉ ACK 2 |
| Tag 3 xong | `basicAck(3,true)` tiếp tục ACK dải thấp hơn còn outstanding | `basicAck(3,false)` chỉ ACK 3 |
| Tag 4 xong | `basicAck(4,true)` không chứng minh các tag trước đã commit | `basicAck(4,false)` chỉ ACK 4 |
| Tag 1 thực sự xong | Có thể message đã bị ACK quá sớm | `basicAck(1,false)` mới ACK 1 |

**Kết luận:** Với xử lý bất đồng bộ hoàn thành không theo thứ tự, `basicAck(tag, false)` thường là lựa chọn mặc định dễ chứng minh tính đúng đắn nhất.

## 6. Rủi ro số 2: hai worker cùng gửi cumulative ACK và gây double-ack

Ngay cả khi tất cả worker xử lý thành công, dùng `multiple=true` từ nhiều thread có thể tạo **ACK chồng lấn**.

Ví dụ một channel đã giao tag 1–4:

~~~text
Worker A: xử lý xong tag 4 -> basicAck(4, true)
Worker B: xử lý xong tag 3 -> basicAck(3, true)

Nếu broker nhận basicAck(4, true) trước:
  các delivery 1..4 outstanding được xác nhận.

Sau đó basicAck(3, true) không còn một delivery tag 3 hợp lệ
để xác nhận; broker có thể đóng channel do unknown delivery tag.
~~~

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant C as Worker B
    participant B as RabbitMQ
    A->>B: basicAck(4, multiple=true)
    Note over B: ACK outstanding tags 1..4
    C->>B: basicAck(3, multiple=true)
    B-->>C: PRECONDITION_FAILED / channel closed
    Note over A,C: Các delivery khác trên channel có thể bị ảnh hưởng
~~~

Rủi ro không chỉ là **sai thời điểm** mà còn là **trùng vùng ACK**. Một thread thấy tag 4 đã xong không có nghĩa nó biết thread khác đã ACK/nack những tag nào trước đó.

### Cả `multiple=false` cũng cần kỷ luật

`basicAck(tag,false)` ngăn việc xác nhận các tag khác một cách không chủ đích, nhưng **không cho phép double-ack cùng tag**, ack nhầm channel hoặc sử dụng một `Channel` Java Client đồng thời thiếu phối hợp.

Do đó cần hai quy tắc độc lập:

1. **Quy tắc phạm vi:** chỉ ACK đúng delivery đã hoàn tất; ưu tiên `multiple=false`.
2. **Quy tắc sở hữu:** chỉ **một luồng điều phối** được phép quyết định và phát ACK/NACK cho mỗi delivery/channel.

## 7. `multiple` trên ACK và NACK: cùng phạm vi, khác mục đích

`basicNack(tag, multiple, requeue)` cũng có tham số `multiple`, nhưng thay vì ACK, nó **từ chối** một hoặc nhiều delivery.

| Lệnh | Phạm vi | Điều broker có thể làm sau khi xử lý |
| --- | --- | --- |
| `basicAck(5,false)` | Đúng tag 5 | Kết thúc delivery 5 |
| `basicAck(5,true)` | Các tag outstanding ≤ 5 | Kết thúc cả dải |
| `basicNack(5,false,true)` | Đúng tag 5 | Requeue 5 để giao lại |
| `basicNack(5,true,true)` | Các tag outstanding ≤ 5 | Requeue tất cả trong dải |
| `basicNack(5,false,false)` | Đúng tag 5 | Không requeue; có thể dead-letter |
| `basicNack(5,true,false)` | Các tag outstanding ≤ 5 | Không requeue nhiều delivery; có thể dead-letter hoặc loại |
| `basicReject(5,false)` | Đúng tag 5 | Reject không requeue; không có `multiple` |

**Cạm bẫy:** một worker xử lý tag 5 thất bại nhưng gọi `basicNack(5,true,false)` có thể **dead-letter cả các delivery 1–4 chưa xử lý xong**. Lúc đó hệ thống sẽ mất tiến độ, kích hoạt retry/DLQ không cần thiết và gây khó điều tra.

### Không đồng nhất requeue với delayed retry

`basicNack(tag,false,true)` yêu cầu broker đưa message lại vào queue. Nếu lỗi vẫn tồn tại, consumer có thể lập tức nhận lại và tạo **requeue loop**. Với lỗi tạm thời, nên dùng chiến lược retry có giới hạn, backoff và DLX/DLQ phù hợp, không lặp nack/requeue nóng vô hạn.

### Dead-lettering cần topology riêng

`nack(requeue=false)` không tự bảo đảm có message trong DLQ. Queue nguồn phải có cấu hình DLX (hoặc cơ chế thích hợp) và exchange đó phải route được tới queue đích; độ tin cậy của luồng dead-letter phụ thuộc queue type và cấu hình RabbitMQ.

## 8. Một queue, nhiều consumer khác một channel, nhiều worker

Phân biệt hai dạng song song:

~~~mermaid
flowchart TB
    Q[("payments.q")] --> A["Consumer A<br/>Channel A"]
    Q --> B["Consumer B<br/>Channel B"]
    A --> A1["A1: xử lý tag=1"]
    A --> A2["A2: xử lý tag=2"]
    B --> B1["B1: xử lý tag=1"]
    B --> B2["B2: xử lý tag=2"]
~~~

- **Nhiều consumer trên nhiều channel:** mỗi channel có không gian tag riêng. `basicAck(2,true)` trên Channel A không ack tag 1–2 của Channel B.
- **Một consumer/channel giao việc cho nhiều worker:** các worker xử lý song song nhưng delivery tags vẫn cùng thuộc **Channel A**. Cumulative ACK có thể ảnh hưởng công việc của worker khác.
- **Nhiều consumer cùng một channel:** vẫn dùng chung không gian delivery tag của channel, nên càng không thể dùng cumulative ACK mà không biết trạng thái của **mọi delivery** trên channel đó.

**Tên queue và consumer tag không quyết định phạm vi cumulative ACK.** Chính **consuming channel** là ranh giới.

### Tại sao `prefetch=1` thường dễ hiểu hơn?

Nếu một channel có đúng một consumer, không chuyển công việc sang background thread và `prefetch=1`, thường chỉ có một delivery chưa ack tại thời điểm xử lý. Rủi ro xác nhận gộp vô tình nhỏ hơn, nhưng dùng `multiple=true` vẫn không cần thiết; **`false` rõ ràng hơn**.

Khi tăng `prefetch`, số delivery outstanding có thể tăng. Trong RabbitMQ, `basicQos(n)` với các cách dùng phổ biến được diễn giải theo consumer; cần chú ý tham số `global`, phiên bản và loại consumer khi thiết kế giới hạn. **Prefetch không bảo đảm thứ tự hoàn tất công việc**.

## 9. Khi nào cumulative ACK có thể hợp lý?

`basicAck(tag,true)` không phải lệnh “sai” về bản chất. Nó hữu ích khi **consumer biết chắc mọi delivery outstanding có tag ≤ `tag` đều đã đủ điều kiện ACK**.

Hai mô hình có thể xem xét:

1. **Xử lý tuần tự một batch** trên cùng channel: chỉ sau khi tất cả delivery trong khoảng được xử lý thành công mới gửi cumulative ACK.
2. **Ack coordinator theo contiguous watermark**: workers xử lý song song, nhưng **chỉ một coordinator** phát ACK cho **tiền tố liên tiếp đã xử lý thành công** từ tag nhỏ nhất còn chưa ack.

### Ví dụ batch tuần tự

~~~text
Nhận tag: 1, 2, 3, 4
Xử lý thành công: 1, 2, 3, 4
Commit các thay đổi nghiệp vụ cần thiết
basicAck(4, true)

Chỉ an toàn khi không còn một delivery nào ≤ 4 chưa hoàn tất
trong phạm vi channel đó.
~~~

Khi một message trong batch thất bại, không thể dùng cumulative ACK tới tag lớn hơn như thể cả batch thành công. Phải có chiến lược xử lý phần lỗi, rollback/điều phối và phát ACK/NACK chính xác.

### Tối ưu số frame không luôn đáng đổi lấy độ phức tạp

Ack gộp có thể giảm số AMQP frames, nhưng lợi ích phụ thuộc throughput, network, batching, queue và thư viện. Với phần lớn hệ thống nghiệp vụ, **độ rõ ràng và tính đúng đắn của `basicAck(tag,false)`** quan trọng hơn tiết kiệm một số frame; chỉ tối ưu khi đã đo thực tế.

## 10. Thuật toán contiguous watermark: điều kiện để ACK gộp an toàn

Giả sử một channel **mới**, tracker theo dõi **mọi delivery từ tag 1 trở đi**, không có lệnh ACK/NACK ở nơi khác, và **mọi delivery chỉ được ACK khi xử lý thành công**. Các worker báo kết quả về một coordinator duy nhất.

~~~text
Delivery tags:              1   2   3   4   5
Đã hoàn tất nghiệp vụ:      x   ✓   ✓   x   ✓
Có thể cumulative ACK tới:  chưa có (tag 1 chưa xong)

Sau khi tag 1 hoàn tất:
Đã hoàn tất nghiệp vụ:      ✓   ✓   ✓   x   ✓
Có thể cumulative ACK tới:  3

Sau khi tag 4 hoàn tất:
Đã hoàn tất nghiệp vụ:      ✓   ✓   ✓   ✓   ✓
Có thể cumulative ACK tới:  5
~~~

Coordinating thread có thể giữ một `Set<Long>` chứa các tag **đã thành công** nhưng chưa nằm trong tiền tố ACK liên tục:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.HashSet;
import java.util.Set;

// Chỉ gọi từ một luồng điều phối; giả định tracker bắt đầu
// trước delivery đầu tiên trên channel MỚI (tag bắt đầu từ 1).
final class PrefixAckCoordinator {
    private final Channel channel;
    private final Set<Long> completed = new HashSet<>();
    private long acknowledgedThrough = 0;

    PrefixAckCoordinator(Channel channel) {
        this.channel = channel;
    }

    void onProcessedSuccessfully(long tag) throws IOException {
        if (tag <= acknowledgedThrough) {
            throw new IllegalStateException("Already acknowledged: " + tag);
        }
        completed.add(tag);

        long contiguous = acknowledgedThrough;
        while (completed.contains(contiguous + 1)) {
            contiguous++;
        }
        if (contiguous > acknowledgedThrough) {
            // Chỉ phát từ một thread; tất cả tag trong tiền tố
            // phải được xác nhận xử lý thành công.
            channel.basicAck(contiguous, true);
            for (long t = acknowledgedThrough + 1; t <= contiguous; t++) {
                completed.remove(t);
            }
            acknowledgedThrough = contiguous;
        }
    }
}
~~~

**Đây là mô hình thuật toán để học, không phải một thư viện ack coordinator production**. Nó giả định:

- Channel mới, tag tăng liên tiếp từ 1; tracker không bỏ sót delivery nào trên channel.
- Không có worker khác gọi `basicAck`/`basicNack` trên channel; coordinator là nơi duy nhất quyết định ACK.
- Không có NACK/requeue, retry hoặc những delivery bị loại trước trong khoảng. Nếu có, phải quản lý tập tag đã **giải quyết** theo một mô hình tinh vi hơn; đừng dùng nguyên code này.
- Nếu lệnh ACK gặp lỗi hoặc connection đóng, **không mang trạng thái coordinator của channel cũ sang channel mới**. Broker có thể redeliver; xử lý bằng eventId/idempotency, tái tạo tracker cho channel mới.
- Hoạt động trên channel phải tuân thủ quy tắc đồng thời của RabbitMQ Java Client; coordinator là luồng duy nhất phát ACK trên channel đó.
- Bộ `completed` có thể tăng khi một tag thấp bị “kẹt” trong thời gian dài; cần timeout/backpressure và xử lý lỗi, nếu không tiết kiệm frame sẽ đổi thành rủi ro bộ nhớ.

**Watermark an toàn là watermark của công việc hoàn tất nghiệp vụ, không phải delivery tag lớn nhất vừa được nhìn thấy.**

## 11. Lựa chọn mặc định: ACK riêng lẻ khi worker xử lý xong

Với worker pool xử lý không theo thứ tự, hướng đơn giản hơn:

~~~java
// Worker đã xử lý tag 4 xong, trong khi tag 1 còn bận:
channel.basicAck(4, false); // Chỉ tag 4 được xác nhận.

// Worker tag 2 đã hoàn tất:
channel.basicAck(2, false); // Chỉ tag 2.

// Worker tag 1 xử lý xong và commit DB:
channel.basicAck(1, false); // Chỉ tag 1.
~~~

Mã trên minh họa **thứ tự các quyết định ACK**, không khuyến nghị nhiều worker gọi trực tiếp chung một `Channel`. Trong ứng dụng thật hãy **xếp yêu cầu ACK/NACK về một lane điều phối** để tránh tranh chấp và bảo đảm **mỗi delivery chỉ được settle một lần**.

### Hai điều kiện độc lập phải đúng

1. **Nghiệp vụ đã hoàn tất:** worker đã commit transaction hoặc lưu công việc chuyển tiếp theo hợp đồng, hoặc xác minh đây là duplicate đã xử lý.
2. **Điều phối ACK an toàn:** dùng đúng consuming channel, tag còn outstanding, chưa ACK/NACK lần nào và không làm ảnh hưởng delivery khác.

Chỉ thỏa điều kiện thứ nhất nhưng để nhiều thread gọi `multiple=true` vẫn rủi ro. Chỉ thỏa điều kiện thứ hai nhưng ack trước commit cũng rủi ro.

## 12. Java Client: consumer song song với một ACK lane

Ví dụ dùng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) và Java 11+. Mục tiêu là **cho phép các worker xử lý không theo thứ tự**, nhưng mọi ACK/NACK đều đi qua **một `ExecutorService` single-thread** và dùng **`multiple=false`**.

Giả định RabbitMQ tại `localhost:5672`, vhost `ack-lab` đã được tạo, user có quyền khai báo/consume. Lab khai báo một **durable queue** và **DLX fanout + DLQ** để message lỗi dữ liệu có đích điều tra.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class SafeParallelAckConsumer {
    private static final String QUEUE = "lab.multiple.work.q";
    private static final String DLX = "lab.multiple.dlx";
    private static final String DLQ = "lab.multiple.dlq";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("ack-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(DLX, "fanout", true);
            channel.queueDeclare(DLQ, true, false, false, null);
            channel.queueBind(DLQ, DLX, "");
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of("x-dead-letter-exchange", DLX));
            channel.basicQos(8);

            ExecutorService workers = Executors.newFixedThreadPool(4);
            ExecutorService ackLane = Executors.newSingleThreadExecutor();
            try {
                DeliverCallback callback = (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    String payload = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                    try {
                        workers.execute(() -> {
                            boolean success;
                            try {
                                processBusiness(payload);
                                success = true;
                            } catch (Exception businessError) {
                                System.err.println(
                                    "Processing failed for tag=" + tag
                                    + ": " + businessError);
                                success = false;
                            }

                            final boolean completed = success;
                            // Worker không trực tiếp chạm vào channel.
                            ackLane.execute(() -> {
                                try {
                                    if (completed) {
                                        channel.basicAck(tag, false);
                                    } else {
                                        // Lab: lỗi được đưa DLX/DLQ;
                                        // production cần phân loại retry.
                                        channel.basicNack(tag, false, false);
                                    }
                                } catch (IOException ackError) {
                                    System.err.println(
                                        "ACK/NACK uncertain: " + ackError);
                                }
                            });
                        });
                    } catch (RejectedExecutionException stopping) {
                        // Đang shutdown: không ACK delivery chưa xử lý.
                        // Đóng channel sẽ cho broker xử lý unacked.
                        System.err.println("Not accepted, tag=" + tag);
                    }
                };

                String consumerTag = channel.basicConsume(
                    QUEUE, false, callback, tag -> { });
                System.out.println("Nhấn Enter để dừng lab...");
                System.in.read();
                channel.basicCancel(consumerTag);
            } finally {
                workers.shutdown();
                workers.awaitTermination(30, TimeUnit.SECONDS);
                ackLane.shutdown();
                ackLane.awaitTermination(30, TimeUnit.SECONDS);
                // Sau khi ra khỏi try, channel đóng. Bất kỳ delivery
                // chưa ACK còn lại có thể được broker giao lại.
            }
        }
    }

    private static void processBusiness(String payload)
            throws InterruptedException {
        if (payload.isBlank() || payload.startsWith("invalid")) {
            throw new IllegalArgumentException("Invalid payload");
        }
        // Giả lập thời gian xử lý khác nhau.
        Thread.sleep(payload.contains("slow") ? 1500 : 80);
        System.out.println("Business done: " + payload);
    }
}
~~~

### Phân tích tính an toàn

- `basicConsume(..., false, ...)` bật **manual ack**.
- Delivery callback gửi công việc sang **worker pool 4 thread**. Một worker tag 4 có thể hoàn thành trước tag 1.
- Worker chỉ gửi **kết quả** sang `ackLane` (single-thread), không trực tiếp gọi `basicAck` từ nhiều worker.
- `ackLane` gọi `basicAck(tag,false)` cho delivery thành công, `basicNack(tag,false,false)` cho lỗi trong lab. Không có cumulative ACK và không có multi-ack chồng lấn.
- `basicQos(8)` giới hạn số delivery đang chờ ack theo cơ chế RabbitMQ phù hợp, không bắt worker phải xử lý theo thứ tự tag.
- Cấu hình DLX chỉ minh họa bảo toàn lỗi dữ liệu. Trong production, đừng đẩy **mọi** lỗi tạm thời vào DLQ ngay; cần phân loại, retry giới hạn và backoff.

**Phạm vi ví dụ:** `processBusiness` chỉ giả lập công việc; không có transaction DB/idempotency hoặc cơ chế phục hồi ack-lane sau crash. Khi ứng dụng dừng quá nhanh, worker hoặc ACK còn pending sẽ dẫn tới delivery chưa được xác nhận và có thể redeliver. Để triển khai production, cần xử lý kết quả `awaitTermination` (timeout, hủy an toàn), tình trạng channel bị đóng, lỗi của `ackLane.execute`, reconnect và quy trình drain/shutdown. Dùng queue lab riêng để chạy, **không xóa queue production** khi declare gặp `PRECONDITION_FAILED`.

## 13. Java Client: một ví dụ sai và bản sửa tối thiểu

### Không an toàn — dùng `multiple=true` trực tiếp từ worker

~~~java
// Trong worker pool; các job hoàn tất không theo thứ tự.
workers.submit(() -> {
    process(message); // Tag 4 có thể xong trước tag 1.
    channel.basicAck(deliveryTag, true); // SAI: ack cả tag thấp hơn.
});
~~~

Đây là pseudocode minh họa anti-pattern: chưa xử lý checked exceptions hay vòng đời thread. Cái sai là **cumulative ACK trên channel chia sẻ** chứ không phải chỉ ở cú pháp Java.

### An toàn hơn — phản hồi thành công theo delivery

~~~java
// Sau khi transaction nghiệp vụ của riêng deliveryTag hoàn tất:
ackLane.execute(() -> {
    try {
        channel.basicAck(deliveryTag, false);
    } catch (IOException e) {
        // Ghi trạng thái không chắc chắn; không ACK lại mù quáng.
        System.err.println("Ack failed: " + e);
    }
});
~~~

**`multiple=false` ngăn ack nhầm các delivery thấp hơn**, nhưng vẫn yêu cầu `ackLane` quản lý **mỗi tag một lần**, giữ channel sống và đảm bảo callback không bị submit trùng. Nếu `basicAck` gặp lỗi transport, chưa chắc broker đã xử lý hay chưa; việc redelivery phải được giải quyết bằng **idempotency**.

## 14. Spring AMQP: concurrency và chế độ ACK

Spring AMQP cung cấp `@RabbitListener`, `SimpleRabbitListenerContainerFactory` và `DirectRabbitListenerContainerFactory` để quản lý consumer. Hai chế độ thường gặp:

| Chế độ Spring | Ai phát ACK? | Liên hệ với `multiple` |
| --- | --- | --- |
| **`AUTO`** | Listener container ACK khi phương thức hoàn tất thành công theo chính sách | Framework có thể tối ưu ACK/batch; ứng dụng không tự gọi `basicAck(tag,true)` |
| **`MANUAL`** | Ứng dụng gọi `basicAck`/`basicNack` | Ứng dụng phải chọn `multiple`, tag và channel đúng |
| **`NONE`** | RabbitMQ giao message theo chế độ auto-ack | Không gửi manual ACK |

**Lưu ý đặc biệt:** Spring `AUTO` **không** tương đương với AMQP `autoAck=true`. Trong Spring, `AUTO` nghĩa là **container quản lý acknowledgement sau listener**; `NONE` mới tương ứng với không sử dụng acknowledgement thủ công theo giao thức.

### 14.1. Mẫu AUTO an toàn cho công việc tuần tự mỗi delivery

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: ack-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 4
        max-concurrency: 8
        prefetch: 5
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AutoAckListener {
    private final PaymentService paymentService;

    public AutoAckListener(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @RabbitListener(queues = "lab.multiple.work.q")
    public void handle(String body) {
        // Phương thức service phải trả về sau khi commit thành công.
        paymentService.processIdempotently(body);
        // Không gọi channel.basicAck: container quản lý ACK.
    }
}
~~~

`PaymentService` là service nghiệp vụ ví dụ (không bao gồm implementation ở đây): nó cần transaction và idempotency đúng. Với Spring `AUTO`, nếu listener **nuốt exception rồi trả về bình thường**, framework có thể ACK công việc chưa hoàn tất. Nếu listener tự khởi chạy công việc bất đồng bộ rồi **trả về ngay**, phải hiểu chính sách asynchronous listener và ACK; nếu không, đừng coi việc background job đang chạy là công việc đã hoàn tất.

Với `concurrency: 4`, Spring có thể tạo nhiều consumer dùng channel riêng; delivery tags của các consumer này **không phải một chuỗi toàn cục**. Cấu hình `prefetch` giới hạn số outstanding nhưng không tự chứng minh nghiệp vụ đã xong.

### 14.2. Mẫu MANUAL khi ứng dụng cần tự quyết định ACK

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 8
~~~

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckListener {
    private final PaymentService paymentService;

    public ManualAckListener(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @RabbitListener(queues = "lab.multiple.work.q")
    public void handle(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        try {
            paymentService.processIdempotently(body);
        } catch (IllegalArgumentException invalidEvent) {
            // Giả sử đây là lỗi dữ liệu vĩnh viễn:
            // queue phải cấu hình DLX/DLQ nếu muốn giữ để điều tra.
            channel.basicNack(tag, false, false);
            return;
        }

        // Không bao gồm basicAck trong try/catch nghiệp vụ:
        // lỗi transport của ACK không có nghĩa DB chưa commit.
        channel.basicAck(tag, false);
    }
}
~~~

Mẫu Spring này **xử lý đồng bộ trong listener** rồi ACK một delivery. Nếu muốn chạy worker pool ngoài listener, không được dùng đồng thời `basicAck(tag,true)` từ các thread hoặc để listener trả về mà không quản lý chế độ hoàn tất; phải có coordinator chịu trách nhiệm tới cuối vòng đời delivery.

**Chỉ chạy một trong hai listener AUTO hoặc MANUAL trên cùng queue trong lab**; nếu đăng ký cả hai thì sẽ có competing consumers, làm kết quả không còn đơn giản để quan sát.

### Batch và “messages-per-ack” của framework

Một số listener container có tùy chọn tối ưu ACK theo batch, như `batchSize`, `messagesPerAck` (tên/tác dụng cụ thể phụ thuộc container và phiên bản Spring AMQP). Những tùy chọn đó là **cơ chế của container**, không phải giấy phép để ứng dụng tự gọi cumulative ACK trong worker pool.

Khi cấu hình batch, cần kiểm tra:

- Phạm vi channel và cách framework thu thập delivery.
- Khi nào transaction commit và khi nào ACK được gửi.
- Hành vi khi message giữa batch lỗi hoặc consumer shutdown.
- Khả năng duplicate sau crash, giới hạn prefetch và độ trễ giải phóng unacked.

Đừng giả định “framework gom ACK” luôn đồng nghĩa ACK an toàn cho tác vụ bất đồng bộ đã tách khỏi callback.

## 15. Lab 1: tái hiện ACK quá sớm do `multiple=true`

**Phạm vi:** vhost `ack-lab`, queue test riêng, không có consumer khác. Lab này **cố tình chứng minh một lỗi làm mất công việc**; tuyệt đối không chạy trên queue chứa dữ liệu production.

### 15.1. Chuẩn bị bốn message

Khai báo queue `lab.multiple.risk.q` trong chương trình Java Client, rồi publish bốn message persistent qua **default exchange**:

~~~java
String queue = "lab.multiple.risk.q";
channel.queueDeclare(queue, true, false, false, null);
channel.confirmSelect();

for (int i = 1; i <= 4; i++) {
    var props = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
        .messageId("risk-" + i)
        .deliveryMode(2)
        .build();
    channel.basicPublish(
        "", queue, props,
        ("job-" + i).getBytes(java.nio.charset.StandardCharsets.UTF_8));
}
channel.waitForConfirmsOrDie(5_000);
~~~

Dùng một channel mới **để nhận** bốn message với `autoAck=false`. `basicGet` giúp diễn đạt lab rõ ràng, nhưng production nên dùng consumer push `basicConsume` thay vì polling liên tục:

~~~java
com.rabbitmq.client.Channel consumer = connection.createChannel();
var d1 = consumer.basicGet(queue, false);
var d2 = consumer.basicGet(queue, false);
var d3 = consumer.basicGet(queue, false);
var d4 = consumer.basicGet(queue, false);

if (d1 == null || d2 == null || d3 == null || d4 == null) {
    throw new IllegalStateException("Lab queue chưa có đủ 4 message");
}

// Cố ý mô phỏng: job-1 CHƯA xử lý, job-2/3/4 đã xong.
long tag4 = d4.getEnvelope().getDeliveryTag();
consumer.basicAck(tag4, true); // CỐ TÌNH SAI TRONG LAB.
~~~

### 15.2. Quan sát hậu quả

Khi broker xử lý `basicAck(tag4,true)`, **bốn delivery chưa ack tới tag4** trên channel này đều được xác nhận. Đóng channel rồi tạo consumer mới sẽ **không khiến job-1 tự quay lại chỉ vì chương trình đã bỏ quên xử lý**.

| Giá trị quan sát | Kỳ vọng khi không có consumer khác |
| --- | --- |
| `messages_unacknowledged` trước ACK | Có bốn delivery chưa ack |
| Sau `basicAck(tag4,true)` | Các delivery 1–4 được xác nhận |
| Job-1 đã xử lý nghiệp vụ? | **Chưa** trong kịch bản mô phỏng |
| Sau khi đóng channel | Không còn delivery chưa ack từ 1–4 để redeliver |

**Tại sao đây là lỗi nghiêm trọng?** Broker không biết job-1 đang chạy. Cumulative ACK đã cho phép broker xóa nghĩa vụ giao lại, dẫn đến **mất xử lý** nếu ứng dụng không có nguồn phục hồi riêng.

## 16. Lab 2: `multiple=false` giữ được delivery còn dang dở

Lặp lại với **một queue test mới**, bốn message mới và channel nhận mới:

~~~java
// Giả sử d1..d4 được basicGet(..., false) như lab 1.
consumer.basicAck(d2.getEnvelope().getDeliveryTag(), false);
consumer.basicAck(d3.getEnvelope().getDeliveryTag(), false);
consumer.basicAck(d4.getEnvelope().getDeliveryTag(), false);

// D1 vẫn chưa xử lý và chưa ACK.
consumer.close();
~~~

Khi broker phát hiện channel kết thúc, delivery chưa ack (job-1) có thể được requeue và nhận lại qua channel khác với **delivery tag mới** và thường `redelivered=true`.

| Message | Đã xử lý? | Đã ACK? | Có cơ sở redeliver do chưa ack? |
| --- | --- | --- | --- |
| job-1 | Chưa | Chưa | **Có** khi channel đóng |
| job-2 | Có | Có | Không vì thiếu ACK |
| job-3 | Có | Có | Không vì thiếu ACK |
| job-4 | Có | Có | Không vì thiếu ACK |

Chỉ có thể kết luận như bảng khi ACK được broker xử lý và queue không có policy/consumer khác làm thay đổi kịch bản. Nếu message đã ack thì **không có đường tự khôi phục** từ queue chỉ vì bạn muốn chạy lại.

## 17. Lab 3: hai cumulative ACK chồng nhau

Một bài thử lỗi giao thức riêng (không chạy tiếp trên channel đã đóng từ lab 1):

~~~java
// Channel mới đang có các delivery tag=1..4 chưa ack.
consumer.basicAck(4, true);
consumer.basicAck(3, true); // CỐ TÌNH GỬI CUMULATIVE ACK CHỒNG LẤN.
~~~

Khi broker xử lý ACK thứ hai với tag không còn outstanding, nó có thể báo **`PRECONDITION_FAILED - unknown delivery tag`** và đóng channel. Dùng một channel/vhost lab riêng để tránh lẫn lỗi với các delivery khác.

Trong thực tế, hai lệnh có thể đến từ **hai worker hoàn tất gần nhau**. Việc dùng synchronized quanh một lệnh gọi `basicAck` **không đủ** để biết vùng ACK đã được xác nhận đến đâu; bạn còn phải đảm bảo toàn bộ **quyết định settle** là đơn nhất và không chồng lấn.

## 18. Crash sau commit nhưng trước ACK: `multiple=false` chưa phải đủ

Ngay cả khi đã thay tất cả bằng `basicAck(tag,false)`, hệ thống vẫn có thể gặp **redelivery**:

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant DB as Database
    B->>C: Deliver eventId=E1, tag=7
    C->>DB: COMMIT nghiệp vụ E1
    DB-->>C: Thành công
    Note over B,C: Connection mất trước khi ACK đến broker
    B->>C: Redeliver E1 trên channel khác, tag mới
    C->>DB: Kiểm tra E1 đã xử lý
    DB-->>C: Đã xử lý, bỏ qua side effect
    C->>B: ACK delivery mới
~~~

**Manual ACK và `multiple=false` giải quyết nguy cơ xác nhận nhầm delivery khác, không tự bảo đảm exactly-once.** Để tránh duplicate nghiệp vụ:

1. Publisher tạo `eventId` ổn định, có thể dùng transactional outbox để lưu nguồn sự kiện.
2. Consumer dùng bảng `processed_message(consumer_name, event_id)` hoặc unique constraint nghiệp vụ.
3. Ghi nhận đã xử lý và cập nhật dữ liệu nghiệp vụ **trong cùng transaction** nếu cùng database.
4. Chỉ ACK sau khi commit hoặc sau khi xác nhận đây là duplicate đã hoàn tất.
5. Nếu downstream là dịch vụ bên ngoài, dùng idempotency key/reconciliation hoặc quy trình bù phù hợp.

Ví dụ schema:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

`deliveryTag` **không** dùng làm `eventId`: tag gắn với consuming channel và có thể thay đổi khi redelivery.

## 19. Monitoring, backpressure và rủi ro vận hành

`prefetch`, concurrency, batch size và giới hạn queue cần phối hợp với chiến lược ACK. Nếu quá nhiều delivery nằm ở trạng thái unacked, broker có thể ngừng cấp thêm cho consumer khi đạt giới hạn prefetch.

| Chỉ số | Gợi ý điều tra |
| --- | --- |
| `messages_ready` tăng | Consumer thiếu năng lực hoặc không nhận message |
| `messages_unacknowledged` tăng | Tác vụ xử lý chậm, ACK bị kẹt, coordinator chờ gap |
| ACK rate tăng bất thường | Có thể ack nhiều hơn lượng công việc hoàn tất nếu dùng cumulative sai; cần đối chiếu log nghiệp vụ |
| Redelivery rate tăng | Consumer/channel crash, requeue loop hoặc ACK không tới broker |
| Channel closures `unknown delivery tag` | Double-ack, ack nhầm channel hoặc ACK ranges chồng lấn |
| DLQ tăng | NACK không requeue, TTL/limit hoặc lỗi xử lý thường xuyên |
| Confirm latency của publisher | Mức độ broker chấp nhận publish; **không phải** xác nhận consumer đã xử lý |
| Disk/memory alarm, flow control | Broker bị áp lực tài nguyên; cần điều chỉnh tải và lưu trữ |

**Coordinator theo watermark có thể làm `unacknowledged` tăng** vì một task chậm tag thấp ngăn ACK gộp các task cao đã hoàn tất. Nếu cần giảm áp lực unacked mà vẫn an toàn, dùng ACK đơn `multiple=false` cho các delivery hoàn tất không theo thứ tự.

### Vận hành với quorum queue

Quorum queue có cơ chế replication và có thể áp dụng delivery limit/poison-message handling theo phiên bản và cấu hình. Tuy nhiên, `basicAck(tag,true)` vẫn có **cùng semantics về phạm vi channel**. Quorum queue không thể đoán tag nào đã commit DB, cũng không cứu được nghiệp vụ bị ACK quá sớm.

Khi dùng dead-letter với quorum queue, cần kiểm chứng kiểu queue đích, bảo đảm chuyển tiếp dead-letter theo cấu hình, retention, capacity và kế hoạch khôi phục; **không lấy số message vào DLQ làm bằng chứng tất cả lỗi đã được xử lý nghiệp vụ**.

## 20. Câu hỏi thiết kế và anti-pattern phổ biến

| Anti-pattern | Nguyên nhân rủi ro | Cách sửa |
| --- | --- | --- |
| `basicAck(latestCompletedTag,true)` | ACK các tag thấp còn chạy | ACK từng tag, hoặc contiguous coordinator |
| Các worker trực tiếp `basicAck(tag,true)` | Race và vùng ACK chồng lấn | Một ACK owner/lane |
| Đổi `true` thành `false` nhưng cùng tag được ack 2 lần | Double-ack gây đóng channel | Trạng thái settle một lần cho mỗi tag |
| Dùng tag từ channel cũ sau reconnect | Tag không còn hợp lệ | Chỉ dùng tag của delivery mới |
| Spring `AUTO` mà code vẫn tự gọi `basicAck` | Framework có thể ACK lần nữa | Chọn `MANUAL` hoặc để container tự quản |
| Listener phát task async rồi return ngay | ACK của framework có thể đi trước hoàn tất | Quản lý completion/async listener đúng API |
| `basicNack(tag,true,false)` khi một job lỗi | NACK cả những job khác | `multiple=false` hoặc phối hợp rõ phạm vi |
| `nack(requeue=true)` vô hạn | Hot loop, tải broker và consumer tăng | Retry giới hạn, backoff, DLX/DLQ |
| ACK trước commit DB | Mất xử lý khi DB lỗi | Commit nghiệp vụ trước ACK |
| Không có idempotency | Redelivery sau crash có thể tạo double side effect | `eventId` + unique key và transaction |
| Dùng `deliveryTag` làm ID nghiệp vụ | Không ổn định qua channel/recovery | `messageId`/`eventId` theo hợp đồng |
| Bật prefetch lớn để “chạy nhanh” mà không đo | Unacked và bộ nhớ tăng, recovery chậm | Benchmark theo throughput/latency và memory |

### Quy tắc quyết định ngắn

Khi **có hơn một delivery outstanding trên cùng channel** và **thứ tự hoàn tất không chắc chắn**, hãy chọn **`basicAck(tag,false)` sau khi xử lý xong**; phát ACK/NACK qua một nơi điều phối. Chỉ dùng `multiple=true` khi bạn chứng minh được **tất cả delivery outstanding trong phạm vi ACK gộp đã hoàn tất** và không có nơi nào khác tranh chấp xác nhận.

## 21. Checklist review trước production

- [ ] Người viết code biết `multiple=true` ACK **mọi tag outstanding ≤ tag** trên **cùng channel**.
- [ ] Mỗi delivery có điều kiện hoàn tất nghiệp vụ rõ ràng, không ACK trước commit.
- [ ] Không dùng cumulative ACK dựa trên **tag vừa hoàn tất lớn nhất** khi xử lý không theo thứ tự.
- [ ] Có một nơi sở hữu quyết định ACK/NACK cho mỗi delivery/channel.
- [ ] Không double-ack, không ACK lại sau NACK/reject hoặc channel close.
- [ ] Nếu thật sự cần cumulative ACK, có tracker ghi nhận **tiền tố đã xử lý liên tục**, xử lý gap/failure/shutdown và recovery.
- [ ] Spring `AUTO`/`MANUAL`/`NONE` được chọn đúng semantics; không trộn manual ACK với container ACK.
- [ ] Không dùng `multiple=true` trên NACK để requeue/dead-letter nhầm công việc khác.
- [ ] Có `eventId` ổn định, idempotency và cách xử lý crash sau commit trước ACK.
- [ ] Có retry giới hạn/backoff, DLX/DLQ được kiểm chứng, không requeue nóng vô hạn.
- [ ] Có kiểm thử completion ngoài thứ tự, double-ack, mất channel, redelivery, shutdown và unacked backlog.
- [ ] Theo dõi ready/unacked, ACK/NACK rate, redelivery, channel closures, DLQ và alarms.
- [ ] Thiết lập prefetch/concurrency theo workload thực, không theo suy đoán.
- [ ] Vhost/user có ACL ít quyền, TLS khi cần, secret ngoài source code, tránh log payload nhạy cảm.
- [ ] Có kế hoạch backup/recovery, chọn classic/quorum queue và replication phù hợp với mức chịu lỗi.

## 22. Câu hỏi tự đánh giá

1. Khi Channel A có tag 1–5 chưa ack, `basicAck(4,true)` xác nhận những tag nào?
2. Khi đã `basicAck(2,false)`, sau đó `basicAck(4,true)`, còn tag outstanding nào sẽ được xác nhận?
3. Tại sao worker xử lý xong tag 8 **không** được mặc định gọi `basicAck(8,true)`?
4. Hai worker cùng channel gọi `basicAck(6,true)` rồi `basicAck(5,true)`. Điều gì có thể xảy ra?
5. Hai consumer ở hai channel riêng cùng có tag 1. ACK trên channel A có ảnh hưởng channel B không?
6. `basicNack(5,true,false)` khác `basicNack(5,false,false)` ở điểm nào?
7. Khi các tag 2, 3, 4 xong nhưng tag 1 vẫn đang chạy, watermark cho cumulative ACK tối đa là gì?
8. Vì sao một ack coordinator phải sở hữu **toàn bộ** quyết định settle trong khoảng tag mà nó ACK gộp?
9. `prefetch=1` có thay thế idempotency khi consumer crash sau DB commit trước ACK không?
10. Trong Spring AMQP, `AUTO` khác `NONE` như thế nào? Vì sao manual ACK từ code trong chế độ AUTO dễ gây lỗi?
11. Hãy mô tả một lab dùng `basicGet(autoAck=false)` để chứng minh `basicAck(4,true)` đã ACK cả delivery chưa xử lý tag 1.
12. Thiết kế một consumer Java xử lý bốn message song song và chỉ ACK riêng lẻ từ một ACK lane, có DLQ khi lỗi dữ liệu.

## 23. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck`, delivery tags, `multiple`, consumer/publisher acknowledgement.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basicNack`, `multiple` và `requeue`.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, prefetch, acknowledgements và timeout.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn outstanding messages và cách RabbitMQ áp dụng QoS.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject/nack không requeue và luồng DLX/DLQ.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit và điều kiện chịu lỗi.
- [RabbitMQ Java Client — API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel.basicAck`, `basicNack`, `basicConsume`.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): listener acknowledgement mode, concurrency, prefetch và batch.

### Ghi nhớ

**`basicAck(tag,true)` không xác nhận “các task đã xử lý xong”; nó xác nhận mọi delivery còn outstanding có tag nhỏ hơn hoặc bằng `tag` trên cùng consuming channel.** Khi xử lý song song và hoàn tất không theo thứ tự, cách gọi này có thể **ACK sớm công việc chưa commit**, hoặc khi các worker cùng ACK gộp sẽ gây **double-ack, `unknown delivery tag` và đóng channel**. Cách dễ bảo vệ nhất là **`basicAck(tag,false)` chỉ sau khi nghiệp vụ hoàn tất**, chuyển mọi quyết định ACK/NACK về một lane điều phối. Nếu tối ưu cumulative ACK, chỉ phát theo **tiền tố tag liên tục đã xử lý thành công**, sở hữu độc quyền channel và quản lý failure/gap. Dù chọn cách nào, consumer vẫn cần idempotency, retry/DLQ, giám sát unacked, lựa chọn queue thích hợp và kiểm soát tải để chịu được crash và redelivery.
