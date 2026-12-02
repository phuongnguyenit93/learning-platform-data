# Sắp xếp theo nhiều trường với quy tắc phá hòa

Trong một pipeline dữ liệu, yêu cầu “sắp xếp các giao dịch” thường chưa đủ để tạo ra kết quả đúng và có thể tái lập. Hai giao dịch có thể cùng mức ưu tiên, cùng thời gian hoặc cùng giá trị tiền. Nếu chỉ sắp xếp theo một trường, vị trí tương đối của các bản ghi bằng nhau theo trường ấy có thể phụ thuộc thứ tự đọc dữ liệu, cách chia partition hoặc lần chạy. **Sắp xếp theo nhiều trường** xác định thứ tự ưu tiên so sánh; **quy tắc phá hòa** (*tie-breaking*) xác định phải làm gì khi một hoặc nhiều trường bằng nhau.

Trong chương **Sắp xếp và lựa chọn** của module **DATA_PROCESSING**, kỹ năng này kết nối trực tiếp với chuẩn hóa, lọc, biến đổi, gom nhóm, join, tổng hợp và chọn Top-K bằng Java Collections/Stream API. Một hợp đồng thứ tự rõ ràng cũng giúp phân trang ổn định, chọn bản ghi mới nhất theo khóa, xuất báo cáo batch có thể đối soát và hợp nhất kết quả giữa các worker phân tán. Với nguồn streaming liên tục, cần thêm ranh giới thời gian và trạng thái để biết tập dữ liệu nào đang được sắp xếp.

## 1. Thứ tự nhiều trường và quy tắc phá hòa

Giả sử cần sắp xếp yêu cầu xử lý theo hợp đồng:

1. **`priority` giảm dần**: ưu tiên lớn xử lý trước.
2. **`eventTime` tăng dần**: trong cùng mức ưu tiên, sự kiện xảy ra sớm hơn đứng trước.
3. **`amountUsd` giảm dần**: khi ưu tiên và thời gian bằng nhau, số tiền lớn hơn đứng trước.
4. **`sourceId` tăng dần**, rồi **`orderId` tăng dần**: phá hòa cuối cùng bằng định danh ổn định.

Quy tắc này gọi là so sánh **từ điển theo bộ khóa** (*lexicographic ordering*): so trường thứ nhất; nếu khác nhau, kết luận ngay; nếu bằng nhau, chuyển sang trường kế tiếp. Giá trị ở trường sau chỉ có tác dụng khi tất cả trường đứng trước đã hòa.

| Bản ghi | priority | eventTime (UTC) | amountUsd | sourceId | orderId |
|---|---:|---|---:|---|---|
| A | 9 | 08:00 | 200.00 | GW | ORD-002 |
| B | 9 | 08:00 | 200.00 | GW | ORD-001 |
| C | 9 | 08:00 | 250.00 | GW | ORD-003 |
| D | 9 | 07:00 | 100.00 | GW | ORD-004 |
| E | 8 | 06:00 | 500.00 | GW | ORD-005 |

Giả định các mốc giờ trong bảng đều thuộc **ngày 29/11/2026 theo UTC**. **Thứ tự kết quả: D → C → B → A → E.** D đứng trước vì xảy ra sớm nhất trong mức ưu tiên 9; C đứng sau D nhưng trước B/A vì số tiền lớn hơn trong cùng thời điểm 08:00; B đứng trước A vì `ORD-001` đứng trước `ORD-002` theo thứ tự mã; E đứng cuối vì có mức ưu tiên 8, mặc dù thời gian sớm và số tiền lớn.

Điểm mấu chốt: quy tắc “thời gian tăng dần” **không** được ưu tiên hơn “priority giảm dần”. Thứ tự các cột so sánh là một phần của hợp đồng nghiệp vụ.

## 2. Khóa sắp xếp, khóa nghiệp vụ và tính duy nhất

Cần phân biệt ba khái niệm:

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| **Khóa sắp xếp chính** | Xác định tiêu chí quan trọng nhất | `priority` |
| **Khóa phá hòa** | Phân biệt các bản ghi khi các tiêu chí trước bằng nhau | `eventTime`, `amountUsd`, `sourceId`, `orderId` |
| **Khóa định danh nghiệp vụ** | Xác định bản ghi/sự kiện thuộc đối tượng nào | `(sourceId, orderId)` |

Khóa sắp xếp không nhất thiết là khóa duy nhất. Hai bản ghi cùng ưu tiên vẫn là hai bản ghi khác nhau. Trong ví dụ, cặp `(sourceId, orderId)` được **giả định duy nhất và ổn định trong tập bản ghi đã chuẩn hóa**. Khi được đưa vào cuối chuỗi so sánh, cặp ấy đảm bảo hai bản ghi khác nhau có thể được phân biệt nếu các trường trước hòa.

Nếu nguồn có thể gửi nhiều phiên bản của cùng `(sourceId, orderId)`, cần **lựa chọn một phiên bản hoặc thêm revision/version ổn định** trước khi tuyên bố thứ tự là duy nhất. Việc thêm `UUID.randomUUID()` hoặc `Instant.now()` vào lúc sort **không** phải quy tắc phá hòa thích hợp cho kết quả cần tái lập: cùng một bản ghi được replay sẽ có khóa khác.

