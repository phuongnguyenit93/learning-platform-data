# Phân biệt Java Stream với hệ thống xử lý luồng sự kiện

> **Định hướng · DATA_PROCESSING** — Từ **stream** xuất hiện trong cả `java.util.stream.Stream` và các hệ thống xử lý sự kiện như Kafka Streams, Apache Flink hoặc Spark Structured Streaming. Chúng có thể cùng diễn đạt các phép **lọc, biến đổi, gom nhóm, join và tổng hợp**, nhưng khác nhau về nguồn dữ liệu, vòng đời xử lý, thời gian sự kiện, trạng thái, khả năng chịu lỗi và cách mở rộng. Hiểu đúng khác biệt này giúp chọn kiến trúc phù hợp trước khi thiết kế pipeline dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `Stream<T>` trong Java là gì, khi nào một pipeline được thực thi và vì sao `parallelStream()` không đồng nghĩa với hệ thống phân tán.
2. Mô tả một hệ thống xử lý luồng sự kiện: nguồn sự kiện, phân vùng, xử lý liên tục, state, cửa sổ thời gian và nơi xuất kết quả.
3. Áp dụng cùng logic nghiệp vụ **chuẩn hóa → lọc → biến đổi → gom nhóm/tổng hợp** lên một tập dữ liệu hữu hạn bằng Java Stream API, sau đó chỉ ra những thành phần cần bổ sung khi nguồn là luồng sự kiện liên tục.
4. Phân biệt **event time**, **processing time**, dữ liệu đến muộn, trùng lặp, backpressure, replay và khôi phục sau lỗi.
5. Chọn Java Stream API, batch hoặc streaming engine dựa trên nhu cầu độ trễ, kích thước dữ liệu và yêu cầu vận hành.

## 2. Cùng tên “Stream”, khác tầng trách nhiệm

### 2.1. Java Stream API: cách viết phép biến đổi trên một nguồn phần tử

`java.util.stream.Stream<T>` (có từ Java 8) là **API xử lý chuỗi phần tử** trong một chương trình Java. Nguồn có thể là `List`, mảng, tập kết quả, dữ liệu sinh theo yêu cầu hoặc một nguồn do lập trình viên cung cấp. Một pipeline thường gồm:

```text
Nguồn (source)
  → map / filter / flatMap / distinct / sorted / ...  [trung gian]
  → collect / reduce / count / forEach / ...          [kết thúc]
```

Các thao tác trung gian như `filter` và `map` thường **lazy**: chúng mô tả phép tính, còn việc duyệt dữ liệu thực sự bắt đầu khi gọi thao tác kết thúc (*terminal operation*). Một đối tượng `Stream` chỉ dùng cho **một lượt thực thi**; muốn duyệt lại, cần tạo stream mới từ nguồn.

`Stream` không nhất thiết tải mọi phần tử vào RAM ngay lập tức: xử lý có thể theo từng phần tử, tùy nguồn và toán tử. Tuy nhiên, `sorted`, một số phép gom nhóm và các bước trung gian khác có thể cần giữ nhiều dữ liệu. Java Stream API **không tự cung cấp** message broker, lưu offset, checkpoint, cửa sổ theo event time hay khả năng khôi phục một pipeline phân tán.

Một stream Java thậm chí có thể là **vô hạn về mặt lý thuyết**, ví dụ `Stream.generate(...)`; nhưng để chương trình kết thúc, ta thường cần phép dừng như `limit(n)` hoặc một terminal operation có thể kết thúc sớm. Vì vậy, định nghĩa chính xác không phải “Java Stream chỉ xử lý dữ liệu hữu hạn”, mà là: **Java Stream là cơ chế duyệt và biến đổi phần tử trong một tiến trình, không phải một nền tảng vận hành luồng sự kiện liên tục**.

### 2.2. Hệ thống xử lý luồng sự kiện: một kiến trúc vận hành liên tục

Một ứng dụng xử lý sự kiện thường nhận dữ liệu mới từ topic/log, CDC, message queue hoặc nguồn thay đổi liên tục; áp dụng logic nghiệp vụ; cập nhật kết quả theo thời gian. Tùy nền tảng và cấu hình, hệ thống có thể có:

