# Tổng hợp trên tập rỗng và giá trị thiếu

Trong pipeline **DATA_PROCESSING**, các phép nhóm và tổng hợp như `count`, `sum`, `average`, `min` và `max` thường tạo ra báo cáo doanh thu, số lượng giao dịch, giá trị đo cảm biến hay thống kê theo cửa sổ thời gian. Nhưng kết quả sẽ có ý nghĩa rất khác nhau giữa các tình huống **không có bản ghi**, **có bản ghi nhưng giá trị cần tính bị thiếu**, và **có bản ghi với giá trị thực sự bằng 0**.

Ví dụ, báo cáo doanh thu của một khu vực hiển thị **0 đồng** có thể nghĩa là khu vực đó không bán được hàng. Nhưng nếu hệ thống chưa nhận được dữ liệu hoặc toàn bộ số tiền đều `null`, con số 0 lại là một khẳng định không có căn cứ. Vấn đề này xuất hiện ở mọi giai đoạn của pipeline: sau chuẩn hóa và lọc, sau khi tách bản ghi thành nhiều phần tử, khi join với nguồn khác, khi gom nhóm trong Java Collections/Stream API, và khi tổng hợp các partition batch, streaming hoặc xử lý phân tán.

Bài thuộc chương **Nhóm và tổng hợp** này hướng dẫn cách xác định ý nghĩa của kết quả trên tập rỗng và dữ liệu thiếu, triển khai đúng bằng Java, phân biệt với SQL, giới hạn trạng thái/tài nguyên và kiểm chứng rằng pipeline không âm thầm biến “chưa biết” thành “bằng không”.

## 1. Bốn tình huống phải phân biệt

Giả sử cần tính tổng tiền `amount` theo `region`. Hãy xét bốn trường hợp:

| Khu vực | Bản ghi trong nhóm | Giá trị `amount` | Tình trạng |
|---|---:|---|---|
| VN | 3 | `100, null, 50` | Có giá trị hợp lệ **và** giá trị thiếu |
| SG | 1 | `null` | Có bản ghi nhưng **mọi amount đều thiếu** |
| JP | 1 | `0` | Có **giá trị 0 hợp lệ** |
| TH | 0 | Không có bản ghi | **Nhóm không tồn tại** trong đầu vào quan sát |

Nếu cộng những số đã biết:

- VN có tổng **150** trên **2** giá trị hợp lệ; bản ghi thứ ba vẫn thiếu `amount`.
- SG chưa có số tiền nào đủ điều kiện để tính tổng có ý nghĩa theo dữ liệu thực tế.
- JP có tổng **0**, vì đã quan sát một giá trị 0 hợp lệ.
- TH không có bản ghi; `groupingBy` trên dữ liệu thô sẽ không tự tạo nhóm TH.

Một giá trị `sum=0` nếu đứng một mình không phân biệt được ba trường hợp sau cùng. Để kết quả có thể kiểm toán, nên giữ **số bản ghi trong nhóm**, **số giá trị hợp lệ** và **số giá trị thiếu** cùng số tổng.

### Bảng phân loại kết quả

| Trạng thái nhóm | `rowCount` | `knownCount` | `missingCount` | Ý nghĩa |
|---|---:|---:|---:|---|
| `NO_ROWS` | 0 | 0 | 0 | Không có bản ghi thuộc nhóm trong phạm vi dữ liệu đã quan sát |
| `ALL_MISSING` | > 0 | 0 | Bằng `rowCount` | Có bản ghi, nhưng trường cần tổng hợp chưa có giá trị |
| `PARTIAL_MISSING` | > 0 | > 0 | > 0 | Có một phần giá trị hợp lệ, kết quả cộng được mới là **tổng phần đã biết** |
| `COMPLETE` | > 0 | Bằng `rowCount` | 0 | Mọi bản ghi trong nhóm có giá trị hợp lệ, có thể báo tổng theo phạm vi đã cam kết |

Bảng này giả định mỗi bản ghi được xét có đúng một trường số tiền và đã phân loại các lỗi kiểu dữ liệu ở bước validation. Nếu bản ghi bị reject, hoặc bị lọc trước khi nhóm, phải đo thêm các chỉ số tương ứng; không thể dùng `rowCount` sau lọc để kết luận rằng nguồn gốc không có dữ liệu.

## 2. Tổng hợp trên tập rỗng theo toán học

Một phép tổng hợp thường áp dụng toán tử lên nhiều phần tử. Một số phép có **phần tử đơn vị** (*identity*), một số phép không có giá trị hiển nhiên trên tập rỗng.

| Phép tổng hợp | Tập có dữ liệu | Tập rỗng: kết quả toán học/kiểu trả về |
|---|---|---|
| Đếm phần tử `count` | Số phần tử | **0** |
| Tổng `sum` | Cộng tất cả số | **0** nếu định nghĩa tổng rỗng bằng phần tử đơn vị của phép cộng |
| Tích `product` | Nhân tất cả số | **1** nếu định nghĩa tích rỗng bằng phần tử đơn vị của phép nhân |
| Trung bình `average` | Tổng / số phần tử | **Không xác định** vì mẫu số bằng 0 |
| Nhỏ nhất `min` | Phần tử bé nhất | **Không có giá trị**, trừ khi miền bài toán định nghĩa sentinel đặc biệt |
| Lớn nhất `max` | Phần tử lớn nhất | **Không có giá trị**, trừ khi miền bài toán định nghĩa sentinel đặc biệt |
| Trung vị `median` | Giá trị giữa sau khi sắp xếp | **Không xác định** khi không có phần tử |
| Tỷ lệ `numerator / denominator` | Thương hai đại lượng | **Không xác định** khi mẫu số bằng 0, trừ khi quy tắc nghiệp vụ ghi rõ cách công bố |

Với phép cộng:

~~~text
sum([])               = 0
sum([100, 50])        = 150
sum([0])              = 0
count([])             = 0
average([])           = không xác định (không thể chia cho 0)
~~~

**Phân biệt hai tầng:**

1. Ở tầng **thuật toán**, giá trị đơn vị `0` giúp cộng các phần dữ liệu, kể cả khi một partition không có phần tử.
2. Ở tầng **báo cáo nghiệp vụ**, “0 giao dịch đã quan sát” không nhất thiết chứng minh “doanh thu thực tế bằng 0”, đặc biệt khi nguồn chưa hoàn tất hoặc dữ liệu đang thiếu.

Vì vậy một accumulator có thể bắt đầu bằng tổng `0`, nhưng đầu ra nên lưu cả **trạng thái đủ dữ liệu** và **phạm vi quan sát**, thay vì luôn công bố 0 như kết quả cuối cùng.

### Vì sao identity quan trọng trong hệ phân tán?

Một phép tổng hợp hỗ trợ chia nhỏ/ghép lại hiệu quả thường có phép kết hợp thỏa tính kết hợp và phần tử đơn vị, tức cấu trúc dạng *monoid*. Với cộng các số nguyên không tràn:

~~~text
(A + B) + C = A + (B + C)
A + 0 = 0 + A = A
~~~

Khi một partition không có bản ghi, tổng cục bộ 0 vẫn ghép được với các tổng khác mà không làm thay đổi số học. Tuy nhiên **thông tin partition đó có dữ liệu hay không không được suy ra chỉ từ tổng 0**; phải chuyển cả các bộ đếm hoặc metadata cần thiết.

## 3. “Thiếu dữ liệu” bao gồm những trường hợp nào?

Dữ liệu thiếu không chỉ là Java `null`:

| Trường hợp | Ví dụ | Cách hiểu có thể đúng |
|---|---|---|
| Trường vắng mặt | JSON `{"id":"E1"}` không có `amount` | Schema không cung cấp số tiền |
| Trường explicit null | JSON `{"id":"E1","amount":null}` | Giá trị chưa biết hoặc được xóa theo giao ước |
| Chuỗi rỗng | CSV có ô tiền trống hoặc `""` | Có thể biểu diễn thiếu theo đặc tả CSV, hoặc là dữ liệu không hợp lệ |
| Sai kiểu | `{"amount":"abc"}` | Lỗi parse/validation, không phải số 0 |
| Giá trị không hợp lệ | `amount=-10` khi hợp đồng chỉ cho không âm | Cần phân loại lỗi nghiệp vụ/schema |
| Bản ghi hoàn toàn không đến | Một file/sự kiện cần có nhưng chưa được nhận | Không thể phát hiện chỉ bằng duyệt các bản ghi đang có |
| Join không tìm được dữ liệu | `LEFT JOIN` không có bản tham chiếu | Thiếu phía join, khác với giá trị tham chiếu thật sự null |
| Giá trị số thực đặc biệt | `NaN`, `+Infinity` khi xử lý số thực | Cần chính sách loại, cách ly hoặc xử lý riêng |

Quyết định chuẩn hóa phải được đưa ra ở biên nguồn. Đừng tự động viết `null → 0` cho `amount` nếu 0 là một giá trị hợp lệ khác về mặt nghiệp vụ. Tương tự, không nên coi mọi lỗi parse đều thành “bỏ qua bản ghi” vì khi đó tỷ lệ thiếu dữ liệu biến mất khỏi báo cáo.

**Ví dụ quan trọng:** hai sự kiện khác nhau đều có `amount=0`. Chúng vẫn là **hai bản ghi hợp lệ**, vì vậy `count=2` và `sum=0`. Ngược lại, hai bản ghi có `amount=null` cho `rowCount=2`, `knownCount=0` và chưa biết tổng. Số tiền của nhóm này không thể suy ra từ việc máy tính đã xử lý xong hai record.

## 4. Trong Java Stream API: các toán tử trả gì trên tập rỗng?

Java không có một quy tắc duy nhất cho tất cả phép tổng hợp. Cần biết **kiểu trả về của từng API**:

| Biểu thức Java | Tập rỗng | Chi tiết cần nhớ |
|---|---|---|
| `Stream.empty().count()` | `0L` | Đếm số phần tử của stream |
| `IntStream.empty().sum()` | `0` | Identity của phép cộng |
| `LongStream.empty().sum()` | `0L` | Có thể overflow với dữ liệu lớn |
| `DoubleStream.empty().sum()` | `0.0` | Floating point có vấn đề về độ chính xác |
| `IntStream.empty().average()` | `OptionalDouble.empty()` | Không có mẫu để tính trung bình |
| `IntStream.empty().min()` | `OptionalInt.empty()` | Không tồn tại min trên tập rỗng |
| `IntStream.empty().max()` | `OptionalInt.empty()` | Không tồn tại max trên tập rỗng |
| `Stream.<BigDecimal>empty().reduce(BigDecimal.ZERO, BigDecimal::add)` | `BigDecimal.ZERO` | Có identity nên trả về tổng 0 |
| `Stream.<BigDecimal>empty().reduce(BigDecimal::add)` | `Optional.empty()` | Không có identity nên không có phần tử để trả |
| `Stream.empty().collect(Collectors.counting())` | `0L` | Không có phần tử sau collector |
| `Stream.<Integer>empty().collect(Collectors.averagingInt(x -> x))` | `0.0` | **Khác** `IntStream.average()` |
| `Stream.empty().collect(Collectors.toList())` | List rỗng | Không tự tạo dữ liệu nghiệp vụ |

### Hai cách tính trung bình có ngữ nghĩa API khác nhau

~~~java
import java.util.List;
import java.util.OptionalDouble;
import java.util.stream.Collectors;

List<Integer> empty = List.of();

OptionalDouble averageWithStream =
        empty.stream().mapToInt(Integer::intValue).average();

double averageWithCollector =
        empty.stream().collect(
                Collectors.averagingInt(Integer::intValue));

System.out.println(averageWithStream.isEmpty()); // true
System.out.println(averageWithCollector);        // 0.0
~~~

`Collectors.averagingInt` trả `0.0` khi không có phần tử theo hợp đồng API; không nên dùng trực tiếp giá trị đó để kết luận “trung bình bằng 0” trong báo cáo khi dữ liệu rỗng. Nếu cần diễn đạt “không có trung bình”, lưu thêm `count` và chỉ công bố average khi `count > 0`, hoặc dùng kiểu `OptionalDouble` ở phép tính phù hợp.

### Giá trị đặc biệt của statistics

`IntSummaryStatistics` lưu `count`, `sum`, `min`, `max`, `average`. Khi chưa có phần tử, `count=0`, `sum=0`, `average=0.0`, còn `min=Integer.MAX_VALUE` và `max=Integer.MIN_VALUE` là **sentinel kỹ thuật**. Không xuất hai sentinel đó ra dashboard như min/max thực.

~~~java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

IntSummaryStatistics stats =
        IntStream.empty().summaryStatistics();

System.out.println(stats.getCount());   // 0
System.out.println(stats.getSum());     // 0
System.out.println(stats.getAverage()); // 0.0
System.out.println(stats.getMin());     // Integer.MAX_VALUE
System.out.println(stats.getMax());     // Integer.MIN_VALUE
~~~

Phải kiểm tra `getCount()>0` trước khi biến `min`, `max` hay `average` của statistics thành số liệu nghiệp vụ.

## 5. Null trong Java: cách tính tổng giá trị đã biết

Một `Stream<BigDecimal>` có thể chứa null nếu dữ liệu nguồn chưa được kiểm tra. Gọi phép cộng trực tiếp lên null dễ gây `NullPointerException`:

~~~java
// Chưa an toàn nếu source chứa null:
BigDecimal sum = source.stream()
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Một cách **có chủ đích** để cộng các giá trị hiện diện:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

List<BigDecimal> amounts = java.util.Arrays.asList(
        new BigDecimal("100"), null, new BigDecimal("50"));

