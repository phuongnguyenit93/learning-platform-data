# Dữ liệu hữu hạn và dữ liệu không giới hạn

Trong lập trình dataflow, dữ liệu đi qua các nguồn, toán tử và sink theo một đồ thị phụ thuộc. Một đặc điểm quan trọng của nguồn là **tập dữ liệu có hữu hạn hay không có điểm kết thúc tự nhiên**. Tệp CSV có số dòng xác định là dữ liệu hữu hạn; luồng sự kiện từ cảm biến hoặc giao dịch trực tuyến có thể tiếp tục phát sinh mà hệ thống không biết trước khi nào sẽ dừng.

Sự khác biệt này ảnh hưởng đến cách thiết kế pipeline. Với dữ liệu hữu hạn, hệ thống có thể chờ nguồn kết thúc, xử lý hết dữ liệu và tính kết quả tổng thể. Với dữ liệu không giới hạn, không thể chờ “phần tử cuối cùng” để hoàn tất phép tổng hợp toàn cục; cần dùng cửa sổ thời gian, trạng thái gia tăng, checkpoint hoặc truy vấn theo thời điểm.

Bài thuộc chương **Lô và luồng** của module DATAFLOW_PROGRAMMING. Ta sẽ phân biệt bản chất dữ liệu với cách thực thi batch/stream, tìm hiểu event time, window, watermark, dữ liệu đến muộn và cách triển khai bằng Java 17 cùng Reactive Streams.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu hữu hạn (bounded) và dữ liệu không giới hạn (unbounded) dựa trên khả năng xác định điểm kết thúc.
2. Giải thích mối quan hệ giữa bounded/unbounded data và batch/stream processing mà không đồng nhất hai cặp khái niệm.
3. Chọn chiến lược xử lý theo độ trễ, khối lượng, yêu cầu hoàn tất và khả năng cập nhật kết quả.
4. Phân biệt event time, processing time và ingestion time.
5. Thiết kế tumbling window, sliding window và session window.
6. Giải thích watermark, late event, trigger, state retention và checkpoint.
7. Viết ví dụ Java 17 cho dữ liệu hữu hạn và Reactor cho stream liên tục có thể hủy.
8. Nhận diện rủi ro về bộ nhớ, backpressure, dữ liệu trùng, retry và tính đầy đủ của kết quả.

## 2. Dữ liệu hữu hạn và dữ liệu không giới hạn

### 2.1. Dữ liệu hữu hạn (bounded data)

Một nguồn dữ liệu được xem là **hữu hạn** khi tập phần tử cần xử lý có điểm kết thúc xác định. Hệ thống có thể biết số lượng phần tử trước khi chạy, hoặc có tín hiệu/ranh giới đáng tin cậy cho biết nguồn đã kết thúc.

Ví dụ:

- Một tệp log đã đóng sau khi xuất xong.
- Một bảng dữ liệu được chụp tại một snapshot cụ thể.
- Danh sách đơn hàng của một ngày đã chốt.
- Một tập ảnh cần xử lý trong một thư mục.
- Một batch message có offset bắt đầu và kết thúc được xác định.

~~~mermaid
flowchart LR
    S["Finite source"] --> A["Process item 1"]
    A --> B["Process item 2"]
    B --> C["..."]
    C --> D["Last item"]
    D --> E["Completion"]
~~~

Khi nguồn hữu hạn phát xong và pipeline xử lý hết dữ liệu được chấp nhận, hệ thống có thể đánh dấu batch hoàn tất. Khi đó, các phép tổng hợp như tổng doanh thu, số đơn hoặc giá trị lớn nhất có thể được chốt cho toàn bộ tập.

### 2.2. Dữ liệu không giới hạn (unbounded data)

Một nguồn được xem là **không giới hạn** khi nó không có điểm kết thúc tự nhiên được biết trước. Nó có thể tiếp tục phát sinh dữ liệu trong thời gian dài hoặc liên tục.

Ví dụ:

