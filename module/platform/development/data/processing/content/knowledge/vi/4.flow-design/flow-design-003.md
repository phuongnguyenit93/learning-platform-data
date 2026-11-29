# Tách phép biến đổi thuần túy khỏi thao tác có tác dụng phụ

> **Thiết kế luồng · DATA_PROCESSING** — Trong một pipeline dữ liệu, các phép chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp cần tạo ra kết quả có thể giải thích và kiểm chứng. Một nguyên tắc thiết kế hiệu quả là **tách logic tính toán dựa trên đầu vào khỏi những thao tác làm thay đổi hoặc phụ thuộc vào thế giới bên ngoài** như đọc database, gọi API, ghi file, phát sự kiện, ghi log hoặc lấy đồng hồ hệ thống. Với Java Collections và Stream API, nguyên tắc này giúp giảm lỗi khi chạy lại và tạo nền tảng vững chắc để mở rộng sang batch, streaming hoặc xử lý phân tán.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Phân biệt **phép biến đổi thuần túy** (*pure transformation*) với **tác dụng phụ** (*side effect*) bằng các ví dụ Java cụ thể.
2. Thiết kế luồng theo mô hình **functional core – imperative shell**: nhận dữ liệu ở ranh giới, tính toán trong lõi, ghi kết quả ở ranh giới.
3. Viết các hàm chuẩn hóa, kiểm tra, lọc, join và tổng hợp không phụ thuộc trực tiếp vào thời gian thực, mạng, file hay database.
4. Nhận diện các tác dụng phụ nguy hiểm trong `map`, `filter`, `peek`, `forEach` và các collector tự viết, nhất là khi dùng `parallelStream()`.
5. Xử lý lỗi, trạng thái, cửa sổ thời gian, retry và idempotency khi đem pipeline sang batch, streaming hoặc xử lý phân tán.
6. Kiểm chứng kết quả bằng dữ liệu cố định, đẳng thức đối soát và thử nghiệm với đầu vào có thể tái lập.

## 2. Thế nào là hàm thuần túy?

Một hàm được coi là **thuần túy** khi, với cùng đầu vào và cùng quy tắc đã cố định, nó **trả về cùng kết quả**, và việc gọi hàm **không tạo ra tác động quan sát được bên ngoài**.

Hai tính chất này có liên quan:

- **Tính xác định** (*determinism*): cùng dữ liệu đầu vào và ngữ cảnh được đưa vào tường minh thì cho cùng giá trị đầu ra.
- **Không có tác dụng phụ quan sát được**: không sửa đối tượng dùng chung, không cập nhật database, không gửi message, không ghi file/log, không thay đổi biến toàn cục.

Ví dụ:

```java
// Thuần túy với đầu vào ổn định và BigDecimal bất biến.
static BigDecimal applyDiscount(BigDecimal amount, BigDecimal discount) {
    return amount.subtract(discount);
}

// Không thuần túy: làm thay đổi đối tượng dùng chung.
static void addRevenue(Map<String, BigDecimal> totals,
                       String region, BigDecimal amount) {
    totals.merge(region, amount, BigDecimal::add);
}

// Không xác định nếu chỉ nhìn vào tham số: ngày phụ thuộc đồng hồ máy.
static LocalDate reportDay() {
    return LocalDate.now();
}
```

Hàm `applyDiscount` có thể gọi lại với cùng hai `BigDecimal` để nhận cùng giá trị; nó không sửa các đối tượng đầu vào. Hàm `addRevenue` sửa `totals` mà caller có thể đang sử dụng. Hàm `reportDay` đọc thời gian bên ngoài: cùng một lời gọi có thể trả hai ngày khác nhau.

Một cách sửa hàm phụ thuộc đồng hồ là **truyền thời điểm vào như dữ liệu**:

```java
static LocalDate reportDay(Instant now, ZoneId zone) {
    return now.atZone(zone).toLocalDate();
}

// Đồng hồ được đọc ở ranh giới bên ngoài:
Instant capturedNow = Instant.now();
LocalDate day = reportDay(capturedNow, ZoneId.of("Asia/Ho_Chi_Minh"));
```

Ở đây, `Instant.now()` vẫn là thao tác phụ thuộc bên ngoài, nhưng nó xuất hiện tại ranh giới có thể kiểm soát; logic tính ngày có thể kiểm thử bằng một `Instant` cố định.

### Không nên hiểu “thuần túy” theo nghĩa cấm mọi biến cục bộ

Một hàm có thể tạo `ArrayList` hoặc `HashMap` mới, thêm phần tử vào cấu trúc cục bộ rồi trả kết quả mà **vẫn có tính thuần túy ở giao diện** nếu mọi trạng thái đó không bị chia sẻ, không làm thay đổi tham số, không rò rỉ đối tượng mutable có thể khiến kết quả thay đổi về sau. Chẳng hạn, collector trong Stream API thường dùng bộ tích lũy nội bộ; đây là cách triển khai, không nhất thiết là tác dụng phụ đối với bên ngoài.

Ngược lại, một hàm chỉ gồm một dòng `map(...)` vẫn có thể không thuần túy nếu lambda bên trong ghi log, dùng biến dùng chung hoặc gọi dịch vụ mạng.

| Biểu thức/thao tác | Thuần túy trong điều kiện nào? | Vì sao cần chú ý? |
|---|---|---|
| `s -> s.strip().toUpperCase(Locale.ROOT)` | `s` không `null`, quy tắc `Locale` cố định | Cùng đầu vào tạo cùng chuỗi |
| `o -> o.amount().multiply(rate)` | `rate` là giá trị được đưa vào, `o` bất biến | Không đọc cấu hình thay đổi ngầm |
| `o -> repository.find(o.customerId())` | Thường **không** | Gọi I/O, trạng thái database có thể thay đổi |
| `o -> cache.get(o.customerId())` | Chỉ khi cache là snapshot bất biến được coi là đầu vào | Cache mutable có thể đổi giữa hai lần gọi |
| `o -> { counter++; return o; }` | **Không** | Sửa biến bên ngoài hoặc tạo race nếu song song |
| `o -> { log.info("{}", o); return o; }` | **Không** | Ghi log là tác dụng phụ |
| `o -> new Order(o.id(), o.amount())` | Có, nếu các trường và quy tắc tạo không có state ngầm | Tạo đối tượng kết quả mới không tự là side effect |

