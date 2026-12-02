# Xử lý chia cho không, NaN và giá trị vô hạn

Một pipeline dữ liệu có thể đọc, chuẩn hóa, lọc, biến đổi, gom nhóm và tổng hợp hàng triệu bản ghi mà vẫn tạo ra một chỉ số **không có nghĩa**: tỷ lệ chuyển đổi khi chưa có lượt truy cập, giá trung bình khi không có giao dịch, hoặc tốc độ tính từ khoảng thời gian bằng không. Trong Java, chia cho không có những kết quả **khác nhau theo kiểu số**: phép chia số nguyên có thể ném ngoại lệ; phép chia số thực `double` có thể tạo `NaN` hoặc `Infinity` mà không ném lỗi. Nếu những giá trị đặc biệt này đi tiếp vào `Stream API`, phép tổng hợp, JSON hay kho dữ liệu, chúng có thể làm hỏng kết quả và khó truy vết.

Trong chương **Số và thời gian** của module **DATA_PROCESSING**, mục tiêu là thiết kế hợp đồng cho phép chia, phân biệt **số 0 hợp lệ**, **giá trị không xác định**, **dữ liệu sai** và **giá trị không hữu hạn**, rồi xử lý nhất quán trong Java Collections, Stream API, batch, streaming và hệ thống phân tán. Với dữ liệu thời gian, các phép tính tốc độ hoặc thời lượng cũng cần kiểm mẫu số là thời gian trôi qua thực tế, đơn vị đo và phạm vi cửa sổ.

## 1. Định nghĩa đúng trước khi chia

Một tỷ lệ thường có dạng:

\[
  r=\frac{n}{d}.
\]

Ở đây `n` là tử số và `d` là mẫu số, nhưng chỉ biết hai số chưa đủ để quyết định hành vi khi `d = 0`. Phải xác định chúng đại diện cho **đơn vị nghiệp vụ nào** và dữ liệu nào là hợp lệ.

Ví dụ tỷ lệ chuyển đổi `conversions / visits`:

| conversions | visits | Diễn giải | Quyết định trong hợp đồng minh họa |
|---:|---:|---|---|
| 3 | 10 | Có 3 chuyển đổi trên 10 lượt | Tỷ lệ **0,3** (30%) |
| 0 | 10 | Có truy cập nhưng không chuyển đổi | Tỷ lệ **0** (0%), hoàn toàn hợp lệ |
| 0 | 0 | Chưa có lượt truy cập để đánh giá | **UNDEFINED**: chưa xác định tỷ lệ |
| 5 | 0 | Chuyển đổi lớn hơn 0 nhưng không có lượt truy cập | **INVALID**: dữ liệu bất nhất |
| 8 | 4 | Số chuyển đổi vượt tổng lượt theo mô hình “tối đa một chuyển đổi/lượt” | **INVALID** trong hợp đồng này |
| -1 | 10 | Bộ đếm âm ngoài miền cho phép | **INVALID** |
| 3 | *thiếu* | Không biết mẫu số | **MISSING_INPUT**, không tự hiểu thành 0 |

**Không được tự động chuyển mọi trường hợp chia cho không thành 0.** Giá trị 0 có nghĩa “đã đo trên mẫu số dương nhưng không có kết quả ở tử số”; còn `0/0` có nghĩa “không có cơ sở để tính tỷ lệ”. Hai trường hợp này cần được hiển thị và đối soát khác nhau.

Quy tắc `conversions <= visits` ở bảng trên là **giả định riêng** của mô hình chuyển đổi một lần trên mỗi lượt. Một nghiệp vụ khác có thể cho phép nhiều đơn hàng trên mỗi phiên truy cập; khi đó cần định nghĩa lại miền hợp lệ, không sao chép máy móc quy tắc ấy.

### Bốn trạng thái nên phân biệt

| Trạng thái | Ý nghĩa | Đường xử lý |
|---|---|---|
| **DEFINED** | Đầu vào hợp lệ, mẫu số khác 0, kết quả hữu hạn và có nghĩa | Phát chỉ số để báo cáo/tổng hợp |
| **UNDEFINED** | Đầu vào hợp lệ nhưng chưa có cơ sở tính, ví dụ `0/0` lượt chuyển đổi | Giữ trạng thái chưa xác định; không phát số giả |
| **INVALID** | Vi phạm hợp đồng: mẫu số âm, tử số không thể xảy ra, đơn vị sai, hoặc dữ liệu không hữu hạn | Từ chối/quarantine/cảnh báo |
| **MISSING_INPUT** | Thiếu trường, `null`, lỗi parse hoặc chưa nhận đủ dữ liệu | Bổ sung, chờ hoặc tách nhánh lỗi theo chính sách |

Không phải bài toán nào cũng chọn cùng một trạng thái. Với phép đo vật lý, một mẫu số bằng 0 có thể chỉ ra lỗi cảm biến; với một báo cáo lưu lượng, `0/0` có thể là “không có quan sát”. **Hợp đồng nghiệp vụ phải quyết định**, thư viện số học chỉ mô tả hành vi của kiểu dữ liệu.

## 2. Java xử lý phép chia theo kiểu số như thế nào?

### 2.1. `int` và `long`: chia cho không tạo ngoại lệ

```java
int visits = 0;
int conversions = 3;

try {
    int ratio = conversions / visits;
    System.out.println(ratio);
} catch (ArithmeticException ex) {
    System.out.println("Integer division by zero");
}
```

Với `int` hoặc `long`, chia cho 0 gây `ArithmeticException` tại phép toán. **Chia số nguyên hợp lệ vẫn có phép cắt phần lẻ**: `3 / 10` bằng `0`, không bằng `0.3`. Vì vậy không dùng phép chia hai số nguyên rồi ép kết quả thành `double`.