Đôi khi thứ tự chỉ cần chia thành các *nhóm bằng nhau* (ví dụ xếp hạng đồng hạng) thay vì phân biệt mọi bản ghi. Khi đó cần ghi rõ “bằng nhau theo tiêu chí xếp hạng” khác “thứ tự trình bày duy nhất”: người dùng có thể muốn mọi đơn cùng điểm đạt cùng hạng, nhưng màn hình phân trang vẫn cần một ID cuối cùng để xếp chúng vào vị trí ổn định.

## 3. Tiền điều kiện: chuẩn hóa trước khi so sánh

Một comparator đúng cú pháp vẫn có thể tạo kết quả sai nếu các trường có ngữ nghĩa chưa thống nhất.

| Trường | Hợp đồng đầu vào | Lỗi thường gặp |
|---|---|---|
| `priority` | Số nguyên trong miền mức ưu tiên đã công bố, mức lớn quan trọng hơn | Một nguồn dùng 1 là cao nhất, nguồn khác dùng 9 là cao nhất |
| `eventTime` | `Instant` của thời gian sự kiện, không phải chuỗi có múi giờ mơ hồ | So sánh chuỗi ngày giờ theo locale khác hoặc nhầm ingestion-time |
| `amountUsd` | `BigDecimal` không âm, cùng USD, không dùng `double` cho tiền | Trộn USD/EUR hoặc so sánh `"100"` và `"9"` như chuỗi |
| `sourceId` / `orderId` | ID không rỗng; quy tắc phân biệt chữ hoa/thường và chuẩn hóa nhất quán | Đổi chữ hoa ở một worker nhưng giữ nguyên ở worker khác |
| Dữ liệu thiếu | Cách xử lý `null` phải được quyết định trước | Nơi thì bỏ dòng, nơi đẩy `null` lên đầu mà không có hợp đồng |

Ví dụ `"9" > "100"` khi so sánh chuỗi theo từ điển, dù `9 < 100` về số. Chuỗi ngày `"02/12/2026"` không thể được dùng để sắp xếp toàn cục nếu chưa biết mẫu ngày và timezone. Nếu các bản ghi dùng các đơn vị tiền khác nhau, chỉ đưa `amount` vào comparator sau khi đã quy đổi hoặc phân nhóm theo currency theo quy tắc nghiệp vụ.

Một pipeline thích hợp thường đi theo trình tự:

```text
Nguồn -> parse/validate -> normalize -> filter -> tính khóa so sánh
      -> sort/Top-K -> group/join/aggregate hoặc xuất dữ liệu
```

Không phải lúc nào sort cũng đứng trước group/join. Sort phục vụ lựa chọn bản ghi mới nhất theo nhóm có thể được áp dụng **trong từng nhóm**; sort cho báo cáo thường được áp dụng **sau tổng hợp** để sắp xếp kết quả. Thời điểm đặt phép sort phụ thuộc mục tiêu và chi phí, cần nêu rõ trong hợp đồng.

## 4. Java 17: xây dựng `Comparator` nhiều cấp

Ví dụ dùng `record` bất biến để mỗi bản ghi có đủ các trường cần so sánh. Phần đọc/kiểm tra đầu vào được giả định đã bảo đảm: các trường tham gia so sánh không `null`, `priority` hợp lệ, số tiền cùng USD, và cặp định danh duy nhất.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;

record OrderRow(
    String sourceId,
    String orderId,
    int priority,
    Instant eventTime,
    BigDecimal amountUsd
) {}

final class OrderRanking {
    private OrderRanking() {}

    // Hợp đồng: priority DESC, eventTime ASC, amountUsd DESC,
    //          sourceId ASC, orderId ASC.
    static final Comparator<OrderRow> BEST_FIRST =
        Comparator.comparingInt(OrderRow::priority)
            .reversed()
            .thenComparing(OrderRow::eventTime)
            .thenComparing(
                OrderRow::amountUsd,
                Comparator.reverseOrder()
            )
            .thenComparing(OrderRow::sourceId)
            .thenComparing(OrderRow::orderId);

    static List<OrderRow> sortedCopy(List<OrderRow> input) {
        return input.stream()
            .sorted(BEST_FIRST)
            .toList();
    }
}
```

Sử dụng:

```java
List<OrderRow> input = List.of(
    new OrderRow("GW", "ORD-002", 9,
        Instant.parse("2026-11-29T08:00:00Z"),
        new BigDecimal("200.00")),
    new OrderRow("GW", "ORD-001", 9,
        Instant.parse("2026-11-29T08:00:00Z"),
        new BigDecimal("200.00")),
    new OrderRow("GW", "ORD-003", 9,
        Instant.parse("2026-11-29T08:00:00Z"),
        new BigDecimal("250.00")),
    new OrderRow("GW", "ORD-004", 9,
        Instant.parse("2026-11-29T07:00:00Z"),
        new BigDecimal("100.00")),
    new OrderRow("GW", "ORD-005", 8,
        Instant.parse("2026-11-29T06:00:00Z"),
        new BigDecimal("500.00"))
);

