# Kết hợp nhiều phép biến đổi và giữ rõ thứ tự thực hiện

> **Chương:** Biến đổi dữ liệu  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu bằng chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp trên Java Collections, Stream API; vận dụng trong batch, streaming và xử lý phân tán, chú ý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và khả năng kiểm chứng.

Trong thực tế, hiếm có dữ liệu nào chỉ trải qua một phép biến đổi. Một giao dịch có thể được **kiểm tra cấu trúc → parse kiểu → chuẩn hóa mã vùng → loại giao dịch hủy → tính khuyến mãi → gán cửa sổ thời gian → gom nhóm → tính tổng → xuất kết quả**. Mỗi bước riêng lẻ có thể đúng, nhưng **đổi thứ tự các bước có thể làm cả pipeline sai**.

Ví dụ, nếu chính sách chỉ thống kê giao dịch có số tiền *sau chiết khấu* từ 100 trở lên, một giao dịch 105 giảm 10% còn 94,50 phải bị loại. Nếu lọc theo ngưỡng trước khi giảm giá thì giao dịch này lại được giữ. Hai phép xử lý đều thực hiện đúng thuật toán riêng; lỗi nằm ở **thứ tự kết hợp**.

Bài này hướng dẫn thiết kế thứ tự thành một hợp đồng có thể đọc, kiểm thử và giám sát, thay vì một chuỗi lời gọi ngẫu nhiên hoặc một hàm dài chứa nhiều tác dụng phụ.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Phân biệt **thứ tự logic của các công đoạn**, **thứ tự phần tử được quan sát** và **thứ tự thực thi thực tế** khi dùng Java Stream API.
2. Nhận ra những phép biến đổi có thể hoán đổi an toàn và những phép **không giao hoán** như lọc theo ngưỡng với giảm giá, làm tròn với nhân tỷ lệ, hay chọn top N với sắp xếp.
3. Thiết kế các stage có kiểu đầu vào/đầu ra, điều kiện tiên quyết, hậu điều kiện và chính sách lỗi rõ ràng.
4. Kết hợp `map`, `filter`, `flatMap`, `distinct`, `sorted`, `collect` và `Function.andThen` đúng ngữ nghĩa; hạn chế tác dụng phụ khi dùng Stream.
5. Xác định thứ tự parse, chuẩn hóa khóa, khử trùng lặp, join, gán window, group và aggregate trong batch và streaming.
6. Kiểm chứng kết quả, tính xác định khi replay và các tác động khi chạy song song hoặc phân tán.

## 2. “Thứ tự” có ba nghĩa khác nhau

**Thứ tự công đoạn (stage order)** là sự phụ thuộc giữa các phép xử lý:

```text
raw -> parse -> normalize -> transform -> filter -> group -> aggregate -> sink
```

**Thứ tự gặp phần tử (encounter order)** là thứ tự các phần tử trong một nguồn có thứ tự, chẳng hạn `ArrayList` hoặc `Stream.of("A", "B", "C")`. Một số thao tác của Stream giữ hoặc sử dụng thứ tự này; một số thao tác như gom vào `HashMap` không bảo đảm thứ tự duyệt khóa.

**Thứ tự thực thi (execution order)** là lúc JVM thực sự chạy từng lời gọi trên các phần tử. Với stream tuần tự, nhiều intermediate operation được thực thi lười theo từng phần tử; với parallel stream, các phần tử có thể được xử lý đồng thời và xen kẽ. **Sơ đồ stage không phải lời hứa rằng JVM xử lý toàn bộ batch ở stage A rồi mới sang stage B**.

Ví dụ:

```java
List<String> result = Stream.of(" a ", "  ", " b ")
    .map(String::strip)
    .filter(s -> !s.isBlank())
    .map(String::toUpperCase)
    .toList();

// result: ["A", "B"]
```

Ở cấp logic, `strip` diễn ra trước `isBlank` và viết hoa. Nhưng với stream tuần tự, phần tử `" a "` có thể đi qua cả ba stage trước khi JVM xử lý phần tử `"  "`. Các thao tác stateful như `sorted` và `distinct` có thể cần giữ thêm dữ liệu, nên không suy diễn thời điểm xử lý từng phần tử chỉ từ vị trí dấu chấm trong source code.

## 3. Mô hình hóa mỗi phép biến đổi bằng hợp đồng

Một stage cần trả lời: **nhận gì, tạo gì, được phép thay đổi gì, có thể thất bại thế nào và có yêu cầu thứ tự với stage khác không?**

| Stage | Đầu vào → đầu ra | Điều kiện tiên quyết | Hậu điều kiện và lỗi |
| --- | --- | --- | --- |
| Validate | `RawEvent → ValidRawEvent` hoặc nhánh lỗi | Có bản ghi từ nguồn | Phân biệt thiếu bắt buộc, sai schema, giá trị chưa hợp lệ |
| Parse | `ValidRawEvent → ParsedEvent` | Có định dạng, locale, timezone rõ | Số/ngày giờ có kiểu chính xác; lỗi parse được truy vết |
| Normalize | `ParsedEvent → CanonicalEvent` | Có bảng mã chuẩn, quy tắc version | Mã vùng/khóa thống nhất; không tự đoán giá trị thiếu |
| Enrich/Join | `CanonicalEvent + Reference → EnrichedEvent` | Khóa đã chuẩn; nguồn tham chiếu đúng thời điểm | Có dữ liệu bổ sung cùng thực thể và thời gian hiệu lực |
| Transform | `EnrichedEvent → CalculatedEvent` | Đã rõ tiền tệ, đơn vị, cách làm tròn | Trường phái sinh có công thức và phiên bản |
| Filter | `CalculatedEvent → 0 hoặc 1 Event` | Predicate dùng các trường đã sẵn có | Giữ/loại theo đúng giá trị nghiệp vụ được yêu cầu |
| Assign window | `Event → (Key, Window, Event)` | Có event time hợp lệ | Gắn đúng cửa sổ thời gian và chính sách late event |
| Group/Aggregate | `Stream<Event> → Map<Key, Result>` | Khóa ổn định, phép gộp được quy định | Tổng hợp đúng; kết quả không lộ accumulator khả biến |
| Sink | `Result → output` | Đầu ra đạt hợp đồng schema và phiên bản | Lưu/đẩy kết quả theo yêu cầu idempotency hoặc cập nhật |

