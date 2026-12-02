# Luồng dữ liệu từ đầu vào qua phép biến đổi tới kết quả

> **Định hướng · DATA_PROCESSING** — Một pipeline xử lý dữ liệu nhận dữ liệu thô, kiểm tra và chuẩn hóa, lọc và biến đổi, kết hợp các nguồn, gom nhóm và tổng hợp để tạo ra kết quả có thể sử dụng và kiểm chứng. Trong Java, có thể bắt đầu bằng **Collections** và **Stream API**, rồi mở rộng tư duy sang xử lý **batch**, **streaming** và **phân tán**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Vẽ được đường đi của một bản ghi từ nguồn đến kết quả, chỉ rõ đầu vào, đầu ra và hợp đồng dữ liệu của từng bước.
- Phân biệt **chuẩn hóa**, **kiểm tra hợp lệ**, **lọc**, **biến đổi**, **join**, **gom nhóm** và **tổng hợp**; nhận biết bước nào có thể làm mất hoặc nhân số bản ghi.
- Xây dựng pipeline nhỏ bằng Java Collections và Stream API, đối chiếu kết quả với dữ liệu nguồn.
- Nhận ra các vấn đề phát sinh khi chuyển từ xử lý batch sang streaming/phân tán: trạng thái, cửa sổ thời gian, dữ liệu đến muộn, điều tiết tải, lỗi và chạy lại.

## 2. Một pipeline dữ liệu thực sự làm gì?

Giả sử hệ thống bán hàng cần lập **doanh thu từ đơn đã thanh toán theo ngày và khu vực khách hàng**. Đơn hàng nằm ở một nguồn; thông tin khu vực khách hàng ở nguồn khác. Dữ liệu có thể bị nhập thừa khoảng trắng, sai kiểu tiền, có đơn bị hủy và có mã khách hàng chưa tồn tại.

Kết quả mong muốn là mỗi dòng có dạng:

| Ngày | Khu vực | Số đơn đã thanh toán | Tổng doanh thu |
|---|---|---:|---:|
| 2026-11-01 | Bắc | 1 | 250000 |
| 2026-11-01 | Nam | 1 | 100000 |

Để tạo được bảng này, không thể chỉ cộng toàn bộ cột số tiền. Ta phải hiểu và thực hiện các bước theo đúng thứ tự:

```mermaid
flowchart LR
    I["Đầu vào: đơn hàng và khách hàng"] --> N["Chuẩn hóa kiểu dữ liệu, mã, thời gian"]
    N --> V{"Dữ liệu hợp lệ?"}
    V -- "Không" --> E["Ghi nhận bản ghi lỗi và lý do"]
    V -- "Có" --> F["Lọc đơn đã thanh toán"]
    F --> J["Join thông tin khu vực"]
    J --> G["Gom nhóm theo ngày, khu vực"]
    G --> A["Đếm đơn, cộng doanh thu"]
    A --> O["Xuất kết quả và kiểm chứng"]
```

**Pipeline** là chuỗi phép xử lý có quy tắc rõ ràng. Mỗi bước nhận dữ liệu theo một cấu trúc và chuyển tiếp dữ liệu theo cấu trúc khác. Một pipeline tốt cho phép trả lời hai câu hỏi: **“Kết quả này được tính như thế nào?”** và **“Bản ghi nào bị loại, vì lý do gì?”**

### Hợp đồng đầu vào và đầu ra

Trước khi viết code, cần mô tả dữ liệu tối thiểu:

| Nguồn / kết quả | Trường quan trọng | Ý nghĩa và ràng buộc |
|---|---|---|
| `orders` (dữ liệu thô) | `orderId`, `customerId`, `amountText`, `status`, `dateText` | Mỗi đơn có mã, mã khách, số tiền dạng chuỗi, trạng thái và ngày |
| `customers` | `customerId`, `region` | Tra cứu khu vực theo mã khách; mã khách phải duy nhất trong dữ liệu tham chiếu |
| `cleanOrders` | `orderId`, `customerId`, `amount`, `status`, `day` | Mã được chuẩn hóa, `amount` là `BigDecimal`, `day` là `LocalDate` |
| `report` | `day`, `region`, `orderCount`, `revenue` | Một dòng cho mỗi cặp `(day, region)`; doanh thu chỉ gồm đơn `PAID` hợp lệ |

