# Theo dõi offset và khôi phục tiến độ của từng consumer trong RabbitMQ Streams

Trong RabbitMQ Streams, nhiều ứng dụng có thể đọc độc lập cùng một luồng dữ liệu. Muốn khởi động lại sau khi triển khai, mất kết nối hoặc gặp sự cố mà không phải đọc lại từ đầu, mỗi ứng dụng cần biết **đã xử lý an toàn đến đâu**. RabbitMQ Stream hỗ trợ lưu tiến độ đó dưới dạng **offset tracking**.

Bài này tập trung vào Stream protocol và Java Stream Client. Đây là cơ chế theo dõi tiến độ của stream consumer; nó khác với `basicAck` của consumer trên queue AMQP truyền thống.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt **offset của message**, **offset đã lưu (checkpoint)** và **vị trí đọc tiếp**.
- Tổ chức tiến độ độc lập cho từng consumer bằng tên định danh ổn định.
- Cấu hình automatic/manual offset tracking trong Java Stream Client.
- Khôi phục sau crash, hiểu giới hạn của checkpoint và thiết kế xử lý trùng lặp.
- Nhận diện các vấn đề khi xử lý bất đồng bộ, dùng super stream hoặc hết thời hạn retention.

## 2. Vì sao mỗi consumer cần một tiến độ riêng?

Giả sử stream `orders-stream` chứa các sự kiện `OrderCreated`. Hai ứng dụng cùng đọc stream:

- `billing-service` lập hóa đơn; đang xử lý đến sự kiện có offset 520.
- `analytics-service` tính báo cáo; mới xử lý đến sự kiện có offset 410.

Nếu hai dịch vụ dùng cùng một checkpoint thì việc `billing-service` đi nhanh hơn có thể khiến `analytics-service` bỏ qua dữ liệu. Thay vào đó, mỗi dịch vụ cần **một tên consumer riêng** và tiến độ lưu tương ứng:

| Stream | Consumer name | Offset xử lý và đã checkpoint (minh họa) |
| --- | --- | ---: |
| `orders-stream` | `billing-service-v1` | 520 |
| `orders-stream` | `analytics-service-v1` | 410 |

Khi `analytics-service-v1` khởi động lại, client có thể dùng offset đã lưu của **chính tên đó** để đọc tiếp. Nó không phụ thuộc `billing-service-v1` đã tiến xa đến đâu.

> **Quy tắc thiết kế:** Giữ `name` ổn định qua các lần khởi động lại của cùng một logical consumer. Dùng tên khác cho ứng dụng muốn có tiến độ đọc độc lập. Việc vô tình đổi tên thường làm client coi đó là consumer mới.

## 3. Offset là gì và checkpoint lưu cái gì?

Stream là log ghi nối tiếp (append-only). Mỗi message có một **offset**, biểu thị vị trí trong stream. Consumer có thể chọn đọc từ một vị trí cũ mà không làm mất dữ liệu đang được consumer khác đọc. Message chỉ bị loại bỏ theo **retention** của stream, không bị xóa vì consumer đã xử lý.

Ba khái niệm thường bị nhầm lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Offset message | Vị trí của message do broker gán trong một stream | Message vừa xử lý có offset `520` |
| Offset đã lưu / checkpoint | Mốc consumer đã ghi lại để có thể khôi phục | `billing-service-v1` lưu `520` |
| Vị trí đọc sau khôi phục | Điểm client tiếp tục tìm message khi subscribe lại | Message đầu tiên có offset từ `521` trở đi, nếu còn trong log |

Mốc checkpoint nên đại diện cho **message đã xử lý thành công**, không chỉ là message đã nhận từ mạng. Nếu một consumer đã nhận offset `530` nhưng tác vụ nghiệp vụ mới hoàn tất đến `520`, không được lưu `530` như một checkpoint an toàn.

**Offset không nhất thiết liên tiếp**: offset 520 không có nghĩa đã có đúng 521 message. Stream chứa cả các entry nội bộ như bản ghi tracking; vì vậy không dùng `offset % 100 == 0` để kết luận đã xử lý đủ 100 message và không dùng hiệu hai offset làm số message tồn đọng chính xác.