List<OrderRow> sorted = OrderRanking.sortedCopy(input);
List<String> ids = sorted.stream().map(OrderRow::orderId).toList();
// [ORD-004, ORD-003, ORD-001, ORD-002, ORD-005]
```

**Vì sao comparator đúng thứ tự?**

- `comparingInt(OrderRow::priority).reversed()` đảo **chỉ comparator ưu tiên đầu tiên** trước khi nối các tiêu chí khác.
- `thenComparing(OrderRow::eventTime)` dùng thứ tự tự nhiên của `Instant`: thời điểm sớm hơn đứng trước.
- `thenComparing(OrderRow::amountUsd, Comparator.reverseOrder())` đảo **riêng mức tiền**.
- Hai `thenComparing` cuối cùng dùng ID để phá hòa. Khi cặp ID là duy nhất, comparator không coi hai bản ghi khác nhau là bằng nhau sau khi so hết năm trường.

`Stream.sorted(comparator)` trả một stream sắp xếp và `toList()` tạo danh sách kết quả. Với `List` đầu vào hữu hạn, đây là cách trực quan và không sửa `input`. Nếu cần sort trực tiếp danh sách có thể thay đổi, dùng `list.sort(BEST_FIRST)`; không gọi `sort` trên `List.of(...)` hoặc danh sách do `Stream.toList()` trả về vì chúng không cho phép sửa.

### Một lỗi rất dễ gặp với `reversed()`

Hai đoạn dưới **không tương đương**:

```java
// ĐÚNG: priority giảm dần, eventTime tăng dần.
Comparator<OrderRow> c1 =
    Comparator.comparingInt(OrderRow::priority)
        .reversed()
        .thenComparing(OrderRow::eventTime);

// KHÁC HỢP ĐỒNG: đảo ngược toàn bộ chuỗi đã ghép.
Comparator<OrderRow> c2 =
    Comparator.comparingInt(OrderRow::priority)
        .thenComparing(OrderRow::eventTime)
        .reversed();
// c2: priority giảm dần, eventTime cũng giảm dần.
```

Hãy đặt `reversed()` **ngay sau comparator của trường cần đảo**, hoặc truyền `Comparator.reverseOrder()` cho một trường cụ thể. Không kết thúc toàn chuỗi bằng `reversed()` nếu chỉ muốn thay hướng một tiêu chí.

## 5. Quy tắc phá hòa đủ mạnh: từ xếp hạng đến thứ tự duy nhất

Khi comparator trả `0`, điều đó chỉ có nghĩa là **hai phần tử không phân biệt được theo chuỗi tiêu chí đã khai báo**. Nó không chứng minh hai bản ghi là cùng một sự kiện hay có cùng nội dung.

Ví dụ nếu chỉ sắp xếp theo `priority` và `eventTime`:

```java
Comparator<OrderRow> incomplete =
    Comparator.comparingInt(OrderRow::priority)
        .reversed()
        .thenComparing(OrderRow::eventTime);