long knownCount = amounts.stream()
        .filter(Objects::nonNull)
        .count();

long missingCount = amounts.size() - knownCount;

BigDecimal sumKnown = amounts.stream()
        .filter(Objects::nonNull)
        .reduce(BigDecimal.ZERO, BigDecimal::add);

System.out.println(knownCount);   // 2
System.out.println(missingCount); // 1
System.out.println(sumKnown);     // 150
~~~

**Lưu ý:** `sumKnown=150` ở ví dụ chỉ là tổng của các giá trị đã biết. Nếu báo cáo yêu cầu **doanh thu chính xác của mọi bản ghi**, chưa thể coi 150 là kết quả đã hoàn tất, vì còn một bản ghi không có tiền. Cần đánh dấu `PARTIAL_MISSING` hoặc chờ sửa/đối soát theo chính sách.

Các lựa chọn xử lý missing có thể khác nhau:

| Chính sách | Tác dụng | Khi nào có thể dùng |
|---|---|---|
| **Bỏ qua null khi cộng, giữ counter** | Có tổng phần đã biết, không mất dấu việc thiếu | Thống kê quan sát và báo cáo chưa chốt |
| **Quarantine bản ghi thiếu** | Ngăn kết quả chính nhận dữ liệu chưa hợp lệ | Tiền, kiểm toán hoặc trường bắt buộc |
| **Fail cả nhóm/batch** | Bảo vệ tính toàn vẹn theo hợp đồng nghiêm ngặt | Báo cáo tài chính yêu cầu đầy đủ |
| **Thay null bằng 0** | Cho tổng tính được nhưng có thể làm sai nghĩa | Chỉ khi schema xác định null tương đương 0 |
| **Impute giá trị theo phương pháp thống kê** | Có thể hữu ích trong phân tích/máy học | Phải công bố cách ước lượng, độ bất định và không coi là số đo gốc |

Không trộn **bỏ qua** với **thay bằng 0** khi tính average: `[100, null, 50]` có trung bình của giá trị biết là `75` (chia cho 2), còn `[100, 0, 50]` có trung bình `50` (chia cho 3). Cả hai đều khác “trung bình thật của cả ba bản ghi” khi giá trị thứ ba chưa biết.

## 6. Java 17: mô hình đầy đủ giữ cả trạng thái dữ liệu

Đây là ví dụ Java 17 có thể đặt trong một file `MissingValueAggregation.java` và chạy độc lập. Nó thể hiện bốn trường hợp trong mục 1, đồng thời phân biệt **tổng kỹ thuật mặc định 0** với **tổng các giá trị đã biết có thể công bố**.

Hợp đồng minh họa:

- `region` là khóa bắt buộc, không null và không rỗng. Dữ liệu vùng sai phải bị validate/quarantine ở biên nguồn.
- `amount` được phép null để biểu diễn số tiền chưa có; bản ghi vẫn được đếm.
- Không ép null thành 0.
- Nhóm `TH` là nhóm được **yêu cầu báo cáo** nhưng không có bản ghi nào trong input.
- Khi có giá trị hiện diện, `knownSum` có thể được công bố với trạng thái `PARTIAL_MISSING` nếu còn missing; không được gắn nhãn `FINAL_TOTAL` trong tình huống đó.
- Trung bình chỉ tính trên **các giá trị đã biết**, có làm tròn hai chữ số theo `HALF_UP` để minh họa.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

public final class MissingValueAggregation {

    record Sale(String id, String region, BigDecimal amount) {
        Sale {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
            if (id.isBlank() || region.isBlank()) {
                throw new IllegalArgumentException(
                        "id and region are required");
            }
            // amount có thể null theo hợp đồng ví dụ này.
        }
    }

    enum Completeness {
        NO_ROWS, ALL_MISSING, PARTIAL_MISSING, COMPLETE
    }

    record Summary(
            long rowCount,
            long knownCount,
            long missingCount,
            BigDecimal sumIdentity,
            Optional<BigDecimal> knownSum,
            Optional<BigDecimal> averageOfKnown,
            Optional<BigDecimal> minKnown,
            Optional<BigDecimal> maxKnown,
            Completeness completeness) {}

    static Summary summarize(List<Sale> group) {
        List<BigDecimal> knownValues = group.stream()
                .map(Sale::amount)
                .filter(Objects::nonNull)
                .toList();

        long rows = group.size();
        long known = knownValues.size();
        long missing = rows - known;

        // Identity cho phép cộng. Bằng 0 cả khi knownValues rỗng.
        BigDecimal sum = knownValues.stream()
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Không công bố một số tiền khi không có số nào được quan sát.
        Optional<BigDecimal> knownSum = known == 0
                ? Optional.empty()
                : Optional.of(sum);

        Optional<BigDecimal> average = known == 0
                ? Optional.empty()
                : Optional.of(sum.divide(
                        BigDecimal.valueOf(known),
                        2,
                        RoundingMode.HALF_UP));

        Optional<BigDecimal> min =
                knownValues.stream().min(BigDecimal::compareTo);

        Optional<BigDecimal> max =
                knownValues.stream().max(BigDecimal::compareTo);

        Completeness status = rows == 0
                ? Completeness.NO_ROWS
                : known == 0
                        ? Completeness.ALL_MISSING
                        : missing > 0
                                ? Completeness.PARTIAL_MISSING
                                : Completeness.COMPLETE;

        return new Summary(
                rows, known, missing, sum,
                knownSum, average, min, max, status);
    }

    static String display(Optional<BigDecimal> value) {
        return value.map(BigDecimal::toPlainString).orElse("N/A");
    }

    public static void main(String[] args) {
        List<Sale> sales = Arrays.asList(
                new Sale("E1", "VN", new BigDecimal("100")),
                new Sale("E2", "VN", null),
                new Sale("E3", "VN", new BigDecimal("50")),
                new Sale("E4", "SG", null),
                new Sale("E5", "JP", BigDecimal.ZERO));

        Map<String, List<Sale>> byRegion = sales.stream()
                .collect(Collectors.groupingBy(Sale::region));

        // Mục tiêu báo cáo gồm cả vùng không xuất hiện trong input.
        for (String region : List.of("VN", "SG", "JP", "TH")) {
            Summary s = summarize(
                    byRegion.getOrDefault(region, List.of()));

            System.out.printf(
                    "%s: status=%s, rows=%d, known=%d, missing=%d,"
                    + " identitySum=%s, knownSum=%s, avgKnown=%s%n",
                    region, s.completeness(),
                    s.rowCount(), s.knownCount(), s.missingCount(),
                    s.sumIdentity().toPlainString(),
                    display(s.knownSum()),
                    display(s.averageOfKnown()));
        }
    }
}
~~~

Kết quả mong đợi (tên trường rút gọn để dễ đọc):