Thứ tự mặc định phụ thuộc bài toán; bảng trên là một khung thiết kế, **không phải** quy tắc bắt buộc cho mọi hệ thống. Chẳng hạn, có thể lọc cờ hủy trước parse để tiết kiệm chi phí **nếu** chính sách nói rằng giao dịch hủy không cần kiểm tra các trường còn lại. Nếu cần kiểm toán mọi bản ghi nhận được, phải validate và ghi nhận lỗi trước khi loại bản ghi hủy.

### Đặt tên gắn với ý nghĩa, không chỉ động từ

Tên `normalize` quá chung chung dễ che giấu thứ tự. Nên ưu tiên `parseAmount`, `canonicalizeRegion`, `convertCurrency`, `applyDiscount`, `roundMoney`, `filterMinimumNetAmount`, `assignEventTimeWindow`. Nhìn tên người đọc biết giá trị nào cần có trước và giá trị nào được tạo ra.

Khi có thể, hãy dùng kiểu trung gian khác nhau, ví dụ `RawSale`, `ParsedSale`, `CanonicalSale`; compiler sẽ ngăn đưa dữ liệu chưa parse vào hàm chỉ nhận giá trị số. Nhưng nếu hai stage cùng nhận và trả `CanonicalSale`, thứ tự nghiệp vụ vẫn phải được ghi rõ và kiểm thử.

## 4. Khi nào đổi thứ tự làm kết quả khác?

Hai phép biến đổi `A` và `B` chỉ có thể hoán đổi nếu cùng miền dữ liệu, cùng chính sách lỗi và thỏa điều kiện:

\[
A(B(x)) = B(A(x))
\]

trên mọi đầu vào được chấp nhận. Đây là **tính giao hoán**. Điều kiện ấy thường không đúng trong xử lý dữ liệu thực tế.

### 4.1. Lọc trước và sau phép tính

Giả sử một đơn có tiền gốc 105, giảm giá 10%, và yêu cầu “chỉ lấy đơn có tiền **sau giảm** từ 100 trở lên”.

```text
Đúng:   105 -> giảm 10% = 94,50 -> lọc >= 100 -> loại
Sai:    105 -> lọc >= 100 (giữ) -> giảm 10% = 94,50 -> giữ
```

Vì predicate phụ thuộc số tiền sau giảm, nó phải chạy **sau** phép giảm. Ngược lại, lọc `cancelled == false` có thể được đẩy lên trước nếu trạng thái hủy độc lập với các phép biến đổi sau và chính sách kiểm toán cho phép.

### 4.2. Làm tròn trước và sau phép tính

Với `BigDecimal("10.005")` và chiết khấu 10%, dùng `HALF_UP` và làm tròn kết quả cuối về hai chữ số:

```text
Làm tròn trước: 10.005 -> 10.01 -> * 0.90 = 9.009 -> 9.01
Giảm trước:     10.005 -> * 0.90 = 9.0045 -> làm tròn = 9.00
```

Kết quả khác nhau vì làm tròn **không giao hoán** với phép nhân. Phải quy định làm tròn từng dòng, từng hóa đơn, hay chỉ làm tròn tổng và dùng đơn vị tiền phù hợp. Không thay `BigDecimal` bằng `double` nếu bài toán yêu cầu độ chính xác thập phân.

### 4.3. Chuẩn hóa trước khi so sánh hoặc join

```text
" hcm " == "HCM"                    -> false
canonicalize(" hcm ") == "HCM"       -> true
```

Join theo mã vùng phải dùng khóa đã chuẩn hóa trên **cả hai phía**, theo cùng phiên bản quy tắc. Nếu join trước khi làm sạch, có thể bỏ sót bản ghi; nếu chuẩn hóa quá mạnh làm hai ID khác nhau trở thành một, có thể ghép sai thực thể. Vì thế chuẩn hóa cần giữ ngữ nghĩa, không tự xóa số 0 đầu mã định danh hoặc thay giá trị thiếu bằng một khóa giả.

### 4.4. Khử trùng lặp trước hay sau chuẩn hóa

Hai ID sự kiện `" ev-01 "` và `"ev-01"` có thể là một sự kiện theo hợp đồng nguồn. Nếu khử trùng lặp theo chuỗi thô, cả hai vẫn được giữ. Nếu chuẩn hóa ID đúng quy tắc rồi khử trùng lặp, chỉ một ID logic được xét.

Tuy nhiên, **không được tùy tiện chọn bản ghi đầu tiên** khi hai bản ghi trùng ID nhưng payload xung đột. Chính sách phải quyết định reject/quarantine, ưu tiên phiên bản mới, hay dùng sequence number và nguồn tin cậy. Khử trùng lặp là thao tác **giữ trạng thái và phụ thuộc thứ tự/quy tắc phân xử**.

### 4.5. Sắp xếp và giới hạn số phần tử

```java
List<Integer> scores = List.of(70, 95, 80);

List<Integer> topTwo = scores.stream()
    .sorted(Comparator.reverseOrder())
    .limit(2)
    .toList(); // [95, 80]

List<Integer> firstTwoSorted = scores.stream()
    .limit(2)
    .sorted(Comparator.reverseOrder())
    .toList(); // [95, 70]
```

`sorted().limit(2)` nghĩa là **chọn 2 điểm cao nhất**; `limit(2).sorted()` chỉ **sắp xếp 2 điểm xuất hiện đầu tiên**. Cả hai đều hợp lệ về cú pháp nhưng khác yêu cầu nghiệp vụ.

### 4.6. Aggregate trước hay sau việc loại bỏ bản ghi

Đối với doanh thu ròng, phải định nghĩa số tiền nào được cộng: các giao dịch chưa hủy, đã chuyển đổi tiền tệ, đã áp chiết khấu hay gồm cả hoàn tiền. Nếu cộng trước rồi mới lọc sự kiện hủy, bạn không thể khôi phục đúng tổng bằng một bộ lọc trên dòng kết quả đã gộp, trừ khi accumulator còn đủ thông tin để loại chính xác phần đã cộng.