```

Hai giao dịch B và C trong bảng đầu có cùng priority và eventTime nên `incomplete.compare(B, C) == 0`, mặc dù amount và ID khác nhau. Nếu bảng được lấy từ hai partition không có thứ tự đầu vào ổn định, hai giao dịch có thể đảo chỗ giữa những lần chạy. Vì vậy, khi yêu cầu thứ tự toàn phần trên tập bản ghi duy nhất, cần thêm khóa phá hòa cuối cùng **ổn định và duy nhất trong phạm vi đang sort**.

### Stable sort không thay được phá hòa

Một thuật toán sort **ổn định** giữ thứ tự tương đối ban đầu của hai phần tử khi comparator trả `0`. Với `List` có encounter order, `Stream.sorted` bảo đảm ổn định trên stream có thứ tự; `List.sort` cũng là stable sort.

Tuy nhiên, ổn định nghĩa là **giữ nguyên thứ tự đầu vào**, không có nghĩa thứ tự đầu vào luôn giống nhau:

- Tập đầu vào lấy từ `HashMap`/`HashSet` không có encounter order cần cam kết.
- Database không có `ORDER BY` không cam kết thứ tự hàng.
- Nhiều partition có thể được nhận và ghép theo thời điểm khác nhau.
- Replay hoặc chạy lại batch có thể đọc file theo thứ tự khác.

Vì thế với báo cáo phân trang, Top-K, xuất dữ liệu hoặc tái lập sau sự cố, hãy **phá hòa bằng định danh ổn định** thay vì chỉ dựa vào thuật toán sort ổn định.

### Khi nào cố ý giữ các bản ghi đồng hạng?

Trong bài toán xếp hạng nhân viên theo doanh số, có thể cần hai người bằng điểm **cùng hạng**. Khi ấy:

1. Dùng comparator thứ nhất chỉ theo **tiêu chí xếp hạng** để xác định các nhóm đồng hạng.
2. Dùng thêm **ID ổn định** trong comparator trình bày để thứ tự hiển thị/phân trang xác định.
3. Tính hạng theo tiêu chí xếp hạng, **không** gán hạng khác nhau chỉ vì hai ID khác nhau.

Phân biệt “hạng” và “vị trí trình bày” tránh vô tình phá ý nghĩa đồng hạng khi thêm tie-breaker cuối.

## 6. Hợp đồng comparator và các lỗi cần tránh

Một `Comparator` có ích trong sort, `PriorityQueue` và các cấu trúc có thứ tự phải tuân thủ quan hệ nhất quán. Những đặc tính quan trọng:

- **Phản đối xứng về dấu:** dấu của `compare(a,b)` phải ngược với dấu `compare(b,a)`.
- **Bắc cầu:** nếu `a < b` và `b < c` thì `a < c` theo comparator.
- **Nhất quán tại thời điểm dùng:** dữ liệu tham gia so sánh không đổi trong lúc sort; cùng hai giá trị và cùng cấu hình phải cho cùng kết quả.
- **Quan hệ bằng nhau theo comparator:** `compare(a,b)==0` có thể khác `a.equals(b)`. Điều đó có thể hợp lệ, nhưng phải hiểu hệ quả nếu dùng comparator làm quan hệ tương đương trong `TreeSet`/`TreeMap`.

Một số lỗi minh họa:

| Sai lầm | Vấn đề | Cách sửa |
|---|---|---|
| `(int) (a.amount - b.amount)` | Có thể tràn số hoặc mất phần thập phân | Dùng `Integer.compare`, `Long.compare`, `BigDecimal.compareTo` |
| Chỉ trả `1` hoặc `-1`, kể cả khi bằng nhau | Vi phạm hợp đồng comparator | Trả `0` khi các tiêu chí đã bằng nhau |
| Dùng `Math.random()` trong comparator | Cùng cặp bản ghi cho kết quả đổi mỗi lần | Dùng khóa xác định, bất biến |
| So sánh `"100"` và `"9"` như văn bản | Kết quả thứ tự số sai | Parse thành kiểu số trước |
| Sửa trường `priority` của phần tử đang ở `TreeSet` | Cấu trúc có thứ tự có thể bị hỏng giả định | Dùng kiểu bất biến, xóa/chèn lại đúng quy tắc |
| Chỉ compare số tiền mà quên đồng tiền | Trộn các đại lượng không tương thích | Chuẩn hóa tiền hoặc phân nhóm theo currency |
| Bỏ qua `NaN`/`Infinity` trong `double` | Thứ tự số thực có giá trị đặc biệt | Định nghĩa chính sách hợp lệ; cân nhắc `BigDecimal` cho tiền |

Với `BigDecimal`, `compareTo` so sánh giá trị số: `new BigDecimal("1.0")` và `new BigDecimal("1.00")` có `compareTo(...) == 0`, nhưng `equals(...)` có thể `false` do khác `scale`. Đây là một lý do không dùng comparator tiền để kết luận hai record là cùng một đối tượng. Nếu dùng `TreeSet<BigDecimal>` với thứ tự tự nhiên, hai số đó được coi là cùng vị trí so sánh và chỉ giữ một phần tử trong tập; cần chủ động chọn cấu trúc dữ liệu phù hợp.

## 7. Giá trị thiếu, text theo locale và khóa thời gian

### 7.1. Chính sách `null`

Nếu cho phép `eventTime` thiếu và muốn đẩy các bản ghi này xuống cuối **trong cùng nhóm priority**, có thể định nghĩa:

```java
import java.time.Instant;
import java.util.Comparator;

Comparator<OrderRow> withMissingTimes =
    Comparator.comparingInt(OrderRow::priority)
        .reversed()
        .thenComparing(
            OrderRow::eventTime,
            Comparator.nullsLast(Comparator.naturalOrder())
        )
        .thenComparing(OrderRow::sourceId)
        .thenComparing(OrderRow::orderId);
```

Trong hợp đồng này, hai bản ghi bằng priority và có eventTime `null` vẫn được phá hòa bằng ID. **`nullsLast` áp dụng cho trường thời gian**, không bắt các giá trị `null` của những trường ID khác. Nếu timestamp là bắt buộc để quyết định thứ tự nghiệp vụ, nên từ chối bản ghi thiếu trường từ bước validate thay vì âm thầm xếp cuối.

Chính sách `null` cần đồng nhất khi chuyển từ Java sang SQL/engine phân tán. Quy tắc `NULLS FIRST/LAST` mặc định có thể khác giữa cơ sở dữ liệu hoặc hướng sắp xếp; khi chuyển hệ, nên khai báo tường minh.

### 7.2. So sánh văn bản theo ngôn ngữ

Với tên người hoặc tên sản phẩm, thứ tự Unicode theo mã ký tự không nhất thiết giống thứ tự ngôn ngữ người dùng mong đợi. Java có `Collator` để sắp xếp theo locale, ví dụ:

```java
import java.text.Collator;
import java.util.Comparator;
import java.util.Locale;