~~~text
VN: status=PARTIAL_MISSING, rows=3, known=2, missing=1,
    identitySum=150, knownSum=150, avgKnown=75.00
SG: status=ALL_MISSING, rows=1, known=0, missing=1,
    identitySum=0, knownSum=N/A, avgKnown=N/A
JP: status=COMPLETE, rows=1, known=1, missing=0,
    identitySum=0, knownSum=0, avgKnown=0.00
TH: status=NO_ROWS, rows=0, known=0, missing=0,
    identitySum=0, knownSum=N/A, avgKnown=N/A
~~~

Trong output thật từ `printf`, mỗi vùng nằm trên **một dòng**; các dòng trong ví dụ được xuống dòng chỉ để dễ đọc.

**Ý nghĩa hai trường tổng:**

- `sumIdentity` phục vụ thuật toán nội bộ; với SG và TH nó trả `0` vì không có số nào để cộng.
- `knownSum` là giá trị tùy chọn: chỉ hiện diện khi có ít nhất một số tiền hợp lệ. Với VN, giá trị 150 **chưa phải tổng đầy đủ** vì `completeness=PARTIAL_MISSING`. Với JP, giá trị 0 là số thật vì `knownCount=1`.

Nếu nghiệp vụ nghiêm ngặt chỉ cho phép công bố tổng **khi `completeness=COMPLETE`**, có thể thêm `reportableTotal` và trả `Optional.empty()` cho cả VN, SG và TH. Chính sách đó nên được ghi rõ trong hợp đồng đầu ra.

Ví dụ cố ý dùng `BigDecimal` thay vì `double` cho tiền; độ chính xác và cách làm tròn thật phải theo quy tắc tiền tệ của hệ thống. Nếu nguồn số tiền sai định dạng, cần parse/validate trước, không tự biến lỗi thành null để tránh làm mất lý do gốc.

## 7. Không có group và có group rỗng không phải cùng một kết quả

Một trong những khác biệt quan trọng nhất của `groupingBy`:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

// Input hoàn toàn rỗng:
Map<String, Long> counts = List.<String>of().stream()
        .collect(Collectors.groupingBy(
                String::toString, Collectors.counting()));

// counts.isEmpty() == true, KHÔNG có key "VN" với giá trị 0.
~~~

`Collectors.groupingBy` tạo những nhóm **đã thực sự có phần tử được nhận qua pipeline**. Một key không hề xuất hiện sẽ không có entry trong Map, trừ khi chương trình chủ động tạo nhóm đó. Vì vậy:

~~~text
{}                   -> không có nhóm nào được tạo
{"VN": 0}            -> nhóm VN có giá trị tổng hợp 0 được công bố
{"VN": null}         -> nhóm VN có giá trị null, cần hợp đồng diễn giải
{"VN": 0, "SG": 0}   -> hai nhóm được hiện diện và có tổng 0
~~~

Chỉ khi bạn biết **danh mục nhóm dự kiến** (ví dụ danh sách 63 tỉnh/thành theo một phiên bản dữ liệu, danh mục vùng hoặc tất cả sản phẩm đang hoạt động), bạn mới có thể tạo đầu ra cho các nhóm không xuất hiện. Cần phân biệt:

- Nhóm rỗng nhưng **được phép báo 0** vì đã xác nhận không có bản ghi trong snapshot hoàn chỉnh.
- Nhóm chưa có dữ liệu **do nguồn chưa hoàn tất**, không thể báo 0 như kết quả cuối.
- Nhóm không thuộc danh mục hợp lệ, không nên tự tạo.

### Grouping key null còn là một vấn đề riêng

Trong Java:

~~~java
import java.util.List;
import java.util.stream.Collectors;

record Row(String region, long amount) {}

List<Row> rows = List.of(new Row(null, 100));

// Sẽ ném NullPointerException ở collector groupingBy
// vì hàm phân loại trả null:
var byRegion = rows.stream()
        .collect(Collectors.groupingBy(Row::region));
~~~

`HashMap` có thể chứa khóa null nhưng `Collectors.groupingBy` trong Java không chấp nhận classifier trả null. Không nên chỉ viết `groupingBy(row -> row.region())` rồi hy vọng tự có “nhóm null”. Trường khóa thiếu cần được **validate** và định tuyến riêng hoặc được ánh xạ có chủ đích sang một kiểu giá trị như `RegionKey.Unknown`. Việc dùng chuỗi `"UNKNOWN"` cần cẩn thận vì có thể va chạm với mã vùng thật cùng tên.

## 8. So sánh ngữ nghĩa với SQL

SQL có cách xử lý `NULL` khác các primitive Stream của Java. Xét bảng:

| region | amount |
|---|---:|
| VN | 100 |
| VN | NULL |
| VN | 50 |
| SG | NULL |
| JP | 0 |

Truy vấn:

~~~sql
SELECT
    region,
    COUNT(*) AS row_count,
    COUNT(amount) AS known_count,
    SUM(amount) AS sum_known,
    AVG(amount) AS avg_known,
    MIN(amount) AS min_known,
    MAX(amount) AS max_known
FROM sales
GROUP BY region
ORDER BY region;
~~~

Theo ngữ nghĩa SQL phổ biến:

| region | COUNT(*) | COUNT(amount) | SUM(amount) | AVG(amount) |
|---|---:|---:|---:|---:|
| JP | 1 | 1 | 0 | 0 |
| SG | 1 | 0 | NULL | NULL |
| VN | 3 | 2 | 150 | 75 |

`COUNT(*)` đếm **hàng**, kể cả hàng có `amount=NULL`. `COUNT(amount)` chỉ đếm các hàng mà biểu thức `amount` không phải null. `SUM/AVG/MIN/MAX(amount)` bỏ qua các giá trị null, nhưng nếu **không có giá trị khác null nào** thì `SUM/AVG/MIN/MAX` trả `NULL`. Đây là lý do `SUM(amount)` với SG là `NULL`, khác `sumIdentity=0` của Java.

### SQL trên bảng hoàn toàn rỗng

Không có `GROUP BY`:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(amount) AS total_amount
FROM sales
WHERE 1 = 0;
~~~

Kết quả là **một hàng tổng hợp** gồm `total_rows=0` và `total_amount=NULL`. Nhưng khi có `GROUP BY region` trên tập không có hàng, kết quả **không có hàng nhóm** nào. Đây là sự khác nhau giữa **aggregate trên toàn tập** và **aggregate theo từng nhóm có tồn tại**.

### Cẩn thận với COALESCE

~~~sql
SELECT
    region,
    COALESCE(SUM(amount), 0) AS amount_defaulted
FROM sales
GROUP BY region;
~~~

`COALESCE(SUM(amount),0)` biến SG từ `NULL` thành `0`, làm mất khả năng phân biệt “mọi giá trị thiếu” với “có doanh thu bằng 0”. Để bảo toàn ý nghĩa, kết quả có thể gồm `COUNT(*)`, `COUNT(amount)`, `SUM(amount)` và trạng thái completeness. Chỉ dùng default 0 khi báo cáo/luật nghiệp vụ **cho phép** cách diễn giải đó.