```mermaid
flowchart LR
    S["orders-stream<br/>append-only log"] --> B["billing-service-v1"]
    S --> A["analytics-service-v1"]
    B --> BC["Checkpoint riêng<br/>offset 520"]
    A --> AC["Checkpoint riêng<br/>offset 410"]
    BC --> R1["Restart billing:<br/>đọc sau 520"]
    AC --> R2["Restart analytics:<br/>đọc sau 410"]
```

Các con số trong sơ đồ chỉ dùng để minh họa; vị trí thực tế khi tiếp tục đọc còn phụ thuộc message nào vẫn được stream giữ lại.

## 4. RabbitMQ lưu và tìm checkpoint như thế nào?

RabbitMQ Streams hỗ trợ **server-side offset tracking**: broker lưu thông tin offset theo consumer có tên trong chính stream. Ứng dụng không bắt buộc tạo thêm bảng cơ sở dữ liệu chỉ để lưu vị trí đọc.

Để cơ chế này có tác dụng trong Java Stream Client, cần hai điều kiện:

1. Consumer có một `name` ổn định, ví dụ `billing-service-v1`.
2. Client **lưu offset định kỳ**, bằng chiến lược tự động hoặc bằng lệnh lưu thủ công.

Ví dụ, nếu lần chạy trước đã lưu offset `520`, khi lần chạy mới dùng đúng tên và stream, Java client sẽ ưu tiên offset đã lưu để tiếp tục. Offset cấu hình làm điểm bắt đầu chỉ là phương án cho **lần đầu chưa có checkpoint**.

**Không được dùng chung tên một cách tùy tiện.** RabbitMQ không áp đặt tính duy nhất tuyệt đối của `name`. Hai consumer độc lập cùng stream, cùng tên, cùng ghi checkpoint có thể ghi đè hoặc xen kẽ tiến độ của nhau. Nếu chủ đích là có một consumer đang hoạt động và một consumer dự phòng, hãy nghiên cứu **single active consumer** thay vì chạy hai consumer độc lập tranh cùng một checkpoint.

## 5. Chọn offset lúc bắt đầu đọc

Java Stream Client cung cấp `OffsetSpecification`:

| Cấu hình | Hành vi khi **chưa có** checkpoint đã lưu |
| --- | --- |
| `OffsetSpecification.first()` | Đọc từ message đầu tiên hiện còn được giữ lại |
| `OffsetSpecification.next()` | Chỉ chờ message mới xuất hiện sau khi subscribe; đây là mặc định khi không cấu hình điểm bắt đầu |
| `OffsetSpecification.last()` | Đọc từ **chunk cuối** đang có, có thể gồm nhiều message, không tương đương "chỉ message cuối cùng" |
| `OffsetSpecification.offset(n)` | Yêu cầu bắt đầu tại offset `n` (hoặc vị trí hợp lệ tiếp theo nếu không có đúng offset đó) |

Khi consumer có server-side tracking và đã lưu offset, **client ưu tiên vị trí từ checkpoint** so với `.offset(OffsetSpecification.first())` hay `.next()` lúc khởi tạo. Muốn phát lại một khoảng dữ liệu có chủ đích, hãy thiết kế luồng replay riêng thay vì chỉ đổi `.offset(...)` trên consumer cũ rồi cho rằng checkpoint đã được bỏ qua.

## 6. Automatic offset tracking: giải pháp khởi đầu

Với Java Stream Client, chỉ cần gắn tên cho consumer là **automatic tracking** được bật theo mặc định. Có thể ghi rõ chiến lược và điều chỉnh tần suất:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.OffsetSpecification;
import java.time.Duration;

// Giả sử `environment` đã được tạo và `orders-stream` đã tồn tại.
Consumer consumer = environment.consumerBuilder()
    .stream("orders-stream")
    .name("analytics-service-v1")
    .offset(OffsetSpecification.first()) // Dùng nếu chưa có checkpoint
    .autoTrackingStrategy()
        .messageCountBeforeStorage(5_000)
        .flushInterval(Duration.ofSeconds(5))
    .builder()
    .messageHandler((context, message) -> {
        // Xử lý đồng bộ hoàn tất ở đây trước khi handler trả về.
        processAnalyticsEvent(message);
    })
    .build();
