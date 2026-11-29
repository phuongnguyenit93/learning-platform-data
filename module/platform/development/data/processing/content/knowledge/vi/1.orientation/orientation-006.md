# Dữ liệu hữu hạn và dữ liệu đến liên tục

Trong hệ thống xử lý dữ liệu, một câu hỏi cần trả lời trước khi chọn thuật toán là: **tập dữ liệu có điểm kết thúc xác định hay dữ liệu sẽ còn tiếp tục đến?** Câu trả lời ảnh hưởng trực tiếp đến cách đọc nguồn, thời điểm công bố kết quả, cách lưu trạng thái, xử lý lỗi và cách kiểm chứng phép tổng hợp.

Ví dụ, file CSV gồm 10.000 đơn hàng của ngày hôm qua là một **tập dữ liệu hữu hạn**. Ngược lại, các sự kiện `order-paid` được ứng dụng bán hàng gửi mỗi khi có thanh toán tạo thành **dòng dữ liệu đến liên tục**: tại thời điểm hiện tại ta chỉ biết những sự kiện đã đến, chưa thể nói toàn bộ dòng đã hoàn tất. Dù vậy, ta vẫn có thể tính doanh thu của từng khoảng thời gian bằng cách xác định cửa sổ, thời điểm chốt và chính sách cập nhật khi sự kiện đến muộn.

Trong module **DATA_PROCESSING**, cả hai kiểu dữ liệu đều có thể trải qua **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp**. Java Collections và Stream API là điểm khởi đầu để hiểu những phép biến đổi này. Khi dữ liệu đến liên tục hoặc xử lý trên nhiều máy, ta cần bổ sung các cơ chế về **trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả**.

## 1. Hữu hạn và liên tục khác nhau ở đâu?

**Dữ liệu hữu hạn (bounded data)** là một tập bản ghi có ranh giới xác định cho một lần xử lý. Hệ thống có thể biết khi nào đã đọc hết đầu vào: ví dụ một file đã hoàn chỉnh, ảnh chụp (snapshot) của bảng tại thời điểm xác định, hoặc toàn bộ giao dịch của một khoảng ngày đã được đóng sổ.

**Dữ liệu đến liên tục (unbounded data)** là dòng bản ghi không có điểm kết thúc tự nhiên được biết trước. Nguồn vẫn có thể phát sinh bản ghi mới: sự kiện thanh toán, dữ liệu cảm biến, nhật ký truy cập, thay đổi từ cơ sở dữ liệu hoặc thông điệp trong broker. Dòng này có thể tạm thời không có sự kiện nào; **im lặng không có nghĩa là đã kết thúc**.

| Tiêu chí | Dữ liệu hữu hạn | Dữ liệu đến liên tục |
| --- | --- | --- |
| Ranh giới đầu vào | Có điểm bắt đầu và kết thúc xác định cho công việc | Có điểm bắt đầu đọc, chưa biết điểm cuối của toàn bộ dòng |
| Cách hình dung | Một lô/snapshot gồm `N` bản ghi | Chuỗi sự kiện tiếp tục xuất hiện theo thời gian |
| Thời điểm tính kết quả | Có thể đợi đọc hết tập rồi tổng hợp | Thường cần cập nhật hoặc phát kết quả nhiều lần |
| Trạng thái | Có thể giữ tạm trong RAM nếu kích thước cho phép, hoặc ghi trung gian | Thường phải duy trì trạng thái qua các lần nhận, có checkpoint và dọn dẹp |
| Thời gian | Có thể xử lý tập theo khoảng đã chọn | Phải phân biệt thời điểm xảy ra, thời điểm đến và thời điểm xử lý |
| Rủi ro nổi bật | Lô quá lớn, chạy lỗi giữa chừng, dữ liệu nguồn chưa đầy đủ | Sai thứ tự, đến muộn, gửi trùng, tồn đọng, trạng thái tăng mãi |
| Cách kiểm chứng | Đối chiếu đầu vào và kết quả sau khi lô kết thúc | Kiểm chứng từng cửa sổ, từng checkpoint và những bản cập nhật sau đó |

**Hữu hạn không đồng nghĩa với nhỏ.** Một file nhiều terabyte vẫn hữu hạn, nhưng có thể cần đọc từng phần hoặc xử lý phân tán. **Liên tục không đồng nghĩa với tốc độ cao.** Một cảm biến chỉ gửi một bản ghi mỗi giờ vẫn là nguồn không có điểm kết thúc xác định.

### Ranh giới phụ thuộc vào cách đặt bài toán

Cùng một nguồn có thể được nhìn theo hai cách:

- Một topic sự kiện hoạt động nhiều năm là **nguồn liên tục**, nhưng truy vấn “đọc các sự kiện từ offset 100 đến offset 5.000” tạo ra **một tập hữu hạn**.
- Bảng đơn hàng đang được cập nhật là nguồn thay đổi liên tục; một **snapshot nhất quán** của bảng tại thời điểm 00:00 tạo ra một tập hữu hạn cho job ngày hôm đó.
- Một file CSV đã đóng là hữu hạn; một thư mục mà mỗi phút có thêm file mới lại có thể trở thành nguồn dữ liệu liên tục xét trên toàn bộ vòng đời hệ thống.
- Báo cáo “doanh thu hôm nay” có giới hạn theo ngày nhưng **chưa chắc đã hoàn chỉnh** tại lúc 15:00: dữ liệu có thể tiếp tục đến hoặc có đơn hàng đến muộn.

Vì vậy, trước khi nói “đã xử lý xong”, cần xác định rõ **xong phần nào, theo ranh giới nào, và kết quả có còn được sửa không**.

## 2. Đừng nhầm tính hữu hạn của dữ liệu với cách chạy batch, streaming và phân tán

Ba khái niệm sau liên quan nhưng không cùng một trục phân loại:

- **Bounded/unbounded:** ranh giới của tập dữ liệu hoặc nguồn dữ liệu đang xét.
- **Batch/streaming:** cách tổ chức công việc theo thời gian. Batch xử lý một tập/lô đã chọn; streaming nhận và xử lý sự kiện theo tiến độ dữ liệu đến, có thể cập nhật dần.
- **Đơn máy/phân tán:** cách bố trí tính toán trên một hay nhiều tiến trình/nút máy.

| Tình huống | Tính hữu hạn | Cách thực thi hợp lý |
| --- | --- | --- |
| Chạy báo cáo cuối ngày trên file giao dịch đã chốt | Hữu hạn | Batch trên một máy hoặc phân tán |
| Tính lại dữ liệu lịch sử từ một đoạn offset có đầu/cuối | Hữu hạn | Batch hoặc xử lý bằng engine streaming chạy đến hết đoạn |
| Dashboard cập nhật doanh thu khi đơn mới thanh toán | Liên tục | Streaming, cập nhật tăng dần |
| Cứ mỗi 5 phút xử lý các sự kiện mới nhận được | Nguồn liên tục, từng lô nhỏ hữu hạn | Micro-batch |
| Tính tổng sự kiện theo khách hàng trên nhiều máy | Có thể hữu hạn hoặc liên tục | Phân tán, kết hợp batch hoặc streaming |

```mermaid
flowchart TD
    A["Nguồn dữ liệu"] --> B{"Có ranh giới kết thúc cho đầu vào đang xét?"}
    B -->|"Có"| C["Tập hữu hạn"]
    B -->|"Không"| D["Dòng đến liên tục"]
    C --> E["Xử lý theo lô / đọc từng phần / phân tán"]
    D --> F["Xử lý sự kiện hoặc micro-batch"]
    E --> G["Lọc, biến đổi, join, group, aggregate"]
    F --> G
    G --> H["Kết quả, trạng thái, kiểm chứng"]
```

Sơ đồ này là cách định hướng lựa chọn, không phải giới hạn cứng: một engine streaming vẫn có thể xử lý đầu vào hữu hạn; một hệ batch có thể liên tục chạy các lô mới. Chọn công nghệ phải dựa vào **độ trễ chấp nhận được, khối lượng dữ liệu, yêu cầu đúng và chi phí vận hành**.

## 3. Một phép tổng hợp, hai cách tính

Giả sử hệ bán hàng cần tính **doanh thu thanh toán theo từng 5 phút**, chỉ tính giao dịch hợp lệ, có `eventId` riêng để tránh đếm trùng.

**Cách xử lý tập hữu hạn:** lấy danh sách sự kiện trong khoảng đã xác định, chuẩn hóa `eventTime`, loại sự kiện trùng, lọc trạng thái `PAID`, chia nhóm theo cửa sổ 5 phút rồi tính tổng. Khi đã đọc hết tập, ta có một kết quả cho tập đầu vào đó.

**Cách xử lý liên tục:** mỗi sự kiện mới đến được kiểm tra; nếu hợp lệ và chưa xử lý, cập nhật tổng của cửa sổ chứa `eventTime`. Hệ thống có thể gửi bản tổng tạm thời ngay lập tức, nhưng phải quyết định khi nào cửa sổ được coi là đủ dữ liệu và xử lý thế nào nếu có sự kiện đến muộn.

Ví dụ cùng một dòng sự kiện được **nhận** theo thứ tự sau (giờ Việt Nam):