- Clickstream của website đang hoạt động.
- Sự kiện giao dịch từ hệ thống thanh toán.
- Telemetry từ hàng nghìn thiết bị.
- Log từ dịch vụ đang chạy.
- Dữ liệu thị trường hoặc trạng thái hệ thống được cập nhật liên tục.

~~~mermaid
flowchart LR
    S["Unbounded source"] --> A["Event 1"]
    A --> B["Event 2"]
    B --> C["Event 3"]
    C --> D["Event 4"]
    D --> E["..."]
    E -.-> D
~~~

Hệ thống không thể dựa vào một phần tử cuối để biết tổng số sự kiện cuối cùng. Nó phải xử lý từng phần tử hoặc từng nhóm trong khi nguồn tiếp tục hoạt động, đồng thời quy định cách cập nhật kết quả và quản lý trạng thái.

### 2.3. Hữu hạn không có nghĩa là nhỏ

Một tập dữ liệu có thể hữu hạn nhưng rất lớn, ví dụ hàng chục terabyte log lưu trữ. Ngược lại, một stream không giới hạn có thể có tốc độ rất thấp, chỉ một event mỗi giờ.

Cần tách hai câu hỏi:

- **Boundedness:** dữ liệu có điểm kết thúc hay không?
- **Volume/rate:** có bao nhiêu dữ liệu và dữ liệu đến nhanh tới mức nào?

Boundedness quyết định khả năng hoàn tất tự nhiên và loại phép tổng hợp có thể chốt. Volume/rate quyết định tài nguyên, phân vùng, song song hóa và cách kiểm soát tải.

## 3. Bounded/unbounded data và batch/stream processing

Hai cặp khái niệm liên quan nhưng không đồng nghĩa:

- **Bounded/unbounded** mô tả đặc điểm của tập dữ liệu.
- **Batch/stream** mô tả cách tổ chức thực thi và quan sát kết quả.

| Dữ liệu | Cách thực thi | Ví dụ |
| --- | --- | --- |
| Hữu hạn | Batch | Tính tổng doanh thu từ file đơn hàng đã chốt |
| Hữu hạn | Stream-style | Đọc file lớn theo từng record, xử lý liên tục rồi kết thúc khi hết file |
| Không giới hạn | Streaming | Xử lý clickstream trong lúc website hoạt động |
| Không giới hạn | Micro-batch | Gom event thành batch nhỏ theo chu kỳ rồi xử lý lặp lại |

Một file hữu hạn vẫn có thể được xử lý bằng pipeline streaming để tránh nạp toàn bộ vào RAM. Một nguồn không giới hạn vẫn có thể được xử lý theo micro-batch, ví dụ cứ vài giây gom dữ liệu mới rồi chạy một lượt xử lý.

### 3.1. Batch processing

Batch thường thu thập tập dữ liệu có ranh giới, xử lý theo lịch hoặc theo yêu cầu, rồi tạo kết quả cho tập đó.

~~~mermaid
flowchart LR
    I["Input snapshot"] --> R["Read batch"]
    R --> T["Transform"]
    T --> A["Aggregate"]
    A --> O["Output result"]
~~~

Ưu điểm là dễ xác định phạm vi dữ liệu và điều kiện hoàn tất; phù hợp báo cáo tổng thể, đối soát, ETL và tác vụ định kỳ. Có thể tối ưu throughput và chạy lại trên cùng snapshot để tái lập kết quả nếu nguồn, logic và cấu hình được cố định. Đổi lại, kết quả có thể chỉ xuất hiện sau khi batch hoàn tất nên độ trễ cao hơn.

### 3.2. Stream processing

Streaming xử lý dữ liệu khi event đến. Pipeline có thể phát kết quả liên tục, cập nhật state và phản ứng với sự kiện mới mà không cần chờ toàn bộ nguồn kết thúc.

~~~mermaid
flowchart LR
    S["Event source"] --> V["Validate"]
    V --> M["Transform"]
    M --> W["Window / state"]
    W --> O["Continuous result"]