```

Trong ví dụ trên, `processAnalyticsEvent` là hàm nghiệp vụ ứng dụng phải triển khai. Client theo dõi số message được handler xử lý và định kỳ lưu offset. Theo tài liệu Java Stream Client, giá trị mặc định hiện hành của chiến lược automatic là **10.000 message** trước mỗi lần lưu theo số lượng và **5 giây** cho chu kỳ kiểm tra/lưu khi ít hoạt động; các giá trị trong ví dụ đã điều chỉnh ngưỡng thành 5.000.

**Điều kiện rất quan trọng:** Handler không nên trả về như thể đã thành công khi công việc thực tế vẫn đang chạy trong `CompletableFuture`, thread pool hoặc một hàng đợi nội bộ. Nếu công việc được chuyển sang xử lý bất đồng bộ, auto tracking có thể ghi checkpoint quá sớm. Khi đó cần cơ chế xác nhận hoàn thành thật sự và chỉ tiến checkpoint qua các message đã hoàn tất an toàn.

Automatic tracking phù hợp với handler xử lý tuần tự, đồng bộ, và có khả năng chạy lại mà không tạo tác dụng phụ sai. Cấu hình lưu thường xuyên hơn làm giảm lượng xử lý lặp sau crash nhưng tăng chi phí ghi metadata tracking.

## 7. Manual offset tracking: kiểm soát thời điểm ghi

Manual tracking cho phép ứng dụng gọi `context.storeOffset()` sau khi xử lý thành công. Ví dụ dưới đây lưu checkpoint sau mỗi 500 message thành công để giảm số thao tác lưu:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.OffsetSpecification;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong processed = new AtomicLong();

// `environment` đã được tạo; `processOrderIdempotently` là hàm nghiệp vụ.
Consumer consumer = environment.consumerBuilder()
    .stream("orders-stream")
    .name("billing-service-v1")
    .offset(OffsetSpecification.first())
    .manualTrackingStrategy().builder()
    .messageHandler((context, message) -> {
        try {
            // Chỉ trả về khi giao dịch nghiệp vụ đã hoàn tất thành công.
            processOrderIdempotently(message);

            if (processed.incrementAndGet() % 500 == 0) {
                context.storeOffset(); // Lưu offset của message hiện tại.
            }
        } catch (Exception failure) {
            System.err.printf("Lỗi tại offset %d: %s%n",
                context.offset(), failure.getMessage());
            // Dừng đọc để không checkpoint qua message thất bại.
            context.consumer().close();
        }
    })
    .build();
```

Đây là **đoạn mã minh họa** cho handler xử lý đồng bộ; các hàm nghiệp vụ và vòng đời `Environment` cần được bổ sung trong ứng dụng thực tế. Với xử lý lỗi phức tạp, hãy dùng chính sách retry/đưa vào luồng xử lý lỗi có kiểm soát trước khi cho phép checkpoint đi tiếp.

Một số lưu ý khi dùng manual tracking:

- `context.storeOffset()` lưu offset của message đang xử lý; không cần tự tính `offset + 1` tại đây.
- Với **stream đơn**, cũng có thể lưu một offset được chọn bằng `consumer.store(long)`; lập trình viên phải chắc chắn các message trước mốc đó đã hoàn tất.
- Khi đóng consumer có kiểm soát, cần xử lý nốt phần đang chạy và lưu mốc hoàn tất cuối cùng, nếu muốn giảm số message phải đọc lại.
- Đừng gọi `storeOffset()` sau khi chỉ *nhận* message hoặc khi xử lý nghiệp vụ chưa commit thành công.
- Không cần lưu từng message trong tải lớn. Mỗi lần tracking tạo thêm bản ghi trong stream; chọn chu kỳ theo chi phí I/O và mức độ chấp nhận đọc lặp.

Ví dụ ứng dụng dừng sau 780 message nhưng mới checkpoint ở message thứ 500: nếu gặp crash, lần sau có thể đọc lại những message từ 501 đến 780. Điều này bình thường trong mô hình xử lý **at-least-once**.

## 8. Quy trình khôi phục sau khi consumer bị dừng

Hãy hình dung một lần chạy có 1.000 message sẵn trong stream:

1. `billing-service-v1` đọc và xử lý thành công; lần checkpoint cuối ghi offset của message thứ 600.
2. Dịch vụ tiếp tục xử lý đến message thứ 650 rồi bị tắt đột ngột. Những kết quả nghiệp vụ 601–650 có thể đã được commit, nhưng chưa được checkpoint.
3. Dịch vụ chạy lại với **cùng tên consumer**, cùng stream, và cùng cấu hình tracking.
4. Java client lấy checkpoint đã lưu và yêu cầu RabbitMQ phát lại từ sau offset đó. Những message đã xử lý nhưng chưa checkpoint có thể xuất hiện lại.
5. Ứng dụng xử lý các message lặp bằng idempotency, rồi tiếp tục nhận message mới.

```mermaid
sequenceDiagram
    participant B as Billing consumer
    participant R as RabbitMQ Stream
    participant D as CSDL nghiệp vụ
    B->>R: Subscribe (name=billing-service-v1)
    R-->>B: Message @600
    B->>D: Commit kết quả @600
    B->>R: Store offset @600
    R-->>B: Message @601..650
    B->>D: Commit các kết quả
    Note over B: Crash trước lần checkpoint tiếp theo
    B->>R: Subscribe lại (cùng name)
    R-->>B: Đọc lại sau offset @600
    B->>D: Áp dụng idempotency khi nhận lặp
```

Mô hình này mang lại khả năng **khôi phục tiến độ**, nhưng không bảo đảm kết quả nghiệp vụ được thực hiện đúng một lần. Ghi kết quả vào cơ sở dữ liệu và lưu offset vào broker là hai thao tác độc lập; giữa chúng luôn có thể xảy ra crash.

### Dùng idempotency để xử lý message lặp

Một cách phổ biến là mỗi sự kiện có `eventId` ổn định. Bảng nghiệp vụ có ràng buộc duy nhất trên `eventId` hoặc có bảng `processed_events` lưu các ID đã xử lý. Trong **cùng một giao dịch cơ sở dữ liệu**:

1. Kiểm tra/ghi dấu `eventId` bằng cơ chế có tính nguyên tử (ví dụ unique constraint).
2. Nếu mới, ghi hóa đơn hoặc thay đổi trạng thái nghiệp vụ.
3. Commit giao dịch; sau đó mới cho phép consumer tăng checkpoint.

Nếu crash sau bước 3 nhưng trước checkpoint, replay sẽ gặp lại `eventId` đã có và không ghi hóa đơn lần thứ hai. Không dùng một biến boolean chỉ nằm trong RAM làm dấu đã xử lý, vì giá trị đó mất sau crash.

### Vì sao checkpoint sớm là nguy hiểm?

| Thứ tự thao tác | Tình huống crash | Hậu quả |
| --- | --- | --- |
| Xử lý thành công → lưu offset | Crash trước khi lưu offset | Có thể đọc lại; xử lý được bằng idempotency |
| Lưu offset → xử lý nghiệp vụ | Crash sau khi lưu nhưng trước khi xử lý | Có thể **bỏ sót nghiệp vụ** vì tiến độ đã đi qua message |
| Xử lý bất đồng bộ → checkpoint khi mới submit job | Job lỗi sau khi checkpoint | Có thể bỏ sót nghiệp vụ nếu không có cơ chế xác nhận hoàn tất |

Nếu nhiều tác vụ được chạy song song, hãy theo dõi **mốc hoàn tất liên tục** (contiguous completed frontier), không lưu ngay offset lớn nhất vừa hoàn tất. Chẳng hạn message tại offset 105 đã xong nhưng offset 104 còn chạy, checkpoint không được vượt qua 104.

## 9. Những tình huống cần quyết định rõ

### Consumer lần đầu chưa có checkpoint

Chọn `first()` để đọc lịch sử còn giữ, hoặc `next()` nếu chỉ xử lý dữ liệu mới. Tên consumer mới không tự thừa hưởng offset của tên cũ. Hãy ghi nhận chủ đích này khi đổi tên service, môi trường hoặc phiên bản consumer.

### Consumer gián đoạn lâu hơn retention

Streams có thể áp dụng chính sách `max-age` và/hoặc `max-length-bytes`, xóa các segment cũ. Nếu phần log tại vị trí cần khôi phục đã bị loại bỏ, offset tracking **không thể tái tạo những message đã mất**. Cần chọn retention dựa trên thời gian gián đoạn có thể xảy ra, cộng thời gian xử lý để bắt kịp dữ liệu, và có quy trình backfill từ nguồn dữ liệu gốc khi cần.