```java
int a = 3;
int b = 10;

double wrong = (double) (a / b); // 0.0, đã mất phần lẻ
double better = (double) a / b;  // 0.3 (xấp xỉ nhị phân)
```

Ép kiểu `double` giải quyết phép chia nguyên bị cắt, **không tự giải quyết mẫu số 0, NaN hoặc độ chính xác của dữ liệu tài chính**.

### 2.2. `float` và `double`: IEEE 754 có các giá trị đặc biệt

Java dùng kiểu dấu phẩy động theo quy tắc IEEE 754, trong đó phép chia cho `+0.0` hoặc `-0.0` thường trả **vô hạn có dấu** hoặc **NaN** thay vì ném ngoại lệ.

```java
double positiveInfinity = 5.0 / 0.0;
double negativeInfinity = -5.0 / 0.0;
double undefined = 0.0 / 0.0;
double negativeZeroResult = 5.0 / -0.0;

System.out.println(positiveInfinity);     // Infinity
System.out.println(negativeInfinity);     // -Infinity
System.out.println(undefined);            // NaN
System.out.println(negativeZeroResult);   // -Infinity
```

| Biểu thức `double` | Kết quả | Ý nghĩa đối với pipeline |
|---|---|---|
| `5.0 / +0.0` | `+Infinity` | Không phải tỷ lệ kinh doanh hữu hạn |
| `-5.0 / +0.0` | `-Infinity` | Giá trị không hữu hạn, phải xử lý |
| `5.0 / -0.0` | `-Infinity` | `-0.0` có dấu trong IEEE 754 |
| `0.0 / 0.0` | `NaN` | Không phải số xác định |
| `Double.POSITIVE_INFINITY / Double.POSITIVE_INFINITY` | `NaN` | Hai vô hạn không tạo tỷ số hữu hạn |
| `Double.MAX_VALUE * 2.0` | `Infinity` | Overflow dấu phẩy động có thể sinh vô hạn dù không chia cho 0 |
| `1e-300 / 1e300` | `0.0` | Underflow có thể làm mất độ lớn, không phải bằng chứng dữ liệu gốc bằng 0 |

**Lưu ý:** `NaN` là viết tắt của *Not a Number*, không có nghĩa mọi đầu vào là chuỗi chữ. Đó là một giá trị đặc biệt thuộc kiểu `float`/`double`. `Infinity` cũng là biểu diễn máy, không nên mặc nhiên dùng như một số đo nghiệp vụ hợp lệ.

### 2.3. `BigDecimal`: số thập phân chính xác nhưng vẫn có tiền điều kiện

`BigDecimal` không biểu diễn `NaN` hay `Infinity`. Chia `BigDecimal` cho số 0 gây `ArithmeticException`; phép chia có kết quả thập phân vô hạn tuần hoàn cũng cần **quy tắc làm tròn**.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal three = new BigDecimal("3");
BigDecimal ten = new BigDecimal("10");

BigDecimal exact = three.divide(ten); // 0.3, chia hết ở thập phân
BigDecimal rounded = BigDecimal.ONE.divide(
    new BigDecimal("3"), 6, RoundingMode.HALF_UP
); // 0.333333

// three.divide(BigDecimal.ZERO) -> ArithmeticException.
// BigDecimal.ONE.divide(new BigDecimal("3")) cũng có thể
// -> ArithmeticException vì không có thập phân kết thúc.
```

Không đánh đồng hai lý do `ArithmeticException`: **mẫu số bằng 0** và **kết quả không thể biểu diễn chính xác theo cách gọi `divide` hiện tại**. Kiểm mẫu số, rồi chọn `scale`/`RoundingMode` theo hợp đồng, thay vì chỉ bắt exception và gán 0.

## 3. Phát hiện `NaN`, vô hạn và số hữu hạn

Với dữ liệu từ cảm biến, phép đo hoặc mô hình dùng `double`, kiểm cả **trước** và **sau** các phép biến đổi. Một giá trị hữu hạn ban đầu vẫn có thể overflow thành vô hạn trong phép nhân/chia tiếp theo.

```java
double value = Double.parseDouble("NaN");

boolean isNan = Double.isNaN(value);          // true
boolean isInfinite = Double.isInfinite(value);// false
boolean isFinite = Double.isFinite(value);    // false

double positive = Double.POSITIVE_INFINITY;
if (!Double.isFinite(positive)) {
    throw new IllegalArgumentException("Non-finite metric");
}
```

Các kiểm tra tương ứng cũng tồn tại cho `Float`. `Double.parseDouble` có thể chấp nhận chuỗi đặc biệt như `"NaN"` hoặc `"Infinity"`; việc parse thành công **không chứng minh dữ liệu hợp lệ** theo hợp đồng nghiệp vụ.

### Không so `NaN` bằng `==`

```java
double x = Double.NaN;

System.out.println(x == Double.NaN); // false
System.out.println(x != x);          // true
System.out.println(Double.isNaN(x)); // true
```

Theo quy tắc so sánh số học của dấu phẩy động, `NaN` không bằng bất kỳ giá trị nào, kể cả chính nó. Hãy dùng `Double.isNaN(...)`, không dùng `x == Double.NaN`. Tuy nhiên, **`Double.compare` và `Double.equals` có quy tắc riêng** phục vụ thứ tự/tập hợp, được giải thích ở phần sắp xếp.

### `-0.0` không hoàn toàn giống `+0.0`

```java
double a = -0.0;
double b = +0.0;