Collator viCollator = Collator.getInstance(
    Locale.forLanguageTag("vi-VN")
);
Comparator<String> displayOrder =
    (a, b) -> viCollator.compare(a, b);
```

`Collator` và cấu hình collation nên được tạo/quản lý theo phạm vi sử dụng phù hợp; không chia sẻ một đối tượng mutable giữa các thread rồi đồng thời thay cấu hình. Locale, mức nhạy dấu/chữ hoa và dữ liệu collation phụ thuộc môi trường/phiên bản có thể ảnh hưởng thứ tự; cần chuẩn hóa và cố định hợp đồng nếu đầu ra phải tái lập qua các máy.

Đối với **khóa kỹ thuật** như `customerId` hoặc `orderId`, thường cần quy tắc so sánh xác định theo schema (sau chuẩn hóa ID), thay vì so sánh theo cách hiển thị tên người. Nếu comparator collation đánh giá hai chuỗi khác nhau là bằng nhau, thêm ID ổn định cuối cùng để tránh thứ tự trình bày mơ hồ, nếu hợp đồng yêu cầu.

### 7.3. Thời gian và timezone

Nên so `Instant` đã chuẩn hóa khi muốn sắp xếp theo thời điểm thực sự xảy ra. `2026-11-29T09:00:00+07:00` và `2026-11-29T02:00:00Z` là **cùng thời điểm**, dù chuỗi khác. Nếu bài toán yêu cầu sắp xếp theo ngày nghiệp vụ của chi nhánh, phải chọn `ZoneId` theo hợp đồng và chuyển sang `LocalDate` trước khi so. Không suy diễn timezone từ định dạng chuỗi hoặc ngôn ngữ người dùng.

Một số hệ thống cần phân biệt **eventTime** và **receivedAt**: hai trường cho ra những thứ tự khác nhau khi sự kiện đến trễ. Chọn một trường theo ý nghĩa nghiệp vụ, rồi dùng trường kia chỉ làm phá hòa nếu được chấp nhận và có bảo đảm ổn định.

## 8. Sắp xếp toàn bộ hay chọn Top-K?

Nếu cần mọi phần tử theo thứ tự, có thể sort toàn bộ với chi phí thông thường khoảng `O(n log n)` và bộ nhớ phụ thuộc cách triển khai/nguồn dữ liệu. Nhưng khi chỉ cần **K phần tử đứng đầu**, không nhất thiết phải sắp toàn bộ tập.

### 8.1. Cách trực quan bằng Stream API

```java
List<OrderRow> firstTen = input.stream()
    .sorted(OrderRanking.BEST_FIRST)
    .limit(10)
    .toList();
```

Đúng về ý nghĩa trên tập hữu hạn với comparator rõ ràng; tuy nhiên `sorted` là phép toán có trạng thái, nhìn chung phải xét toàn bộ nguồn trước khi khẳng định Top-K. Đừng mặc định `sorted().limit(k)` chỉ giữ K bản ghi trong RAM ở mọi triển khai.

### 8.2. Top-K bằng heap có giới hạn

Khi chỉ cần K kết quả tốt nhất, duy trì một `PriorityQueue` chứa tối đa K phần tử. Hàng đợi ưu tiên được sắp theo **phần tử tệ nhất trong K phần tử đang giữ ở đầu**, để có thể thay nhanh khi gặp phần tử tốt hơn.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

final class TopOrders {
    private TopOrders() {}

    static List<OrderRow> bestK(
            Iterable<OrderRow> source, int k) {
        if (k < 0) {
            throw new IllegalArgumentException("k must not be negative");
        }
        if (k == 0) {
            return List.of();
        }

        Comparator<OrderRow> bestFirst = OrderRanking.BEST_FIRST;
        // PQ.peek() phải là phần tử tệ nhất trong tập đang giữ.
        PriorityQueue<OrderRow> heap =
            new PriorityQueue<>(bestFirst.reversed());

        for (OrderRow candidate : source) {
            if (heap.size() < k) {
                heap.offer(candidate);
            } else if (bestFirst.compare(candidate, heap.peek()) < 0) {
                heap.poll();
                heap.offer(candidate);
            }
        }

        List<OrderRow> selected = new ArrayList<>(heap);
        selected.sort(bestFirst);
        return List.copyOf(selected);
    }
}
```

Với N bản ghi và K nhỏ hơn N, việc xử lý dùng khoảng `O(N log(K+1))` thời gian và `O(K)` bộ nhớ cho heap, cộng chi phí `O(K log K)` để sắp xếp K kết quả ở cuối. Cách viết `log(K+1)` bao gồm trường hợp K = 1 với chi phí tuyến tính. Nếu nguồn có ít hơn K phần tử thì trả toàn bộ. Điều kiện đầu vào vẫn là các bản ghi chuẩn hóa, không `null`, có định danh duy nhất nếu cần thứ tự cuối cố định.