~~~

Streaming phù hợp cảnh báo, giám sát, phát hiện gian lận và dashboard gần thời gian thực. Đổi lại, hệ thống cần quản lý state lâu dài, dữ liệu đến muộn, duplicate, checkpoint, backpressure và điều kiện dừng.

### 3.3. Micro-batch và kiến trúc lai

Micro-batch gom dữ liệu trong một khoảng ngắn hoặc theo ngưỡng số lượng rồi xử lý như một batch nhỏ:

~~~text
Event source
    → buffer trong 2 giây hoặc tối đa 10.000 events
    → process batch
    → commit offset và kết quả
    → bắt đầu batch kế tiếp
~~~

Một kiến trúc thực tế có thể kết hợp: streaming phát hiện cảnh báo tức thời, batch đối soát cuối ngày và sửa sai từ dữ liệu đầy đủ hơn.

## 4. Phép tổng hợp trên dữ liệu hữu hạn và không giới hạn

### 4.1. Tổng hợp toàn cục với dữ liệu hữu hạn

Với tập hữu hạn `X = [x₁, x₂, ..., xₙ]`, tổng có thể được xác định sau khi xử lý phần tử cuối:

\[
total(X)=\sum_{i=1}^{n}x_i
\]

Khi nguồn kết thúc và tất cả phần tử đã được xử lý, kết quả có thể được chốt:

~~~text
Orders: 10, 20, 30
Total: 60
Source completed → final result = 60
~~~

### 4.2. Tổng hợp toàn cục với dữ liệu không giới hạn

Với stream tiếp tục phát sinh, tổng hiện tại chỉ là **kết quả tạm thời tại thời điểm quan sát**:

\[
total(t)=\sum_{event\ received\ by\ time\ t}value(event)
\]

Nếu nguồn còn phát event mới, tổng có thể tiếp tục thay đổi. Không thể tuyên bố đó là tổng cuối cùng nếu không có ranh giới như một ngày nghiệp vụ đã chốt, snapshot hoặc tín hiệu kết thúc.

### 4.3. Chuyển tổng hợp toàn cục thành tổng hợp có phạm vi

Thay vì hỏi “tổng doanh thu từ trước đến nay là bao nhiêu?”, hệ thống có thể hỏi tổng doanh thu trong mỗi phút, số giao dịch của từng tài khoản trong 15 phút gần nhất, hoặc số lỗi theo dịch vụ trong mỗi giờ.

Windowing tạo phạm vi hữu hạn cho phép tổng hợp trên nguồn không giới hạn.

## 5. Event time, processing time và ingestion time

Khi xử lý stream, “thời gian của event” có thể mang nhiều nghĩa.

| Loại thời gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện thực sự xảy ra theo timestamp của nguồn | Thiết bị ghi nhận nhiệt độ lúc 10:00:02 |
| **Ingestion time** | Thời điểm hệ thống nhận event vào pipeline/broker | Broker nhận event lúc 10:00:05 |
| **Processing time** | Thời điểm operator thực sự xử lý event | Worker xử lý event lúc 10:00:08 |

Ví dụ, thiết bị mất mạng và gửi lại dữ liệu đã ghi lúc 10:00:02 vào lúc 10:05:00. Event time là 10:00:02, ingestion time gần 10:05:00, processing time có thể là 10:05:01.

Nếu tính báo cáo theo event time, số đo thuộc cửa sổ 10:00. Nếu tính theo processing time, nó có thể được cộng vào cửa sổ 10:05. Lựa chọn phụ thuộc ý nghĩa nghiệp vụ.

### 5.1. Event time phù hợp khi dữ liệu có thể đến trễ

Event time thường phù hợp với log, telemetry hoặc sự kiện từ thiết bị phân tán, nơi thời điểm phát sinh có ý nghĩa hơn thời điểm worker nhận được dữ liệu. Tuy nhiên, timestamp nguồn có thể sai lệch do clock drift, timezone hoặc đồng hồ chưa đồng bộ. Hệ thống cần chuẩn hóa timestamp và xử lý dữ liệu có thời gian bất thường.