System.out.println(a == b);       // true
System.out.println(1.0 / a);      // -Infinity
System.out.println(1.0 / b);      // Infinity
System.out.println(Double.compare(a, b) < 0); // true
```

Khi kiểm mẫu số `denominator == 0.0`, phép so này nhận diện **cả hai dấu 0**. Trong pipeline, muốn xem `-0.0` là số 0 hợp lệ hay tín hiệu bất thường phải được ghi trong hợp đồng nguồn; không tự dùng dấu của 0 để suy đoán ý nghĩa kinh doanh.

## 4. Thiết kế kết quả có trạng thái thay vì trả `double` đặc biệt

Giả sử nguồn gửi số lượt truy cập và chuyển đổi cho từng chiến dịch. Yêu cầu là:

- `visits >= 0`, `conversions >= 0`;
- trong ví dụ, mỗi lượt truy cập có tối đa một chuyển đổi, nên `conversions <= visits`;
- nếu `visits > 0`, tính tỷ lệ thập phân đến **6 chữ số sau dấu chấm**, làm tròn `HALF_UP`;
- nếu `visits == 0` và `conversions == 0`, trả trạng thái **UNDEFINED**;
- các trường hợp vi phạm miền được trả về **INVALID**.

Thay vì trả `Double.NaN` hoặc `null` không có lời giải thích, Java 17 có thể dùng `sealed interface` để thể hiện các trường hợp.

### 4.1. Các kiểu kết quả

```java
import java.math.BigDecimal;

record CampaignCounts(String campaignId, long conversions, long visits) {}

sealed interface RateResult
    permits DefinedRate, UndefinedRate, InvalidRate {}

record DefinedRate(
    String campaignId, BigDecimal rate
) implements RateResult {}

record UndefinedRate(
    String campaignId, String reason
) implements RateResult {}

record InvalidRate(
    String campaignId, String reason
) implements RateResult {}
```

### 4.2. Hàm tính tỷ lệ có kiểm tra tiền điều kiện

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class CampaignMetrics {
    private CampaignMetrics() {}

    static RateResult compute(CampaignCounts row) {
        if (row == null || row.campaignId() == null
                || row.campaignId().isBlank()) {
            return new InvalidRate(
                row == null ? null : row.campaignId(),
                "MISSING_CAMPAIGN_ID"
            );
        }
        if (row.visits() < 0 || row.conversions() < 0) {
            return new InvalidRate(row.campaignId(), "NEGATIVE_COUNT");
        }
        if (row.conversions() > row.visits()) {
            return new InvalidRate(
                row.campaignId(), "CONVERSIONS_EXCEED_VISITS"
            );
        }
        if (row.visits() == 0) {
            // Đến đây conversions cũng bằng 0.
            return new UndefinedRate(
                row.campaignId(), "NO_VISITS"
            );
        }

        BigDecimal rate = BigDecimal.valueOf(row.conversions())
            .divide(
                BigDecimal.valueOf(row.visits()),
                6,
                RoundingMode.HALF_UP
            );
        return new DefinedRate(row.campaignId(), rate);
    }
}
```

Ví dụ:

```java
import java.util.List;

List<CampaignCounts> input = List.of(
    new CampaignCounts("A", 3, 10),
    new CampaignCounts("B", 0, 10),
    new CampaignCounts("C", 0, 0),
    new CampaignCounts("D", 5, 0),
    new CampaignCounts("E", 8, 4)
);

List<RateResult> results = input.stream()
    .map(CampaignMetrics::compute)
    .toList();

// A: DefinedRate(rate=0.300000)
// B: DefinedRate(rate=0.000000)
// C: UndefinedRate(reason=NO_VISITS)
// D: InvalidRate(reason=CONVERSIONS_EXCEED_VISITS)
// E: InvalidRate(reason=CONVERSIONS_EXCEED_VISITS)
```

**Ưu điểm của mô hình này:** mỗi bản ghi đầu vào tạo đúng một kết quả phân loại; phía sau không phải đoán `NaN` nghĩa là “chưa có người truy cập”, “dữ liệu mất” hay “đã gặp lỗi toán học”. Dữ liệu sai được thấy rõ, còn `0.000000` vẫn là một kết quả hợp lệ khi thực sự có lượt truy cập nhưng không có chuyển đổi.

### 4.3. Tách nhánh kết quả khi làm pipeline

```java
long definedCount = results.stream()
    .filter(DefinedRate.class::isInstance)
    .count();

long undefinedCount = results.stream()
    .filter(UndefinedRate.class::isInstance)
    .count();

long invalidCount = results.stream()
    .filter(InvalidRate.class::isInstance)
    .count();

// definedCount = 2; undefinedCount = 1; invalidCount = 2
// results.size() == definedCount + undefinedCount + invalidCount
```

Trong batch hữu hạn, khi một đầu vào nhận đúng một trạng thái, bất biến đối soát là:

\[
\text{inputRows}=
\text{definedRows}+\text{undefinedRows}+\text{invalidRows}.
\]

Trong streaming có retry, các counter phải thống nhất đếm **lượt xử lý** hay **sự kiện duy nhất**. Không áp công thức lên các bộ đếm thuộc hai phạm vi khác nhau rồi kết luận có mất dữ liệu.

## 5. Đọc dữ liệu nguồn: không để giá trị đặc biệt lọt qua hợp đồng

Nếu đầu vào cung cấp số đếm ở dạng chuỗi, nên parse thành **số nguyên không âm**; đừng cố đưa vào `double` chỉ để chấp nhận mọi định dạng. Với đo lường thực sự dùng `double`, kiểm dữ liệu hữu hạn:

```java
final class FiniteNumbers {
    private FiniteNumbers() {}

    static double requireFinite(double value, String field) {
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException(
                field + " is not finite"
            );
        }
        return value;
    }

    static double safeRatio(double numerator, double denominator) {
        requireFinite(numerator, "numerator");
        requireFinite(denominator, "denominator");
        if (denominator == 0.0) {
            // Cả +0.0 và -0.0 đều bị chặn.
            throw new IllegalArgumentException("ZERO_DENOMINATOR");
        }
        double result = numerator / denominator;
        return requireFinite(result, "result");
    }
}
```