**Vì sao chọn `bestFirst.compare(candidate, heap.peek()) < 0`?** Comparator `BEST_FIRST` đặt phần tử tốt hơn trước, tức là nó so sánh “nhỏ hơn” phần tử tệ hơn theo quy tắc sắp xếp. `heap.peek()` là phần tử tệ nhất trong K phần tử hiện tại, nên chỉ thay khi `candidate` thực sự đứng trước nó.

Lưu ý Top-K không tự khử trùng nghiệp vụ. Nếu một sự kiện được gửi hai lần, cả hai bản sao có thể chiếm hai vị trí trong K. Nên deduplicate trước khi xếp hạng khi hợp đồng yêu cầu mỗi sự kiện chỉ xuất hiện một lần.

## 9. Sắp xếp theo nhóm và chọn bản ghi mới nhất

Không phải mọi bài toán cần thứ tự toàn cục. “Lấy đơn mới nhất của từng khách hàng” là **lựa chọn theo nhóm**, cần định nghĩa thứ tự trong từng nhóm.

Ví dụ chọn bản ghi có `eventTime` lớn nhất; nếu cùng thời điểm thì chọn theo `sourceId` và `orderId` để kết quả xác định. Sau khi chuẩn hóa dữ liệu và khẳng định ID phù hợp:

```java
import java.util.Comparator;
import java.util.Map;
import java.util.function.BinaryOperator;
import java.util.stream.Collectors;

Comparator<OrderRow> latestFirst =
    Comparator.comparing(OrderRow::eventTime).reversed()
        .thenComparing(OrderRow::sourceId)
        .thenComparing(OrderRow::orderId);

// source đã được tổ chức thành các nhóm customerId bởi hợp đồng đầu vào.
// Ví dụ nếu OrderRow có trường customerId thì có thể dùng:
// Map<String, OrderRow> latestByCustomer = rows.stream().collect(
//     Collectors.toMap(
//         OrderRow::customerId,
//         java.util.function.Function.identity(),
//         BinaryOperator.minBy(latestFirst)
//     )
// );
```

Trong kiểu `OrderRow` của bài này không có `customerId` để tập trung vào năm trường sắp xếp; đoạn ghép nhóm cuối chỉ là **minh họa mẫu khi mô hình dữ liệu có khóa nhóm**. Nếu cần code chạy độc lập với record ở mục 4, có thể nhóm theo `sourceId` (đây là một bài toán khác: bản ghi mới nhất của từng nguồn):

```java
Map<String, OrderRow> latestBySource = input.stream().collect(
    Collectors.toMap(
        OrderRow::sourceId,
        java.util.function.Function.identity(),
        BinaryOperator.minBy(latestFirst)
    )
);
```

`BinaryOperator.minBy(latestFirst)` chọn phần tử **đứng trước** theo comparator, ở đây là timestamp mới hơn; khi thời gian bằng nhau, `sourceId` rồi `orderId` phá hòa. Việc dùng `maxBy` với comparator đã đảo sẽ cho kết quả ngược ý định.

Với nguồn streaming không kết thúc, không có “bản ghi mới nhất cuối cùng” cho một khóa nếu không định nghĩa cửa sổ, deadline, watermark hoặc chính sách cập nhật. Cần trạng thái per key và thời hạn giữ dữ liệu; một phép `collect` trên stream Java vô hạn không có điều kiện kết thúc sẽ không tạo kết quả cuối.

## 10. Phân trang ổn định: ORDER BY và keyset

Sắp xếp dùng cho phân trang đòi hỏi thứ tự **duy nhất và xác định**. Với cùng giả định schema của `OrderRow`, SQL tương ứng có thể là:

```sql
SELECT source_id, order_id, priority, event_time, amount_usd
FROM orders
ORDER BY
    priority DESC,
    event_time ASC,
    amount_usd DESC,
    source_id ASC,
    order_id ASC
LIMIT 50;
```

Nếu bỏ `source_id, order_id`, các giao dịch hòa theo ba trường đầu không có vị trí xác định; chúng có thể đổi trang giữa hai lần query. Thêm các trường phá hòa giúp xác định thứ tự **cho một tập dữ liệu cố định**, nhưng không giải quyết mọi trường hợp dữ liệu thay đổi khi phân trang.

### Keyset/cursor pagination

Với thứ tự nhiều trường, cursor của trang tiếp theo phải chứa **toàn bộ bộ khóa đủ để phân biệt vị trí cuối**, chẳng hạn:

```text
(priority=9, eventTime=08:00, amountUsd=200.00,
 sourceId=GW, orderId=ORD-002)
```

Điều kiện trang tiếp theo phải tìm những phần tử **đứng sau** bộ khóa đó theo chính comparator, với các nhánh lexicographic phù hợp hướng ASC/DESC. Không thể chỉ dùng `event_time > cursorTime` vì điều đó bỏ qua priority, amount và các bản ghi hòa thời gian. Trong hệ thống có SQL hỗ trợ biểu thức so sánh tuple, cần cẩn thận khi các chiều ASC/DESC pha trộn; so tuple trực tiếp theo thứ tự tự nhiên có thể **không tương đương** comparator nhiều chiều.