### 5.2. Processing time đơn giản nhưng nhạy với tải

Processing time dễ đo và không cần tin timestamp nguồn. Nhưng nếu pipeline bị nghẽn, event cũ có thể được xử lý muộn và bị tính vào cửa sổ hiện tại. Kết quả phản ánh thời điểm hệ thống xử lý, không nhất thiết phản ánh thời điểm sự kiện diễn ra.

## 6. Windowing: chia nguồn không giới hạn thành phạm vi hữu hạn

Window gom event vào nhóm có ranh giới, cho phép tổng hợp hoặc phân tích theo từng phạm vi.

### 6.1. Tumbling window

Tumbling window có độ dài cố định và không chồng lấn. Ví dụ cửa sổ 5 phút:

~~~mermaid
flowchart LR
    A["10:00–10:05"] --> B["10:05–10:10"]
    B --> C["10:10–10:15"]
    C --> D["..."]
~~~

Mỗi event theo event time thường thuộc đúng một cửa sổ trong cùng một phép phân cửa sổ. Loại này phù hợp với báo cáo theo phút/giờ, đếm giao dịch theo khoảng thời gian hoặc thống kê lỗi theo chu kỳ.

### 6.2. Sliding window

Sliding window có độ dài và bước trượt riêng. Ví dụ cửa sổ 10 phút, cập nhật mỗi phút:

~~~mermaid
flowchart LR
    W1["10:00–10:10"]
    W2["10:01–10:11"]
    W3["10:02–10:12"]
    W4["..."]
~~~

Một event có thể thuộc nhiều cửa sổ. Vì vậy, chi phí tính toán và lưu state có thể cao hơn tumbling window.

### 6.3. Session window

Session window nhóm event của cùng key theo khoảng thời gian không hoạt động. Nếu người dùng ngừng tương tác đủ lâu, session hiện tại kết thúc; event tiếp theo có thể mở session mới.

~~~text
User A:
10:00 click ─ 10:04 view ─ 10:20 purchase
                           |
                     gap < 30m → same session

10:55 click
     gap > 30m → new session
~~~

Session window phù hợp phân tích hành vi người dùng, phiên chơi, phiên làm việc hoặc chuỗi hoạt động theo thực thể.

### 6.4. Chọn loại window theo câu hỏi nghiệp vụ

| Câu hỏi | Window thường phù hợp |
| --- | --- |
| Bao nhiêu giao dịch trong mỗi 5 phút? | Tumbling |
| Doanh thu 10 phút gần nhất, cập nhật mỗi phút? | Sliding |
| Một phiên truy cập kéo dài bao lâu? | Session |
| Trung bình của 100 mẫu mới nhất? | Count-based window/buffer |
| Tổng theo ngày nghiệp vụ đã chốt? | Tumbling theo event time hoặc batch snapshot |

Cần định nghĩa ranh giới, timezone, key, chính sách late event và thời điểm chốt kết quả.

## 7. Watermark và dữ liệu đến muộn

### 7.1. Vì sao cần watermark?

Event time có thể không tăng theo thứ tự đến. Một event xảy ra lúc 10:02 có thể tới trước event xảy ra lúc 10:01. Nếu hệ thống chốt cửa sổ ngay khi processing time vượt qua cuối cửa sổ, event đến muộn có thể bị bỏ khỏi kết quả.

**Watermark** là một ước lượng hoặc cam kết theo chính sách của hệ thống về tiến độ event time: hệ thống cho rằng các event có timestamp nhỏ hơn một mốc đã có khả năng được quan sát đầy đủ, trong phạm vi giả định lateness của nguồn.

Watermark 10:05 cho biết hệ thống đang tiến triển qua event time 10:05; nó không phải bằng chứng tuyệt đối rằng sẽ không bao giờ có event cũ hơn 10:05 đến nữa.