Hàm này chỉ là **rào chắn kỹ thuật cho số hữu hạn**, chưa xác định liệu tử/mẫu được phép âm, có phải cùng đơn vị, hay phép chia có nghĩa nghiệp vụ không. Với các hợp đồng cần trả **UNDEFINED** thay vì ném lỗi, bao hàm nó trong một lớp phân loại có trạng thái giống ví dụ `CampaignMetrics`.

### Vì sao kiểm trước *và* sau?

- Đầu vào `NaN` hoặc `Infinity` cần bị từ chối trước tính toán để không lan sang downstream.
- Hai đầu vào đều hữu hạn vẫn có thể tạo `Infinity` do overflow hoặc cho `0.0` do underflow.
- Kết quả hữu hạn vẫn có thể **kém chính xác** do làm tròn số dấu phẩy động; `Double.isFinite` chỉ kiểm tính hữu hạn, không kiểm độ chính xác, miền nghiệp vụ hoặc sai lệch số học.

Ví dụ `Double.MAX_VALUE / 0.5` là phép chia hai số hữu hạn nhưng cho `Infinity`. Một phép kiểm chỉ ở bước decode sẽ không bắt được nó. Tùy ứng dụng, underflow thành 0 cũng cần cảnh báo nếu giá trị nhỏ nhưng khác 0 quan trọng.

## 6. `NaN` và vô hạn có thể làm sai tổng hợp, sắp xếp và lọc

### 6.1. Truyền qua phép tổng/average

Một phần tử `NaN` trong luồng `double` có thể khiến tổng hoặc trung bình thành `NaN`:

```java
import java.util.Arrays;

double[] readings = { 12.0, Double.NaN, 18.0 };
double sum = Arrays.stream(readings).sum();         // NaN
double average = Arrays.stream(readings)
    .average()
    .orElseThrow();                                 // NaN
```

Lọc `Double.isFinite` trước khi thống kê là một **quyết định có tác động nghiệp vụ**: mẫu số và số quan sát thay đổi. Nếu hợp đồng cho phép bỏ giá trị đo hỏng, cần báo số bị bỏ và lý do; nếu không, phải fail batch hoặc đưa dữ liệu vào kênh lỗi, **không lặng lẽ bỏ rồi gọi đó là toàn bộ tập đo**.

Với tập rỗng, `DoubleStream.average()` trả `OptionalDouble.empty()`, khác với một số API thống kê có thể trả giá trị mặc định 0 khi không có phần tử. Đừng dùng `orElse(0.0)` nếu báo cáo cần phân biệt “không có quan sát” với “trung bình thực sự bằng 0”.

### 6.2. `NaN` trong điều kiện so sánh

```java
double metric = Double.NaN;

boolean above = metric > 0.5; // false
boolean below = metric < 0.5; // false
boolean equal = metric == 0.5; // false
```

Nếu viết `filter(value -> value >= 0.0)`, `NaN` có thể bị loại mà không có log, còn `+Infinity` có thể được giữ vì nó lớn hơn 0.0. Ngược lại, điều kiện `value < threshold` sẽ không nhận `NaN`, nhưng vẫn không thay việc kiểm chứng rằng dữ liệu hợp lệ.

### 6.3. `Double.compare` tạo thứ tự khác `==`

Java `Double.compare(a,b)` định nghĩa thứ tự toàn phần hữu dụng cho sort: theo thứ tự đó, `-0.0` nhỏ hơn `+0.0` và `NaN` được xem lớn hơn mọi số khác, kể cả `+Infinity`; các giá trị `NaN` được so sánh bằng nhau. Điều này **khác** các phép so sánh toán học `==`, `<`, `>` với NaN.

Nếu dữ liệu có giá trị không hữu hạn, hãy định nghĩa rõ **lọc/quarantine** hay **xếp vào một nhóm lỗi**, thay vì cho phép chúng “tự nhiên” xuất hiện ở đầu/cuối xếp hạng nhờ quy tắc của `Double.compare`.

Ví dụ sắp xếp chỉ số hữu hạn, từ thấp đến cao:

```java
import java.util.List;

List<Double> values = List.of(
    0.2, Double.NaN, Double.POSITIVE_INFINITY, 0.1
);

List<Double> validSorted = values.stream()
    .filter(Double::isFinite)
    .sorted(Double::compare)
    .toList(); // [0.1, 0.2]
```

Đoạn code chỉ phù hợp khi hợp đồng đã quyết định bỏ dữ liệu không hữu hạn **và có ghi nhận số lượng lỗi riêng**. Không tự áp dụng cách lọc này lên KPI tài chính hoặc điều kiện an toàn mà bỏ qua kênh xử lý lỗi.

## 7. Chia tổng cho tổng, không lấy trung bình tùy tiện các tỷ lệ

Một sai lầm phổ biến trong báo cáo phân nhóm/phân tán là tính tỷ lệ từng dòng rồi **lấy trung bình không trọng số**. Hai nhóm có mẫu số rất khác nhau sẽ bị coi có cùng trọng lượng.

Ví dụ:

| Phân vùng | conversions | visits | Tỷ lệ riêng |
|---|---:|---:|---:|
| A | 1 | 2 | 0,5 |
| B | 1 | 100 | 0,01 |

Trung bình hai tỷ lệ là `(0.5 + 0.01) / 2 = 0.255` (25,5%), **không phải tỷ lệ tổng**. Tỷ lệ thực trên toàn bộ 102 lượt truy cập là:

\[
\frac{1+1}{2+100}=\frac{2}{102}\approx 0.019608
\quad\text{(khoảng 1,96\%)}.
\]