**Nguyên tắc:** thao tác mất thông tin (`filter`, `distinct`, `groupBy`, `aggregate`, `round`, `limit`) cần được đặt sau những bước đòi hỏi thông tin mà nó sẽ làm mất; nếu thay đổi thứ tự vì tối ưu, phải chứng minh được kết quả tương đương.

## 5. Biểu diễn quan hệ phụ thuộc như đồ thị

Khi số stage tăng, một danh sách tuyến tính có thể che giấu các bước độc lập và nhánh lỗi:

```mermaid
flowchart TD
    A["Raw sale + source metadata"] --> B["Validate / Parse"]
    B -->|Hợp lệ| C["Normalize ID & region"]
    B -->|Sai| E["Quarantine + reason"]
    C --> D["Deduplicate theo ID chuẩn"]
    D --> F["Enrich theo thời điểm sự kiện"]
    F --> G["Tính số tiền / chiết khấu / làm tròn"]
    G --> H["Filter theo điều kiện số tiền ròng"]
    H --> I["Assign event-time window"]
    I --> J["Group & aggregate"]
    J --> K["Xuất snapshot kết quả"]
    A --> L["Metric tổng số bản ghi nhận"]
    E --> M["Metric lỗi / theo dõi"]
    K --> N["Metric kết quả"]
```

Các cạnh trong đồ thị thể hiện điều kiện **phải có trước** (*happens-before* ở mức logic), chứ không buộc mọi nhánh chạy tuần tự. Chẳng hạn đếm số bản ghi raw có thể thực hiện song song với các bước parse nếu số liệu đếm không phụ thuộc kết quả parse.

Đồ thị giúp xác định:

- **Điểm tạo ngữ nghĩa:** parse sinh số/ngày; normalize sinh khóa chuẩn; enrich sinh thông tin tham chiếu; transform sinh số tiền sau giảm.
- **Điểm mất thông tin:** filter bỏ bản ghi; distinct bỏ bản sao; aggregate mất chi tiết từng giao dịch; làm tròn mất chữ số.
- **Điểm yêu cầu trạng thái:** deduplicate cần nhớ ID; join cần bảng tham chiếu; window cần trạng thái cửa sổ và chính sách late data.
- **Điểm phát lỗi:** mỗi stage cần quyết định dừng batch, cô lập bản ghi, retry có kiểm soát hoặc đưa vào luồng lỗi.

## 6. Java 17: ví dụ pipeline có thứ tự và kiểu rõ ràng

Giả sử hệ thống nhận các giao dịch có `eventId`, `region`, `amount`, `eventTime` và `cancelled`. Yêu cầu: bỏ giao dịch đã hủy; chỉ nhận tiền không âm với định dạng thập phân hai chữ số; chuẩn hóa mã vùng; giảm 10% cho tất cả giao dịch được nhận; làm tròn tiền sau giảm về hai chữ số; gom tổng theo **khu vực và cửa sổ event time 5 phút**.