## 3. Vì sao nên tách tính toán khỏi I/O?

Hãy xét một chức năng tạo báo cáo doanh thu: ứng dụng nhận đơn hàng từ database, chuẩn hóa trạng thái, lọc đơn `PAID`, ghép khu vực từ dữ liệu khách hàng, gom nhóm theo ngày và khu vực, rồi ghi báo cáo.

Nếu logic tính toán vừa đọc database vừa ghi báo cáo ngay trong lambda, cùng một phép tính có thể bị ảnh hưởng bởi lỗi mạng, một bản ghi tham chiếu đổi giữa chừng, số lần retry hoặc thứ tự các thread. Khi đó rất khó xác định việc chạy lại có tạo ra **cùng kết quả** hay ghi trùng.

Cách tổ chức dễ kiểm soát hơn:

```mermaid
flowchart LR
    S[("Nguồn: file, DB, sự kiện")] --> A["Ranh giới nhận dữ liệu<br/>đọc + snapshot + metadata"]
    A --> V["Lõi thuần túy<br/>chuẩn hóa + validate"]
    V --> F["Lõi thuần túy<br/>lọc + biến đổi"]
    F --> J["Lõi thuần túy<br/>join trên snapshot"]
    J --> G["Lõi thuần túy<br/>gom nhóm + tổng hợp"]
    G --> C["Kết quả + lý do loại<br/>+ thông tin đối soát"]
    C --> W["Ranh giới ghi<br/>DB, file, topic, báo cáo"]
    V --> E["Danh sách lỗi có mã"]
    E --> W
```

Mô hình này thường được gọi là **functional core – imperative shell**:

- **Lõi thuần túy (functional core):** các hàm nhận dữ liệu cùng chính sách, trả dữ liệu mới; không tự đi tìm nguồn hay thực hiện ghi kết quả.
- **Vỏ thực thi (imperative shell):** nhận sự kiện, truy vấn database, đọc cấu hình, giữ transaction, truy xuất thời gian, gọi API, ghi kết quả, phát thông báo và xử lý việc chạy lại.

Tách ranh giới không có nghĩa bỏ hẳn tác dụng phụ; không có bước đọc/ghi thì một pipeline thực tế không tạo ra báo cáo có ích. Mục tiêu là **đặt tác dụng phụ ở vị trí rõ ràng**, giảm số điểm phụ thuộc bên ngoài và bảo đảm phần tính toán có thể chạy với dữ liệu mẫu trong bộ nhớ.

## 4. Những tác dụng phụ thường gặp trong pipeline

| Tác dụng phụ | Ví dụ | Nguy cơ trong pipeline | Nơi nên đặt |
|---|---|---|---|
| Đọc nguồn ngoài | JDBC, HTTP, file, message broker | Dữ liệu thay đổi giữa các lần đọc; timeout | Adapter đọc dữ liệu ở ranh giới |
| Ghi hệ thống ngoài | `INSERT`, upload file, gửi event | Ghi trùng nếu retry; ghi một phần nếu lỗi | Adapter ghi, transaction/idempotent sink |
| Ghi log/metric | `logger.info(...)`, tăng counter | Thứ tự/số lần gọi bị ảnh hưởng bởi lazy execution và retry | Ghi nhận tại bước điều phối hoặc từ kết quả có số liệu |
| Đọc đồng hồ | `Instant.now()` | Không thể tái lập cách chọn ngày/cửa sổ | Ghi thời điểm một lần ở ranh giới và truyền vào |
| Sinh giá trị ngẫu nhiên | `UUID.randomUUID()`, `Math.random()` | Retry tạo ID khác, khó chống trùng | Sinh/nhận ID tại ranh giới, truyền như đầu vào |
| Sửa dữ liệu dùng chung | `sharedMap.merge(...)` trong `map` | Race condition, kết quả không ổn định | Tạo accumulator cục bộ/collector phù hợp |
| Đọc cấu hình thay đổi | `System.getenv(...)`, feature flag động | Cùng bản ghi nhưng quy tắc khác nhau giữa lần chạy | Chụp cấu hình/version thành tham số của lần chạy |
| Gọi dịch vụ bên ngoài khi join | Một HTTP request trên mỗi dòng | N+1 requests, rate limit, kết quả không nhất quán | Lấy snapshot tham chiếu hoặc enrich qua adapter có kiểm soát |

Một số tác dụng phụ là cần thiết, như ghi log lỗi hoặc phát sự kiện sau xử lý. Điều quan trọng là hàm lõi trả **kết quả đủ thông tin** để lớp ngoài thực hiện các thao tác đó theo chính sách thống nhất.

## 5. Thiết kế hợp đồng dữ liệu cho một ví dụ

Bài toán: tính **số đơn và doanh thu đã thanh toán theo ngày, khu vực**. Dữ liệu nguồn gồm mã đơn, mã khách, số tiền dạng chuỗi, trạng thái và ngày. Bảng tham chiếu cho biết khu vực của từng khách hàng.

Để tập trung vào việc tách tác dụng phụ, ví dụ dùng một tập đầu vào bất biến, một bảng khách hàng bất biến và các quy tắc:

1. Chuẩn hóa mã đơn, mã khách và trạng thái bằng `strip()` và `toUpperCase(Locale.ROOT)`.
2. Ngày có định dạng ISO `yyyy-MM-dd`; tiền là số VND nguyên, dương, được biểu diễn bằng `BigDecimal`.
3. Kiểm tra kiểu và miền hợp lệ trước khi lọc. Bản ghi sai trở thành **kết quả từ chối có mã lý do**, không bị lặng lẽ bỏ đi.
4. Chỉ giữ đơn `PAID`; đơn `CANCELLED` hợp lệ bị lọc vì nghiệp vụ, không phải lỗi dữ liệu.
5. Dùng **inner join** theo `customerId`, yêu cầu mỗi khách chỉ có một khu vực trong snapshot; bản ghi thiếu tham chiếu được đếm riêng.
6. Gom nhóm theo `(day, region)` và cộng doanh thu; `orderId` được giả định duy nhất trong tập mẫu. Dữ liệu thực cần chính sách khử trùng/phiên bản riêng.

Các kiểu bản ghi:

| Loại | Trường tiêu biểu | Nhiệm vụ |
|---|---|---|
| `RawOrder` | `orderId, customerId, amountText, statusText, dayText` | Đại diện dữ liệu chưa xác minh |
| `CleanOrder` | `orderId, customerId, amount, status, day` | Chỉ đại diện bản ghi sau chuẩn hóa và kiểm tra |
| `Sale` | `day, region, amount` | Bản ghi đã ghép thông tin khu vực |
| `GroupKey` | `day, region` | Khóa của phép tổng hợp |
| `Totals` | `count, revenue` | Giá trị tổng hợp |
| `Report` | Các bộ đếm, danh sách lỗi và nhóm tổng | Kết quả tính toán cùng bằng chứng đối soát |

Định nghĩa đầu ra phải chính xác: **doanh thu là tổng tiền của đơn `PAID` hợp lệ và ghép được với khu vực trong snapshot tham chiếu**. Nếu nghiệp vụ yêu cầu giữ đơn thiếu khu vực vào nhóm `UNKNOWN`, phải thay đổi hợp đồng, ví dụ và số liệu đối soát tương ứng.

## 6. Thực hành Java 17: lõi tính toán không tự đọc/ghi

Ví dụ dưới đây chạy độc lập với Java 17+. Dữ liệu mẫu được chuẩn bị trong `main`. Các hàm `parse`, `enrich`, `summarize` và `calculate` tính toán theo tham số. Việc in kết quả nằm riêng trong `publish` để chỉ ra ranh giới tác dụng phụ.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class PureFlowDemo {
    record RawOrder(String orderId, String customerId, String amountText,
                    String statusText, String dayText) {}

    enum Status { PAID, CANCELLED }

    record CleanOrder(String orderId, String customerId,
                      BigDecimal amount, Status status, LocalDate day) {}

    record Sale(LocalDate day, String region, BigDecimal amount) {}
    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(CleanOrder order) implements ParseResult {}
    record Rejected(String orderId, String reason) implements ParseResult {}

    // Report là giá trị kết quả; không đưa các collection mutable ra ngoài.
    record Report(
        int received, int valid, int paid, int included,
        List<Rejected> rejected,
        List<String> unmatchedOrderIds,
        Map<GroupKey, Totals> totals
    ) {
        Report {
            rejected = List.copyOf(rejected);
            unmatchedOrderIds = List.copyOf(unmatchedOrderIds);
            totals = Map.copyOf(totals);
        }
    }

    // Lõi: chuẩn hóa tường minh, không dùng Locale mặc định của máy.
    static String normalize(String value) {
        return value == null
            ? null
            : value.strip().toUpperCase(Locale.ROOT);
    }

    // Lõi: phân tích dữ liệu và trả lỗi dưới dạng giá trị.
    static ParseResult parse(RawOrder raw) {
        if (raw == null) return new Rejected("?", "NULL_RECORD");

        String id = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String statusText = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(statusText) && !"CANCELLED".equals(statusText))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.amountText() == null)
            return new Rejected(id, "MISSING_AMOUNT");

        // Hợp đồng demo: VND nguyên dương, không chứa dấu phân cách.
        String amountText = raw.amountText().strip();
        if (!amountText.matches("[0-9]+"))
            return new Rejected(id, "INVALID_AMOUNT");
        BigDecimal amount = new BigDecimal(amountText);
        if (amount.signum() <= 0)
            return new Rejected(id, "INVALID_AMOUNT");

        if (raw.dayText() == null || raw.dayText().isBlank())
            return new Rejected(id, "MISSING_DAY");

        try {
            LocalDate day = LocalDate.parse(raw.dayText().strip());
            Status status = Status.valueOf(statusText);
            return new Accepted(
                new CleanOrder(id, customerId, amount, status, day));
        } catch (DateTimeParseException ex) {
            return new Rejected(id, "INVALID_DAY");
        }
    }

    // Lõi: join với snapshot bất biến được truyền vào như tham số.
    static Optional<Sale> enrich(
        CleanOrder order, Map<String, String> regionByCustomer
    ) {
        return Optional.ofNullable(
            regionByCustomer.get(order.customerId())
        ).map(region -> new Sale(order.day(), region, order.amount()));
    }

    // Lõi: Collector tạo state cục bộ, không sửa Map dùng chung bên ngoài.
    static Map<GroupKey, Totals> summarize(List<Sale> sales) {
        return sales.stream().collect(
            Collectors.groupingBy(
                sale -> new GroupKey(sale.day(), sale.region()),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    sale -> new Totals(1L, sale.amount()),
                    (left, right) -> new Totals(
                        left.count() + right.count(),
                        left.revenue().add(right.revenue()))
                )
            )
        );
    }

    // Lõi điều phối: các cấu trúc trung gian không thoát ra dưới dạng mutable.
    static Report calculate(
        List<RawOrder> source,
        Map<String, String> regionByCustomer
    ) {
        List<ParseResult> parsed = source.stream()
            .map(PureFlowDemo::parse)
            .toList();

        List<Rejected> rejected = parsed.stream()
            .filter(value -> value instanceof Rejected)
            .map(value -> (Rejected) value)
            .toList();

        List<CleanOrder> valid = parsed.stream()
            .filter(value -> value instanceof Accepted)
            .map(value -> ((Accepted) value).order())
            .toList();

        List<CleanOrder> paid = valid.stream()
            .filter(order -> order.status() == Status.PAID)
            .toList();

        List<String> unmatched = paid.stream()
            .filter(order -> !regionByCustomer.containsKey(order.customerId()))
            .map(CleanOrder::orderId)
            .toList();

        List<Sale> joined = paid.stream()
            .flatMap(order -> enrich(order, regionByCustomer).stream())
            .toList();

        return new Report(
            source.size(), valid.size(), paid.size(), joined.size(),
            rejected, unmatched, summarize(joined));
    }

    // Ranh giới có tác dụng phụ: xuất dữ liệu, log hoặc ghi DB có thể thay ở đây.
    static void publish(Report result) {
        System.out.printf(
            "input=%d valid=%d invalid=%d paid=%d joined=%d unmatched=%d groups=%d%n",
            result.received(),
            result.valid(),
            result.rejected().size(),
            result.paid(),
            result.included(),
            result.unmatchedOrderIds().size(),
            result.totals().size());

        result.totals().entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) -> e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | %d | %s%n",
                entry.getKey().day(),
                entry.getKey().region(),
                entry.getValue().count(),
                entry.getValue().revenue().toPlainString()));

        result.rejected().forEach(item ->
            System.out.printf("REJECT %s: %s%n",
                item.orderId(), item.reason()));
        result.unmatchedOrderIds().forEach(id ->
            System.out.println("UNMATCHED " + id));
    }

    public static void main(String[] args) {
        // Ranh giới vào: thay bằng adapter JDBC, CSV hoặc message source khi cần.
        List<RawOrder> snapshot = List.of(
            new RawOrder("O-101", " C01 ", "120000", " paid ", "2026-11-01"),
            new RawOrder("O-102", "C02", "80000", "PAID", "2026-11-01"),
            new RawOrder("O-103", "C01", "50000", "CANCELLED", "2026-11-01"),
            new RawOrder("O-104", "C99", "45000", "PAID", "2026-11-01"),
            new RawOrder("O-105", "C02", "abc", "PAID", "2026-11-01"),
            new RawOrder(" O-106 ", "c01", "30000", "PAID", "2026-11-01")
        );
        Map<String, String> regions = Map.of(
            "C01", "Bắc",
            "C02", "Nam"
        );

        Report result = calculate(snapshot, regions);
        publish(result);  // Tác dụng phụ chỉ ở ranh giới xuất.
    }
}
```

**Kết quả dự kiến:**

```text
input=6 valid=5 invalid=1 paid=4 joined=3 unmatched=1 groups=2
2026-11-01 | Bắc | 2 | 150000
2026-11-01 | Nam | 1 | 80000
REJECT O-105: INVALID_AMOUNT
UNMATCHED O-104
```

Đối soát số lượng:

```text
input = invalid + valid
      = 1 + 5 = 6