**Quy tắc:** nếu các nhóm cộng gộp theo cùng đơn vị, giữ các bộ đếm `numerator`/`denominator`, cộng chúng rồi mới chia. Không cộng tỷ lệ, không trung bình các tỷ lệ không trọng số, và không chuyển nhóm có `0/0` thành 0 để kéo thấp trung bình.

### Java: gộp chính xác bộ đếm và chia sau cùng

```java
import java.util.List;

List<CampaignCounts> partitions = List.of(
    new CampaignCounts("A", 1, 2),
    new CampaignCounts("B", 1, 100)
);

long allConversions = partitions.stream()
    .mapToLong(CampaignCounts::conversions)
    .reduce(0L, Math::addExact);

long allVisits = partitions.stream()
    .mapToLong(CampaignCounts::visits)
    .reduce(0L, Math::addExact);

RateResult overall = CampaignMetrics.compute(
    new CampaignCounts("ALL", allConversions, allVisits)
);
// DefinedRate(rate=0.019608)
```

Đoạn này **giả định** mỗi phân vùng đã được validate, không có sự kiện trùng giữa các phân vùng và `conversions` là một phần của `visits` theo cùng hợp đồng. Nếu dữ liệu từng nhóm có `InvalidRate`, cần xử lý nhánh lỗi/quarantine **trước khi gộp**; không âm thầm cộng cả nhóm bất thường rồi hi vọng phép chia trả số hợp lệ.

`Math.addExact` phát hiện overflow của `long` thay vì âm thầm quay vòng. Khi số đếm có thể vượt `long`, cân nhắc `BigInteger`/`BigDecimal` hoặc cơ chế cộng gộp của engine với miền được xác nhận. Đổi một số đếm `long` rất lớn sang `double` có thể mất chính xác vì `double` không biểu diễn chính xác mọi số nguyên lớn.

## 8. Thời gian: mẫu số bằng không không chỉ là lỗi số học

Các công thức như “bản ghi/giây”, “km/giờ” hoặc “bytes/giây” có mẫu số là thời lượng. Cần biết **thời gian nào** đang được trừ và **đơn vị** của nó.

Giả sử tốc độ đọc:

\[
\text{throughput}=\frac{\text{recordsProcessed}}{\text{elapsedSeconds}}.
\]

Hai mốc thời gian bằng nhau có thể làm `elapsedSeconds=0`. Nếu dùng phép chia số thực, `recordsProcessed / 0.0` sẽ tạo Infinity, nhưng không có nghĩa hệ thống có thông lượng vô hạn. Mẫu số bằng 0 có thể phản ánh độ phân giải đồng hồ, đo sai cách, hoặc một khoảng quá ngắn để báo cáo đáng tin.

### Tránh biến thời lượng dương dưới một giây thành 0

```java
import java.time.Duration;
import java.time.Instant;
import java.math.BigDecimal;
import java.math.RoundingMode;

Instant start = Instant.parse("2026-11-29T09:00:00Z");
Instant end = start.plusMillis(250);

Duration elapsed = Duration.between(start, end);
long secondsTruncated = elapsed.getSeconds(); // 0
long nanos = elapsed.toNanos();                // 250_000_000

if (nanos <= 0) {
    throw new IllegalArgumentException("Non-positive elapsed time");
}

long records = 100L;
BigDecimal recordsPerSecond = BigDecimal.valueOf(records)
    .multiply(BigDecimal.valueOf(1_000_000_000L))
    .divide(
        BigDecimal.valueOf(nanos),
        2, RoundingMode.HALF_UP
    );
// 400.00 records/second
```

`Duration.getSeconds()` cho **phần số giây nguyên** của thời lượng; dùng nó làm mẫu số cho khoảng 250 ms sẽ có 0 dù khoảng thời gian thực là dương. Ví dụ dùng `toNanos()` để giữ độ phân giải nano trong phạm vi ngắn; với thời lượng rất dài, `Duration.toNanos()` có thể ném `ArithmeticException` do tràn `long`, cần chọn cách biểu diễn/phân rã chính xác hơn.

**Phân biệt loại đồng hồ:**

- **Event time** là thời điểm sự kiện xảy ra theo nguồn, thích hợp để xác định cửa sổ và trễ dữ liệu.
- **Processing/ingestion time** là thời điểm công đoạn xử lý/nhận dữ liệu; không thay thế event time trong phép tính nghiệp vụ.
- **Đo elapsed time của tác vụ** nên dùng nguồn thời gian đo khoảng trôi qua phù hợp, chẳng hạn `System.nanoTime()` cho hai lần đo trong cùng tiến trình, không dùng thời gian lịch như một đồng hồ đơn điệu khi có nguy cơ điều chỉnh đồng hồ.

`System.nanoTime()` không mang ý nghĩa thời điểm UTC, không dùng để ghi timestamp nghiệp vụ; nó phục vụ đo chênh lệch thời gian. Một nguồn có độ phân giải giới hạn vẫn có thể cho chênh lệch 0; quyết định báo **UNDEFINED** hoặc tăng cửa sổ đo theo hợp đồng, không tự đặt tốc độ bằng 0 hay vô hạn.

## 9. SQL và lưu trữ: xử lý mẫu số 0 cùng trạng thái kết quả

Trong SQL, hành vi chia cho 0 và kiểu số phụ thuộc hệ quản trị, kiểu biểu thức và cấu hình. Không giả định mọi database đều trả Infinity hoặc `NULL` giống Java `double`. Nên chủ động tách nhánh trước phép chia.

Ví dụ từ bảng `campaign_counts` đã xác nhận mỗi dòng có số đếm không âm thuộc cùng miền:

```sql
WITH totals AS (
    SELECT campaign_id,
           SUM(conversions) AS conversions,
           SUM(visits) AS visits
    FROM campaign_counts
    GROUP BY campaign_id
)
SELECT campaign_id, conversions, visits,
       CASE
           WHEN conversions < 0 OR visits < 0
                OR conversions > visits THEN 'INVALID'
           WHEN visits = 0 THEN 'UNDEFINED'
           ELSE 'DEFINED'
       END AS rate_status,
       CASE
           WHEN visits > 0 AND conversions >= 0
                AND conversions <= visits
           THEN CAST(conversions AS DECIMAL(30, 6))
                / NULLIF(visits, 0)
           ELSE NULL
       END AS conversion_rate
FROM totals;
```

`NULLIF(visits,0)` biến mẫu số 0 thành `NULL` trong biểu thức SQL, là một biện pháp bảo vệ cho phép chia; `CASE` vẫn cần dùng để diễn đạt trạng thái nghiệp vụ. Kiểu `DECIMAL(30,6)`, scale đầu ra và cách làm tròn sau phép chia cần được kiểm tra theo **DBMS thực tế**, không mặc định kết quả khớp từng chữ số với `BigDecimal.divide(..., 6, HALF_UP)` của Java.

Nếu `SUM` gặp overflow, `NULL` đầu vào, dữ liệu không hợp lệ hoặc kiểu số quá hẹp, phải có chính sách xử lý riêng; ví dụ SQL trên là minh họa **phân loại sau khi các bộ đếm đã được xác thực**. Không dùng `COALESCE(conversion_rate,0)` để xóa khác biệt giữa “không có dữ liệu” và “tỷ lệ thực bằng 0” nếu người tiêu dùng cần sự khác biệt này.

### JSON và các định dạng trao đổi

JSON chuẩn **không có token số** `NaN`, `Infinity` hoặc `-Infinity`. Một số thư viện có cấu hình cho phép ghi giá trị không chuẩn hoặc đổi sang `null`/chuỗi; không được dựa vào hành vi mặc định của mọi serializer.

Định dạng đầu ra có hợp đồng rõ hơn:

```json
{
  "campaignId": "A",
  "rateStatus": "DEFINED",
  "rate": "0.300000",
  "scale": 6
}
```

Với trường hợp không xác định:

```json
{
  "campaignId": "C",
  "rateStatus": "UNDEFINED",
  "rate": null,
  "reason": "NO_VISITS"
}
```

Chuỗi thập phân trong ví dụ đầu bảo toàn cách biểu diễn chính xác theo hợp đồng; nếu API dùng JSON number, consumer phải hiểu chính xác miền/độ chính xác. Dù chọn cách nào, **không tự serialize `Double.NaN` thành số JSON** rồi hi vọng mọi parser chấp nhận. `null` ở ví dụ thứ hai đi kèm `rateStatus` và `reason` để không nhập nhằng với giá trị 0.

## 10. Batch: phân loại trước khi tổng hợp và công bố

Trong batch hữu hạn, lựa chọn nhất quán thường là:

```text
read snapshot
   |
   v
parse/validate (kiểu, đơn vị, null, số hữu hạn)
   |
   +--> invalid/rejected (mã lỗi, nguồn, ID)
   |
   v
normalize -> deduplicate -> filter nghiệp vụ
   |
   v
group -> cộng bộ đếm gốc chính xác
   |
   v
kiểm mẫu số và miền -> tính tỷ lệ
   |
   +--> DEFINED / UNDEFINED / INVALID
   |
   v
publish kết quả đã đối soát + run metadata
```

Không nên tính tỷ lệ trên từng dòng rồi bỏ mẫu số vì downstream sẽ không thể gộp đúng tỷ lệ toàn cục. Nếu một bước `map` trả Infinity khi visits=0, việc gọi `filter(Double::isFinite)` ở bước sau có thể làm nhóm “không có lượt truy cập” biến mất khỏi báo cáo và khiến phép đối soát đầu vào/đầu ra thiếu số liệu.

**Bất biến cần kiểm chứng:** số bản ghi được phân loại phải khớp số bản ghi đã vào bước phân loại, các nhánh rejected/undefined được ghi nhận, các bộ đếm tính trên cùng snapshot và phạm vi lọc. Chỉ công bố báo cáo khi các nhánh cần thiết đã lưu thành công; kết quả của job bị dừng giữa lô không nên được xem là kết quả cuối.

## 11. Streaming: cửa sổ rỗng, replay và cập nhật kết quả

Trong streaming, một tỷ lệ có thể đổi trạng thái theo thời gian:

1. Chưa có sự kiện nào trong cửa sổ: `visits=0`, `conversions=0` → **UNDEFINED**.
2. Có một lượt truy cập nhưng chưa chuyển đổi: `visits=1`, `conversions=0` → **DEFINED = 0**.
3. Sự kiện chuyển đổi đến muộn: `visits=1`, `conversions=1` → **DEFINED = 1**, nếu sự kiện ấy hợp lệ theo cửa sổ và mô hình nghiệp vụ.
4. Nếu sự kiện chuyển đổi được gửi lại, phải chống trùng theo `eventId`; không được cộng lần nữa rồi tạo `conversions > visits`.

Cần định nghĩa **cửa sổ event-time**, watermark, allowed lateness, kiểu cập nhật (`INSERT`/`UPDATE`/retraction), chính sách state và cách ghi sink. Watermark là ước lượng tiến độ, không chứng minh sẽ không còn bản ghi muộn. Khi phát lại kết quả cửa sổ, dùng khóa cố định như `(campaignId,windowStart,windowEnd)` và revision/idempotent upsert, tránh consumer tưởng mỗi bản cập nhật là một cửa sổ mới.