Quy tắc tính tổng phải được phát biểu chính xác: **doanh thu = tổng số tiền của các đơn đã thanh toán, hợp lệ, có thể gắn với một khu vực khách hàng**, trong phạm vi dữ liệu đầu vào đã chọn. Nếu nghiệp vụ muốn tính cả đơn thiếu khu vực, hợp đồng đầu ra phải nêu thêm nhóm `UNKNOWN` hoặc chính sách xử lý khác.

## 3. Ý nghĩa của từng bước

| Bước | Ví dụ | Tác động đến số bản ghi | Điều cần kiểm soát |
|---|---|---|---|
| **Đọc (ingest)** | Đọc CSV, API, database hoặc message | Thường giữ số bản ghi; có thể đọc trùng | Điểm bắt đầu, phiên bản dữ liệu, nguồn và thời điểm đọc |
| **Chuẩn hóa (normalize)** | `" c01 "` → `"C01"`, chuỗi ngày → `LocalDate` | Thường 1 → 1 nếu thành công | Quy tắc viết hoa, múi giờ, định dạng số và ngày |
| **Kiểm tra (validate)** | Loại số tiền `"abc"` hoặc số tiền không dương | Có thể giảm | Không làm mất dấu bản ghi lỗi và nguyên nhân |
| **Lọc (filter)** | Chỉ giữ `status == PAID` | Giảm hoặc giữ nguyên | Tiêu chí nghiệp vụ cần nhất quán |
| **Biến đổi (map)** | Tạo đối tượng đơn hàng sạch; tính trường mới | Thường 1 → 1 | Kiểu dữ liệu và tính đúng của phép tính |
| **Join** | Ghép đơn hàng với khu vực theo `customerId` | Có thể giảm, giữ hoặc tăng | Kiểu join, khóa trùng, khóa không khớp |
| **Gom nhóm (group)** | Nhóm theo `(day, region)` | Nhiều dòng → các nhóm | Định nghĩa khóa nhóm, giá trị `null` |
| **Tổng hợp (aggregate)** | `COUNT`, `SUM` | Một kết quả mỗi nhóm | Đếm bản ghi nào, độ chính xác của số tiền |
| **Xuất (sink)** | Bảng báo cáo, file hoặc database | Phụ thuộc kiểu đầu ra | Ghi trùng, ghi thiếu, tái chạy, kiểm chứng |

Trong thực tế, các bước có thể được kết hợp để tối ưu hiệu năng. Tuy nhiên, khi mới thiết kế, hãy giữ ranh giới logic rõ ràng để dễ kiểm thử và giải thích kết quả.

### Chú ý đến phép join

Với **inner join**, một đơn có `customerId` không tồn tại trong bảng khách hàng sẽ biến mất khỏi kết quả. Với **left join**, đơn có thể được giữ lại với khu vực chưa xác định. Nếu bảng khách hàng chứa hai dòng cho cùng một mã, join một-nhiều có thể **nhân đôi số tiền** khi cộng doanh thu. Vì thế, phải quyết định trước: dữ liệu tham chiếu có duy nhất theo khóa không, xử lý khóa thiếu ra sao và số bản ghi sau join có hợp lý không.

## 4. Thực hành: Java Collections và Stream API