valid = notPaid + paid
      = 1 + 4 = 5

paid = unmatched + joined
     = 1 + 3 = 4

SUM(report.count) = joined = 3
SUM(report.revenue) = 150000 + 80000 = 230000
```

Bốn đơn `PAID` hợp lệ trước join có tổng tiền `275000`; chênh lệch `45000` là đơn `O-104` thiếu khách hàng tham chiếu. Lõi trả cả `unmatchedOrderIds` để lớp ngoài ghi lại và xử lý tiếp; nếu chỉ trả `Map<GroupKey, Totals>`, nguyên nhân chênh lệch có thể khó truy tìm.

### Điều gì làm ví dụ có tính thuần túy?

- `normalize` và `parse` nhận giá trị đầu vào, trả kết quả mới, không ghi log hay sửa bản ghi gốc.
- `enrich` đọc bảng `regionByCustomer` đã được đóng băng trong `Map.of(...)`; cùng `CleanOrder` và cùng bảng tham chiếu sẽ cho cùng kết quả.
- `summarize` tạo bảng nhóm mới; việc collector dùng bộ tích lũy nội bộ không khiến phương thức sửa dữ liệu mà caller sở hữu.
- `calculate` chỉ điều phối các phép biến đổi; `Report` sao chép danh sách/bảng kết quả sang cấu trúc không thể sửa qua API của nó.
- `publish` có tác dụng phụ rõ ràng. Nếu muốn ghi database thay vì in console, thay adapter ở lớp ngoài mà không cần sửa lại hàm `parse` hoặc `summarize`.

**Phạm vi bảo đảm:** hàm `calculate` chỉ được xem là thuần túy khi đầu vào không bị sửa trong lúc tính. `List.of` và `Map.of` ở ví dụ giúp bảo đảm điều đó. Với `List`/`Map` mutable từ thư viện khác, adapter đọc nên tạo **snapshot bất biến** hoặc bảo đảm quyền sở hữu độc quyền trước khi gọi lõi. `Report` có `record` chứa các kiểu bất biến (`BigDecimal`, `LocalDate`, `String`), nên sao chép `Map`/`List` là đủ cho trường hợp mẫu; nếu phần tử bên trong mutable, cần biện pháp sao chép thích hợp.

## 7. Chuyển một pipeline có tác dụng phụ vào đúng ranh giới

Xét một cách viết có vấn đề:

```java
// Minh họa phản ví dụ. Không dùng trong production.
List<Order> orders = repository.findAll().stream()
    .filter(o -> {
        metrics.increment("seen");
        return o.isPaid();
    })
    .map(o -> {
        Customer customer = customerApi.fetch(o.customerId());
        auditRepository.save("processing " + o.id());
        return o.withRegion(customer.region());
    })
    .toList();