| Thứ tự nhận | `eventId` | Thời điểm sự kiện | Số tiền | Cửa sổ 5 phút |
| --- | --- | --- | ---: | --- |
| 1 | `E1` | 10:01 | 100.000 VND | `[10:00, 10:05)` |
| 2 | `E2` | 10:04 | 200.000 VND | `[10:00, 10:05)` |
| 3 | `E3` | 10:06 | 300.000 VND | `[10:05, 10:10)` |
| 4 | `E4` | 10:03 | 50.000 VND | `[10:00, 10:05)` |
| 5 | `E2` (gửi lại) | 10:04 | 200.000 VND | Không cộng lần hai |

`E4` đến sau `E3` dù có thời điểm sự kiện sớm hơn. Bản ghi `E2` xuất hiện hai lần. Nếu cộng tiền theo thứ tự nhận mà không quan tâm `eventTime` và `eventId`, kết quả sẽ sai.

Kết quả đúng khi đếm mỗi sự kiện một lần là **350.000 VND** cho `[10:00, 10:05)` và **300.000 VND** cho `[10:05, 10:10)`, tổng **650.000 VND**. Những khoảng như `[10:00, 10:05)` **bao gồm** 10:00 nhưng **không bao gồm** 10:05, tránh một sự kiện bị tính ở cả hai cửa sổ.

### Các thao tác xử lý vẫn giống nhau

| Bước | Với batch hữu hạn | Với dòng đến liên tục |
| --- | --- | --- |
| Chuẩn hóa | Chuyển kiểu số, mã trạng thái, timestamp cho toàn bộ lô | Chuẩn hóa từng sự kiện khi nhận |
| Lọc | `filter` dữ liệu hợp lệ và trạng thái cần tính | Bỏ qua hoặc cách ly sự kiện không đạt quy tắc |
| Biến đổi | Tạo khóa `(windowStart, customerGroup)` | Tạo khóa tương tự cho mỗi sự kiện |
| Join | Join với bảng tham chiếu tại snapshot đã chọn | Tra cứu bảng hiện thời hoặc join hai dòng dữ liệu theo thời gian |
| Gom nhóm và tổng hợp | `groupingBy`/`reduce` rồi xuất kết quả | Cập nhật tổng theo khóa trong trạng thái lưu giữ |
| Kiểm chứng | Đối soát cả lô khi hoàn tất | Đối soát từng cửa sổ, từng lần cập nhật và khi phát lại |

Điểm khác lớn là **thời điểm được phép kết luận một nhóm đã đầy đủ**. Với batch, có thể kết thúc sau khi đọc xong tập dữ liệu đã chốt. Với dòng liên tục, một khoảng thời gian đã qua vẫn có thể nhận sự kiện mang `eventTime` thuộc khoảng đó.

## 4. Java 17: từ tổng hợp trên tập hữu hạn đến cập nhật tăng dần