- **Nguồn và vị trí đọc**: topic/partition, offset hoặc vị trí tiếp tục sau khi lỗi.
- **Dữ liệu theo khóa**: `orderId`, `customerId`, `region` để phân phối công việc, join và lưu state.
- **Khái niệm thời gian**: event time, processing time, cửa sổ, chính sách đối với sự kiện đến trễ.
- **State lâu dài**: tổng theo khóa/cửa sổ, thông tin phục vụ join, dấu vết chống trùng; snapshot, checkpoint hoặc changelog tùy engine.
- **Điều phối tải và lỗi**: xử lý chậm, retry, khôi phục tiến độ và đồng bộ với đầu ra.
- **Đầu ra**: topic khác, database, dashboard hoặc bảng tổng hợp được cập nhật nhiều lần.

Không phải tất cả nền tảng đều cung cấp mọi bảo đảm giống nhau; một số khả năng còn phụ thuộc connector và cấu hình. Điểm cốt lõi là hệ thống phải **tiếp tục hoạt động qua nhiều đợt dữ liệu đến**, chứ không chỉ chạy một phép `collect()` trên tập dữ liệu hiện có.

### 2.3. Bảng so sánh nhanh

| Tiêu chí | Java `Stream<T>` | Hệ thống xử lý luồng sự kiện |
|---|---|---|
| **Bản chất** | API lập trình trong JVM | Engine/thư viện và kiến trúc xử lý sự kiện liên tục |
| **Nguồn** | Collection, mảng, file, generator, nguồn do Java cung cấp | Topic/log sự kiện, CDC, queue, nguồn sự kiện hoặc bảng thay đổi |
| **Điểm bắt đầu xử lý** | Terminal operation kích hoạt pipeline | Job/application đang chạy và nhận các sự kiện khi chúng xuất hiện |
| **Vòng đời** | Thường kết thúc khi xử lý nguồn xong; có thể duyệt nguồn vô hạn | Thường chạy dài hạn, trạng thái được cập nhật theo sự kiện |
| **Trạng thái** | Biến, `Map`, collector trong một tiến trình | State theo khóa/window, có thể được lưu và phục hồi |
| **Thời gian sự kiện** | Tự lập trình theo các trường dữ liệu | Có thể hỗ trợ event time, watermark, window, late events |
| **Lỗi / khôi phục** | Ứng dụng tự quản lý | Có thể có checkpoint, offset, replay, cơ chế chịu lỗi |
| **Mở rộng** | Sequential hoặc parallel trong một JVM | Có thể phân vùng và mở rộng qua nhiều tiến trình/nút |
| **Độ bền** | API không lưu kết quả hay nguồn một cách tự động | Có thể kết hợp log bền vững và state backend; tùy cấu hình |
| **Đầu ra** | Một giá trị, collection hoặc tác động phụ sau khi duyệt | Cập nhật liên tục, nhiều lần phát kết quả, ghi vào sink |

**Không nên so sánh như hai sản phẩm thay thế hoàn toàn cho nhau.** Trong một streaming application viết bằng Java, ta vẫn có thể dùng Java Stream API để biến đổi một tập phần tử nhỏ đã nhận. Ngược lại, việc gọi `.stream()` trên danh sách dữ liệu từ Kafka hoặc JDBC **không tự biến ứng dụng thành hệ thống streaming chịu lỗi**.

## 3. Ví dụ cùng bài toán: doanh thu theo khu vực trong cửa sổ năm phút

Một nền tảng thương mại điện tử muốn theo dõi **số đơn và doanh thu đã thanh toán theo khu vực trong mỗi cửa sổ năm phút**. Mỗi sự kiện chứa:

| Trường | Ý nghĩa |
|---|---|
| `eventId` | Định danh duy nhất của sự kiện để phát hiện bản gửi lặp |
| `region` | Khu vực đã được chuẩn hóa, ví dụ `Bắc`, `Nam` |
| `status` | Trạng thái nghiệp vụ: `PAID`, `CANCELLED`, ... |
| `amount` | Số tiền `BigDecimal`, không dùng `double` cho tiền |
| `occurredAt` | Thời điểm sự kiện xảy ra trong nghiệp vụ, lưu dưới dạng `Instant` |

Giả sử tập dữ liệu dùng múi giờ nghiệp vụ `Asia/Ho_Chi_Minh`:

| Thứ tự nhận | Sự kiện | Giờ xảy ra (+07:00) | Khu vực | Trạng thái | Tiền |
|---:|---|---|---|---|---:|
| 1 | E01 | 09:00 | Bắc | PAID | 120000 |
| 2 | E02 | 09:01 | Nam | PAID | 80000 |
| 3 | E03 | 09:02 | Bắc | PAID | 30000 |
| 4 | E04 | 09:03 | Bắc | CANCELLED | 70000 |
| 5 | E02 | 09:01 | Nam | PAID | 80000 |
| 6 | E05 | 08:59 | Bắc | PAID | 20000 |

Ở dòng 5, `E02` được gửi lặp; dòng 6 là **sự kiện xảy ra sớm nhưng đến muộn** so với các bản ghi khác. Quy tắc tính của ví dụ: chỉ nhận `PAID`, giữ một bản cho mỗi `eventId`, và gom theo **giờ xảy ra** của sự kiện chứ không theo thứ tự nhận.

### 3.1. Java 17: xử lý một tập sự kiện đã có sẵn

Ví dụ dưới đây chạy độc lập với Java 17+. Sử dụng `List` làm nguồn, `filter` để loại trạng thái không hợp lệ, `toMap` để loại event trùng theo `eventId`, sau đó `groupingBy` và `reducing` để tổng hợp.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class JavaStreamRevenueDemo {
    record PaymentEvent(String eventId, String region, String status,
                        BigDecimal amount, Instant occurredAt) {}
    record WindowKey(Instant start, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    static PaymentEvent event(String id, String region, String status,
                              String amount, String occurredAt) {
        return new PaymentEvent(id, region, status,
            new BigDecimal(amount), Instant.parse(occurredAt));
    }

    // Cửa sổ 5 phút, chia đều theo epoch. Mốc đầu cửa sổ là Instant UTC.
    static Instant windowStart(Instant eventTime) {
        long sizeSeconds = 5 * 60;
        return Instant.ofEpochSecond(
            Math.floorDiv(eventTime.getEpochSecond(), sizeSeconds) * sizeSeconds);
    }

    public static void main(String[] args) {
        List<PaymentEvent> input = List.of(
            event("E01", "Bắc", "PAID", "120000", "2026-11-01T02:00:00Z"),
            event("E02", "Nam", "PAID", "80000", "2026-11-01T02:01:00Z"),
            event("E03", "Bắc", "PAID", "30000", "2026-11-01T02:02:00Z"),
            event("E04", "Bắc", "CANCELLED", "70000", "2026-11-01T02:03:00Z"),
            event("E02", "Nam", "PAID", "80000", "2026-11-01T02:01:00Z"),
            event("E05", "Bắc", "PAID", "20000", "2026-11-01T01:59:00Z")
        );

        List<PaymentEvent> paid = input.stream()
            .filter(e -> "PAID".equals(e.status()))
            .toList();

        // Chính sách demo: lần xuất hiện đầu tiên của eventId được giữ lại.
        Map<String, PaymentEvent> unique = paid.stream().collect(
            Collectors.toMap(PaymentEvent::eventId, Function.identity(),
                (first, duplicate) -> first, LinkedHashMap::new));

        Map<WindowKey, Totals> report = unique.values().stream().collect(
            Collectors.groupingBy(
                e -> new WindowKey(windowStart(e.occurredAt()), e.region()),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    e -> new Totals(1L, e.amount()),
                    (a, b) -> new Totals(a.count() + b.count(),
                                         a.revenue().add(b.revenue()))
                )
            )
        );

        DateTimeFormatter formatter = DateTimeFormatter
            .ofPattern("uuuu-MM-dd HH:mm XXX")
            .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

        System.out.printf("input=%d paid=%d unique=%d windows=%d%n",
            input.size(), paid.size(), unique.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<WindowKey, Totals> e) -> e.getKey().start())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf("%s | %s | %d | %s%n",
                formatter.format(e.getKey().start()),
                e.getKey().region(), e.getValue().count(),
                e.getValue().revenue().toPlainString()));
    }
}
```

Kết quả dự kiến:

```text
input=6 paid=5 unique=4 windows=3
2026-11-01 08:55 +07:00 | Bắc | 1 | 20000
2026-11-01 09:00 +07:00 | Bắc | 2 | 150000
2026-11-01 09:00 +07:00 | Nam | 1 | 80000
```

Giải thích phép kiểm chứng: **6 bản ghi vào − 1 bản CANCELLED − 1 sự kiện E02 lặp = 4 sự kiện tính doanh thu**. Tổng doanh thu của ba nhóm là `20000 + 150000 + 80000 = 250000`. Sự kiện `E05` đến cuối danh sách nhưng được xếp vào cửa sổ `08:55–09:00` vì `occurredAt = 08:59`.

Các bước này chứng minh **Java Stream API hoàn toàn có thể tính kết quả trên dữ liệu có trường thời gian sự kiện**. Nhưng chương trình chỉ đưa ra báo cáo **sau khi đã có toàn bộ danh sách**, không tự theo dõi thông điệp mới; cũng chưa có offset, checkpoint, quy tắc phát kết quả tạm thời, hay cơ chế giữ state giữa các lần chạy. Nếu dữ liệu mới tiếp tục đến, người viết phải tự quyết định cách nhận, duy trì và cập nhật kết quả.

> **Giới hạn của ví dụ:** Chỉ dùng chính sách “giữ bản ghi đầu tiên theo `eventId`” để minh họa chống trùng trong một tập hữu hạn. Nếu cùng `eventId` có hai phiên bản khác nhau hoặc một đơn được cập nhật/hủy, cần định nghĩa quy tắc phiên bản và điều chỉnh giá trị cũ; nếu nhiều `eventId` cùng thuộc một `orderId`, chỉ khử trùng theo `eventId` chưa ngăn việc đếm đơn nghiệp vụ hai lần. Trong streaming, danh sách ID đã thấy cũng cần giới hạn thời gian lưu hoặc cơ chế quản lý riêng.

### 3.2. Nếu sự kiện đến từng giây, pipeline cần thêm những gì?

Một hệ thống xử lý luồng sự kiện có thể tổ chức cùng bài toán như sau:

```mermaid
flowchart LR
    P["Ứng dụng phát sự kiện thanh toán"] --> B[("Topic / log sự kiện")]
    B --> R["Đọc sự kiện và tiến độ đọc"]
    R --> V["Kiểm tra, chuẩn hóa, lọc PAID"]
    V --> D["Chống trùng theo khóa nghiệp vụ"]
    D --> K["Phân vùng theo region"]
    K --> W["Gắn event time và cửa sổ 5 phút"]
    W --> S[("State: số đơn và tổng tiền theo cửa sổ")]
    S --> O["Công bố / cập nhật kết quả"]
    O --> T[("Topic hoặc bảng báo cáo")]