```

Vấn đề không chỉ là code dài:

- `filter` có thao tác đếm metric; nếu stream không chạy terminal operation, metric chưa tăng. Nếu pipeline được chạy lại, metric có thể tăng lần nữa.
- Mỗi `map` thực hiện I/O; lỗi mạng của một khách có thể khiến cả pipeline dừng, hoặc làm kết quả không nhất quán nếu thông tin khách thay đổi giữa các lần gọi.
- `auditRepository.save` nằm trong lambda, gây tác dụng phụ trong quá trình biến đổi; khi retry hoặc xử lý song song, thứ tự và số lần ghi khó kiểm soát.
- `findAll` có thể nạp quá nhiều dữ liệu; logic báo cáo bị ràng buộc với nguồn và phương thức đọc.
- Đơn vị kiểm thử phải dựng repository, API và audit sink ngay cả khi chỉ muốn thử phép lọc.

Cách tách dễ kiểm soát hơn:

```text
Application service / Adapter (có I/O)
    1. Đọc snapshot đơn hàng và dữ liệu khách hàng
    2. Ghi sourceVersion, contractVersion, thời điểm chạy
    3. Gọi calculate(snapshot, referenceSnapshot) [lõi thuần túy]
    4. Kiểm tra số liệu và chính sách công bố
    5. Ghi báo cáo + dòng lỗi theo khóa/phiên bản xác định
    6. Ghi metrics/log và đánh dấu công việc hoàn tất
```

Có thể thiết kế lớp nhận dữ liệu từ JDBC, S3, API hoặc Kafka để trả một dạng `BatchInput` chứa `records`, `referenceSnapshot` và `metadata`. Lõi nhận một đối tượng này hoặc các trường tương ứng làm **đầu vào tường minh**, không gọi trực tiếp các adapter.

Trong ứng dụng thật, toàn bộ các bước 1–6 không tự động là một transaction. Cần quy định rõ điều kiện “đã xử lý xong”, cách ghi lại nếu thất bại và chiến lược đối soát khi một hệ thống đã được cập nhật nhưng hệ thống khác chưa nhận kết quả.

## 8. Stream API: lambda và tác dụng phụ

### 8.1. `map`, `filter` và `flatMap` nên mô tả dữ liệu, không điều khiển I/O

Các toán tử như `map`, `filter`, `flatMap`, `sorted` và `groupingBy` có thể diễn đạt logic rõ ràng nếu lambda không phụ thuộc vào trạng thái dùng chung. Một ví dụ tốt:

```java
List<String> normalized = source.stream()
    .filter(Objects::nonNull)
    .map(String::strip)
    .filter(value -> !value.isBlank())
    .map(value -> value.toUpperCase(Locale.ROOT))
    .toList();
```

Ngược lại, cách dùng biến ngoài để thu thập kết quả có rủi ro:

```java
// Phản ví dụ: mutate một List chung bên trong pipeline.
List<String> bad = new ArrayList<>();
source.parallelStream()
    .filter(Objects::nonNull)
    .forEach(value -> bad.add(value.strip())); // race và hành vi không ổn định
```

`ArrayList` không an toàn cho nhiều thread cùng ghi. Kể cả thay bằng collection đồng bộ, code vẫn dựa vào tác dụng phụ và thứ tự thực thi, dễ phát sinh vấn đề hiệu năng. Nếu mục tiêu là tạo danh sách, dùng `map(...).toList()` hoặc `collect(...)` phù hợp.

### 8.2. `peek` không phải nơi đặt nghiệp vụ

`peek` thường được dùng để quan sát/debug, nhưng Stream API **lazy** và một số tối ưu có thể khiến số lần gọi `peek` không đúng kỳ vọng của người dùng nếu terminal operation không cần duyệt phần tử. Ví dụ:

```java
// Phản ví dụ: không dùng peek để ghi audit, trừ tiền hoặc tăng counter.
long count = source.stream()
    .peek(order -> auditRepository.save(order.id()))
    .count();