Đoạn chương trình sau dùng cùng một danh sách sự kiện giả lập để minh họa hai cách tính. Phần **batch** dùng Java Collections và Stream API (`groupingBy`, `reducing`). Phần **cập nhật tăng dần** mô phỏng vòng lặp xử lý từng sự kiện khi đến bằng `Map.merge` và `Set` chống lặp.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class FiniteVsContinuousDemo {
    record PaidEvent(String id, Instant eventTime, BigDecimal amountVnd) {}

    static PaidEvent event(String id, String timeUtc, String amount) {
        return new PaidEvent(id, Instant.parse(timeUtc), new BigDecimal(amount));
    }

    static Instant windowStart(Instant eventTime) {
        long windowMs = Duration.ofMinutes(5).toMillis();
        long startMs = Math.floorDiv(eventTime.toEpochMilli(), windowMs)
                       * windowMs;
        return Instant.ofEpochMilli(startMs);
    }

    public static void main(String[] args) {
        // Năm lần nhận, trong đó E2 bị nhận trùng; E4 đến sai thứ tự thời gian.
        List<PaidEvent> arrivals = List.of(
            event("E1", "2026-11-28T03:01:00Z", "100000"),
            event("E2", "2026-11-28T03:04:00Z", "200000"),
            event("E3", "2026-11-28T03:06:00Z", "300000"),
            event("E4", "2026-11-28T03:03:00Z", "50000"),
            event("E2", "2026-11-28T03:04:00Z", "200000")
        );

        // A. BATCH: chốt danh sách đầu vào, khử trùng theo eventId rồi tổng hợp.
        Map<String, PaidEvent> unique = new LinkedHashMap<>();
        arrivals.forEach(e -> unique.putIfAbsent(e.id(), e));

        Map<Instant, BigDecimal> batchTotals = unique.values().stream()
            .collect(Collectors.groupingBy(
                e -> windowStart(e.eventTime()),
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, PaidEvent::amountVnd, BigDecimal::add
                )
            ));

        // B. MÔ PHỎNG STREAMING: cập nhật mỗi khi có một event mới.
        Set<String> seenIds = new HashSet<>();
        Map<Instant, BigDecimal> runningTotals = new TreeMap<>();
        for (PaidEvent e : arrivals) {
            if (!seenIds.add(e.id())) {
                continue; // eventId đã xử lý; không tính doanh thu lần hai
            }
            Instant start = windowStart(e.eventTime());
            runningTotals.merge(start, e.amountVnd(), BigDecimal::add);
            // Thực tế: phát kết quả mới và checkpoint trạng thái theo chính sách.
        }

        DateTimeFormatter formatter = DateTimeFormatter
            .ofPattern("yyyy-MM-dd HH:mm")
            .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

        for (var entry : runningTotals.entrySet()) {
            System.out.printf("%s | %s VND%n",
                formatter.format(entry.getKey()),
                entry.getValue().toPlainString());
        }
        System.out.println("Số lần nhận: " + arrivals.size());
        System.out.println("Số sự kiện duy nhất: " + seenIds.size());
        System.out.println("Batch và cập nhật tăng dần khớp: "
            + batchTotals.equals(runningTotals));
    }
}
```

Kết quả dự kiến:

```text
2026-11-28 10:00 | 350000 VND
2026-11-28 10:05 | 300000 VND
Số lần nhận: 5
Số sự kiện duy nhất: 4
Batch và cập nhật tăng dần khớp: true
```

**Điểm cần hiểu về ví dụ:** `arrivals` là danh sách hữu hạn dùng để **giả lập** những lần nhận sự kiện. Vòng `for` giúp quan sát cách cập nhật trạng thái trên mỗi sự kiện; nó **không tự trở thành một hệ thống streaming chạy liên tục**. Trong hệ thực tế, nguồn có thể là message broker; trạng thái cần được lưu bền vững, có checkpoint, giới hạn bộ nhớ và được khôi phục sau sự cố. `Set` chứa `eventId` cũng không thể tăng vô hạn; cần chính sách lưu vết và thời hạn chống trùng tương ứng với cam kết phát lại.

Ví dụ giả định một `eventId` trùng là cùng một sự kiện. Nếu cùng ID nhưng payload khác nhau, hệ thống thực tế nên phát hiện **xung đột dữ liệu** để điều tra hoặc cách ly, thay vì âm thầm chấp nhận bản ghi đầu tiên. Trạng thái giao dịch, hoàn tiền và thay đổi sau thanh toán cũng đòi hỏi quy tắc nghiệp vụ rõ ràng trước khi cộng doanh thu.

### Java Stream API có phải streaming dữ liệu liên tục?

Không. Từ `Stream` trong `java.util.stream.Stream` chỉ **abstraction cho chuỗi thao tác trên phần tử** như `filter`, `map` và `reduce`; nó không tự cung cấp broker, checkpoint, watermark hay kết quả cập nhật theo sự kiện. Ví dụ:

```java
List<Integer> numbers = List.of(2, 4, 6, 8);
int sum = numbers.stream().mapToInt(Integer::intValue).sum(); // 20
```

Java Stream cũng có thể tạo chuỗi có khả năng không kết thúc, ví dụ `Stream.iterate(0, n -> n + 1)`. Tuy nhiên, gọi một phép toán terminal như `collect()` trên chuỗi đó mà không giới hạn có thể chạy mãi và tiêu tốn tài nguyên. Dùng `.limit(5).toList()` sẽ thu một **phần hữu hạn**. Đây vẫn không phải một hệ xử lý sự kiện phân tán. `parallelStream()` chỉ tổ chức xử lý song song trong JVM, không thay thế việc phân vùng, phục hồi và điều tiết tải của nền tảng streaming.

## 5. Ba loại thời gian quyết định ý nghĩa của kết quả

Khi xử lý các sự kiện đến liên tục, cần phân biệt:

| Loại thời gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện thực sự xảy ra theo nghiệp vụ | Khách thanh toán lúc 10:03 |
| **Ingestion time** | Thời điểm hệ thống tiếp nhận sự kiện | Broker nhận lúc 10:06 |
| **Processing time** | Thời điểm chương trình thực thi xử lý sự kiện | Worker xử lý lúc 10:08 |

Nếu cần doanh thu **theo thời điểm thanh toán**, hãy đặt cửa sổ theo `eventTime`, không theo lúc worker xử lý. Nếu cần đo tải của hạ tầng nhận message, `ingestionTime` hoặc `processingTime` lại có thể là trục thời gian phù hợp.

Sự kiện có thể **đến sai thứ tự** vì mất kết nối, retry, đồng bộ offline, thời gian truyền hoặc độ trễ từ nguồn. Một sự kiện xảy ra lúc 10:03 có thể đến lúc 10:09, sau khi hệ thống đã thấy sự kiện xảy ra lúc 10:07. Vì vậy, quy tắc “đã thấy sự kiện 10:07 thì mọi sự kiện trước 10:07 đều đầy đủ” thường **không an toàn**.

### Cửa sổ thời gian (window)

Một dòng dữ liệu không có điểm kết thúc chung, nhưng có thể chia thành những **phần hữu hạn theo thời gian** để tổng hợp:

| Loại cửa sổ | Cách chia | Tình huống phù hợp |
| --- | --- | --- |
| **Tumbling** | Các khoảng liên tiếp không chồng nhau: `[10:00, 10:05)`, `[10:05, 10:10)` | Doanh thu từng 5 phút |
| **Sliding/hopping** | Các khoảng có thể chồng nhau, như 10 phút tính lại mỗi 1 phút | Theo dõi mức tải của 10 phút gần nhất |
| **Session** | Gom chuỗi sự kiện gần nhau, ngắt phiên khi không có hoạt động quá một ngưỡng | Nhóm hoạt động của người dùng theo phiên |

```mermaid
flowchart LR
    A["10:00"] --> B["10:05"] --> C["10:10"] --> D["10:15"]
    E["Cửa sổ 1: 10:00–10:05"] --- B
    F["Cửa sổ 2: 10:05–10:10"] --- C
    G["Cửa sổ 3: 10:10–10:15"] --- D