Với `LEFT JOIN` từ bảng danh mục vùng sang dữ liệu bán hàng, một vùng không khớp có thể tạo **một hàng kết quả** với các cột fact là `NULL`. Khi đó `COUNT(*)` của kết quả join có thể bằng **1**, dù không có giao dịch nào. Muốn đếm giao dịch phải đếm một khóa fact **không-null** (ví dụ `COUNT(sale.id)`) và phân biệt thật rõ missing join với amount null của giao dịch có tồn tại.

Các hệ quản trị có thể khác nhau về cú pháp, kiểu số, cách làm tròn và overflow; cần xác nhận các chi tiết triển khai khi cần Java và SQL trả kết quả trùng nhau.

## 9. Average: không được lấy trung bình của các trung bình không trọng số

Khi phân tán dữ liệu theo partition, rất dễ tính sai average.

Giả sử:

~~~text
Partition A: 2 giá trị [10, 20]
    sum = 30, knownCount = 2, avg = 15

Partition B: 1 giá trị [100]
    sum = 100, knownCount = 1, avg = 100
~~~

**Sai:** `(15 + 100) / 2 = 57.5`.

**Đúng:** `(30 + 100) / (2 + 1) = 130 / 3 ≈ 43.33`.

Thống kê cần ghép là **`(sum, knownCount)`**, không phải chỉ `average`. Nếu có missing, thêm `rowCount`, `missingCount` để biết mẫu số đã loại những bản ghi nào.

Một accumulator có thể lưu:

~~~text
Accumulator {
  rowCount: long,
  knownCount: long,
  missingCount: long,
  sumKnown: BigDecimal
}
~~~

Phép kết hợp giữa các accumulator:

~~~text
combine(A, B) = (
  A.rowCount + B.rowCount,
  A.knownCount + B.knownCount,
  A.missingCount + B.missingCount,
  A.sumKnown + B.sumKnown
)

empty = (0, 0, 0, 0)
~~~

Sau khi combine, phân loại completeness và chỉ tính average nếu `knownCount > 0`. Với giá trị tiền, cần quy tắc precision, rounding ở **bước cuối** phù hợp; làm tròn average cục bộ rồi kết hợp có thể tạo sai lệch.

### Java 17: tích lũy từng partition rồi ghép

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record Partial(long rows, long known, BigDecimal sumKnown) {
    Partial {
        Objects.requireNonNull(sumKnown);
    }

    static Partial empty() {
        return new Partial(0, 0, BigDecimal.ZERO);
    }

    static Partial fromAmounts(List<BigDecimal> amounts) {
        Partial result = empty();
        for (BigDecimal value : amounts) {
            result = new Partial(
                    result.rows() + 1,
                    result.known() + (value == null ? 0 : 1),
                    result.sumKnown().add(
                            value == null ? BigDecimal.ZERO : value));
        }
        return result;
    }

    Partial merge(Partial other) {
        return new Partial(
                rows + other.rows(),
                known + other.known(),
                sumKnown.add(other.sumKnown()));
    }

    long missing() {
        return rows - known;
    }
}
~~~

Đoạn trên là **một record Java có thể dùng làm phần của lớp hoặc file riêng**, mô tả partial aggregate bất biến. Ví dụ đầy đủ ở mục 6 thể hiện đầu ra; record này chỉ diễn tả quy tắc ghép khi xử lý phân tán.

Nếu dùng `double`, phép cộng dấu phẩy động **không kết hợp tuyệt đối** do làm tròn; thứ tự cộng các partition có thể ảnh hưởng tới vài chữ số cuối. Nếu cần kết quả tiền tệ chính xác, ưu tiên số nguyên theo đơn vị tiền nhỏ nhất có kiểm tra overflow hoặc `BigDecimal` với chính sách scale phù hợp.

## 10. Batch: điều kiện để công bố 0 là kết quả cuối

Batch hữu hạn thường thuận tiện vì có mốc kết thúc rõ ràng, nhưng **đã đọc được 0 bản ghi** chưa chắc có nghĩa dữ liệu nghiệp vụ thực sự rỗng. Ví dụ file input chưa được tạo, kết nối đến nguồn lỗi, truy vấn timeout, hoặc snapshot chưa hoàn tất.

Để công bố “không có giao dịch hôm nay, tổng = 0” với độ tin cậy phù hợp, cần:

1. **Xác định phạm vi snapshot:** ngày nghiệp vụ, timezone, phiên bản nguồn và cutoff tiếp nhận.
2. **Xác minh nguồn hoàn tất hợp lệ:** file rỗng có thực sự được phát hành, query thành công và đã đọc hết, hoặc manifest ghi rõ `rowCount=0`.
3. **Đối soát các nhánh:** đã đọc bao nhiêu hàng, bao nhiêu hàng bị loại theo filter, bao nhiêu hàng lỗi, bao nhiêu amount bị thiếu.
4. **Áp dụng chính sách tổng hợp:** tổng trên tập rỗng có hiển thị 0 hay hiển thị “không có dữ liệu”?
5. **Commit kết quả nhất quán:** nếu kết quả của nhiều vùng được ghi cùng kỳ, bảo đảm trạng thái complete/final theo đúng giao thức của hệ thống.

Ví dụ:

| Trường hợp | Nguồn | Kết quả nên công bố |
|---|---|---|
| File snapshot hợp lệ, chứng minh không có giao dịch trong ngày | Đầu vào 0 bản ghi, manifest đầy đủ | Có thể báo `0` với trạng thái `FINAL_EMPTY` nếu hợp đồng cho phép |
| Query lỗi timeout, không đọc được bản ghi | Chưa xác nhận phạm vi | `UNKNOWN/FAILED`, **không** phát 0 như số thật |
| Đọc 100 giao dịch, bộ lọc loại tất cả hợp lệ | `input=100, filtered=100` | `0` cho tập đã chọn, kèm số liệu lọc và trạng thái phù hợp |
| Đọc 100 giao dịch, toàn bộ `amount=null` | `input=100, known=0, missing=100` | `ALL_MISSING`; tổng chưa xác định theo dữ liệu thực tế |
| Có 5 dòng tiền bằng 0 hợp lệ | `known=5, missing=0` | Tổng 0 thật, trạng thái `COMPLETE` |

Nếu chạy lại batch, cùng snapshot và cùng policy phải cho kết quả như nhau; cần tránh cộng lại khi sink dùng thao tác cộng dồn. Tốt nhất ghi theo khóa kỳ báo cáo và phiên bản dữ liệu với cơ chế upsert/idempotent hoặc transaction phù hợp.

## 11. Streaming: cửa sổ không có sự kiện không tự tạo kết quả 0