```

Không thể coi việc gọi `peek` là hợp đồng rằng mọi bản ghi chắc chắn đã được ghi audit. Việc hoàn thành tác dụng phụ phải được thực hiện riêng trong lớp điều phối và có cơ chế theo dõi thành công/thất bại.

### 8.3. `forEach` là terminal operation, có thể có tác dụng phụ

`forEach` phù hợp khi ý định thực sự là thực hiện một thao tác, như in kết quả trong `publish`. Tuy nhiên, thứ tự `forEach` trên parallel stream không được bảo đảm; `forEachOrdered` duy trì encounter order khi có, nhưng có thể giảm lợi ích song song và vẫn không cung cấp transaction hay retry an toàn.

Nếu chỉ muốn **xây dựng kết quả mới**, ưu tiên `map`, `filter`, `reduce`, `collect` để diễn đạt dữ liệu. Nếu cần **ghi ra ngoài**, gom kết quả hoặc xây dựng command để lớp ngoài điều phối quá trình ghi với chính sách thành công rõ ràng.

### 8.4. Collector cần phép kết hợp đúng

`reduce(identity, accumulator, combiner)` có thể chạy với nhiều phần dữ liệu. Để kết quả đúng khi chia dữ liệu, `identity` phải là phần tử trung hòa và phép kết hợp phải **có tính kết hợp** (*associative*).

Với báo cáo doanh thu:

- `identity = (0, 0)`;
- kết hợp `(countA, sumA)` và `(countB, sumB)` bằng phép cộng từng thành phần;
- `BigDecimal.add` và cộng số đếm theo quy tắc hợp lệ có thể kết hợp theo nhóm; số đếm `long` vẫn cần đánh giá nguy cơ tràn khi quy mô cực lớn.

Không nên dùng một `Totals` mutable dùng chung làm identity rồi để các thread cùng sửa nó. Ngoài ra, phép trừ hoặc làm tròn ở mỗi bước thường không có tính kết hợp như yêu cầu; muốn tổng hợp phân tán phải thiết kế phép kết hợp và quy tắc làm tròn nhất quán.

## 9. Tách tính toán không có nghĩa bỏ qua lỗi

Trong ví dụ, `parse` không gọi `logger.error` hay gửi dữ liệu vào dead-letter queue. Thay vào đó, nó trả `Accepted` hoặc `Rejected` cùng mã nguyên nhân. Đây là cách xử lý lỗi dưới dạng **giá trị** (*error as data*).

| Kết quả của lõi | Ý nghĩa | Tác động ở lớp ngoài |
|---|---|---|
| `Accepted(CleanOrder)` | Đã chuẩn hóa và kiểm tra hợp lệ | Cho phép đi tới phép lọc/join |
| `Rejected(orderId, reason)` | Bản ghi thiếu/sai cấu trúc hoặc miền giá trị | Ghi tập lỗi, thống kê theo mã; cho phép sửa rồi xử lý lại |
| `unmatchedOrderIds` | Bản ghi hợp lệ nhưng thiếu tham chiếu | Tra cứu lại, cách ly hoặc nhóm `UNKNOWN` theo hợp đồng |
| `Report.totals` | Dữ liệu đã tổng hợp | Kiểm tra bất biến rồi ghi ra sink |
| Các bộ đếm | Bằng chứng chặng xử lý | Xuất metric, cảnh báo và đối soát |

**Không phải lỗi nào cũng nên biến thành `Rejected`**. Việc truyền đến database thất bại, mạng timeout hoặc ổ đĩa đầy là lỗi **vận hành/I/O** của adapter. Lớp ngoài phải quyết định retry có giới hạn, backoff, circuit breaker, dead-letter hay dừng tác vụ. Ngược lại, một số tiền `"abc"` sai định dạng không nên retry vô hạn: cùng đầu vào sẽ tiếp tục sai cho đến khi dữ liệu được sửa.

Khi có nhiều lỗi trong một bản ghi, hợp đồng cần chọn trả **lỗi đầu tiên** hay **danh sách tất cả lỗi**. Mẫu `parse` phía trên trả lỗi đầu tiên để giữ ví dụ ngắn; pipeline sản xuất có thể trả danh sách mã lỗi nếu nghiệp vụ cần đối soát chi tiết.

## 10. Batch: cùng phép tính, khác lần chạy

Với **batch**, ứng dụng thường xử lý một tập hữu hạn và công bố kết quả sau khi xử lý xong.

Giả sử job báo cáo tháng nhận:

```text
BatchInput {
  sourceSnapshotId
  referenceSnapshotId
  contractVersion
  reportingPeriod
  orders
  customerRegions
}
```

Lõi tính toán chỉ nhận snapshot và chính sách để tạo báo cáo. Khi job thất bại trước lúc ghi báo cáo, có thể tính lại cùng `BatchInput` và kỳ vọng **cùng giá trị**. Tuy vậy, điều này chỉ đúng nếu snapshot thực sự được giữ cố định và không có quy tắc phụ thuộc biến bên ngoài.

**Ghi đầu ra vẫn là tác dụng phụ**:

- Nếu ghi báo cáo bằng `INSERT` mỗi lần, chạy lại có thể tạo hai dòng cho cùng `(day, region)`.
- Có thể ghi theo khóa duy nhất `(snapshotId, day, region)` hoặc `(reportVersion, day, region)` và dùng `UPSERT`/ghi đè có kiểm soát.
- Nếu báo cáo đang được công bố cho người dùng, cần xác định khi nào toàn bộ phân vùng/ngày đã ghi xong mới đổi trạng thái thành “sẵn sàng”.
- Nếu luồng lỗi nằm ở sink khác, phải cân nhắc việc ghi một phần và cơ chế đối soát sau lỗi.

Tách lõi khiến việc **tái tính** dễ hơn, nhưng tính **idempotent** của quá trình ghi vẫn do adapter và hợp đồng đầu ra bảo đảm.

### Khi dữ liệu lớn hơn bộ nhớ

Ví dụ dùng nhiều `List` trung gian để dễ học. Trên hàng triệu bản ghi, không nhất thiết cần nạp toàn bộ dữ liệu vào heap. Có thể đọc theo trang/luồng, lọc và tổng hợp từng phần, rồi kết hợp các giá trị `Totals` theo khóa. Nếu số nhóm vẫn rất lớn, cần bộ nhớ/trạng thái ngoài RAM hoặc engine batch phù hợp.

Tư duy tách ranh giới vẫn áp dụng: I/O là **đọc chunk tiếp theo**, lõi là **biến chunk + cập nhật trạng thái tính toán được truyền tường minh**, I/O đầu ra là **ghi kết quả/checkpoint**. Tránh che I/O trong lambda để việc giới hạn tài nguyên và retry có thể được điều phối từ bên ngoài.

## 11. Streaming: biến trạng thái thành đầu vào và đầu ra tường minh

Ở hệ thống xử lý sự kiện liên tục, không thể đợi “hết dữ liệu” để trả một `Report` hoàn chỉnh. Cần giữ trạng thái theo khóa và cửa sổ; ví dụ, doanh thu theo `(region, windowStart)`.

Tư duy **lõi thuần túy** vẫn hữu ích. Thay vì hàm tự sửa một state store toàn cục, mô tả phép chuyển trạng thái:

```text
transition(currentState, event, explicitPolicy)
    -> { nextState, outputs, errors }

effectful adapter:
    1. Đọc event và trạng thái hiện tại
    2. Gọi transition(...)
    3. Lưu nextState + tiến độ đọc theo cơ chế của engine
    4. Phát outputs vào sink phù hợp
```

Một ví dụ cực nhỏ, dùng state bất biến dưới dạng giá trị:

```java
record RevenueState(long count, BigDecimal amount) {}