```

Khoảng cửa sổ thường dùng ký hiệu **`[start, end)`** để mỗi sự kiện nằm trong đúng một cửa sổ tumbling. Đối với sliding window, một sự kiện **có thể tham gia nhiều cửa sổ theo thiết kế**; không được dùng quy tắc “mỗi sự kiện chỉ vào một cửa sổ” cho mọi loại cửa sổ.

### Watermark và sự kiện đến muộn

**Watermark** biểu diễn tiến độ thời gian sự kiện mà engine tin là đã xử lý đủ đến một mức nào đó, theo chính sách và giả định cụ thể. Ví dụ, chính sách đơn giản có thể ước lượng watermark bằng `eventTime` lớn nhất đã thấy trừ **2 phút**; nếu lớn nhất là 10:08 thì watermark xấp xỉ 10:06. Khi watermark đi qua thời điểm cuối `[10:00, 10:05)`, engine có thể tiến hành chốt một kết quả cho cửa sổ này theo quy tắc được cấu hình.

Đây **không phải bằng chứng tuyệt đối rằng không còn sự kiện cũ**. Khi một sự kiện mang `eventTime = 10:03` đến sau watermark, hệ thống phải có chính sách rõ ràng, chẳng hạn:

1. **Bỏ qua hoặc cách ly sự kiện quá muộn:** đơn giản nhưng có thể làm thiếu kết quả; phải theo dõi số lượng và chấp nhận bằng nghiệp vụ.
2. **Cho phép đến muộn trong một thời hạn:** giữ cửa sổ lâu hơn và phát bản cập nhật mới khi có sự kiện hợp lệ đến muộn.
3. **Tính bù/đối soát lại:** ghi kết quả tạm thời, sau đó dùng batch từ dữ liệu gốc để sửa bảng đã công bố nếu cần.

Watermark thực tế phụ thuộc engine, phân vùng và nguồn dữ liệu; phân vùng ngừng phát sự kiện cũng có thể ảnh hưởng tiến độ watermark. Các con số “trễ 2 phút” hoặc “giữ thêm 10 phút” chỉ là **ví dụ chính sách**, phải được chọn từ hành vi nguồn và yêu cầu độ đúng của sản phẩm.

## 6. Trạng thái là chìa khóa của phép tổng hợp liên tục

Trong batch, phép `groupingBy` có thể tạo toàn bộ nhóm trong một lần duyệt. Trong streaming, để cập nhật doanh thu cho `(cửa_sổ, nhóm_khách)`, engine phải **nhớ tổng trước đó**. Đó là *state*.

Các dạng trạng thái thường gặp:

- **Aggregation state:** tổng, số lượng, min/max, cấu trúc tính thống kê theo khóa và cửa sổ.
- **Deduplication state:** tập ID hoặc khóa đã xử lý để ngăn việc cộng lại khi nguồn gửi trùng.
- **Join state:** sự kiện của hai phía đang chờ bản ghi tương ứng hoặc dữ liệu tham chiếu đã cache.
- **Progress/checkpoint state:** offset, vị trí tiêu thụ và snapshot đủ để khôi phục sau khi tiến trình lỗi.

Giả sử mỗi phút có hàng nghìn khách hàng mới. Nếu lưu trạng thái cho **mọi khóa và mọi cửa sổ mãi mãi**, bộ nhớ/dung lượng sẽ tăng vô hạn. Bởi vậy, mỗi trạng thái phải có vòng đời: được tạo khi cần, cập nhật, checkpoint, đóng cửa sổ theo watermark/chính sách đến muộn và **dọn dẹp khi hết thời hạn giữ**. TTL cho deduplication phải đủ dài so với khả năng phát lại; TTL quá ngắn có thể khiến sự kiện cũ bị cộng lại.

### Join với dữ liệu liên tục phức tạp hơn join một lô

Batch có thể join `orders` với snapshot `customers` theo `customerId`. Trong streaming, cần quyết định:

- Join sự kiện đơn hàng với **bảng tra cứu hiện tại** hay phiên bản bảng khách **tại thời điểm đơn phát sinh**? Nếu phân khúc khách thay đổi, hai lựa chọn cho kết quả lịch sử khác nhau.
- Nếu join **hai dòng sự kiện**, hai phía có thể đến không cùng lúc. Phải có điều kiện thời gian, ví dụ chỉ ghép các sự kiện cách nhau không quá 10 phút, cùng quy tắc xử lý bản ghi không tìm thấy.
- Nếu join tạo nhiều kết quả cho một khóa, phép tổng doanh thu phía sau có thể bị **nhân đôi**. Cần định nghĩa tính duy nhất và quan hệ một–một, một–nhiều trước khi tổng hợp.

Những quyết định này tác động trực tiếp đến độ đúng, kích thước trạng thái và thời điểm có thể công bố kết quả.

## 7. Điều tiết tải: hệ thống làm gì khi dữ liệu đến nhanh hơn tốc độ xử lý?

Với batch, có thể ước lượng kích thước lô và lên kế hoạch tài nguyên. Với nguồn liên tục, có những khoảng tải tăng đột biến. Nếu hệ nhận **10.000 sự kiện/giây** nhưng chỉ xử lý được **7.000 sự kiện/giây** trong một khoảng, phần tồn đọng sẽ tăng khoảng **3.000 sự kiện/giây** trong khoảng đó, nếu không có mất, hủy hay thay đổi tải. Hàng đợi tăng mãi sẽ gây trễ hoặc hết bộ nhớ.

**Backpressure (điều tiết tải)** là cơ chế để phần xử lý phía sau báo hoặc áp đặt giới hạn tốc độ cho phần phía trước, tránh đẩy dữ liệu nhanh hơn khả năng nhận. Tùy hạ tầng, có thể phối hợp:

- **Giới hạn số phần tử đang chờ và số tác vụ đồng thời**, thay vì dùng hàng đợi trong RAM không giới hạn.
- **Tạm ngừng/giảm tốc độ đọc** broker khi consumer xử lý chậm; theo dõi độ trễ đọc và mức tồn đọng (lag).
- **Đệm trên hệ có lưu bền vững**, cho phép xử lý sau khi tải giảm, với giới hạn dung lượng và chính sách lưu giữ rõ ràng.
- **Mở rộng số worker/phân vùng** khi tải kéo dài, đồng thời xét giới hạn của nơi ghi và tính phân bố của khóa.
- **Giới hạn hoặc loại bớt có chủ đích** đối với loại dữ liệu cho phép mất mát; giao dịch tài chính thường không được xử lý theo cách âm thầm bỏ sự kiện.

Chọn kích thước buffer và số worker theo chỉ số đo thực tế: throughput, hàng đợi, độ trễ từ event đến kết quả, CPU/bộ nhớ, tốc độ ghi đích và số lần retry. **Tăng buffer chỉ trì hoãn hậu quả** nếu tốc độ đến lớn hơn tốc độ xử lý trong thời gian dài.

## 8. Lỗi, phát lại và kết quả đáng tin

Dòng liên tục chạy lâu có thể gặp lỗi parse, sự kiện trùng, mạng ngắt, worker khởi động lại hoặc ghi dữ liệu đích thất bại. Phải xác định nơi ghi tiến độ để hệ thống biết **nhận lại từ đâu**.

| Cơ chế hoặc tình huống | Tác động đến kết quả | Cách ứng xử cần thiết |
| --- | --- | --- |
| Retry cùng một sự kiện | Có thể cộng doanh thu hai lần | Khóa `eventId`, thao tác ghi idempotent, hoặc cơ chế giao dịch phù hợp |
| Crash sau khi ghi kết quả nhưng trước khi commit offset | Sự kiện có thể được phát lại khi khôi phục | Đảm bảo phát lại không nhân đôi hoặc phối hợp commit nguồn–đích |
| Crash trước khi checkpoint state | Một phần cập nhật trong RAM có thể bị mất | Khôi phục state từ checkpoint và phát lại phần chưa được ghi nhận |
| Dữ liệu sai schema hoặc không hợp lệ | Chặn pipeline hoặc làm sai số liệu | Kiểm tra, ghi lý do lỗi, cách ly bản ghi và có quy trình xử lý lại |
| Event đến muộn sau khi đã công bố kết quả | Dashboard cũ so với dữ liệu đầy đủ | Bản cập nhật/upsert, chấp nhận trễ hoặc đối soát bù |

Các mức bảo đảm thường gặp là **at-most-once** (có thể mất dữ liệu nhưng không lặp lại theo cơ chế chuyển giao), **at-least-once** (có thể nhận lại, phải chống trùng ở mức kết quả) và **exactly-once effects** (kết quả bên ngoài được ghi đúng một lần về mặt hiệu ứng, khi nguồn, state và sink phối hợp phù hợp). Không thể suy ra “exactly once” chỉ từ một vòng lặp Java hoặc từ việc gọi hàm xử lý đúng một lần trong trường hợp bình thường.

Đối với kết quả tổng hợp, nên thiết kế một khóa kết quả như `(windowStart, customerGroup, metricVersion)` và **upsert** khi tính lại, thay vì luôn `INSERT` thêm một hàng mới. Với cửa sổ cho phép cập nhật, nơi tiêu thụ cũng phải biết cách thay thế giá trị cũ hoặc xử lý bản ghi điều chỉnh.

## 9. Phân tán giúp mở rộng nhưng làm tăng yêu cầu phối hợp

Khi dữ liệu vượt khả năng một máy, hệ thống có thể chia nguồn thành các **partition** và phân phối tác vụ cho nhiều worker. Thao tác độc lập như parse/filter/map có thể chia khá dễ; phép **groupBy/join** thường phải đưa các bản ghi cùng khóa về cùng nơi hoặc phối hợp state giữa các máy.

```mermaid
flowchart LR
    I["Dòng sự kiện"] --> P["Chia partition theo khóa"]
    P --> A["Worker A: khóa nhóm 1"]
    P --> B["Worker B: khóa nhóm 2"]
    P --> C["Worker C: khóa nhóm 3"]
    A --> S["Bảng tổng hợp / nơi phục vụ"]
    B --> S
    C --> S