~~~mermaid
flowchart LR
    E["Events by event time"] --> W["Watermark advances"]
    W --> C["Window becomes eligible to close"]
    C --> R["Emit result"]
    L["Late event"] --> P["Late-data policy"]
    P --> U["Update / side output / drop"]
~~~

### 7.2. Late event

Một event được xem là late theo quy tắc cụ thể của framework khi nó tới sau thời điểm cửa sổ đủ điều kiện đóng theo watermark/trigger. Hệ thống có thể:

- Bỏ event và tăng metric late-data.
- Gửi event tới side output hoặc dead-letter stream.
- Cho phép cập nhật kết quả cửa sổ đã phát.
- Mở lại cửa sổ trong một khoảng allowed lateness.
- Ghi nhận correction/retraction để downstream cập nhật số liệu.

Báo cáo tài chính có thể cần cập nhật và đối soát; dashboard gần thời gian thực có thể chấp nhận kết quả tạm rồi sửa; cảnh báo vận hành có thể ưu tiên phát nhanh.

### 7.3. Watermark phụ thuộc nguồn và phân vùng

Trong hệ thống có nhiều partition, watermark toàn cục thường bị chi phối bởi partition chậm nhất hoặc chính sách kết hợp watermark của runtime. Một partition im lặng có thể làm cửa sổ chậm đóng; một partition phát timestamp sai có thể làm watermark tiến quá nhanh hoặc quá chậm.

Cần quan sát watermark lag, idle partition, timestamp skew và số late event theo nguồn/partition. Cơ chế đánh dấu partition idle hoặc watermark alignment phải theo semantics của framework.

## 8. State, retention và kết quả cập nhật

### 8.1. Stream không giới hạn cần state có giới hạn hoặc chính sách lưu trữ

Một phép đếm theo key có thể lưu một bộ đếm cho mỗi key. Nếu key mới xuất hiện liên tục và không bao giờ bị xóa, state tăng mãi.

Các chiến lược phổ biến:

- Window state: giữ dữ liệu trong cửa sổ còn hiệu lực.
- TTL/retention: xóa state sau một khoảng thời gian hoặc khi không còn được dùng.
- Approximate aggregation: dùng cấu trúc xấp xỉ như sketch khi sai số được chấp nhận.
- Compaction: giữ trạng thái mới nhất thay vì toàn bộ lịch sử.
- External state store: lưu state ngoài worker và quản lý checkpoint.
- Snapshot: tạo ảnh trạng thái định kỳ để phục hồi.

State TTL có thể làm mất khả năng kết hợp event rất muộn. Vì vậy, retention phải phù hợp với allowed lateness, thời gian replay và yêu cầu kiểm toán.

### 8.2. Kết quả tạm thời và kết quả cuối cửa sổ

Một window có thể phát nhiều kết quả:

- **Early/firing result:** kết quả tạm khi đang nhận event.
- **On-time result:** kết quả khi watermark vượt ngưỡng đóng theo chính sách.
- **Late update:** kết quả sửa đổi khi có event đến muộn được chấp nhận.

Downstream cần biết đây là bản cập nhật hay bản ghi mới. Có thể dùng khóa kết quả `(windowStart, windowEnd, groupKey)` cùng version/update ID để ghi đè đúng cửa sổ, hoặc dùng changelog với upsert/retraction semantics.

### 8.3. Checkpoint và phục hồi

Checkpoint thường lưu state operator cùng vị trí đọc nguồn hoặc offset đã xử lý để graph có thể phục hồi sau sự cố. Tính nhất quán phụ thuộc cách runtime phối hợp snapshot state với nguồn và sink.

Checkpoint không tự làm mọi side effect exactly-once. Nếu sink không tham gia transaction hoặc không idempotent, retry sau phục hồi vẫn có thể tạo bản ghi trùng. Cần thiết kế commit protocol, idempotency key hoặc sink hỗ trợ giao dịch tương ứng.

## 9. Java 17: xử lý dữ liệu hữu hạn theo batch