Ví dụ dưới đây chạy bằng **Java 17+**. Dữ liệu đặt trong `List`/`Map` để tập trung vào luồng xử lý; khi dùng database, file hoặc hệ thống sự kiện, các phép biến đổi vẫn cần có cùng ý nghĩa nghiệp vụ.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class DataFlowDemo {
    record RawOrder(String orderId, String customerId,
                    String amountText, String status, String dateText) {}

    record Order(String orderId, String customerId,
                 BigDecimal amount, String status, LocalDate day) {}

    record EnrichedOrder(LocalDate day, String region, BigDecimal amount) {}
    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    static Optional<Order> normalizeAndValidate(RawOrder raw) {
        if (raw == null || raw.orderId() == null || raw.customerId() == null
                || raw.amountText() == null || raw.status() == null
                || raw.dateText() == null) {
            return Optional.empty();
        }

        String id = raw.orderId().strip().toUpperCase(Locale.ROOT);
        String customerId = raw.customerId().strip().toUpperCase(Locale.ROOT);
        String status = raw.status().strip().toUpperCase(Locale.ROOT);
        if (id.isBlank() || customerId.isBlank() || status.isBlank()) {
            return Optional.empty();
        }

        try {
            BigDecimal amount = new BigDecimal(raw.amountText().strip());
            LocalDate day = LocalDate.parse(raw.dateText().strip());
            if (amount.signum() <= 0) return Optional.empty();
            return Optional.of(new Order(id, customerId, amount, status, day));
        } catch (NumberFormatException | DateTimeParseException ex) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        List<RawOrder> raw = List.of(
            new RawOrder(" O-101 ", " c01 ", "250000", " paid ", "2026-11-01"),
            new RawOrder("O-102", "c02", "100000", "PAID", "2026-11-01"),
            new RawOrder("O-103", "c01", "99000", "CANCELLED", "2026-11-01"),
            new RawOrder("O-104", "c03", "abc", "PAID", "2026-11-01"),
            new RawOrder("O-105", "c99", "50000", "PAID", "2026-11-01")
        );
        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );

        // 1. Chuẩn hóa + kiểm tra hợp lệ. Optional.empty() là bản ghi bị loại.
        List<Order> clean = raw.stream()
            .map(DataFlowDemo::normalizeAndValidate)
            .flatMap(Optional::stream)
            .toList();

        // 2. Lọc đơn đã thanh toán.
        List<Order> paid = clean.stream()
            .filter(o -> "PAID".equals(o.status()))
            .toList();

        // 3. Inner join bằng khóa customerId.
        List<EnrichedOrder> enriched = paid.stream()
            .flatMap(o -> Optional.ofNullable(regionByCustomer.get(o.customerId()))
                .map(region -> new EnrichedOrder(o.day(), region, o.amount()))
                .stream())
            .toList();

        // 4. Gom nhóm theo ngày + khu vực và tổng hợp đếm đơn, doanh thu.
        Map<GroupKey, Totals> report = enriched.stream().collect(
            Collectors.groupingBy(
                o -> new GroupKey(o.day(), o.region()),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    o -> new Totals(1L, o.amount()),
                    (a, b) -> new Totals(
                        a.count() + b.count(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        // 5. In thông tin đối soát và kết quả theo thứ tự ổn định.
        System.out.printf("raw=%d clean=%d paid=%d joined=%d groups=%d%n",
            raw.size(), clean.size(), paid.size(), enriched.size(), report.size());
        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) -> e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf("%s | %s | %d | %s%n",
                e.getKey().day(), e.getKey().region(),
                e.getValue().count(), e.getValue().revenue().toPlainString()));
    }
}
```

Kết quả dự kiến:

```text
raw=5 clean=4 paid=3 joined=2 groups=2
2026-11-01 | Bắc | 1 | 250000
2026-11-01 | Nam | 1 | 100000
```

**Đọc kết quả theo từng tầng:**

1. `raw=5`: có năm đơn đầu vào.
2. `clean=4`: `O-104` có `amountText="abc"`, không thể chuyển thành `BigDecimal` nên bị loại ở bước kiểm tra.
3. `paid=3`: `O-103` có trạng thái `CANCELLED`, không thuộc doanh thu đã thanh toán.
4. `joined=2`: `O-105` tham chiếu `C99`, không có trong `regionByCustomer`, nên không xuất hiện sau inner join.
5. `groups=2`: hai đơn hợp lệ thuộc hai khu vực khác nhau, tạo hai nhóm báo cáo.

Ta có thể đối soát theo số lượng: **5 đầu vào = 1 sai định dạng + 1 không đạt bộ lọc + 1 thiếu khóa join + 2 được tổng hợp**. Đây là một phép kiểm tra cơ bản nhưng rất có ích khi phân tích kết quả bất ngờ.

> **Giới hạn cố ý của ví dụ:** `Optional.empty()` giúp ví dụ ngắn gọn nhưng làm mất **lý do lỗi**. Hệ thống thật cần lưu bản ghi bị loại cùng mã lỗi (`INVALID_AMOUNT`, `MISSING_CUSTOMER`, …), số lượng theo từng nguyên nhân và khả năng xử lý lại. Ví dụ cũng giả định `orderId` không trùng; khi có bản ghi lặp hoặc cập nhật, cần bổ sung chính sách khử trùng/chọn phiên bản trước khi tổng hợp.

### Vì sao dùng những API này?

- `List` lưu tập bản ghi ở từng chặng; `Map` cung cấp phép tra cứu khách hàng theo khóa.
- `stream().map(...)` biến đổi từng phần tử; `filter(...)` quyết định giữ phần tử nào; `flatMap(Optional::stream)` chỉ giữ kết quả có giá trị.
- `groupingBy(...)` định nghĩa khóa nhóm; `reducing(...)` kết hợp hai đại lượng `count` và `revenue` trong cùng một phép tổng hợp.
- `BigDecimal` giữ phép cộng tiền chính xác theo hệ thập phân; không dùng `double` cho số tiền cần đối soát.
- `toList()` tạo danh sách kết quả không thể sửa trực tiếp trong Java 17. Mỗi chặng ở đây là một lần duyệt riêng để dễ kiểm tra; một pipeline sản xuất có thể kết hợp các chặng khi đã xác nhận đúng logic.

**Lưu ý:** Stream API của Java mô tả thao tác trên dữ liệu trong một tiến trình. Từ khóa `stream()` **không có nghĩa** là hệ thống đang xử lý dòng sự kiện liên tục như Kafka Streams hoặc Flink.

## 5. Từ ví dụ trong bộ nhớ đến các kiểu xử lý dữ liệu

Cùng một công thức tính doanh thu có thể vận hành dưới ba mô hình:

| Khía cạnh | Batch | Streaming | Xử lý phân tán |
|---|---|---|---|
| **Cách nhận dữ liệu** | Tập hữu hạn, chẳng hạn file đơn hàng cuối ngày | Sự kiện đến liên tục trong ngày | Dữ liệu được chia qua nhiều máy hoặc phân vùng; có thể là batch hay streaming |
| **Thời điểm xuất kết quả** | Khi tác vụ hoàn tất | Liên tục hoặc theo cửa sổ | Phụ thuộc loại tác vụ và cơ chế phối hợp giữa các nút |
| **Trạng thái cần giữ** | Có thể là danh sách/nhóm trong bộ nhớ của tác vụ | Tổng lũy kế, khóa nhóm, cửa sổ chưa đóng | Trạng thái chia theo khóa, cần checkpoint/khôi phục nếu có trạng thái lâu dài |
| **Khó khăn nổi bật** | Dữ liệu lớn, tái chạy, thời gian hoàn thành | Dữ liệu đến trễ, đến sai thứ tự, điều tiết tải | Truyền dữ liệu qua mạng, lỗi máy, phân phối khóa không đều, tính nhất quán |

**Batch**: Cuối ngày, đọc tất cả đơn có ngày giao dịch `2026-11-01`, tính một báo cáo và lưu kết quả. Nếu nguồn có thể thay đổi, cần xác định lần chạy sử dụng ảnh chụp dữ liệu nào.

**Streaming**: Mỗi khi một đơn chuyển sang `PAID`, cập nhật tổng doanh thu. Phải quyết định điều gì xảy ra nếu sự kiện đến hai lần, bị hủy sau khi thanh toán, đến trễ hoặc thay đổi khu vực khách hàng.

**Phân tán**: Khi dữ liệu vượt khả năng một máy, hệ thống có thể chia sự kiện theo khóa `(day, region)` để tổng hợp ở nhiều nút, rồi hợp nhất kết quả. Đổi lại, phải quan tâm đến trao đổi dữ liệu giữa các máy (*shuffle*), cân bằng phân vùng, trạng thái và khôi phục lỗi. **Phân tán là cách triển khai; nó không đối lập với batch hay streaming.**

### Trạng thái và cửa sổ thời gian trong streaming

Nếu luồng sự kiện không kết thúc, không thể đợi “toàn bộ dữ liệu” rồi mới `groupBy` như một danh sách hữu hạn. Hệ thống thường giữ **state** cho từng khóa và **window** cho khoảng thời gian tính toán:

```text
Sự kiện PAID ──> xác định khóa (khu vực) và thời gian sự kiện
            └─> gán vào cửa sổ [10:00, 10:05)
                └─> cập nhật {số đơn, tổng tiền}
                    └─> phát kết quả khi cửa sổ đạt điều kiện công bố
```

- **Event time** là thời điểm sự kiện thực sự xảy ra trong nghiệp vụ; **processing time** là lúc hệ thống tiếp nhận/xử lý sự kiện. Hai thời điểm có thể khác nhau.
- **Tumbling window** chia thời gian thành các đoạn không chồng lấn, ví dụ mỗi năm phút. **Sliding window** cho phép cửa sổ chồng lấn, ví dụ độ dài mười phút, trượt mỗi phút.
- **Watermark** biểu thị tiến độ thời gian sự kiện mà hệ thống cho rằng đã đi qua. Sự kiện đến sau watermark/cửa sổ có thể bị loại, được cập nhật bù hoặc tạo bản sửa tùy chính sách.
- State theo khóa/cửa sổ cần thời hạn lưu (TTL), checkpoint hoặc cơ chế khôi phục để tránh mất tổng hoặc tăng bộ nhớ vô hạn.

Nếu bài toán chỉ yêu cầu báo cáo vào cuối ngày, batch có thể đơn giản hơn. Nếu cần theo dõi doanh thu gần như tức thời, streaming phù hợp hơn nhưng đòi hỏi quy tắc cập nhật và khôi phục rõ ràng.

## 6. Những quyết định kỹ thuật làm thay đổi kết quả

### 6.1. Khóa định danh và dữ liệu trùng

Khi nguồn gửi lại cùng `orderId`, cộng tiền hai lần sẽ làm báo cáo sai. `distinct()` chỉ loại phần tử **bằng nhau theo toàn bộ giá trị**; hai phiên bản của cùng `orderId` có thể vẫn khác nhau. Cần quy định khóa nghiệp vụ, phiên bản hoặc thời gian cập nhật và cách xử lý bản ghi muộn. Với sự kiện sửa/hủy, nhiều hệ thống phải **thu hồi giá trị cũ** trước khi cộng giá trị mới.

### 6.2. Định nghĩa thời gian

Ngày trong ví dụ là `LocalDate` đã có sẵn từ nguồn. Nếu nhận timestamp (`Instant`, `OffsetDateTime`), phải thống nhất **múi giờ nghiệp vụ** khi đổi thành ngày báo cáo. Cùng một thời điểm UTC có thể nằm ở hai ngày khác nhau tại hai khu vực. Đổi múi giờ không nhất quán làm sai khóa nhóm.

### 6.3. Trạng thái và khả năng chịu lỗi

Một tác vụ có thể đọc thành công nhưng ghi kết quả thất bại; nếu chạy lại, dữ liệu đầu ra có thể bị nhân đôi. Thiết kế nên hướng đến **idempotency**: ghi lại cùng một báo cáo theo khóa `(ngày, khu vực, phiên bản xử lý)` không tạo thêm bản sao ngoài ý muốn. Trong streaming, cơ chế *at-least-once* có thể phát lại sự kiện; tuyên bố *exactly-once* chỉ có ý nghĩa khi xét đầy đủ nguồn, trạng thái và nơi ghi kết quả.

### 6.4. Điều tiết tải và bộ nhớ

Nếu nguồn đẩy nhanh hơn tốc độ xử lý, hàng đợi và state sẽ phình to. **Backpressure** giúp hệ thống phát tín hiệu giảm tốc hoặc điều tiết lượng dữ liệu đang xử lý. Cần theo dõi độ trễ, kích thước hàng đợi, số khóa đang giữ và dung lượng trạng thái. Với `List` rất lớn, giữ mọi chặng trung gian trong bộ nhớ như ví dụ sẽ không phù hợp; cần xử lý theo lô nhỏ, truy vấn đẩy xuống nguồn hoặc dùng công cụ hỗ trợ phân vùng và state.

### 6.5. Lỗi cần được phân loại

Không nên gom mọi sự cố thành “bản ghi lỗi”:

| Nhóm lỗi | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| **Dữ liệu không hợp lệ** | Tiền `"abc"`, thiếu mã đơn | Ghi lý do vào luồng lỗi, thống kê, sửa nguồn |
| **Thiếu dữ liệu tham chiếu** | `customerId=C99` không có trong bảng khách | Bổ sung tham chiếu, giữ nhóm `UNKNOWN` hoặc cách ly để xử lý lại |
| **Lỗi tạm thời** | Database timeout, mạng chập chờn | Retry có giới hạn, backoff, tránh ghi trùng |
| **Lỗi logic hoặc hợp đồng dữ liệu** | Sai khóa join, đổi schema ngoài dự kiến | Cảnh báo, dừng/điều tra, sửa phép xử lý hoặc schema |

## 7. Kiểm chứng kết quả từ đầu đến cuối

Một pipeline “chạy không lỗi” vẫn có thể xuất kết quả sai. Hãy kiểm tra bằng cả số lượng bản ghi lẫn quy tắc nghiệp vụ:

1. **Tại đầu vào:** số dòng, phạm vi thời gian, phiên bản nguồn, tỷ lệ thiếu trường và số ID trùng.
2. **Sau chuẩn hóa/kiểm tra:** số dòng hợp lệ, số dòng lỗi theo từng mã nguyên nhân; kiểm tra định dạng thời gian và giá trị tiền.
3. **Sau lọc:** mỗi dòng được giữ đều thỏa `status=PAID`; các trường hợp bị loại được thống kê.
4. **Sau join:** đếm khóa không khớp, phát hiện nhân bản do bảng tra cứu có khóa trùng; so sánh doanh thu trước/sau join để hiểu chênh lệch.
5. **Sau tổng hợp:** tổng `orderCount` của các nhóm bằng số đơn thực sự được đưa vào tổng hợp; tổng `revenue` bằng tổng tiền của đúng tập đơn ấy.
6. **Tại đầu ra:** khóa báo cáo duy nhất, thứ tự không ảnh hưởng giá trị, và chạy lại cùng đầu vào/quy tắc tạo cùng kết quả.

Với dữ liệu ví dụ: `sum(orderCount)=2`, `sum(revenue)=350000`, trong khi tổng tiền của **ba** đơn `PAID` hợp lệ trước join là `400000`. Chênh lệch `50000` đến từ `O-105` thiếu khách hàng tham chiếu; đây là dữ kiện cần giải thích, không phải sai số tính toán.

Để vận hành hệ thống, nên xuất các chỉ số như `input_count`, `invalid_count`, `filtered_count`, `unmatched_join_count`, `output_count`, `processing_latency`, `retry_count`; riêng streaming còn cần `event_lag`, `watermark_lag` và kích thước state. Gắn các chỉ số với **một lần chạy hoặc một khoảng thời gian cụ thể** để có thể đối soát.

## 8. Tự kiểm tra cách hiểu

1. Nếu bỏ bước chuẩn hóa `customerId`, đơn `" c01 "` có join được với khóa `"C01"` không? Điều đó ảnh hưởng doanh thu thế nào?
2. Nếu bảng khách hàng có **hai** dòng `C01`, vì sao join có thể khiến doanh thu bị nhân đôi? Bạn sẽ kiểm tra điều kiện nào trước khi tổng hợp?
3. Nếu một đơn `PAID` bị phát lại hai lần trong luồng streaming, bạn cần thêm trạng thái hoặc khóa gì để không đếm trùng?
4. Một đơn xảy ra lúc `23:59` nhưng hệ thống nhận lúc `00:03` hôm sau nên thuộc ngày nào? Câu trả lời thay đổi ra sao khi chọn event time thay cho processing time?
5. Nếu `raw=5` nhưng `joined=2`, những số liệu trung gian nào giúp phân biệt lỗi dữ liệu, lọc theo nghiệp vụ và thất bại của phép join?

**Điểm cần ghi nhớ:** Một luồng dữ liệu có thể xem như chuỗi **đầu vào → chuẩn hóa/kiểm tra → lọc/biến đổi → join → gom nhóm/tổng hợp → đầu ra**. Mỗi mũi tên là một nơi có thể thay đổi số lượng, cấu trúc hoặc ý nghĩa dữ liệu. Java Collections và Stream API giúp thực hành các phép biến đổi; để mở rộng sang batch, streaming và xử lý phân tán, phải giữ nguyên định nghĩa nghiệp vụ đồng thời bổ sung cơ chế quản lý thời gian, trạng thái, tải, lỗi và kiểm chứng.