Đoạn mã sau có thể đặt nguyên vào `OrderedTransformDemo.java` và chạy bằng Java 17. Để tập trung vào thứ tự stage, ví dụ **giả định sự kiện đã được khử trùng lặp ở upstream**. Ở môi trường vận hành, phải bổ sung stage dedup và chính sách lỗi/khôi phục riêng trước aggregate.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class OrderedTransformDemo {
    record RawSale(
        String eventId,
        String regionRaw,
        String amountRaw,
        String eventTimeRaw,
        boolean cancelled
    ) {}

    record ParsedSale(
        String eventId,
        String regionRaw,
        BigDecimal amount,
        Instant eventTime
    ) {}

    record Sale(
        String eventId,
        String region,
        BigDecimal amount,
        Instant eventTime
    ) {}

    record WindowKey(String region, Instant windowStart) {}

    // Stage 1: chuyển chuỗi thành giá trị có kiểu; lỗi phải được
    // xử lý ở ranh giới ingestion/quarantine trong hệ thống thực.
    static ParsedSale parse(RawSale raw) {
        Objects.requireNonNull(raw, "raw");

        String id = Objects.requireNonNull(
            raw.eventId(), "eventId").strip();
        String region = Objects.requireNonNull(
            raw.regionRaw(), "regionRaw").strip();
        String amount = Objects.requireNonNull(
            raw.amountRaw(), "amountRaw").strip();
        String time = Objects.requireNonNull(
            raw.eventTimeRaw(), "eventTimeRaw").strip();

        if (id.isBlank() || region.isBlank()) {
            throw new IllegalArgumentException("Blank eventId/region");
        }
        if (!amount.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException("Invalid amount: " + amount);
        }

        return new ParsedSale(
            id,
            region,
            new BigDecimal(amount),
            Instant.parse(time)
        );
    }

    // Stage 2: biến mã vùng thô thành khóa canonical.
    static Sale canonicalizeRegion(ParsedSale input) {
        String key = input.regionRaw().toUpperCase(Locale.ROOT);

        String canonical = switch (key) {
            case "HCM", "TP.HCM" -> "HCM";
            case "HN", "HA NOI" -> "HN";
            default -> throw new IllegalArgumentException(
                "Unknown region: " + input.regionRaw());
        };

        return new Sale(
            input.eventId(), canonical,
            input.amount(), input.eventTime()
        );
    }

    // Stage 3: dùng số tiền đã parse; làm tròn sau chiết khấu.
    static Sale applyTenPercentDiscount(Sale sale) {
        BigDecimal net = sale.amount()
            .multiply(new BigDecimal("0.90"))
            .setScale(2, RoundingMode.HALF_UP);

        return new Sale(
            sale.eventId(), sale.region(), net, sale.eventTime()
        );
    }

    // Stage 4: gán cửa sổ theo event time, không theo giờ xử lý.
    static WindowKey fiveMinuteWindow(Sale sale) {
        long startSecond =
            Math.floorDiv(sale.eventTime().getEpochSecond(), 300L) * 300L;

        return new WindowKey(
            sale.region(),
            Instant.ofEpochSecond(startSecond)
        );
    }

    static Map<WindowKey, BigDecimal> run(List<RawSale> input) {
        Objects.requireNonNull(input, "input");

        Map<WindowKey, BigDecimal> working = input.stream()
            .filter(raw -> !raw.cancelled())
            .map(OrderedTransformDemo::parse)
            .map(OrderedTransformDemo::canonicalizeRegion)
            .map(OrderedTransformDemo::applyTenPercentDiscount)
            .collect(Collectors.groupingBy(
                OrderedTransformDemo::fiveMinuteWindow,
                Collectors.reducing(
                    BigDecimal.ZERO, Sale::amount, BigDecimal::add
                )
            ));

        return Map.copyOf(working);
    }

    public static void main(String[] args) {
        List<RawSale> source = List.of(
            new RawSale(
                "e-1", " hcm ", "100.00",
                "2026-11-29T01:01:00Z", false
            ),
            new RawSale(
                "e-2", "HN", "50.00",
                "2026-11-29T01:03:00Z", false
            ),
            new RawSale(
                "e-3", "HCM", "200.00",
                "2026-11-29T01:06:00Z", true
            ),
            new RawSale(
                "e-4", "TP.HCM", "20.00",
                "2026-11-29T01:04:00Z", false
            )
        );

        Map<WindowKey, BigDecimal> result = run(source);

        WindowKey hcm = new WindowKey(
            "HCM", Instant.parse("2026-11-29T01:00:00Z"));
        WindowKey hn = new WindowKey(
            "HN", Instant.parse("2026-11-29T01:00:00Z"));

        // HCM = 100 * 0.90 + 20 * 0.90 = 108.00.
        // HN  = 50 * 0.90 = 45.00.
        if (result.size() != 2
                || result.get(hcm).compareTo(new BigDecimal("108.00")) != 0
                || result.get(hn).compareTo(new BigDecimal("45.00")) != 0) {
            throw new AssertionError("Wrong grouped totals: " + result);
        }

        System.out.println("HCM: " + result.get(hcm));
        System.out.println("HN: " + result.get(hn));
    }
}
```

Kết quả mong đợi:

```text
HCM: 108.00
HN: 45.00
```

### Vì sao thứ tự này có ý nghĩa?

1. `filter(raw -> !raw.cancelled())` được thực hiện trước parse vì **yêu cầu ví dụ** loại giao dịch hủy hoàn toàn. Trong thực tế, nếu mọi giao dịch nhận vào đều phải được kiểm toán, hãy ghi và kiểm tra raw trước bước này.
2. `parse` kiểm tra và chuyển amount, event time sang `BigDecimal` và `Instant` trước mọi phép tính; từ đó các stage sau không tự đoán locale, đơn vị hoặc múi giờ.
3. `canonicalizeRegion` thống nhất các alias `" hcm "` / `"TP.HCM"` thành `HCM` trước khi group; nhóm HCM không bị tách do khác định dạng.
4. `applyTenPercentDiscount` tạo `Sale` mới, không sửa dữ liệu đã parse hoặc object đầu vào, và làm tròn theo chính sách của ví dụ **trước khi cộng**.
5. `fiveMinuteWindow` tính đầu cửa sổ bằng epoch seconds và `Math.floorDiv`, tránh lệch với mốc trước năm 1970; timestamp chính là **event time** từ nguồn, không phải `Instant.now()`.
6. `groupingBy` gom và `reducing` cộng đúng theo khóa `(region, windowStart)`; accumulator chỉ ở trong phép collect, sau đó được bao bằng `Map.copyOf` để không lộ bản đồ có thể sửa.
7. Kiểm tra kết quả qua khóa cụ thể vì thứ tự duyệt của `Map.copyOf` **không được bảo đảm**. Kết quả kiểm tra theo giá trị bằng `compareTo` của `BigDecimal` để tránh phụ thuộc scale khi chỉ cần so sánh giá trị số.

Ví dụ có quy tắc giảm giá chung và amount không âm. Nếu áp dụng thuế, nhiều mức chiết khấu, hoàn tiền, đổi tỷ giá hoặc quy tắc phân bổ số dư làm tròn, phải bổ sung các stage và tiêu chí số học theo yêu cầu nghiệp vụ; không tự suy ra công thức từ thứ tự code có sẵn.

### Sử dụng kiểu trung gian để hạn chế tráo stage

`ParsedSale` còn giữ mã vùng thô; `canonicalizeRegion` mới trả về `Sale` chứa mã chuẩn. Vì thế không thể gọi `applyTenPercentDiscount` trực tiếp với `RawSale` bằng một thao tác map hợp lệ về kiểu. Compiler giúp ngăn một phần lỗi thứ tự; với các bước cùng nhận/trả `Sale`, review hợp đồng và kiểm thử vẫn cần thiết.

## 7. Kết hợp các hàm bằng `Function`, `compose` và `andThen`

Với những phép thuần (*pure function*), Java có thể biểu diễn pipeline như phép hợp thành:

```java
import java.util.function.Function;
import java.util.function.UnaryOperator;

// Sử dụng các record và hàm static của OrderedTransformDemo.
Function<ParsedSale, Sale> normalize =
    OrderedTransformDemo::canonicalizeRegion;
UnaryOperator<Sale> discount =
    OrderedTransformDemo::applyTenPercentDiscount;

Function<ParsedSale, Sale> normalizeThenDiscount =
    normalize.andThen(discount);

// Tương đương:
Function<ParsedSale, Sale> sameOrder =
    discount.compose(normalize);
```

- `f.andThen(g)` nghĩa là **làm f trước rồi g**: `g(f(x))`.
- `f.compose(g)` nghĩa là **làm g trước rồi f**: `f(g(x))`.
- Phép hợp thành hợp lệ về kiểu **không tự bảo đảm** hợp lệ về nghiệp vụ; cần đặt tên phản ánh thứ tự và giữ các hàm không gây tác dụng phụ.

Có thể đặt các stage nghiệp vụ vào các hàm có tên, sau đó tạo một pipeline đọc được từ trái sang phải:

```java
Function<ParsedSale, Sale> transform =
    ((Function<ParsedSale, Sale>)
        OrderedTransformDemo::canonicalizeRegion)
    .andThen(OrderedTransformDemo::applyTenPercentDiscount);