Java Stream phù hợp minh họa xử lý tập hữu hạn trong bộ nhớ. Ví dụ dưới đây tính tổng doanh thu theo khách hàng từ một danh sách đơn hàng:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class BoundedBatch {
    record Order(String customerId, BigDecimal amount) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("C-01", new BigDecimal("120.00")),
            new Order("C-02", new BigDecimal("80.00")),
            new Order("C-01", new BigDecimal("35.50"))
        );

        Map<String, BigDecimal> totals = orders.stream()
            .collect(Collectors.groupingBy(
                Order::customerId,
                Collectors.mapping(
                    Order::amount,
                    Collectors.reducing(
                        BigDecimal.ZERO,
                        BigDecimal::add
                    )
                )
            ));

        totals.forEach((customer, total) ->
            System.out.println(customer + " = " + total)
        );
    }
}
~~~

Kết quả logic:

~~~text
C-01 = 155.50
C-02 = 80.00
~~~

Ví dụ dùng `List` nên toàn bộ input đã nằm trong bộ nhớ. Với tập hữu hạn lớn hơn RAM, không nên gom tất cả vào `List`; hãy đọc theo partition/chunk, stream từ file/database và ghi kết quả tăng dần. Dữ liệu hữu hạn không bắt buộc phải được nạp toàn bộ vào bộ nhớ cùng lúc.

### 9.1. Đọc file hữu hạn theo luồng

`Files.lines(path)` tạo một stream lazy của các dòng, cho phép xử lý từng dòng và đóng resource bằng try-with-resources:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;

public class ReadFiniteFile {
    public static void main(String[] args) throws IOException {
        Path path = Path.of("orders.txt");

        try (var lines = Files.lines(path)) {
            long validRows = lines
                .filter(line -> !line.isBlank())
                .filter(line -> line.contains(","))
                .count();

            System.out.println("Valid rows: " + validRows);
        }
    }
}
~~~

Stream này vẫn là dữ liệu hữu hạn: khi hết file, terminal operation hoàn tất. Việc xử lý theo từng dòng giúp giảm bộ nhớ, nhưng không biến nguồn thành unbounded.

## 10. Java 17 và Reactive Streams: xử lý dữ liệu không giới hạn

Java 17 có `java.util.concurrent.Flow` để định nghĩa Publisher/Subscriber/Subscription, nhưng JDK không cung cấp sẵn pipeline map, window hoặc broker connector hoàn chỉnh. Ví dụ sau dùng Project Reactor để minh họa stream phát liên tục; `Flux` và `Disposable` cần dependency Reactor.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.Disposable;
import java.time.Duration;

public class UnboundedStream {
    public static void main(String[] args) throws InterruptedException {
        Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1));

        Flux<String> events = ticks
            .map(tick -> "event-" + tick);

        Disposable subscription =
            events.subscribe(System.out::println);

        // Minh họa một consumer chạy trong 5 giây.
        Thread.sleep(5_000);
        subscription.dispose();
    }
}
~~~

`Flux.interval` tiếp tục phát tick cho tới khi subscription bị hủy. Trong ứng dụng thực, không nên dùng `Thread.sleep` để điều khiển vòng đời service; ví dụ dùng nó chỉ để giới hạn thời gian minh họa. Runtime nên quản lý lifecycle, cancellation và scheduler.

### 10.1. Windowing trên stream

Với Reactor, có thể nhóm event theo cửa sổ thời gian:

~~~java
import reactor.core.publisher.Flux;
import java.time.Duration;

Flux<Long> values = Flux.interval(Duration.ofMillis(100));

Flux<Flux<Long>> windows = values.window(Duration.ofSeconds(1));

windows.subscribe(window ->
    window.collectList().subscribe(batch ->
        System.out.println("Window size = " + batch.size())
    )
);
~~~

Ví dụ này minh họa cửa sổ theo thời gian processing/runtime của Reactor. Nó **không phải event-time window có watermark**. Để xử lý event time, late event và watermark cần dùng framework có hỗ trợ event-time semantics hoặc tự xây dựng chính sách timestamp/trigger đầy đủ.