### Một ứng dụng có nhiều replica

Nếu mỗi replica phải đọc **toàn bộ** stream, cho chúng tên consumer khác nhau. Nếu các replica cùng phục vụ **một** logical workload với một checkpoint và cần failover, hãy xem **single active consumer**. Không giả định rằng đặt cùng `name` cho hai consumer hoạt động đồng thời sẽ tự tạo ra một nhóm phân chia message giống cơ chế competing consumers của queue thông thường.

### Super stream (stream phân vùng)

Trong super stream, offset chỉ có ý nghĩa **trong từng partition/stream con**. Không có một offset số duy nhất áp dụng cho tất cả partition. Java client quản lý tracking theo các partition và cung cấp `context.stream()` để biết partition đang xử lý.

- Với manual tracking trên super stream, dùng `context.storeOffset()`; `Consumer#store(long)` không thể xác định partition phù hợp và không phải API nên dùng ở đây.
- Khi kết hợp super stream và single active consumer, cần quan tâm việc bàn giao partition. Với tracking tự động, client hỗ trợ checkpoint khi trạng thái active thay đổi; với manual tracking, ứng dụng có thể cần `consumerUpdateListener` để lưu mốc cuối và xác định vị trí đọc khi chuyển quyền.
- Nếu dùng kho lưu ngoài, khóa checkpoint phải chứa ít nhất **logical consumer + partition/stream**, thay vì chỉ `consumerName`.

### Lưu checkpoint ngoài RabbitMQ

Có thể lưu offset vào bảng cơ sở dữ liệu hoặc một kho trạng thái khác. Khi đó, ứng dụng tự đọc offset đã lưu và chỉ định điểm subscribe phù hợp (thường là **sau offset cuối đã xử lý**), kể cả sau khi client phải re-subscribe vì kết nối bị gián đoạn. Java client cung cấp `subscriptionListener` cho mục đích này; API đó được đánh dấu experimental trong tài liệu client. Với single active consumer, `consumerUpdateListener` hỗ trợ quyết định offset khi replica trở thành active.

Ưu điểm của kho ngoài là có thể lưu dấu xử lý và thay đổi nghiệp vụ trong cùng giao dịch (nếu thiết kế cho phép). Đổi lại, ứng dụng phải tự xử lý tính nhất quán, khôi phục, lỗi mạng và bảo vệ checkpoint khỏi ghi lùi.

## 10. Theo dõi tiến độ và xử lý sự cố khi vận hành

Nên quan sát các thông tin sau cho **từng consumer name và stream/partition**:

| Tín hiệu | Diễn giải | Điều cần kiểm tra |
| --- | --- | --- |
| Offset message vừa xử lý | Consumer thực sự đã hoàn thành đến đâu | Handler chậm, lỗi nghiệp vụ, backlog trong bộ nhớ |
| Offset đã checkpoint | Mốc có thể khôi phục sau crash | Khoảng cách so với mốc hoàn tất; cấu hình tracking |
| Thời điểm checkpoint gần nhất | Có đang cập nhật tiến độ hay không | Consumer dừng, lỗi lưu offset, quãng lặng không có dữ liệu |
| Tuổi của message chưa xử lý / độ trễ xử lý | Khả năng bắt kịp producer | Tốc độ nhập dữ liệu, số replica/partition, tài nguyên |
| Số message được xử lý lại / bị loại nhờ idempotency | Độ ổn định sau failover | Crash lặp, checkpoint quá thưa, re-subscription |

Đừng suy ra chính xác số message chưa xử lý chỉ bằng phép trừ `latestOffset - storedOffset`, vì offset có thể không liên tiếp. Kết hợp metrics của client, broker và dữ liệu nghiệp vụ khi đánh giá độ trễ.