Trong streaming, một sự kiện có thể đến muộn và đầu vào có thể tạm không có bản ghi. Nếu dùng phép nhóm theo cửa sổ event time, thông thường engine chỉ tạo state cho **cửa sổ/khóa được kích hoạt bởi sự kiện hoặc nguồn thời gian được cấu hình**. Vì vậy không thể mặc định rằng mỗi phút không có sự kiện đều phát ra một hàng có tổng 0.

Ví dụ:

~~~text
10:00-10:01  Có 2 đơn (100, 50)   -> tổng phần đã biết = 150
10:01-10:02  Không có sự kiện      -> có thể không có output nào
10:02-10:03  Có 1 đơn (0)         -> tổng hợp hợp lệ = 0
~~~

Nếu dashboard yêu cầu biểu đồ liên tục mỗi phút, cần thiết kế **nguồn nhịp thời gian (tick/calendar)** hoặc phép lấp khoảng (*gap filling*) có chủ đích, đồng thời xác định “không có sự kiện” có tương đương 0 hay không.

### Dữ liệu đến muộn và cập nhật kết quả cửa sổ

Giả sử cửa sổ `[10:00,10:01)` đã công bố tổng `150` lúc 10:02. Một đơn phát sinh lúc 10:00:55 nhưng nhận lúc 10:05 có `amount=20`. Nếu hợp đồng cho phép nhận sự kiện muộn:

- Kết quả đã công bố có thể cần được **cập nhật lên 170**.
- Nếu cửa sổ đã chốt và state bị dọn, bản ghi phải đi vào luồng đối soát hoặc side output theo chính sách.
- Không chỉ append thêm hàng `170` mà không có khóa/phiên bản cập nhật, vì người đọc có thể cộng cả `150` và `170`.
- Một cửa sổ được báo 0 vì “chưa có sự kiện” không được coi là 0 cuối cùng nếu còn khoảng chờ late data.

Nếu một giá trị ban đầu `null` được sửa thành `20`, accumulator phải điều chỉnh **knownCount/missingCount/sum** phù hợp. Với state hỗ trợ cập nhật/thu hồi (*retraction*), cộng lặp 20 mà không trừ hoặc thay trạng thái cũ sẽ làm sai tổng. Không thể xử lý một cập nhật như một sự kiện mới độc lập nếu nghiệp vụ yêu cầu một giá trị cuối cho mỗi ID.

### Watermark, state và tuổi dữ liệu

Watermark phản ánh tiến độ **event time** theo chính sách engine. Cần phối hợp:

- Thời điểm công bố kết quả **sơ bộ** và **cuối cùng**.
- Allowed lateness: chấp nhận/sửa dữ liệu đến trễ đến mức nào.
- TTL/retention của state: giữ đủ lâu để cập nhật đúng, nhưng không giữ vô hạn.
- Idle partition và nguồn gián đoạn: không coi thiếu sự kiện đồng nghĩa cửa sổ đã hoàn tất.
- Cách phát hiện và ghi nhận những cửa sổ **không có kết quả**.

Việc thêm dữ liệu thiếu sau này cần có ID/version và cơ chế dedup để không tính bản ghi nhiều lần khi retry.

## 12. Phân tán: cộng các partial aggregate và bảo toàn thông tin thiếu

Trong xử lý phân tán, mỗi worker thường chỉ nhìn thấy một phần dữ liệu. Một partition **không có bản ghi** có thể tạo accumulator rỗng, nhưng nó không được dùng để chứng minh rằng **toàn bộ nhóm** không có dữ liệu.

~~~text
Partition A: [100, null]  -> rows=2, known=1, missing=1, sum=100
Partition B: []           -> rows=0, known=0, missing=0, sum=0
Partition C: [50]         -> rows=1, known=1, missing=0, sum=50
                               |
                               v
                      merge theo đúng key
                      rows=3, known=2,
                      missing=1, sum=150
                      status=PARTIAL_MISSING
~~~

Chỉ khi mọi partition nằm trong **phạm vi snapshot/cửa sổ** đã hoàn tất hoặc đạt mốc watermark/cutoff được định nghĩa, mới nên xác định trạng thái final.

### Một số rủi ro dễ bị bỏ qua

| Rủi ro | Hậu quả | Biện pháp |
|---|---|---|
| Một worker chỉ trả `sum=0`, không trả count | Không phân biệt partition rỗng với tập giá trị 0 | Truyền cả `rowCount/knownCount/missingCount` |
| Trung bình các average cục bộ | Sai trọng số giữa partition | Ghép `sum` và `count`, chia ở cuối |
| Dữ liệu trùng sau retry | Đếm và cộng trùng | Dedup theo event ID, checkpoint và sink idempotent |
| Join nhân bản bản ghi | Tổng/đếm tăng sai | Kiểm tra cardinality join và grain của đầu ra |
| Khóa nhóm null/sai kiểu | Rơi nhóm hoặc gây exception | Validate/route riêng trước `groupByKey` |
| Một khóa nóng chiếm phần lớn dữ liệu | Worker quá tải, state lớn | Local pre-aggregation và phân hoạch phù hợp |
| Tăng số partition dùng `double` | Kết quả số thực khác vài chữ số | Chọn biểu diễn và chính sách sai số chính xác |
| State bị dọn sớm | Không cập nhật được dữ liệu muộn | TTL/allowed lateness tương thích |

Không phải mọi phép tổng hợp đều dễ merge:

- `sum` và `count` có thể kết hợp bằng cộng tương ứng.
- `min/max` kết hợp được khi có giá trị; accumulator phải giữ **hasValue/Optional** để không dùng sentinel làm dữ liệu thật.
- `average` cần `sum+count`.
- `distinct count` có thể cần tập khóa hoặc thuật toán gần đúng với sai số được công bố.
- `median/percentile chính xác` có thể cần dữ liệu hoặc cấu trúc tổng hợp phức tạp; không thể cộng các median cục bộ để có median toàn cục.

Khi có khả năng sự kiện bị **xóa hoặc cập nhật**, min/max khó thu hồi hơn sum: nếu giá trị nhỏ nhất bị xóa, một biến `min` duy nhất không đủ để tìm giá trị nhỏ nhất kế tiếp. Cần cấu trúc có thể theo dõi nhiều giá trị/tần suất hoặc tính lại từ dữ liệu nguồn.

## 13. Thứ tự lọc, join, grouping và định nghĩa “tập rỗng”

Trong pipeline phức tạp, có nhiều thời điểm một tập trở thành rỗng:

~~~text
[100 bản ghi nguồn]
        |
        v
[Validate] --------> 10 bản ghi lỗi
        |
        v
[90 bản ghi hợp lệ]
        |
        v
[Filter] ----------> 90 bản ghi ngoài phạm vi
        |
        v
[0 bản ghi được chọn]
        |
        v
[Grouping/Aggregation] -> không có nhóm nếu groupingBy
~~~