Nếu một sự kiện `DELETE` hoặc cập nhật lịch sử làm giảm bộ đếm, việc áp dụng delta phải đúng thứ tự và tránh replay. Sau mỗi cập nhật, kiểm bất biến `0 <= conversions <= visits` cho hợp đồng minh họa; một trạng thái âm hoặc vi phạm ranh giới cho thấy lỗi event ordering/dedup hoặc dữ liệu nguồn, **không được chữa bằng cách ép `max(0,count)` mà che mất sai lệch**.

### Backpressure và state

Các giá trị không hữu hạn liên tục từ một nguồn cảm biến có thể làm tăng nhanh nhánh quarantine. Cần có buffer giới hạn, metrics và chính sách điều tiết tải; không để bộ nhớ phình vô hạn. Với cửa sổ lớn, giữ **tử số và mẫu số đã tổng hợp** theo khóa thay vì giữ mọi tỷ lệ đơn lẻ; checkpoint tiến độ nguồn cùng trạng thái xử lý theo mức bảo đảm của runtime.

**Java `java.util.stream.Stream`** không tự cung cấp watermark, checkpoint, distributed state, backpressure hay exactly-once end-to-end; những khả năng này phải được thiết kế bằng runtime/framework hoặc giao thức pipeline phù hợp.

## 12. Xử lý phân tán: gộp thống kê đúng, đồng nhất chính sách số

Trong môi trường nhiều worker, mỗi worker có thể tính `sumConversions` và `sumVisits` cục bộ. Khi cần tỷ lệ toàn cục:

```text
Worker A -> (1 conversion, 2 visits)   ----+
                                          +--> merge counts (2,102)
Worker B -> (1 conversion, 100 visits) ----+          |
                                                     v
                                             divide once: 0.019608
```

Các điều kiện:

- Các phân vùng chứa dữ liệu được phân phối đầy đủ và không cộng trùng sự kiện nghiệp vụ; khi có replay phải có ID và checkpoint/dedup phù hợp.
- Dùng **cùng đơn vị, bộ lọc, chính sách làm tròn và schema version** ở mọi worker.
- Gộp `long` bằng phép cộng phát hiện overflow (hoặc kiểu số đủ miền); **không gộp giá trị đã làm tròn** nếu mục tiêu là tỷ lệ chính xác trên toàn bộ số đếm.
- Mỗi worker phải giữ cả **trạng thái số đếm gốc**, không chỉ một giá trị tỷ lệ; một nhóm có mẫu số 0 phải được diễn đạt bằng trạng thái rõ.
- Khi xử lý event-time, các worker phải thống nhất cửa sổ và cách xử lý sự kiện muộn; nếu không, tử số và mẫu số có thể đến từ **hai phạm vi thời gian khác nhau**.
- `NaN`, Infinity và giá trị không hợp lệ phải được phân loại theo chính sách chung, không để worker A bỏ bản ghi và worker B gán 0.

Với tổng số đo dấu phẩy động, phép cộng có sai số làm tròn và thứ tự gộp khác nhau giữa worker có thể tạo chênh lệch nhỏ; trong trường hợp cực đoan có thể gây overflow/underflow. Nếu cần đối soát tiền hoặc số đếm chính xác, ưu tiên cent nguyên, `BigDecimal` hoặc cấu trúc số phù hợp trước khi gộp. Khi dữ liệu đo thật sự cần `double`, định nghĩa sai số cho phép và dùng thuật toán tổng ổn định thích hợp khi cần.

## 13. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách làm rõ ràng hơn |
|---|---|---|
| `return 0` khi mẫu số bằng 0 | Nhập nhằng “không có mẫu” với tỷ lệ 0 thật | Trả trạng thái `UNDEFINED` hoặc kết quả tùy hợp đồng |
| Tin rằng `double` chia cho 0 luôn ném lỗi | Phép toán có thể tạo Infinity/NaN | Kiểm mẫu số và `Double.isFinite` |
| Chỉ kiểm `Double.isNaN` | Không phát hiện `+/-Infinity` | Dùng `Double.isFinite` khi chỉ chấp nhận số hữu hạn |
| So `value == Double.NaN` | Điều kiện luôn false theo so sánh số học | Dùng `Double.isNaN` |
| Chia `int` rồi ép sang `double` | Phần lẻ đã bị cắt | Chuyển kiểu trước chia hoặc dùng `BigDecimal` |
| Dùng `BigDecimal.divide` không quy tắc làm tròn | `1/3` có thể ném ngoại lệ | Khai báo scale và rounding |
| Dùng `double` để lưu tiền hoặc bộ đếm rất lớn | Sai số nhị phân hoặc mất chính xác số nguyên | Cent nguyên, `BigDecimal` hoặc kiểu đếm đủ miền |
| Bỏ mọi `NaN` khỏi stream mà không ghi metric | Mẫu số thống kê và phạm vi bị đổi ngầm | Phân loại lỗi, đối soát accepted/rejected |
| Lấy trung bình các tỷ lệ nhóm | Nhóm ít mẫu có trọng số bằng nhóm nhiều mẫu | Gộp tử số/mẫu số, chia cuối |
| Dùng `Duration.getSeconds()` cho 250 ms | Mẫu số bị cắt thành 0 | Dùng độ phân giải và đơn vị thích hợp |
| Serialize Infinity trực tiếp thành JSON number | JSON chuẩn không hỗ trợ | Tách trạng thái, chỉ phát số hữu hạn |
| Chỉ kiểm đầu vào hữu hạn | Phép tính vẫn có thể overflow thành Infinity | Kiểm cả kết quả sau phép tính |
| Chữa counter âm bằng `max(0,count)` | Che lỗi replay/update/tombstone | Kiểm nguồn và cập nhật state đúng |
| Gộp tỷ lệ đã làm tròn từ nhiều partition | Không giữ đủ trọng số và độ chính xác | Gộp bộ đếm thô, chia sau cùng |

## 14. Kiểm thử hợp đồng cho các giá trị biên