```

Một dạng **giả mã kiến trúc** (không phải API Java Stream, cũng không phải cú pháp chạy nguyên vẹn của một sản phẩm cụ thể):

```text
source("payment-events")
  .normalizeAndValidate()
  .filter(status == "PAID")
  .deduplicateBy(eventId, retentionPolicy)
  .assignEventTime(occurredAt)
  .keyBy(region)
  .tumblingWindow(size = 5 minutes, lateEventPolicy = ...)
  .aggregate(count = COUNT, revenue = SUM(amount))
  .sinkUpsert(key = (windowStart, region))
```

Trong hệ thống thật, **lựa chọn và thứ tự** chống trùng, cập nhật trạng thái đơn, join, gán timestamp và xuất kết quả phải được làm rõ theo mô hình dữ liệu và khả năng của engine. Đoạn giả mã nhấn mạnh các thành phần vận hành mà ví dụ `List.stream()` trước đó chưa có.

## 4. Thời gian sự kiện, cửa sổ và dữ liệu đến muộn

Phân biệt ba mốc thời gian:

| Khái niệm | Ý nghĩa | Ví dụ cho `E05` |
|---|---|---|
| **Event time** | Lúc sự kiện thật sự xảy ra theo nghiệp vụ | `08:59` |
| **Ingestion time** | Lúc hệ thống tiếp nhận sự kiện | Có thể sau `09:03` |
| **Processing time** | Lúc một operator thực sự xử lý sự kiện | Cũng có thể sau `09:03` |

Nếu nhóm theo **processing time**, `E05` có thể bị tính vào cửa sổ sau `09:00`. Nếu nhóm theo **event time**, nó thuộc cửa sổ `[08:55, 09:00)`. Dấu ngoặc `[a, b)` nghĩa là **bao gồm mốc đầu, không bao gồm mốc cuối**: sự kiện đúng `09:00:00` thuộc cửa sổ mới.

```text
Event time:
08:55            09:00            09:05
  |----- E05 ------|-- E01 E02 E03 --|
  |  cửa sổ A      |  cửa sổ B       |