```

Phép hợp thành hữu ích khi muốn dùng chung một nhóm xử lý ở batch và streaming hoặc cấu hình một chuỗi biến đổi có kiểm soát. Tuy nhiên, đừng viết một chuỗi `andThen` quá dài mà không giữ tên stage, version và cách xử lý lỗi: khả năng đọc vẫn là yêu cầu chính.

## 8. Stream API: phân biệt pipeline logic và hành vi thực thi

### 8.1. Lười thực thi và terminal operation

`map`, `filter`, `flatMap`, `sorted` là các *intermediate operation*. Chúng thường không xử lý dữ liệu ngay khi được khai báo. `toList`, `collect`, `count`, `reduce` và `forEach` là *terminal operation* kích hoạt việc lấy kết quả.

```java
Stream<String> pipeline = List.of(" a ", " b ").stream()
    .map(String::strip);       // Chưa nhất thiết xử lý phần tử nào.

List<String> result = pipeline.toList(); // Terminal operation.
```

Một stream đã được terminal operation tiêu thụ không thể dùng lại; muốn chạy lần nữa hãy tạo stream mới từ nguồn dữ liệu. Đồng thời, tránh đặt side effect vào `map` hoặc `peek` để dựa vào thứ tự log: JVM có thể tối ưu và không gọi mọi hành động trung gian trong một số trường hợp (ví dụ `count` trên nguồn có kích thước biết trước).

### 8.2. `map`, `filter` và `flatMap`

- `map(f)` tạo một đầu ra cho mỗi phần tử đi qua (một-một).
- `filter(p)` giữ hoặc loại một phần tử (một-không).
- `flatMap(f)` có thể tạo 0, 1 hoặc nhiều phần tử từ một phần tử (một-nhiều).

Ví dụ một đơn chứa nhiều dòng hàng:

```java
record Order(String id, List<String> skus) {}

List<String> allSkus = List.of(
    new Order("o1", List.of("A", "B")),
    new Order("o2", List.of("C"))
).stream()
    .flatMap(order -> order.skus().stream())
    .toList(); // [A, B, C]
```

Nếu cần gắn `orderId` cho từng SKU để truy vết, tạo record chứa cả hai trường **trước khi làm phẳng**, thay vì giữ một danh sách SKU không còn xác định được nguồn.

### 8.3. `distinct`, `sorted`, `limit` và `skip` là các bước nhạy thứ tự

`distinct` dùng `equals` của phần tử để nhận diện trùng lặp; record có thể hữu ích cho value equality nhưng trùng nghiệp vụ theo `eventId` đòi hỏi cơ chế riêng và giải quyết payload xung đột.

`sorted` cần so sánh theo quy tắc rõ ràng. Nếu nhiều bản ghi bằng điểm, nên bổ sung khóa phụ ổn định (ví dụ `eventId`) khi cần top N tái lập được.

`limit` và `skip` phụ thuộc encounter order; với stream không có thứ tự, khái niệm “N bản ghi đầu” không còn có ý nghĩa ổn định. Đừng dùng `limit` để chọn “mới nhất” nếu chưa có `sorted` hoặc một hợp đồng order từ nguồn.

### 8.4. Parallel stream và tác dụng phụ

`parallelStream()` có thể xử lý các phần tử đồng thời; **thứ tự chạy callback không được bảo đảm** ngay cả khi kết quả cuối cùng của một operation còn tuân theo encounter order. Không dùng biến cộng dồn chung như sau:

```java
// Sai khi chạy song song: shared mutation.
List<BigDecimal> amounts = List.of(
    new BigDecimal("10.00"), new BigDecimal("20.00"));

BigDecimal[] sum = { BigDecimal.ZERO };
amounts.parallelStream()
    .forEach(value -> sum[0] = sum[0].add(value));
```

Cách an toàn hơn là một reduction không sửa trạng thái chung:

```java
BigDecimal total = amounts.parallelStream()
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

Với `reduce` hoặc `collect` chạy song song, hàm kết hợp phải đáp ứng hợp đồng của API, đặc biệt tính **kết hợp** (*associativity*) và phần tử đồng nhất (*identity*). Tổng `BigDecimal` bằng phép cộng chính xác phù hợp về mặt giá trị; còn phép cộng số dấu phẩy động `double` có thể tạo khác biệt làm tròn theo cách chia nhóm. Những phép gộp phụ thuộc thứ tự (ví dụ ghép chuỗi phân biệt thứ tự hoặc chọn “bản ghi cuối”) cần chính sách và collector phù hợp.

`forEachOrdered` áp dụng hành động theo encounter order của stream có thứ tự, nhưng điều đó không biến mọi side effect trở nên an toàn khi xử lý song song và không bảo đảm giao dịch ghi ngoài hệ thống. Với dữ liệu lớn hoặc phân tán, ưu tiên phép biến đổi không có tác dụng phụ và sink hỗ trợ idempotency.

## 9. Sắp xếp thứ tự giữa filter, join, group và aggregate

### Filter có thể đẩy lên sớm khi nào?

Đẩy filter lên trước giảm số phần tử cho các stage đắt tiền như join hoặc phân tích văn bản. Nhưng chỉ được làm khi predicate:

1. Chỉ phụ thuộc những trường **đã tồn tại** và có ngữ nghĩa không thay đổi bởi những stage bị vượt qua.
2. Không làm mất bản ghi cần ghi nhận lỗi, metric, hoặc audit trước đó.
3. Không thay đổi ý nghĩa của phép join, group hay giới hạn mẫu theo yêu cầu nghiệp vụ.
4. Không đổi hành vi lỗi có ý nghĩa hoặc quy tắc xử lý ngoại lệ của pipeline.