Với bảng đang thay đổi, một cursor ổn định vẫn chưa bảo đảm snapshot nhất quán. Dòng mới được thêm hoặc cập nhật sau trang đầu có thể thay đổi tập kết quả; các trang có thể không đại diện cho cùng một điểm chụp. Khi yêu cầu phân trang không trùng/thiếu trên một tập cố định, hãy kết hợp **snapshot/transaction hoặc snapshot token** với ORDER BY có phá hòa đầy đủ.

## 11. Tác động trong batch, streaming và xử lý phân tán

### 11.1. Batch

Trong batch hữu hạn, cách đơn giản là đọc dữ liệu đã chốt, chuẩn hóa rồi `sorted(BEST_FIRST)`. Nếu tập dữ liệu quá lớn không vừa RAM, có thể **external sort**: sort các chunk, ghi từng run đã sắp rồi dùng **k-way merge** để tạo một luồng có thứ tự toàn cục. Các run phải cùng comparator, phiên bản chuẩn hóa, tập dữ liệu và chính sách `null`.

Nếu chỉ cần Top-K, có thể dùng heap để giảm bộ nhớ. Khi ghi file đầu ra, cần lưu metadata gồm snapshot đầu vào, comparator version, timezone/currency, số bản ghi và checksum để tái lập thứ tự. Thay đổi kích thước chunk hoặc cách chia lô không được đổi thứ tự kết quả nếu comparator tạo thứ tự duy nhất và nguồn nhất quán.

### 11.2. Streaming

Nguồn liên tục có thể phát sự kiện đến muộn và không có điểm kết thúc. Không thể sắp xếp toàn cục một stream vô hạn và phát “kết quả cuối cùng” mà không có **ranh giới xử lý**. Những thiết kế thường gặp:

- **Sort trong cửa sổ:** gom sự kiện thuộc `[start, end)` theo event-time, rồi sort khi đủ điều kiện phát theo watermark/chính sách hoàn tất.
- **Top-K cập nhật liên tục:** giữ state của K phần tử tốt nhất cho từng nhóm hoặc cửa sổ; có thể phát bản cập nhật khi vị trí thay đổi.
- **Xếp hạng theo điểm tại thời điểm hiện tại:** phải định nghĩa sự kiện update/delete/retraction và cách xóa đóng góp cũ.

Watermark ước lượng tiến độ event-time; không khẳng định tuyệt đối rằng không còn sự kiện muộn. Nếu có late updates, sink cần khóa kết quả ổn định và phiên bản cập nhật để thứ tự/Top-K có thể được điều chỉnh an toàn. Đồng thời phải giới hạn state retention, buffer và điều tiết tải khi downstream chậm. `java.util.stream.Stream` không tự cung cấp watermark, checkpoint hay backpressure của runtime streaming.

### 11.3. Xử lý phân tán

Trong phân tán, mỗi partition có thể sort cục bộ nhưng **nối các danh sách đã sort cục bộ không tạo thứ tự toàn cục**. Cần merge các chuỗi đã sort bằng **cùng comparator**, hoặc thực hiện range partitioning và sắp xếp hợp lệ theo ranh giới partition.

Ví dụ:

```text
Partition A (sort): priority 9, 7, 3
Partition B (sort): priority 8, 6, 4

Nối A + B -> 9,7,3,8,6,4    (sai thứ tự chung)
Merge      -> 9,8,7,6,4,3    (đúng theo priority DESC)
```

Nếu các worker dùng các phiên bản comparator/locale/timezone khác nhau, phép merge không còn giữ thứ tự đúng. Để xếp hạng toàn cục tái lập, các worker cần cùng schema, cùng quy tắc chuẩn hóa, cùng comparator version và khóa phá hòa duy nhất. Đối với tổng tiền hoặc chọn thứ hạng theo score tính toán, quy tắc xử lý tràn số, độ chính xác và làm tròn cũng phải đồng nhất.

**Top-K phân tán:** mỗi partition có thể chọn Top-K cục bộ theo cùng comparator, sau đó merge và chọn Top-K toàn cục. Với phép chọn Top-K thuần túy trên tập cố định, một phần tử không nằm trong Top-K của partition của nó không thể nằm trong Top-K toàn cục (khi comparator xác định thứ tự duy nhất), nên cách này có thể giảm lượng dữ liệu truyền. Điều kiện là dữ liệu được chia đầy đủ và không trùng, K nhất quán và tie-breaker toàn cục ổn định. Nếu có sự kiện đến muộn, update hoặc xóa, cần cơ chế cập nhật và phục hồi state riêng.

## 12. Kiểm chứng quy tắc sắp xếp

Kiểm thử comparator phải dùng những bản ghi **cố ý hòa ở nhiều trường**, không chỉ các giá trị hoàn toàn khác nhau.