static RevenueState addPaid(RevenueState state, BigDecimal payment) {
    return new RevenueState(
        state.count() + 1,
        state.amount().add(payment));
}
```

`addPaid` nhận trạng thái và tiền, trả trạng thái mới, không biết state đang được lưu trong `HashMap`, RocksDB, database hay backend của một streaming engine. Lớp ngoài phải bảo đảm khi cập nhật lại event, state được khôi phục đúng và không cộng trùng.

### Event time và cửa sổ

Với mỗi sự kiện cần biết:

- **Event time**: thời điểm nghiệp vụ xảy ra, thường lưu trong trường như `occurredAt`.
- **Processing time**: thời điểm engine đang xử lý, có thể khác event time.
- **Window**: khoảng thời gian nhóm sự kiện, ví dụ `[10:00, 10:05)`.
- **Watermark/late-event policy**: quy tắc xác định khi nào cửa sổ đủ điều kiện công bố và xử lý sự kiện đến muộn.

Để giữ lõi có thể tái lập, đưa `occurredAt`, chính sách cửa sổ và thông tin tiến độ thời gian cần thiết vào **tham số hoặc sự kiện điều khiển tường minh**. Đừng để hàm tổng hợp gọi `LocalDateTime.now()` theo từng phần tử để quyết định cửa sổ.

Một sự kiện xảy ra lúc `09:59` nhưng đến lúc `10:07` vẫn thuộc cửa sổ event time tương ứng, nếu hợp đồng cho phép xử lý nó. Chính sách cập nhật một cửa sổ đã phát kết quả cần được xác định rõ: bỏ, phát bản hiệu chỉnh hoặc retract giá trị cũ.

### Chống trùng, replay và checkpoint

Tách logic thuần túy không tự giải quyết mọi vấn đề của streaming:

- Khi source hỗ trợ **at-least-once**, một sự kiện có thể bị đọc lại sau lỗi; cần định nghĩa khóa chống trùng (`eventId` hay `orderId + version`).
- State chống trùng có thể tăng vô hạn; phải chọn retention/TTL dựa trên đặc tính nguồn và thời gian replay.
- Một sự kiện thanh toán bị hoàn tiền có thể cần **retraction** hoặc bút toán bù. Chỉ lọc `PAID` rồi cộng không đủ.
- Checkpoint và tiến độ đọc phải phù hợp với state và sink; **exactly-once** chỉ có ý nghĩa trong phạm vi kết nối, engine và hệ thống ghi thực sự hỗ trợ.

Khi từ lõi thuần túy phát ra “lệnh cần ghi”, thao tác ghi vẫn có thể thất bại. Có thể cần transactional sink, outbox, deduplication ở sink hoặc idempotency key để bảo vệ kết quả. Một lệnh đầu ra có ID ổn định dễ chạy lại hơn lệnh mỗi lần retry lại sinh một UUID mới.

## 12. Phân tán, song song và tính đúng

`parallelStream()` xử lý trong cùng một JVM; engine phân tán chia công việc sang nhiều tiến trình/máy. Trong cả hai trường hợp, phép biến đổi thuần túy làm giảm rủi ro tranh chấp vì mỗi bản ghi có thể được xử lý độc lập.

Tuy nhiên, để tổng hợp đúng trên nhiều partition, vẫn cần:

1. **Khóa phân vùng phù hợp**: tất cả bản ghi của cùng `(day, region)` được gom hoặc kết hợp đúng nơi.
2. **Phép kết hợp hợp lệ**: `(count, revenue)` có identity và tính kết hợp; không phụ thuộc thứ tự đến ngẫu nhiên.
3. **Snapshot tham chiếu nhất quán**: nếu join với bảng khách hàng, worker phải dùng bản tham chiếu phù hợp về thời điểm/phiên bản.
4. **Quản lý retry và ghi lại**: chạy lại một partition không làm tăng số liệu đã công bố.
5. **Theo dõi skew và tài nguyên**: một khu vực có quá nhiều đơn có thể trở thành điểm nóng; số nhóm/state có thể tăng nhanh.
6. **Giới hạn và chính sách lỗi rõ ràng**: thất bại của một nguồn hoặc sink không bị giấu dưới dạng “danh sách rỗng hợp lệ”.

**Thuần túy là đặc tính của logic**, còn phân tán, checkpoint, backpressure, scheduling và giao thức commit là đặc tính của hệ thống vận hành. Thiết kế tốt cần cả hai lớp.

## 13. Kiểm chứng: cùng đầu vào phải cùng kết quả

Vì lõi không phụ thuộc vào database, HTTP hay đồng hồ, có thể kiểm thử trực tiếp bằng `List.of(...)` và `Map.of(...)`. Đây là cơ sở cho **unit test**, kiểm thử bảng dữ liệu mẫu và đối soát giữa batch với streaming.

| Điều cần kiểm chứng | Cách kiểm tra trên lõi | Rủi ro phát hiện |
|---|---|---|
| Chuẩn hóa | `" c01 " -> "C01"`, locale cố định | Join thất bại do định dạng khác nhau |
| Validation | `amountText="abc" -> INVALID_AMOUNT` | Bản sai bị cộng hoặc bị mất không dấu vết |
| Lọc | `CANCELLED` không vào doanh thu | Trộn trạng thái không hợp lệ với nghiệp vụ |
| Join | `C99` nằm trong `unmatchedOrderIds` | Mất đơn sau join mà không biết nguyên nhân |
| Tổng hợp | Bắc `150000`, Nam `80000` | Đếm/sum sai, khóa nhóm sai |
| Tính xác định | Gọi `calculate` hai lần trên cùng snapshot cho kết quả bằng nhau | Hàm có state ngầm hoặc phụ thuộc thời gian |
| Không thay đổi đầu vào | Đối tượng trong `List`/`Map` đầu vào giữ nguyên sau tính toán | Mutation ngoài dự kiến |
| Khả năng chạy lại | Ghi cùng báo cáo hai lần không nhân số bản ghi | Sink thiếu idempotency |
| Song song/phân tán | So sánh kết quả khi đổi thứ tự và chia partition hợp lệ | Reducer phụ thuộc thứ tự hoặc shared state |

Một phép kiểm nhanh có thể viết bằng Java mà không cần hệ thống ngoài:

```java
Report once = PureFlowDemo.calculate(snapshot, regions);
Report twice = PureFlowDemo.calculate(snapshot, regions);