Một số lỗi điển hình:

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Restart lại đọc từ đầu hoặc chỉ nhận message mới | Đổi `name`, đổi stream, không có checkpoint; cấu hình `first()`/`next()` khác mong đợi | Kiểm tra định danh consumer và mốc bootstrap |
| Có message bị xử lý lặp sau restart | Checkpoint gần nhất còn ở phía sau kết quả nghiệp vụ | Bảo đảm idempotency; cân chỉnh tần suất lưu |
| Có nguy cơ bỏ sót dù checkpoint rất mới | Lưu trước khi xử lý xong hoặc xử lý async không theo dõi hoàn tất | Chỉ checkpoint mốc hoàn tất an toàn |
| Hai replica liên tục có tiến độ bất thường | Vô tình dùng chung `name` cho hai reader độc lập | Tách tên hoặc triển khai single active consumer |
| Không đọc lại được dữ liệu cũ | Dữ liệu đã hết retention | Tăng retention phù hợp, thiết kế backfill |

## 11. Bài thực hành: chứng minh tính độc lập và khả năng resume

**Chuẩn bị:** RabbitMQ có bật `rabbitmq_stream` và cổng Stream protocol (thông thường `5552`), một stream `orders-stream`, Java Stream Client, cùng producer có thể gửi một loạt sự kiện mang `eventId` dễ nhận biết. Có thể dùng RabbitMQ Management UI hoặc công cụ phù hợp để tạo stream trước khi chạy consumer.

1. Gửi 200 sự kiện vào `orders-stream`. Chạy `billing-service-v1` với `OffsetSpecification.first()` và manual tracking; ở bài lab, lưu mỗi 20 message để nhìn thấy sự thay đổi checkpoint.
2. Cho consumer xử lý 60 sự kiện và dừng sau lần checkpoint; khởi động lại đúng `name`. Kiểm tra nó tiếp tục từ phần message phía sau mốc đã lưu.
3. Để consumer xử lý thêm 15 sự kiện nhưng dừng đột ngột **trước** checkpoint kế tiếp. Khởi động lại và đối chiếu `eventId`: các sự kiện sau checkpoint có thể xuất hiện lại, nhưng bảng kết quả nghiệp vụ không được có dữ liệu trùng.
4. Chạy một consumer khác tên `analytics-service-v1` với `first()`. Xác nhận nó đọc lịch sử của riêng mình thay vì dùng tiến độ `billing-service-v1`.
5. Thử đổi `billing-service-v1` thành `billing-service-v2`: lý giải vì sao đây là định danh mới và vì sao cần quyết định rõ điểm bắt đầu khi chưa có checkpoint.
6. Tăng lượng message, chỉnh khoảng lưu checkpoint từ 20 lên 1.000, rồi đo số message phải xử lý lại sau crash. Ghi nhận đánh đổi giữa tần suất ghi checkpoint và lượng replay.

**Tiêu chí hoàn thành:** Bạn giải thích được vì sao các consumer có tiến độ khác nhau, khởi động lại mà không phụ thuộc vào consumer khác, và không tạo hóa đơn trùng dù dữ liệu được phát lại.

## 12. Câu hỏi tự kiểm tra

1. Vì sao `context.offset() + 1` không phải giá trị truyền cho `context.storeOffset()`?
2. Đặt cùng `name` cho hai consumer độc lập đang chạy đồng thời có rủi ro gì?
3. Tại sao handler gửi job vào thread pool rồi trả về có thể làm automatic tracking sai thời điểm?
4. Sau crash, vì sao message đã xử lý thành công vẫn có thể xuất hiện lần nữa?
5. Vì sao retention phải lớn hơn thời gian gián đoạn dự kiến? Nếu dữ liệu cũ đã bị xóa, checkpoint có phục hồi được nó không?
6. Với super stream, vì sao cần phân biệt offset theo partition?

## Tài liệu tham khảo

- [RabbitMQ Stream Java Client — Tracking the Offset for a Consumer](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/#tracking-the-offset-for-a-consumer): automatic/manual tracking, khôi phục offset, single active consumer và super streams.
- [RabbitMQ Stream Tutorial — Offset Tracking (Java)](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream): thực hành lưu offset và tiếp tục đọc khi khởi động lại.
- [RabbitMQ Docs — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): offset, retention và đặc điểm của stream so với queue.

**Ghi nhớ:** Checkpoint là lời hứa rằng consumer có thể an toàn đi tiếp từ mốc đã lưu. Đặt tên consumer nhất quán, lưu sau khi xử lý thành công và luôn thiết kế để chịu được việc phát lại message.