Kết quả “0 bản ghi được chọn” không phải “nguồn không có bản ghi”. Đối với báo cáo cần giải thích **vì sao không có kết quả**, phải lưu:

- Số bản ghi nguồn đọc (`sourceCount`).
- Số bản ghi bị loại vì sai schema (`invalidCount`).
- Số bản ghi bị lọc theo nghiệp vụ (`filteredCount`).
- Số bản ghi sau lọc (`selectedCount`).
- Số bản ghi sau join và tách bản ghi (`postJoinCount`), cùng hệ số nhân nếu có.
- Số giá trị thuộc nhóm hợp lệ/thiếu (`knownCount/missingCount`).
- Trạng thái hoàn tất input và commit output.

### Join có thể tạo giá trị thiếu mới

Một bảng đơn hàng có `region=VN` và `customerId=C1` được `LEFT JOIN` với bảng khách hàng. Nếu không tìm được C1, `customerTier` phía tham chiếu có thể thành null. Nếu nhóm theo `customerTier` mà không có chính sách, toàn bộ đơn có thể bị đưa vào nhóm “không có tier” hoặc bị loại, khiến tổng theo tier thiếu.

Cần phân biệt **không có bản ghi tham chiếu** và **bản ghi tham chiếu tồn tại nhưng trường tier null**; giữ trạng thái join/match nếu hai trường hợp có nghiệp vụ khác nhau.

### Phép tách bản ghi có thể tạo tập con rỗng

Một đơn có `items=[]` tạo 0 phần tử con sau `flatMap`. Điều này không tương đương đơn bị thiếu trường `items`, cũng không chứng minh đơn giá trị 0. Hãy đối soát `parentCount`, `childCount`, số cha 0 con và các lỗi null để tính tổng đúng ở độ hạt cần báo cáo.

## 14. Hợp đồng đầu ra: truyền giá trị và trạng thái cùng nhau

Một thiết kế đầu ra có khả năng sử dụng lâu dài nên lưu đủ dữ liệu để phân biệt kết quả:

~~~json
{
  "metric": "sales_amount_by_region",
  "region": "VN",
  "period": "2026-11-29",
  "timeZone": "Asia/Ho_Chi_Minh",
  "rowCount": 3,
  "knownCount": 2,
  "missingCount": 1,
  "sumKnown": "150.00",
  "averageOfKnown": "75.00",
  "status": "PARTIAL_MISSING",
  "final": false,
  "snapshotVersion": "daily-orders-v3"
}
~~~

Ví dụ JSON trên là **mẫu hợp đồng mô tả**, không phải một chuẩn chung. `sumKnown` được biểu diễn bằng chuỗi để không phụ thuộc vào độ chính xác của JSON number khi truyền qua hệ thống có kiểu số khác nhau. `final=false` vì bộ dữ liệu còn thiếu giá trị hoặc nguồn chưa được đối soát đầy đủ theo hợp đồng.

Bảng quy tắc đầu ra minh họa:

| Trạng thái | `sumKnown` | `reportableTotal` nếu yêu cầu đầy đủ | Cách hiển thị |
|---|---|---|---|
| `NO_ROWS` | Không có số đã quan sát | Có thể là 0 **chỉ khi** snapshot cuối hợp lệ và hợp đồng cho phép | “Không phát sinh” hoặc 0 có ghi chú |
| `ALL_MISSING` | Không có | Không có | “Thiếu dữ liệu” |
| `PARTIAL_MISSING` | Có tổng phần đã biết | Không có/đang chờ bổ sung | “Tạm tính”, kèm số thiếu |
| `COMPLETE` | Có | Có | Tổng đã xác nhận theo phạm vi |

Việc **không có một hàng kết quả** khác với **có một hàng, giá trị null** và **có một hàng, giá trị 0**. Với hệ thống API hoặc dashboard, cần thống nhất cả ba trường hợp. Không dùng `0` làm sentinel cho “đang xử lý” nếu tiền thực sự có thể bằng 0.

## 15. Quan sát, cảnh báo và giới hạn tài nguyên

Để pipeline kiểm chứng được, nên giám sát:

| Metric | Mục đích |
|---|---|
| `input_records_total` | Tổng bản ghi đã nhận |
| `records_valid_total`, `records_filtered_total`, `records_invalid_total` | Phân biệt nguồn rỗng và kết quả bị lọc/rớt |
| `aggregation_rows_total` | Số bản ghi thực sự đóng góp vào grouping |
| `aggregation_known_values_total` | Số giá trị có thể tính |
| `aggregation_missing_values_total` | Số giá trị null/missing |
| `aggregation_group_count` | Số nhóm xuất hiện |
| `aggregation_empty_expected_groups` | Số nhóm được yêu cầu nhưng không có đầu vào |
| `aggregation_partial_groups_total` | Số nhóm thiếu một phần dữ liệu |
| `aggregation_all_missing_groups_total` | Số nhóm toàn giá trị thiếu |
| `aggregation_latency_seconds` | Thời gian tính toán/gộp các partial |
| `state_entries`, `state_bytes` | Dung lượng state theo khóa/cửa sổ |
| `watermark_lag_seconds`, `late_events_total` | Tiến độ và dữ liệu đến trễ |
| `output_commit_failures_total` | Kết quả tính xong nhưng chưa ghi được |
| `source_completion_status` | Đầu vào đã hoàn tất hay còn thiếu |

Nhãn metric nên có cardinality kiểm soát được, chẳng hạn pipeline, stage, loại trạng thái và phiên bản schema. Không dùng `orderId` hay mỗi giá trị khóa động làm nhãn metric vì có thể làm hệ thống giám sát quá tải; dùng trace/log/audit có kiểm soát khi cần truy vết bản ghi.

### Giới hạn tài nguyên

`Collectors.groupingBy` giữ state theo số nhóm; số nhóm phân biệt lớn có thể làm tăng RAM. Với streaming, bộ nhớ còn phụ thuộc số **cửa sổ đang mở**, retention, số khóa và dữ liệu đến muộn. Nếu lưu cả danh sách bản ghi của mỗi nhóm (`groupingBy(..., toList())`), mức dùng RAM có thể tăng theo toàn bộ input, không chỉ theo số nhóm.

Với phép tổng hợp liên kết được, ưu tiên **accumulator nhỏ theo khóa** như `(rowCount,knownCount,sum)` khi không cần giữ từng bản ghi; phối hợp bounded queue, backpressure, checkpoint/spill có kiểm soát. Nếu dữ liệu cần sửa/retract, accumulator phải có đủ thông tin hoặc kho nguồn để cập nhật đúng, không được tự đánh đổi tính đúng lấy RAM bằng cách xóa state tùy tiện.

## 16. Các tình huống kiểm thử cần có