```

Nếu chia partition ngẫu nhiên, một khách hàng có thể nằm trên nhiều worker, khiến phép tổng phải thêm giai đoạn kết hợp. Nếu chia theo `customerId`, ta có thể gom các sự kiện cùng khách về một worker nhưng cần tránh **khóa quá nóng** khi một khách phát sinh phần lớn dữ liệu. Hệ thống cũng phải kiểm soát thứ tự trong từng partition, cân bằng lại khi worker thay đổi, checkpoint và khôi phục state đúng với vị trí đọc.

`parallelStream()` của Java **không** quản lý các việc này. Nó là công cụ song song hóa thao tác trong một JVM; pipeline phân tán cần cơ chế riêng cho truyền dữ liệu, chịu lỗi và phối hợp nguồn–đích.

## 10. Chọn thiết kế theo yêu cầu nghiệp vụ

Trước khi xây dựng pipeline, hãy trả lời những câu hỏi dưới đây:

| Câu hỏi | Ví dụ câu trả lời | Tác động thiết kế |
| --- | --- | --- |
| Kết quả cần nhanh đến đâu? | Dashboard trễ dưới 1 phút | Ưu tiên streaming/micro-batch, đo độ trễ thực tế |
| Có thể sửa kết quả sau khi công bố không? | Được cập nhật trong 24 giờ | Giữ state đủ lâu, cho phép late event và upsert |
| Dữ liệu gốc có thể phát lại không? | Broker giữ sự kiện trong 7 ngày | Chọn checkpoint và chiến lược phục hồi/phát lại phù hợp |
| Định nghĩa “đúng thời gian” là gì? | Tính theo `eventTime` giờ Việt Nam | Chuẩn hóa timestamp, dùng window theo event time |
| Được phép mất hoặc trùng sự kiện không? | Không được nhân đôi doanh thu | Deduplication/idempotency, đối soát với nguồn |
| Khối lượng dữ liệu và khóa phân bố thế nào? | Hàng triệu event, nhiều khách, có khóa nóng | Phân vùng, lựa chọn state backend và cách scale |
| Có bảng tham chiếu thay đổi theo thời gian không? | Nhóm khách cập nhật hàng ngày | Quy định join snapshot hay join theo phiên bản lịch sử |

Một phương án hợp lý cho báo cáo cuối ngày là **batch trên tập đã chốt** và đối chiếu tổng với dữ liệu nguồn. Một phương án cho dashboard gần thời gian thực là **streaming theo event time**, lưu state theo cửa sổ, phát kết quả tạm thời và có lịch đối soát batch nếu cần. Nhiều hệ thống dùng **cả hai**: streaming cho sự kịp thời, batch để kiểm chứng và tái tính dữ liệu lịch sử.

## 11. Kiểm chứng khi đầu vào chưa kết thúc

Với tập hữu hạn, có thể kiểm tra các bất biến sau khi toàn bộ lô hoàn thành: số dòng nhận = số dòng hợp lệ + số dòng cách ly; tổng các nhóm = tổng sự kiện đủ điều kiện; chạy lại cùng đầu vào cho cùng kết quả.

Với nguồn liên tục, việc kiểm tra phải gắn với **mốc tiến độ, cửa sổ và phiên bản kết quả**:

| Phạm vi kiểm chứng | Câu hỏi cần trả lời |
| --- | --- |
| Nguồn / offset đã nhận | Đã nhận tới vị trí nào? Có khoảng trống, lỗi đọc hoặc sự kiện bị phát lại không? |
| Chuẩn hóa và lọc | Bao nhiêu sự kiện hợp lệ, cách ly, bỏ theo quy tắc nghiệp vụ? |
| Deduplication | Bao nhiêu lần nhận bị nhận diện là trùng? TTL chống trùng có phù hợp không? |
| Cửa sổ | Cửa sổ nào là tạm tính, cửa sổ nào đã chốt theo watermark/chính sách? |
| Trạng thái | Checkpoint mới nhất khi nào? Phát lại sau crash có làm sai tổng không? |
| Đầu ra | Kết quả đã được upsert đến phiên bản nào? Dashboard hiển thị “cập nhật đến” lúc nào? |

Trở lại ví dụ Java: **5 lượt nhận**, **4 sự kiện duy nhất**, **1 lượt trùng**, **2 cửa sổ**, tổng tiền **650.000 VND**. Kết quả batch và cập nhật tăng dần khớp vì đã áp dụng cùng quy tắc `eventId`, `eventTime` và cửa sổ. Trong hệ thống thật, hãy dùng một khoảng dữ liệu hữu hạn đã lưu làm bộ đối soát cho kết quả streaming; khi khác biệt, kiểm tra chính sách cửa sổ, dữ liệu đến muộn, phát lại, join và phiên bản quy tắc nghiệp vụ trước khi kết luận thuật toán tổng sai.

Các bài kiểm tra hữu ích còn gồm: sự kiện ở **đúng biên cửa sổ** (10:05 phải vào cửa sổ sau), sự kiện đến sai thứ tự, sự kiện trùng, sự kiện đến rất muộn, bản ghi không hợp lệ, restart sau một phần ghi đích, và tải tăng đột biến. Kiểm thử nên kiểm tra **kết quả cuối và các lần cập nhật trung gian**, không chỉ việc chương trình chạy không báo lỗi.

## 12. Tự luyện tập

**Tình huống A.** Mỗi sáng hệ thống tải một file chứa toàn bộ đơn hàng đã chốt của ngày trước, tính tổng theo khu vực và ghi bảng kết quả. Đây là dữ liệu hữu hạn hay liên tục? Nếu file rất lớn và phải chia thành nhiều worker, bản chất hữu hạn có thay đổi không?

**Tình huống B.** Thiết bị gửi nhiệt độ bất cứ khi nào có số đo mới. Dashboard hiển thị trung bình từng 10 phút, kể cả lúc mạng mất và dữ liệu gửi bù sau 20 phút. Hãy chọn thời gian tính cửa sổ, chính sách cho dữ liệu muộn và thông tin cần hiển thị để người xem biết số nào còn tạm tính.

**Tình huống C.** Worker đã ghi tổng doanh thu vào database nhưng bị crash trước khi xác nhận offset của broker. Khi chạy lại, cùng sự kiện được nhận lần nữa. Hãy giải thích vì sao `SUM` bằng phép cộng bình thường có thể sai và nêu một cách thiết kế để tránh cộng hai lần.

**Gợi ý đối chiếu:** A là tập hữu hạn dù chạy phân tán; B là nguồn liên tục, nên xét `eventTime`, watermark và thời hạn cho phép đến muộn; C đòi hỏi cách ghi idempotent, chống trùng hoặc phối hợp giao dịch nguồn–state–sink.

### Ghi nhớ

- **Hữu hạn** nghĩa là có ranh giới đầu vào cho công việc đang xét; **liên tục** nghĩa là nguồn còn có thể tạo hoặc gửi thêm dữ liệu.
- **Batch và streaming** nói về cách vận hành; **phân tán** nói về nơi tính toán. Chúng có thể kết hợp linh hoạt.
- Các phép **lọc, map, join, group và aggregate** vẫn là nền tảng ở cả hai kiểu. Với dòng liên tục cần bổ sung **event time, window, watermark, state, backpressure, checkpoint và xử lý phát lại**.
- Một kết quả theo cửa sổ có thể là **tạm thời** trước khi đủ dữ liệu; thiết kế phải nói rõ thời điểm chốt và cách sửa kết quả khi có sự kiện đến muộn.
- **Java Stream API** là công cụ biến đổi dữ liệu trong Java; không tự cung cấp những bảo đảm vận hành của một hệ thống xử lý sự kiện liên tục hoặc phân tán.