| Trường hợp | Đầu vào | Kỳ vọng |
|---|---|---|
| Tỷ lệ có nghĩa | `3/10` theo bộ đếm hợp lệ | `DEFINED = 0.300000` |
| Tỷ lệ đúng bằng 0 | `0/10` | `DEFINED = 0.000000` |
| Không có lượt | `0/0` theo hợp đồng campaign | `UNDEFINED, NO_VISITS` |
| Bộ đếm bất nhất | `5/0` | `INVALID`, không tạo Infinity |
| Bộ đếm vượt miền | `8/4` | `INVALID` trong mô hình tối đa một chuyển đổi/lượt |
| Bộ đếm âm | `-1/10` | `INVALID` |
| Thiếu trường | `visits=null` ở ranh giới decode | `MISSING_INPUT` hoặc reject, không đổi thành 0 |
| Chia số nguyên | `3/10` bằng `int` | Nhận diện kết quả bị cắt `0` |
| Chia số thực cho 0 | `5.0 / 0.0` | `+Infinity` ở Java, bị chặn trước khi xuất KPI |
| Không xác định số thực | `0.0 / 0.0` | `NaN`, bị phân loại |
| Mẫu số âm 0 | `5.0 / -0.0` | `-Infinity`, mẫu số 0 được nhận diện |
| Overflow số thực | `Double.MAX_VALUE / 0.5` | Kết quả không hữu hạn bị chặn |
| Parse chuỗi đặc biệt | `"NaN"`, `"Infinity"` | Không được coi là số đo hữu hạn |
| BigDecimal tuần hoàn | `1/3` | Làm tròn theo scale/chính sách đã chọn |
| Thời lượng 250 ms | 100 records trong 250 ms | 400 records/giây, không chia cho 0 |
| Tập rỗng | Không có observation | Không ngầm biến trung bình thiếu thành 0 |
| Hai phân vùng | `(1,2)` và `(1,100)` | Tỷ lệ gộp `2/102`, không phải `0.255` |
| Replay | Một conversion gửi hai lần | Đếm một lần theo event identity |
| Window late event | Conversion đến muộn trong policy cho phép | Cập nhật tỷ lệ/cửa sổ theo revision và watermark |

Ví dụ kiểm nhanh bằng Java 17 với các lớp đã định nghĩa ở trên:

```java
RateResult a = CampaignMetrics.compute(
    new CampaignCounts("A", 3, 10)
);
if (!(a instanceof DefinedRate defined)
        || defined.rate().compareTo(new BigDecimal("0.300000")) != 0) {
    throw new AssertionError("Incorrect conversion rate");
}

RateResult b = CampaignMetrics.compute(
    new CampaignCounts("B", 0, 0)
);
if (!(b instanceof UndefinedRate)) {
    throw new AssertionError("0/0 must not become 0");
}

RateResult c = CampaignMetrics.compute(
    new CampaignCounts("C", 5, 0)
);
if (!(c instanceof InvalidRate)) {
    throw new AssertionError("Invalid counts must be rejected");
}

if (!Double.isNaN(0.0 / 0.0)
        || !Double.isInfinite(5.0 / 0.0)) {
    throw new AssertionError("Unexpected floating-point semantics");
}
```

Ngoài test đơn vị, hãy kiểm tra **toàn pipeline**: file có số không hữu hạn, batch bị dừng ở giữa, nguồn phát lại sự kiện, tổng có nguy cơ overflow, JSON consumer không hỗ trợ special values, nhiều worker chạy cùng phiên bản chính sách, và streaming đến muộn làm thay đổi mẫu số. Dùng cùng fixture để so kết quả batch và streaming khi chúng được chốt ở cùng phạm vi đầu vào.

### Checklist trước khi đưa phép chia vào production

1. Tử số, mẫu số và đơn vị của chúng đã được định nghĩa rõ chưa? Có phải cùng phạm vi thời gian và cùng tập sự kiện không?
2. `0/positive`, `0/0`, `positive/0`, `negative/0` và `null` mang nghĩa nghiệp vụ gì?
3. Dữ liệu nguồn có thể chứa `NaN`/Infinity hoặc tạo ra chúng do overflow không? Có kiểm trước và sau phép tính không?
4. Có dùng `double` ở nơi đòi hỏi tiền hoặc số đếm chính xác không? Đã xác định `scale`, rounding và miền tràn số chưa?
5. Kênh `DEFINED`, `UNDEFINED`, `INVALID` và `MISSING_INPUT` có được lưu/đối soát rõ, thay vì âm thầm biến thành 0?
6. Khi group, join, deduplicate hoặc window, tử số/mẫu số có còn cùng grain và cùng điều kiện lọc không?
7. Có giữ số đếm gốc để tính tỷ lệ gộp đúng giữa batch, cửa sổ và partition không?
8. Giá trị đặc biệt có bị xuất thành JSON/SQL thiếu hợp đồng không? Consumer có hiểu trạng thái và lý do không?
9. Có kiểm thử mẫu số bằng 0, mất độ chính xác thời lượng ngắn, replay, late data và thay đổi số đếm không?

**Kết luận:** chia cho không, `NaN` và Infinity trước hết là **vấn đề hợp đồng số liệu**, không chỉ là ngoại lệ hay một biểu diễn của Java. Hãy kiểm miền đầu vào, mẫu số và đơn vị; phân biệt số 0 hợp lệ với tỷ lệ chưa xác định hoặc dữ liệu sai; phát hiện giá trị không hữu hạn; giữ bộ đếm gốc để gộp rồi mới chia; và công bố trạng thái kết quả rõ ràng. Khi đó pipeline batch, streaming hay phân tán có thể tổng hợp, đối soát và tái lập chỉ số mà không âm thầm tạo ra tỷ lệ vô nghĩa.