| Tình huống | Input | Kỳ vọng |
|---|---|---|
| Tập hoàn toàn rỗng | `[]` | `count=0`, `sumIdentity=0`, average/min/max không có giá trị |
| Chỉ có giá trị null | `[null,null]` | `rows=2`, `known=0`, `missing=2`; không báo sum 0 là doanh thu thật |
| Giá trị 0 hợp lệ | `[0]` | `rows=1`, `known=1`, `sumKnown=0`, `average=0` |
| Có giá trị và null | `[100,null,50]` | `known=2`, `missing=1`, sum phần đã biết 150, average phần biết 75 |
| Tất cả bị lọc | 100 dòng nguồn, filter về 0 | Đối soát source=100/filtered=100/selected=0 |
| Nhóm không xuất hiện | Không có key TH | `groupingBy` không tạo TH, trừ khi chủ động fill |
| Khóa nhóm null | `region=null` | Validate/quarantine hoặc chính sách nhóm Unknown; không để `groupingBy` ném NPE bất ngờ |
| SQL SUM toàn null | Một nhóm SG có amount NULL | `SUM=NULL`, `COUNT(*)=1`, `COUNT(amount)=0` |
| SQL query không hàng | `WHERE 1=0` | Aggregate không GROUP BY có một hàng count 0, sum NULL; có GROUP BY không hàng |
| Left join không khớp | Một vùng không có fact | Không đếm nhầm hàng null-extended là giao dịch thật |
| Average phân tán | Partition A có 2 giá trị, B có 1 | Ghép sum/count, không trung bình đều hai average |
| Empty partition | Partition không có bản ghi | Identity gộp đúng, nhưng trạng thái nguồn vẫn phải xác minh |
| Event đến muộn | Cửa sổ đã ra tổng 150, thêm giá trị 20 | Update/đối soát thành 170 theo hợp đồng |
| Bản ghi từ null được sửa thành số | Cùng event ID thay amount | Điều chỉnh known/missing/sum và không double count |
| Source timeout | Chưa đọc được file/broker | Trạng thái UNKNOWN/FAILED, không công bố 0 |
| Retry sau ghi sink | Worker restart trước checkpoint | Không làm nhân đôi aggregate |
| Hot key hoặc nhiều cửa sổ | Một khóa chiếm phần lớn dữ liệu | State/backpressure trong hạn mức và kết quả đúng |
| Số nguyên lớn | Tổng vượt kiểu `int/long` | Kiểm tra overflow/chọn kiểu phù hợp |

**Một bộ test tốt phải kiểm tra cả** số liệu được xuất và metadata: `rowCount`, `knownCount`, `missingCount`, completeness, tình trạng nguồn và trạng thái commit. Chỉ assert rằng một hàm `sum()` trả 0 trên tập rỗng chưa chứng minh pipeline đúng.

## 17. Những lỗi thường gặp

1. **Đồng nhất tập rỗng với tổng nghiệp vụ bằng 0.** Giá trị identity của thuật toán không chứng minh dữ liệu đầy đủ.
2. **Đổi null thành 0 không có hợp đồng.** Làm sai average, số lượng giá trị được đo và ý nghĩa kết quả.
3. **Không phân biệt không có nhóm với nhóm có tổng 0.** `groupingBy` không tự sinh mọi nhóm dự kiến.
4. **Dùng `Collectors.averagingInt` trên tập rỗng rồi báo average=0.** API trả 0.0 nhưng average toán học vẫn không xác định.
5. **Đưa sentinel min/max của SummaryStatistics ra báo cáo.** Phải kiểm tra count > 0.
6. **Gộp `COUNT(*)` và `COUNT(amount)` trong SQL.** Một cái đếm hàng, một cái đếm giá trị khác null.
7. **Dùng `COALESCE(SUM(...),0)` quá sớm.** Che mất nhóm all-null.
8. **Cho null làm khóa `Collectors.groupingBy`.** Có thể gây lỗi; cần định tuyến trước.
9. **Trung bình các trung bình cục bộ.** Sai khi partition có số lượng quan sát khác nhau.
10. **Cộng dữ liệu bị lặp sau retry/join 1–N.** Không kiểm chứng grain và idempotency.
11. **Coi streaming không có sự kiện là đã kết thúc.** Cửa sổ có thể chưa đủ điều kiện final theo watermark.
12. **Không cập nhật trạng thái missing khi bản ghi được sửa.** Tổng có thể đúng nhưng báo cáo vẫn ghi thiếu, hoặc ngược lại.
13. **Bỏ các nhánh lỗi/filter khỏi đối soát.** Báo cáo 0 bản ghi sau lọc khiến người đọc tưởng nguồn rỗng.
14. **Không kiểm soát số nhóm và số cửa sổ.** State tăng, gây trễ và vượt ngân sách RAM.

## 18. Checklist chốt hợp đồng tổng hợp

- [ ] Đã quy định chính xác độ hạt bản ghi và khóa nhóm; kiểm tra null/sai kiểu ở khóa trước grouping.
- [ ] Đã phân biệt **NO_ROWS**, **ALL_MISSING**, **PARTIAL_MISSING**, **COMPLETE** hoặc trạng thái tương đương.
- [ ] Đã nêu rõ `sum(empty)` là 0 ở tầng accumulator nhưng không tự quyết định giá trị báo cáo cuối.
- [ ] Đã xác định `average/min/max` không có giá trị khi tập số hợp lệ rỗng; hiểu kiểu trả về của API Java đang dùng.
- [ ] Đã có quy tắc xử lý null: quarantine, bỏ qua có đếm, điền mặc định hoặc ước lượng; không làm ngầm.
- [ ] Đã có `rowCount`, `knownCount`, `missingCount` và trạng thái nguồn để diễn giải tổng.
- [ ] Đã quyết định có tạo nhóm dự kiến không xuất hiện trong input hay không, và cách biểu diễn chúng.
- [ ] Đã đối chiếu khác biệt Java Stream API với SQL `COUNT/SUM/AVG/GROUP BY` và `LEFT JOIN`.
- [ ] Với batch, có snapshot/cutoff, đọc nguồn hoàn tất, đối soát filter/error và commit.
- [ ] Với streaming, có cửa sổ, event time, watermark, allowed lateness, retraction/upsert và TTL.
- [ ] Với phân tán, ghép partial bằng sum/count và không lấy average của averages; kiểm soát key skew, replay, overflow và tài nguyên.
- [ ] Đã có test cho rỗng, all-null, zero hợp lệ, partial missing, thiếu nhóm, lỗi nguồn, retry và dữ liệu muộn.

**Ghi nhớ:** **Không có bản ghi**, **có bản ghi nhưng không có giá trị hợp lệ** và **có giá trị hợp lệ bằng 0** là ba sự kiện khác nhau. Java có thể dùng identity `0` để ghép tổng hiệu quả, nhưng pipeline DATA_PROCESSING chỉ cho ra kết quả đáng tin cậy khi giữ đủ số lượng, trạng thái thiếu dữ liệu, phạm vi hoàn tất của nguồn và chính sách công bố trong cả batch, streaming và hệ phân tán.