### 10.2. Backpressure và nguồn phát nhanh

Nếu producer nhanh hơn consumer, queue/buffer có thể tăng. Reactive Streams cho phép subscriber yêu cầu số phần tử thông qua `request(n)` và publisher tuân thủ demand theo hợp đồng. Tuy nhiên, nguồn ngoài như socket hoặc broker có thể cần adapter để chuyển demand thành pause/resume, prefetch hoặc giới hạn poll.

Backpressure không thay thế windowing:
- Windowing giới hạn **phạm vi dữ liệu được tổng hợp**.
- Backpressure điều tiết **lượng dữ liệu đang được truyền/tiêu thụ**.
- Retention giới hạn **thời gian state được giữ**.

Cần cả ba nếu pipeline xử lý nguồn liên tục có trạng thái.

## 11. Lựa chọn kiến trúc theo yêu cầu

| Tiêu chí | Batch trên dữ liệu hữu hạn | Streaming trên dữ liệu không giới hạn |
| --- | --- | --- |
| Ranh giới input | Snapshot, file, batch ID, offset range | Nguồn tiếp tục phát; cần điều kiện dừng riêng |
| Kết quả | Thường chốt sau batch | Liên tục cập nhật hoặc phát theo event/window |
| Độ trễ | Theo lịch chạy và thời gian batch | Có thể thấp, gần thời điểm event đến |
| Tổng hợp | Có thể tổng hợp toàn bộ tập | Thường cần window/state/snapshot |
| State | Có thể tồn tại trong thời gian batch | Có thể tồn tại lâu; cần retention/checkpoint |
| Late data | Xử lý theo ranh giới snapshot hoặc re-run | Cần watermark/allowed lateness/correction |
| Vận hành | Retry batch/partition | Backpressure, checkpoint, replay, state recovery |
| Phù hợp | ETL, báo cáo, đối soát | Monitoring, alerting, event-driven services |

Các câu hỏi nên trả lời trước khi chọn:

1. Có cần kết quả trong mili giây/giây hay có thể chờ batch?
2. Nguồn có ranh giới đáng tin cậy không?
3. Event có thể đến trễ hoặc sai thứ tự không?
4. Kết quả tạm thời có được phép sửa sau đó không?
5. Cần lưu state trong bao lâu?
6. Khi worker lỗi, có thể replay từ đâu?
7. Sink cần đảm bảo không trùng hay chấp nhận kết quả at-least-once?

Một kiến trúc lai thường hợp lý: streaming tạo kết quả nhanh; batch snapshot đối soát và sửa sai theo lịch.

## 12. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Chờ mãi để tính tổng cuối | Nguồn unbounded không có tín hiệu kết thúc | Dùng window, snapshot hoặc query theo thời điểm |
| RAM tăng theo thời gian | Giữ toàn bộ event hoặc state theo key không có TTL | Window, retention, compaction, external state |
| Event bị tính vào sai khoảng | Dùng processing time thay event time ngoài ý muốn | Xác định time semantics và timestamp chuẩn |
| Báo cáo thiếu event đến trễ | Chốt window quá sớm | Watermark, allowed lateness, correction |
| Kết quả trùng sau phục hồi | Replay và sink không idempotent | Checkpoint nhất quán, idempotency hoặc transaction |
| Queue tăng liên tục | Producer nhanh hơn consumer | Backpressure, giới hạn concurrency, scale consumer |
| File lớn gây OOM | Đọc toàn bộ dữ liệu vào collection | Stream theo dòng/partition/chunk |
| Kết quả batch khác nhau giữa lần chạy | Snapshot thay đổi hoặc xử lý không xác định | Chốt input snapshot, version logic và cấu hình |
| Window không bao giờ đóng | Watermark không tiến hoặc partition idle | Theo dõi watermark lag và chính sách idle partition |