| Phép thử | Dữ liệu đầu vào | Kết quả cần chứng minh |
|---|---|---|
| Khóa chính | priority 9 và 8, thời gian/số tiền ngược hướng | 9 trước 8 bất kể các trường sau |
| Hòa ưu tiên | Cùng priority; eventTime 07:00 và 08:00 | 07:00 trước 08:00 |
| Hòa ưu tiên và thời gian | Cùng priority/eventTime; 250 USD và 200 USD | 250 trước 200 |
| Hòa ba trường | Cùng priority/time/amount; ID ORD-001 và ORD-002 | ORD-001 trước ORD-002 |
| Khác nguồn | Cùng orderId nhưng sourceId khác | Không coi là cùng ID nếu hợp đồng dùng cặp khóa |
| Phần tử đảo thứ tự đầu vào | Cùng tập nhưng thứ tự input ngẫu nhiên | Danh sách kết quả cuối bằng nhau nếu khóa phá hòa duy nhất |
| Null | Timestamp thiếu ở nguồn cho phép thiếu | Theo `nullsLast` hoặc từ chối đúng hợp đồng |
| Đơn vị số | `"100"` và `"9"` dạng chuỗi nguồn | So sau parse số, không so lexicographic |
| Comparator contract | Các bộ ba bản ghi gần nhau | Không vi phạm dấu phản đối xứng và tính bắc cầu |
| Top-K | So heap Top-K với sort toàn bộ rồi limit K | Cùng tập và thứ tự phần tử được chọn |
| Chia partition | Sort ở nhiều worker rồi merge | Cùng thứ tự toàn cục như sort một lần |
| Phân trang | Trang đầu kết thúc giữa các bản ghi hòa | Không bỏ/lặp phần tử với cursor đầy đủ và snapshot ổn định |

Ví dụ kiểm thử Java cơ bản sử dụng các record ở mục 4:

```java
List<String> expected = List.of(
    "ORD-004", "ORD-003", "ORD-001", "ORD-002", "ORD-005"
);
List<String> actual = OrderRanking.sortedCopy(input).stream()
    .map(OrderRow::orderId)
    .toList();
if (!actual.equals(expected)) {
    throw new AssertionError("Wrong multi-field sort order: " + actual);
}

List<String> topThree = TopOrders.bestK(input, 3).stream()
    .map(OrderRow::orderId)
    .toList();
if (!topThree.equals(expected.subList(0, 3))) {
    throw new AssertionError("Wrong Top-K");
}

List<OrderRow> reversedInput = new java.util.ArrayList<>(input);
java.util.Collections.reverse(reversedInput);
if (!OrderRanking.sortedCopy(reversedInput)
        .equals(OrderRanking.sortedCopy(input))) {
    throw new AssertionError("Result depends on input order");
}
```

Với hệ thống thật, hãy thêm trường hợp ID trùng, dữ liệu thiếu, khóa thay đổi khi replay, timezone khác nhau, số tiền sát miền giới hạn, tải lớn và phép join/group sau sắp xếp. Khi chạy bằng nhiều worker, kiểm thử cả k-way merge và lựa chọn Top-K phân tán dưới các cách chia partition khác nhau.

## 13. Checklist thiết kế comparator nhiều trường

Trước khi đưa quy tắc sắp xếp vào pipeline, hãy tự trả lời:

1. **Thứ tự quan trọng của các trường** là gì và mỗi trường ASC hay DESC? Có ví dụ hòa tại từng cấp không?
2. Các trường đã được **chuẩn hóa kiểu, đơn vị, tiền tệ và thời gian** chưa?
3. Có cần thứ tự trình bày **duy nhất, tái lập** hay muốn giữ nhóm **đồng hạng** theo tiêu chí nghiệp vụ?
4. Tie-breaker cuối có **ổn định và duy nhất trong phạm vi dữ liệu** không? Nếu có nhiều revision của một ID thì xử lý ra sao?
5. Giá trị `null`, chuỗi rỗng, enum lạ và thời gian thiếu được xử lý thế nào?
6. Comparator có nhất quán, bắc cầu, không phụ thuộc đồng hồ/random và không mutate dữ liệu không?
7. Nên sort toàn bộ, chọn Top-K hay sort theo từng nhóm/cửa sổ để phù hợp bộ nhớ, độ trễ?
8. Khi phân trang hoặc xử lý phân tán, có **snapshot/cut**, cursor đủ bộ khóa và một comparator version thống nhất không?
9. Khi nguồn cập nhật hoặc có sự kiện đến muộn, người nhận cần **bản cập nhật/retraction** hay chỉ kết quả cuối?
10. Đã kiểm thử bất biến theo thứ tự đầu vào, chia lô/partition, replay và các trường hợp hòa chưa?

**Kết luận:** sắp xếp nhiều trường là một **hợp đồng lựa chọn thứ tự**, không chỉ một lệnh gọi `sorted`. Hãy công bố rõ thứ tự ưu tiên của các trường, hướng so sánh, ý nghĩa dữ liệu và quy tắc phá hòa cuối bằng khóa ổn định. Khi kết hợp hợp đồng ấy với chuẩn hóa đầu vào, comparator đúng, snapshot phù hợp và kiểm thử các trường hợp hòa, pipeline sẽ tạo được thứ tự xác định cho báo cáo, phân trang, Top-K, xử lý batch và phân tán.