Ví dụ, lọc `isActive` trước một phép chuẩn hóa khu vực có thể tương đương về dữ liệu giữ lại nếu trạng thái active đã đáng tin cậy. Nhưng lọc `netAmount >= 100` trước `calculateNetAmount` là sai ngữ nghĩa.

### Join cần chuẩn hóa khóa và xác định thời điểm

Join hai luồng đơn hàng và hồ sơ khách hàng thường cần thứ tự:

```text
parse key -> canonicalize key -> validate -> join by key + valid time
   -> derive customer attributes -> filter by derived attributes
```

Nếu dùng khách hàng hiện tại cho giao dịch lịch sử mà không xét thời gian hiệu lực, kết quả join có thể sai dù khóa trùng hoàn hảo. Trong streaming, join có state, TTL, watermark và khả năng bản ghi đối ứng đến muộn; cách quyết định khi thiếu match phải được viết thành chính sách.

### Group/Aggregate không nên xóa dấu vết quá sớm

Trước khi group, hãy bảo đảm mọi trường dùng làm khóa đã đạt dạng chuẩn. Trước khi aggregate, hãy chắc chắn các yếu tố ảnh hưởng số tiền (đơn vị, tỷ giá, giảm giá, thuế, hoàn tiền, làm tròn) đã có thứ tự chính xác.

Nếu cần tính cả số lượng bản ghi và số lượng lỗi, nên phát metric tại các ranh giới thích hợp hoặc dùng accumulator chứa đủ số đếm. Sau khi chỉ còn một số tiền tổng, không thể suy ra có bao nhiêu giao dịch bị loại, bị sửa hoặc được suy đoán.

### Xác định thứ tự khi có phép không phụ thuộc nhau

Nếu hai phép sửa định dạng tác động lên các trường độc lập và đều là hàm thuần, có thể đổi thứ tự:

```text
trim(region) và normalize(customerName)
```

Nhưng phép parse amount và quyết định currency conversion có thể **phụ thuộc lẫn nhau**: số `100` ở JPY và USD có ý nghĩa khác nhau. Đổi thứ tự là an toàn chỉ khi có cùng dữ liệu tham chiếu, cùng quy tắc lỗi và kết quả toán học tương đương trên tất cả giá trị hợp lệ.

## 10. Thứ tự trong batch, streaming và xử lý phân tán

### 10.1. Batch: cố định đầu vào và phiên bản quy tắc

Một batch thường có tập bản ghi xác định. Nên ghi nhận `batchId`, phiên bản schema, phiên bản canonicalization, bảng tham chiếu/tỷ giá và quy tắc làm tròn. Thứ tự công đoạn cần thể hiện trong code và metadata pipeline. Nếu thay phiên bản, cần có thể so sánh đầu ra cũ/mới và giải thích phần khác biệt.

Tập đầu vào cố định **không tự bảo đảm** kết quả luôn tái lập: nếu phép aggregate chọn phần tử đầu tiên từ `HashMap` hoặc từ nguồn không có thứ tự, kết quả có thể thay đổi. Khi quy tắc yêu cầu “bản ghi mới nhất”, phải dùng timestamp + tie breaker cụ thể.

### 10.2. Streaming: hai đồng hồ và thứ tự đến

Trong streaming, sự kiện có hai thời điểm đáng chú ý:

- **Event time:** thời điểm sự kiện thật sự xảy ra theo nguồn, sau khi parse và xác định timezone.
- **Processing time:** thời điểm hệ thống nhận/xử lý; chịu ảnh hưởng mạng, backlog, backpressure và retry.

Nếu gán cửa sổ trước khi parse event time hoặc thay event time bằng processing time, một sự kiện trễ có thể bị tính vào cửa sổ sai. Thường cần:

```text
decode -> validate -> parse eventTime -> normalize key
-> deduplicate theo eventId -> enrich đúng eventTime
-> derive -> assign window -> aggregate -> publish/update
```

Thứ tự thực tế của dedup, enrich và window còn tùy khóa duy nhất, nhu cầu phiên bản và thiết kế state. Một retry mang cùng `eventId` không được cộng hai lần chỉ vì đến ở hai thời điểm xử lý khác nhau.

Watermark và chính sách allowed lateness quyết định khi nào kết quả cửa sổ được coi là đủ điều kiện công bố. Nếu sau đó vẫn nhận late event, cần có quy ước **drop/quarantine**, **update/upsert**, hoặc **retraction + kết quả mới**. Không sửa ngầm object kết quả đã phát để người nhận hiểu lầm nó chưa từng thay đổi.

### 10.3. Phân tán: thứ tự toàn cục thường không tồn tại

Một pipeline chia partition theo `customerId` hoặc `region` có thể giữ một thứ tự cục bộ nhưng không có thứ tự toàn hệ thống. Hai operator có thể xử lý các partition khác nhau đồng thời. Không dựa vào thứ tự log hoặc thứ tự kết quả `HashMap` để xác định nghiệp vụ.

Cần phân biệt:

- **Thứ tự theo khóa:** mỗi khóa có thể dùng sequence number/event time và cách giải quyết đến trễ để có quy tắc xác định.
- **Tính kết hợp của phép gộp:** aggregate nhiều partition cần hàm gộp cho kết quả đúng khi chia nhóm khác nhau.
- **Version của dữ liệu tham chiếu:** cùng một sự kiện xử lý ở hai node phải sử dụng chính sách tương thích, đặc biệt khi replay.
- **Ngữ nghĩa giao hàng:** at-least-once có thể phát lặp; exactly-once phụ thuộc toàn bộ ranh giới operator/state/sink chứ không chỉ một lệnh Stream.
- **Backpressure:** chậm xử lý làm tăng trễ, khiến việc tra dữ liệu “mới nhất” theo processing time càng dễ sai so với tra theo event time.

Ở quy mô lớn, có thể gộp hoặc đẩy sớm một số stage để giảm lượng dữ liệu truyền, nhưng chỉ sau khi đã kiểm chứng tính tương đương và điều kiện cạnh tranh/state.

## 11. Thứ tự xử lý lỗi cũng là hợp đồng