## 13. Bài tập thực hành

Một hệ thống nhận sự kiện mua hàng:

| Event ID | Event time | Customer | Amount |
| --- | --- | --- | ---: |
| E-01 | 10:00:10 | C-01 | 100 |
| E-02 | 10:01:20 | C-02 | 50 |
| E-03 | 10:00:40 | C-01 | 25 |
| E-04 | 10:02:10 | C-01 | 75 |
| E-05 | 10:00:55 | C-02 | 30 |

Các event được nhận theo thứ tự bảng, nhưng hệ thống có thể nhận event muộn từ thiết bị offline.

Yêu cầu:

1. Giải thích nguồn này là bounded hay unbounded nếu hệ thống tiếp tục nhận event mỗi ngày và không có ngày dừng được định trước.
2. Nếu xuất snapshot các event của ngày hôm qua, snapshot đó có boundedness như thế nào?
3. Tính doanh thu theo customer trên tập năm event hiện có.
4. Với tumbling window 1 phút theo event time, phân event vào cửa sổ phù hợp.
5. Nếu E-03 tới sau khi watermark đã vượt cuối cửa sổ 10:00, nêu ba chính sách xử lý late event.
6. Giải thích vì sao processing time có thể đưa E-03 vào cửa sổ khác event time.
7. Đề xuất state retention cho tổng doanh thu theo customer và lý do.
8. Nếu consumer chậm hơn producer, phân biệt vai trò của backpressure và windowing.
9. Viết Java Stream để tính tổng theo customer trên snapshot hữu hạn.
10. Nêu điều kiện để báo cáo snapshot có thể được chốt và tái lập.

### Gợi ý đối chiếu

- Luồng event trực tiếp là unbounded nếu không có ranh giới kết thúc; snapshot ngày hôm qua là bounded theo phạm vi đã chốt.
- Tổng theo customer trên năm event: C-01 = 200; C-02 = 80.
- Tumbling window event time: 10:00–10:01 gồm E-01, E-03, E-05; 10:01–10:02 gồm E-02; 10:02–10:03 gồm E-04. E-05 thuộc 10:00–10:01 dù xuất hiện cuối bảng.
- Late event có thể bị drop, chuyển side output/DLQ hoặc cập nhật lại kết quả trong allowed lateness.
- Backpressure giới hạn tốc độ/queue; windowing xác định phạm vi dữ liệu tổng hợp.
- Snapshot tái lập cần phạm vi dữ liệu/offset rõ ràng, version schema, logic và cấu hình cố định.

## 14. Ghi nhớ

- **Bounded data** có ranh giới kết thúc; **unbounded data** không có điểm kết thúc tự nhiên được biết trước.
- **Batch/stream** mô tả cách thực thi; dữ liệu hữu hạn vẫn có thể xử lý theo stream và nguồn không giới hạn vẫn có thể dùng micro-batch.
- Với nguồn unbounded, tổng hợp toàn cục không có kết quả cuối nếu không có snapshot, cửa sổ hoặc ranh giới nghiệp vụ.
- Event time mô tả lúc sự kiện xảy ra; processing time mô tả lúc operator xử lý; ingestion time mô tả lúc hệ thống nhận dữ liệu.
- Window tạo phạm vi hữu hạn; watermark điều khiển tiến độ event time và chính sách chốt cửa sổ, nhưng không chứng minh tuyệt đối sẽ không còn event muộn.
- State retention, checkpoint, replay, idempotency và backpressure là các phần quan trọng của vận hành streaming.
- Dữ liệu hữu hạn lớn vẫn nên được đọc theo dòng/partition để giới hạn bộ nhớ.

Khi thiết kế pipeline, hãy xác định **nguồn có ranh giới hay không, kết quả cần chốt khi nào, thời gian nào có ý nghĩa với nghiệp vụ và dữ liệu đến muộn được xử lý ra sao**. Những quyết định này dẫn tới lựa chọn batch, streaming hoặc kiến trúc lai phù hợp.