if (!once.equals(twice)) {
    throw new AssertionError("Pure core produced different results");
}
```

Đoạn này giả định `snapshot` và `regions` là dữ liệu bất biến, `Report` và các giá trị lồng nhau có so sánh theo giá trị. Kiểm tra này **không chứng minh toàn bộ hệ thống là thuần túy**; nó chỉ phát hiện một số vi phạm trên bộ dữ liệu cụ thể. Cần bổ sung trường hợp biên, thử độ chính xác, kiểm tra version/snapshot và kiểm tra adapter khi lỗi I/O.

### Đối soát khi pipeline vận hành

Sau khi viết kết quả, nên ghi kèm:

- `input_count`, `invalid_count`, `filtered_count`, `unmatched_count`, `included_count`.
- `SUM(output.count)` và `SUM(output.revenue)` để đối chiếu với tập được chấp nhận.
- `sourceSnapshotId`, `referenceSnapshotId`, `contractVersion`, `runId` hoặc phiên bản nguồn sự kiện.
- Số lần retry, lỗi đọc/ghi, độ trễ, lag, state size và checkpoint duration nếu có.
- Dấu mốc cho biết **đã tính xong**, **đã ghi xong** hay **đã công bố**; ba trạng thái này không mặc nhiên trùng nhau.

Giữ riêng chỉ số của phần **lõi** (đầu vào, đầu ra, số bản ghi bị lọc) và phần **I/O** (retry, network error, commit status) giúp chẩn đoán nguyên nhân khi báo cáo bất thường.

## 14. Khi nào không nên ép mọi thứ vào hàm thuần túy?

Một số yêu cầu đòi hỏi tương tác bên ngoài: truy vấn dữ liệu tham chiếu quá lớn để tạo snapshot trong RAM, gửi cảnh báo tức thời, cập nhật state store hoặc gọi dịch vụ thanh toán. Không cần giả vờ đây là phép tính thuần túy.

Thay vào đó, nên:

- Định nghĩa **giao diện adapter** rõ ràng cho phần đọc/ghi và chính sách timeout, retry, idempotency.
- Giữ những phép biến đổi có thể tách riêng thành hàm nhận tham số tường minh.
- Tạo ranh giới phù hợp với tài nguyên: có thể xử lý theo chunk hoặc theo từng sự kiện, không nhất thiết gom cả tập dữ liệu vào bộ nhớ.
- Cân nhắc pushdown các phép `WHERE`, `JOIN`, `GROUP BY` vào database nếu phù hợp; phần **truy vấn và đọc snapshot** là I/O, còn logic báo cáo vẫn cần hợp đồng và phép đối soát rõ ràng.
- Với trạng thái streaming, tách **hàm chuyển trạng thái** khỏi **cơ chế lưu state**, để kiểm thử được quy tắc ngay cả khi engine sử dụng checkpoint hay state backend phức tạp.

Mục đích là tạo một thiết kế dễ hiểu và đúng với khối lượng dữ liệu, chứ không phải tối đa hóa số hàm mang tên “pure”.

## 15. Bài tập tự luyện

1. Vì sao `map(order -> { repository.save(order); return order; })` tạo nguy cơ khi chạy lại hoặc chuyển sang `parallelStream()`? Hãy chuyển `save` tới một ranh giới thích hợp.
2. Viết hàm `businessDate(Instant occurredAt, ZoneId zone)` thuần túy. Chỉ ra sự khác nhau giữa truyền `Instant` vào và gọi `Instant.now()` trong hàm.
3. Giải thích vì sao dùng `peek` để ghi audit có thể làm hệ thống thiếu bản ghi audit, kể cả khi terminal operation trả về số lượng hợp lệ.
4. Với dữ liệu mẫu, hãy giải thích đẳng thức `6 = 1 invalid + 1 notPaid + 1 unmatched + 3 included` và cách kết quả thay đổi nếu chuyển từ inner join sang nhóm `UNKNOWN`.
5. Một ứng dụng chuyển `List` theo `Map.copyOf` nhưng các giá trị trong `Map` là đối tượng mutable. Đã bảo đảm bất biến sâu chưa? Cần thay đổi gì?
6. Một luồng `PAID` được xử lý lại sau crash. Lõi `addPaid` thuần túy có đủ ngăn cộng trùng không? Cần những trạng thái và bảo đảm nào ở lớp ngoài?
7. Nếu tính `AVG` trên nhiều worker, vì sao cần giữ `(sum, count)` thay vì tính trung bình các trung bình? Điều kiện nào giúp phép kết hợp đúng?
8. Thiết kế lại luồng có ba tác dụng phụ: đọc khách hàng qua API, ghi database và phát Kafka event. Hãy chỉ rõ đầu vào tường minh của lõi, kết quả tính toán, idempotency key và thứ tự commit/phát thông điệp cần cân nhắc.

**Ghi nhớ:** Trong `DATA_PROCESSING`, hãy đặt **chuẩn hóa, kiểm tra, lọc, biến đổi, join và tổng hợp** vào các hàm có dữ liệu đầu vào/đầu ra rõ ràng; đặt **đọc/ghi, log, đồng hồ, retry và commit** ở những ranh giới được điều phối. Cách tách này giúp lý giải và kiểm chứng kết quả trên Java Collections/Stream API, đồng thời giữ được phần logic nghiệp vụ khi chuyển sang batch, streaming hoặc xử lý phân tán, nơi còn phải giải quyết state, cửa sổ, backpressure, lỗi và chạy lại.