Một pipeline ngắn gọn như `stream.map(parse).map(normalize).collect(...)` sẽ thường dừng terminal operation khi một phần tử gây exception. Điều đó phù hợp với batch yêu cầu **fail-fast**, nhưng có thể không phù hợp khi muốn tiếp tục xử lý bản ghi hợp lệ và giữ bản ghi lỗi.

Các lựa chọn cần xác định:

| Chính sách | Cách hoạt động | Tác động đến thứ tự |
| --- | --- | --- |
| Fail-fast | Dừng job khi gặp lỗi, báo nguyên nhân | Cần biết stage nào được coi là bắt buộc |
| Quarantine theo bản ghi | Bản ghi lỗi đi sang luồng riêng với dữ liệu gốc và `stageId` | Không được lọc âm thầm trước khi ghi nhận lỗi cần audit |
| Retry | Chạy lại bước tạm thời lỗi theo giới hạn đã định | Retry không được nhân đôi side effect hoặc aggregate |
| Fallback | Dùng giá trị thay thế theo hợp đồng | Nếu fallback là suy đoán, phải gắn cờ; có thể làm thay đổi filter/group |
| Backfill | Chạy lại sau khi có dữ liệu hoặc quy tắc được sửa | Cần biết version và stage đã xử lý đến đâu |

Có thể tách kết quả của từng stage thành kiểu như `Result<T, Error>` hoặc record chứa `success/error` để định tuyến một cách tường minh. Khi parse thất bại, giữ `rawEventId`, `stageId`, `ruleVersion`, reason và nguồn đầu vào; không chỉ thay mọi lỗi bằng `null` rồi cho đi qua filter.

Các stage có side effect (ghi database, gửi queue, gọi HTTP) cần chú ý rollback/compensation, idempotency key và thời điểm commit. Sắp xếp các thao tác ấy theo một hợp đồng giao dịch thay vì đặt chúng tùy tiện trong `peek`.

## 12. Kiểm chứng thứ tự bằng ví dụ và bất biến

Một test tốt cần chứng minh thứ tự đang có tác dụng thật, thay vì chỉ kiểm tra pipeline trả ra một danh sách không rỗng.

| Tình huống | Dữ liệu thử | Kết quả cần kiểm |
| --- | --- | --- |
| Lọc sau giảm giá | Giá gốc 105, giảm 10%, lọc `net >= 100` | Loại vì net 94,50 |
| Làm tròn | Giá 10.005, giảm 10%, làm tròn `HALF_UP` sau giảm | 9.00, khác 9.01 khi làm tròn trước |
| Chuẩn hóa trước group | `" hcm "` và `"TP.HCM"` | Cùng nhóm HCM |
| Chuẩn hóa trước dedup | ID `" e-1 "` và `"e-1"` | Cùng khóa logic; xử lý xung đột payload theo chính sách |
| `sorted` trước `limit` | `[70, 95, 80]` | Top 2 = `[95, 80]` |
| Hủy trước aggregate | Giao dịch 200 đã hủy | Không vào tổng tiền nếu chính sách loại hủy |
| Cửa sổ event time | Event `01:04:59Z` và `01:05:00Z` | Hai cửa sổ 5 phút khác nhau |
| Replay | Cùng input + cùng bảng tham chiếu + version | Cùng tập kết quả theo khóa và giá trị |
| Xử lý song song | Tổng nhiều giao dịch cùng vùng | Không sai do shared mutation |
| Dữ liệu lỗi | Amount sai định dạng | Fail-fast hoặc quarantine theo hợp đồng, không âm thầm thành 0 |

### Kiểm tra ranh giới cửa sổ và kết quả mẫu

Với class `OrderedTransformDemo` đã định nghĩa:

```java
OrderedTransformDemo.Sale atBoundary =
    new OrderedTransformDemo.Sale(
        "e-9", "HCM", new BigDecimal("1.00"),
        Instant.parse("2026-11-29T01:05:00Z")
    );

OrderedTransformDemo.WindowKey key =
    OrderedTransformDemo.fiveMinuteWindow(atBoundary);

if (!key.windowStart().equals(
        Instant.parse("2026-11-29T01:05:00Z"))) {
    throw new AssertionError("Event assigned to wrong window");
}
```

Có thể bổ sung ca `01:04:59.999Z` thuộc cửa sổ `01:00Z`. Khi kết quả là Map, so sánh bằng khóa và giá trị thay vì dựa vào thứ tự duyệt ngẫu nhiên.

### Một số bất biến hữu ích

1. **Bất biến về canonicalization:** `canonicalize(canonicalize(x)) = canonicalize(x)` với mọi giá trị hợp lệ, nếu hàm đầu vào/đầu ra cùng miền và quy tắc idempotent.
2. **Bất biến số lượng sau filter:** số bản ghi giữ lại + số bản ghi bị loại + số bản ghi lỗi phải khớp số bản ghi đã nhận tại ranh giới tính toán tương ứng; lưu ý việc `flatMap` có thể làm tăng số dòng.
3. **Bất biến về tổng:** nếu không có filter/giảm giá và không có trùng, tổng theo nhóm bằng tổng toàn bộ amount hợp lệ theo chính sách làm tròn tương thích.
4. **Bất biến về dedup:** replay sự kiện cùng ID, cùng nội dung không được tăng tổng; ID trùng khác payload phải tạo quyết định được truy vết.
5. **Bất biến nguồn gốc:** mỗi kết quả tổng hợp phải liên hệ được với rule version, cửa sổ và tập khóa đầu vào theo chính sách lưu giữ.

Những bất biến này giúp phát hiện lỗi thứ tự ngay cả khi số lượng dữ liệu đầu vào thay đổi, hoặc khi pipeline được tối ưu hóa song song.

## 13. Tối ưu hiệu năng mà không đổi ngữ nghĩa

Một số thay đổi thường được xem xét để giảm thời gian xử lý:

| Thay đổi | Khi có thể làm | Khi cần thận trọng |
| --- | --- | --- |
| Đưa filter lên sớm | Predicate độc lập với phép biến đổi bị vượt qua; không mất audit cần thiết | Predicate dựa trên giá trị phái sinh, side effect hoặc thứ tự lỗi |
| Gộp nhiều `map` | Hàm thuần, có trình tự rõ và xử lý lỗi tương đương | Gộp làm mất khả năng đo metric giữa các stage hoặc làm thay đổi exception |
| Dùng `parallelStream` | Phép toán không có shared mutation, phép gộp kết hợp đúng | Join có state, thứ tự event, chọn “bản ghi đầu/cuối” |
| Đưa projection lên trước join | Chỉ bỏ các cột không dùng cho key, rule, audit và lỗi | Cột bị bỏ cần cho condition hoặc truy vết |
| Gom nhóm cục bộ rồi merge | Aggregate hỗ trợ tính kết hợp và có đủ state | Trung bình không thể merge chỉ bằng trung bình nhóm; cần `(sum, count)` |
| Cache dữ liệu tham chiếu | Cache có version và hiệu lực theo thời gian rõ | “Latest value” làm replay phụ thuộc thời điểm chạy |
| Chuyển sang batch/partition lớn hơn | Giảm overhead trong trường hợp cho phép | Tăng độ trễ, tiêu thụ RAM hoặc thay đổi ranh giới xử lý lỗi |

Ví dụ, trung bình nhóm không được gộp bằng cách cộng hai trung bình rồi chia 2 nếu kích thước nhóm khác nhau. Accumulator đúng thường là `(sum, count)`, rồi tính `sum / count` ở bước cuối. Đây là hệ quả của **thứ tự và cách chia nhóm** khi tính aggregate phân tán.

Nên đo throughput, p95/p99 latency, allocation/GC, kích thước state và tỷ lệ lỗi trước và sau tối ưu. Một tối ưu chỉ nên được nhận khi phép kiểm thử ngữ nghĩa cho cùng kết quả hợp lệ; tốc độ nhanh hơn không bù được việc đổi kết quả báo cáo.

## 14. Mẫu checklist khi thiết kế pipeline mới

Trước khi thêm hoặc di chuyển một stage, hãy trả lời:

1. Dữ liệu đầu vào đã được parse, chuẩn hóa và xác nhận ngữ nghĩa cần thiết chưa?
2. Phép xử lý có thay đổi số bản ghi, khóa, amount, timestamp, đơn vị hay thứ tự không?
3. Predicate lọc phụ thuộc **giá trị trước** hay **giá trị sau** phép biến đổi?
4. Stage có cần state, bảng tham chiếu, version hoặc event time không?
5. Stage có phát lỗi, suy đoán giá trị, gọi hệ thống ngoài hay làm mất thông tin không?
6. Nếu chạy song song, chia partition hoặc replay, kết quả có giữ nguyên không?
7. Có test biên chứng minh sự khác biệt khi đảo hai stage nhạy cảm không?
8. Kết quả và metric có đủ nguồn gốc để giải thích vì sao một bản ghi bị giữ, loại hoặc điều chỉnh không?

Nếu chưa trả lời được câu hỏi về thứ tự, hãy viết rõ hợp đồng trước khi tối ưu hoặc rút gọn pipeline.

## 15. Bài tập vận dụng

Một hệ thống tiếp nhận dữ liệu đơn hàng từ hai nguồn có cấu trúc khác nhau:

- Nguồn A gửi `region = " TP.HCM "`, `amount = "105.00"`, timestamp ISO-8601 có offset và `cancelled = false`.
- Nguồn B gửi `region = "HCM"`, amount tính theo một đơn vị tiền khác, `eventTime` có thể đến trễ và cùng `eventId` có thể được gửi lại.
- Chính sách kinh doanh yêu cầu trừ 10% khuyến mãi, làm tròn hai chữ số, lấy đơn có **giá trị ròng từ 100 trở lên**, rồi tổng hợp theo vùng và cửa sổ event time 5 phút.

Yêu cầu:

1. Vẽ sơ đồ các stage từ ingest đến sink, ghi chú đầu vào/đầu ra và điều kiện tiên quyết cho từng stage.
2. Xác định tối thiểu ba cặp stage **không thể đảo thứ tự** nếu muốn giữ nguyên kết quả. Giải thích bằng một bản ghi cụ thể.
3. Thiết kế kiểu dữ liệu `RawOrder`, `ParsedOrder` và `CalculatedOrder` để Java ngăn một số thao tác gọi sai thứ tự.
4. Đề xuất chính sách xử lý amount có locale hoặc currency không rõ, event time không có timezone, ID trùng và dữ liệu tham chiếu đến trễ.
5. Tính kết quả cho trường hợp `amount = 105.00` cùng chính sách giảm 10% rồi lọc net từ 100; giải thích vì sao không được lọc trước.
6. Đề xuất cách gộp kết quả từ nhiều partition mà vẫn đếm được số bản ghi lỗi và số bản ghi được giữ lại.
7. Viết ít nhất năm test, trong đó có top N, ranh giới cửa sổ, replay, event trùng và phép tính không giao hoán.

**Tiêu chí hoàn thành:** người khác đọc sơ đồ và các hợp đồng stage có thể xác định chính xác phép nào phải chạy trước, phép nào độc lập, lỗi sẽ đi đâu, và vì sao kết quả vẫn đúng khi chuyển từ batch sang streaming/phân tán.

## Ghi nhớ

**Thứ tự phép biến đổi là một phần của yêu cầu nghiệp vụ**, không chỉ là cách sắp xếp lời gọi API. Trong DATA_PROCESSING, hãy mô hình hóa các stage có đầu vào/đầu ra và điều kiện rõ ràng; parse trước phép tính; chuẩn hóa khóa trước join/group; đặt filter theo đúng giá trị nó kiểm tra; xác định thời điểm làm tròn, dedup, window và aggregate. Java Collections và Stream API giúp diễn đạt các thao tác mạch lạc, nhưng tính lười, encounter order, parallel execution và state yêu cầu thêm hợp đồng và kiểm thử. Một pipeline tốt phải **đọc được thứ tự, chứng minh được kết quả và tái lập được khi xử lý lại**.