Thứ tự xử lý thực tế: E01 → E02 → E03 → E04 → E02(lặp) → E05(đến muộn)
```

Các hệ thống có thể dùng **watermark** để biểu diễn mức tiến triển của event time: về cơ bản, engine ước lượng mốc thời gian mà phần lớn sự kiện trước đó đã đến. Watermark **không phải bảo đảm tuyệt đối** rằng không còn sự kiện cũ; việc một bản ghi muộn được tính, cập nhật lại kết quả hay bỏ sang luồng lỗi phụ thuộc chính sách và engine. Đặc biệt, khi đã công bố doanh thu cửa sổ `08:55–09:00`, việc `E05` đến muộn có thể dẫn đến một bản **cập nhật/retraction** hoặc bị loại, tùy yêu cầu báo cáo và cấu hình.

**Window** có nhiều kiểu:

- **Tumbling window:** chia thời gian thành các khoảng cố định không chồng nhau, ví dụ `[09:00,09:05)`, `[09:05,09:10)`.
- **Sliding window:** các cửa sổ có thể chồng nhau, ví dụ cửa sổ dài 10 phút trượt mỗi phút; một sự kiện có thể tham gia nhiều cửa sổ.
- **Session window:** gom các sự kiện gần nhau thành phiên, kết thúc khi không còn hoạt động trong một khoảng thời gian được quy định.

Java Stream API không có sẵn khái niệm watermark, chính sách late events hoặc state cửa sổ được checkpoint. Ta có thể tự cài các phép đó, nhưng từ thời điểm phải quản lý nhiều cửa sổ mở, tiến độ đọc và khôi phục trạng thái, thường cần cân nhắc streaming framework hoặc engine chuyên dụng.

## 5. State là khác biệt cốt lõi khi chạy lâu dài

Trong ví dụ Java Stream, `Map<WindowKey, Totals>` được tạo trong một lượt chạy. Khi chương trình kết thúc hoặc tiến trình mất, kết quả trong RAM sẽ biến mất nếu chưa được ghi ra nơi lưu trữ.

Trong streaming, cần duy trì state qua nhiều sự kiện và thường cả qua lần khởi động lại. Các ví dụ về state:

| State | Khóa | Giá trị | Rủi ro cần xử lý |
|---|---|---|---|
| Tổng theo cửa sổ | `(region, windowStart)` | `count`, `revenue` | Cửa sổ không được dọn, bộ nhớ tăng |
| Chống trùng | `eventId` hoặc khóa nghiệp vụ | Dấu vết đã xử lý, phiên bản | State tăng vô hạn nếu không có retention/TTL |
| Join sự kiện với hồ sơ | `customerId` | Bản ghi tham chiếu hiện hành | Cập nhật hồ sơ, thứ tự sự kiện, thời điểm hiệu lực |
| Theo dõi tiến độ | Partition/offset hoặc checkpoint metadata | Vị trí có thể tiếp tục | Đọc thiếu/trùng khi lỗi và khởi động lại |

Một số engine giữ state trong bộ nhớ, một số dùng state store cục bộ hoặc backend kết hợp RAM/đĩa; trạng thái được khôi phục qua checkpoint, snapshot hoặc changelog tùy nền tảng. Không nên suy diễn rằng “streaming” nghĩa là mọi dữ liệu đều nằm trong RAM. **Phân tán** cũng là một chiều khác: nhiều tiến trình/nút có thể chia dữ liệu và state theo khóa; điều này khác với `parallelStream()` dùng các thread trong một JVM.

### Vì sao phân vùng theo khóa quan trọng?

Muốn cộng doanh thu của một khu vực nhất quán, các sự kiện cùng khóa tổng hợp cần được định tuyến sao cho trạng thái của khóa đó được cập nhật chính xác. Việc repartition/shuffle giúp đưa các bản ghi cùng khóa đến nơi tính tổng, nhưng có chi phí mạng. Khi một khu vực có lưu lượng quá lớn, khóa đó có thể tạo điểm nóng; cần thiết kế phân vùng, chia tổng từng phần hoặc thay đổi chiến lược tổng hợp tùy tính chất phép tính.

Để **join** giữa luồng thanh toán và thông tin khách hàng, engine có thể cần giữ dữ liệu tham chiếu hoặc trạng thái từ hai phía, xử lý sự kiện cập nhật và quyết định dùng bản ghi khách hàng tại thời điểm nào. Join luồng với bảng hay join hai luồng không nhất thiết có cùng ý nghĩa thời gian; đọc đúng tài liệu và khả năng cụ thể của engine trước khi triển khai.

## 6. Lỗi, phát lại, chống trùng và bảo đảm xử lý

Xử lý sự kiện liên tục thường phải tính đến ba tình huống: bản ghi **đến trùng**, **đến sai thứ tự** hoặc **được phát lại sau sự cố**.

| Mức bảo đảm | Ý nghĩa khái quát | Ảnh hưởng có thể gặp |
|---|---|---|
| **At-most-once** | Một sự kiện có thể bị bỏ lỡ khi lỗi; hệ thống không cố phát lại theo mô hình này | Doanh thu có thể thiếu |
| **At-least-once** | Sự kiện được xử lý ít nhất một lần khi tiến trình khôi phục thành công; có thể xử lý lại | Doanh thu có thể tăng nếu cộng trùng |
| **Exactly-once** | Engine có cơ chế tránh tác động trùng trong một phạm vi nguồn, state và sink đã được hỗ trợ/cấu hình | Cần kiểm tra phạm vi bảo đảm, không suy ra mọi API bên ngoài cũng đúng một lần |

Ví dụ: đã cộng `E02` vào state nhưng tiến trình chết trước khi ghi nhận tiến độ đọc. Khi chạy lại, `E02` có thể được nhận thêm lần nữa. Nếu tăng `count` và `revenue` vô điều kiện thì báo cáo sai. Cách khắc phục tùy hệ thống: khử trùng theo khóa nghiệp vụ có retention phù hợp, cập nhật state và offset một cách nhất quán, hoặc ghi đầu ra **idempotent** (ghi lại cùng khóa không tạo bản sao hay cộng thêm lần nữa).

**Checkpoint** và **replay** phục vụ các mục đích liên quan nhưng khác nhau: checkpoint ghi lại trạng thái tính toán tại một mốc, còn replay đọc lại các sự kiện từ nguồn có khả năng lưu lịch sử. Phải ghép đúng tiến độ nguồn với state và sink; chỉ lưu offset hoặc chỉ lưu `Map` là chưa đủ để khẳng định kết quả không trùng/thiếu.

Nếu nguồn phát sự kiện thay đổi trạng thái từ `PAID` sang `REFUNDED`, bài toán **đơn đã thanh toán** cũng cần định nghĩa đó là dòng sự kiện mới hay bản sửa doanh thu. Một phép `filter(PAID)` rồi `SUM` không tự biết trừ đi số tiền đã cộng. Với dữ liệu có cập nhật/hủy, có thể cần upsert, retract hoặc mô hình ledger theo giao dịch; lựa chọn phụ thuộc định nghĩa doanh thu.

## 7. Điều tiết tải, độ trễ và tài nguyên

Với Java Stream trên `List`, tốc độ xử lý chủ yếu phụ thuộc số phần tử, thuật toán, bộ nhớ và CPU; ứng dụng chủ động gọi terminal operation để xử lý tập dữ liệu. Với nguồn sự kiện liên tục, tốc độ đầu vào có thể **vượt khả năng của consumer** trong thời gian dài.

- **Backpressure/flow control** là cơ chế hạn chế tốc độ cấp dữ liệu hoặc lượng dữ liệu đang xử lý khi phía sau chậm; cách hiện thực khác nhau giữa engine, broker, connector và thư viện reactive.
- **Queue/consumer lag** cho biết sự kiện đang tồn đọng và hệ thống chậm hơn nguồn bao nhiêu. Cần phân biệt lag theo offset với độ trễ theo event time.
- **State growth** xuất hiện khi số khóa/window tăng mà chưa được dọn hoặc khi điều kiện join cần giữ quá nhiều sự kiện.
- **Checkpoint, disk I/O và network shuffle** có thể ảnh hưởng đến độ trễ; throughput cao không luôn đồng nghĩa độ trễ thấp.

Một chương trình Java có thể sử dụng `parallelStream()` để xử lý nhiều phần tử trên các thread trong cùng JVM. Điều đó **không** tạo checkpoint, không lưu offset, không cung cấp watermark, cũng không làm một máy tự trở thành cụm xử lý phân tán. Với pipeline có state dùng chung, side effect hoặc thao tác I/O, song song hóa còn có thể tạo race condition và vấn đề hiệu năng; nên ưu tiên các toán tử không có side effect và đo thực tế.

### Java `Flow` và Reactive Streams có khác gì?

Java 9 giới thiệu các giao diện `java.util.concurrent.Flow.Publisher`, `Subscriber`, `Subscription`, `Processor`. Chúng hỗ trợ mô hình phát/nhận bất đồng bộ và **demand-based backpressure** khi được hiện thực đúng. Các thư viện reactive có thể xây dựng pipeline trên cơ chế tương tự.

Tuy vậy, **Flow/Reactive Streams khác `java.util.stream.Stream`** và tự thân những giao diện này không cung cấp durable broker, watermark hay checkpoint của một streaming engine. Có thể kết hợp các công nghệ, nhưng phải phân biệt rõ trách nhiệm của từng tầng. **Kafka Streams** tuy là thư viện chạy bên trong ứng dụng Java vẫn thuộc nhóm **xử lý luồng sự kiện**, vì dựa trên Kafka topics, tiến độ đọc và state stores để xử lý dữ liệu liên tục; tên có chữ “Streams” không làm nó trở thành Java Stream API.

## 8. Batch, streaming và xử lý phân tán có quan hệ thế nào?

Ba khái niệm thường bị trộn lẫn:

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Batch** | Xử lý tập dữ liệu hữu hạn vào thời điểm nào? | Cuối ngày đọc file/SQL, dùng Java Stream tính doanh thu |
| **Streaming** | Kết quả cần cập nhật thế nào khi sự kiện tiếp tục đến? | Mỗi phút cập nhật doanh thu theo event time/window |
| **Phân tán** | Chia phép tính, dữ liệu và trạng thái qua bao nhiêu tiến trình/máy? | Nhiều nút xử lý theo các partition của topic |

Batch có thể chạy phân tán; streaming cũng có thể chạy trên một máy hoặc nhiều máy. Một ứng dụng có thể dùng **batch để đối soát** số liệu cuối ngày, còn streaming để theo dõi gần thời gian thực. Không có công nghệ nào loại bỏ nhu cầu định nghĩa dữ liệu đầu vào, xử lý lỗi và kiểm chứng kết quả.

Với cùng phép chuẩn hóa, lọc, biến đổi, join và tổng hợp, cần xác định thêm **hợp đồng thời gian**: báo cáo cuối ngày có được sửa khi bản ghi đến muộn hay không; có cần kết quả sơ bộ trước khi cửa sổ đóng không; trạng thái `PAID` thay đổi sau đó phải được tính như thế nào. Các câu hỏi này thường quyết định kiến trúc nhiều hơn việc gọi API nào trong Java.

## 9. Chọn cách triển khai phù hợp

| Nhu cầu | Hướng thường phù hợp | Điều cần kiểm tra |
|---|---|---|
| Vài nghìn phần tử đã có trong RAM, cần lọc/map/group | Java Collections và Stream API | Tính đúng, bộ nhớ, tính ổn định của kết quả |
| Tệp hoặc dữ liệu database lớn, chạy báo cáo cuối ngày | Batch đọc cuốn chiếu, SQL/engine batch, hoặc Java Stream khi tài nguyên đáp ứng | I/O, số nhóm, độ trễ hoàn thành và snapshot dữ liệu |
| Sự kiện liên tục, cần tổng theo cửa sổ mỗi vài phút | Streaming engine hoặc ứng dụng xử lý luồng có quản lý state | Event time, late events, checkpoint, sink, replay |
| Cần thông báo bất đồng bộ trong một tiến trình Java | `Flow`/reactive khi phù hợp | Cơ chế demand, hủy đăng ký, lỗi và độ bền cần thiết |
| Dữ liệu phải xử lý vượt một máy, cần chia theo khóa | Engine phân tán phù hợp với batch/streaming | Partition, skew, shuffle, state, khôi phục |

Trước khi chọn công nghệ, nên trả lời theo thứ tự: **đầu vào là tập hữu hạn hay sự kiện không ngừng đến; độ trễ chấp nhận được là bao nhiêu; dùng event time hay processing time; có cần state/window và sửa kết quả không; khi crash có được mất/trùng sự kiện không; dữ liệu và số khóa lớn tới đâu?** Các câu trả lời tạo thành yêu cầu để lựa chọn giải pháp, thay vì suy luận từ chữ “Stream”.

## 10. Kiểm chứng đúng kết quả từ batch đến streaming

Cùng một công thức tổng hợp phải có **nghĩa nghiệp vụ nhất quán** khi đưa từ Java Stream sang một engine xử lý sự kiện. Có thể kiểm chứng theo các lớp:

1. **Hợp đồng bản ghi**: `eventId`/`orderId`, `occurredAt`, vùng giờ, mã khu vực, trạng thái và tiền có kiểu, đơn vị và quy tắc chuẩn hóa rõ ràng.
2. **Số lượng ở từng bước**: với dữ liệu ví dụ, `input=6`, `paid=5`, `unique=4`, `windows=3`.
3. **Ranh giới cửa sổ**: thử bản ghi ngay `08:59:59` và `09:00:00` để chắc chắn chúng thuộc hai cửa sổ khác nhau.
4. **Sự kiện trễ và sai thứ tự**: phát `E05` cuối cùng, đo và so sánh kết quả theo event time; kiểm tra chính sách late events trên engine thật.
5. **Sự kiện trùng và cập nhật**: gửi lại `E02`; thử phiên bản thay đổi trạng thái hoặc số tiền, xác định cách bù trừ và thời gian giữ dấu vết chống trùng.
6. **Khôi phục**: khởi động lại ngay trước/sau khi ghi sink và trước/sau checkpoint; kiểm tra cả state, offset, đầu ra và tính idempotent.
7. **Tải và vận hành**: theo dõi throughput, consumer lag, độ trễ event time, watermark, kích thước state, checkpoint duration, retry, lỗi dữ liệu và số bản ghi vào luồng lỗi.

### Bài tập tư duy

1. `Stream.generate(...).limit(100).count()` có phải là hệ thống streaming thời gian thực không? Vì sao?
2. Bạn có `List<PaymentEvent>` và tính `groupingBy` rất nhanh. Vì sao vẫn không thể tuyên bố ứng dụng hỗ trợ replay và checkpoint?
3. Sự kiện `E05` đến sau `09:03` nhưng xảy ra lúc `08:59`. Kết quả khác nhau thế nào nếu dùng processing time hoặc event time? Watermark ảnh hưởng thế nào?
4. Nếu `E02` được phát lại sau crash, một `Map` lưu tổng trong RAM có đủ chống trùng không? Cần quản lý tiến độ đọc và đầu ra ra sao?
5. Một ứng dụng dùng `parallelStream()` trên 16 core. Điều gì vẫn còn thiếu để xử lý phân tán qua nhiều máy?
6. Trong trường hợp hệ thống chỉ cần báo cáo chính thức một lần mỗi ngày, có nhất thiết triển khai streaming engine không? Những tiêu chí nào giúp ra quyết định?

**Ghi nhớ:** Java Stream API giúp viết các phép biến đổi dữ liệu gọn, rõ trong một tiến trình Java; hệ thống xử lý luồng sự kiện đảm nhiệm việc duy trì xử lý khi sự kiện liên tục đến, với các yêu cầu bổ sung về **thời gian, state, cửa sổ, điều tiết tải, khả năng khôi phục và tính đúng của kết quả**. Khi cần batch, streaming hoặc xử lý phân tán, hãy chọn dựa trên hợp đồng dữ liệu và yêu cầu vận hành, rồi kiểm chứng cùng một nghiệp vụ ở mọi tầng.
