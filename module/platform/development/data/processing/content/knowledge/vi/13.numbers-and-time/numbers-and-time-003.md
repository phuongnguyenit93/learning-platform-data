# Phân biệt số thập phân chính xác với dấu phẩy động

## 1. Vì sao tính đúng một phép cộng vẫn có thể ra báo cáo sai?

Trong module **DATA_PROCESSING**, dữ liệu đi qua các bước đọc, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, thường bằng Java Collections, Stream API hoặc hệ thống batch, streaming và phân tán. Những phép tính như cộng doanh thu, xác định trung bình, chia tỷ lệ, so ngưỡng giá hoặc đo thời gian đều phụ thuộc vào **cách biểu diễn số**.

Hãy xem ví dụ Java:

~~~java
double a = 0.1;
double b = 0.2;

System.out.println(a + b);         // 0.30000000000000004
System.out.println(a + b == 0.3);  // false
~~~

Đây không phải lỗi của phép cộng Java. Vấn đề là giá trị thập phân `0.1` và `0.2` **không được biểu diễn chính xác** bằng dạng nhị phân hữu hạn mà kiểu `double` dùng. Mỗi giá trị được làm tròn sang số có thể biểu diễn gần nhất; phép cộng cũng làm tròn theo quy tắc số học dấu phẩy động. Tích lũy nhiều phép toán có thể tạo ra sai khác, đặc biệt khi so sánh tuyệt đối, kiểm tra cân đối tiền tệ hoặc tổng hợp theo nhiều partition.

Ngược lại, nếu đầu vào là một số thập phân hữu hạn và ta lưu chính biểu diễn thập phân của nó trong `BigDecimal`:

~~~java
import java.math.BigDecimal;

BigDecimal x = new BigDecimal("0.1");
BigDecimal y = new BigDecimal("0.2");

System.out.println(x.add(y).toPlainString()); // 0.3
~~~

Phép cộng trên cho kết quả **thập phân chính xác** vì `0.1` và `0.2` thuộc miền giá trị có thể biểu diễn hữu hạn của `BigDecimal`.

Tuy nhiên, cần tránh suy luận sai rằng **BigDecimal luôn chính xác cho mọi phép tính**: phép chia `1 / 3` không có biểu diễn thập phân hữu hạn, phải xác định độ chính xác/làm tròn; và `BigDecimal` chỉ chính xác đối với **giá trị đã được đưa vào đúng cách**. Nếu nguồn đã chuyển đổi một số sang `double` và làm mất thông tin, đưa sang `BigDecimal` không tự phục hồi được giá trị nguồn.

**Mục tiêu bài học:** phân biệt kiểu dữ liệu, chọn biểu diễn số theo hợp đồng nghiệp vụ, tính tổng và trung bình an toàn, đồng thời hiểu các giới hạn khi chạy lại hoặc tổng hợp song song.

## 2. Hai cách biểu diễn số khác nhau từ gốc

### 2.1. Số dấu phẩy động nhị phân: float và double

Một số dấu phẩy động nhị phân có cấu trúc gồm dấu, phần định trị (*significand*) và số mũ cơ số 2. Theo định dạng IEEE 754 thông dụng:

| Kiểu Java | Độ chính xác định trị | Mức chính xác thập phân xấp xỉ | Cách sử dụng thường gặp |
| --- | --- | --- | --- |
| `float` | 24 bit, tính cả bit ẩn ở số chuẩn hóa | Khoảng 6–7 chữ số có nghĩa | Dữ liệu đo lường dung sai lớn, khi tiết kiệm bộ nhớ quan trọng |
| `double` | 53 bit, tính cả bit ẩn ở số chuẩn hóa | Khoảng 15–17 chữ số có nghĩa | Tính toán khoa học, thống kê, phân tích gần đúng |
| `BigDecimal` | Số nguyên không có giới hạn cố định trong định dạng đối tượng, kèm scale | Phụ thuộc số nhập và quy tắc `MathContext` | Tiền, tỷ lệ làm tròn theo hợp đồng, số thập phân hữu hạn cần đối soát |

Một số nhị phân hữu hạn có dạng:

\[
x = \frac{m}{2^n}
\]

với các điều kiện về độ lớn và số bit của kiểu dữ liệu. Ví dụ `0.5 = 1/2`, `0.25 = 1/4` có thể biểu diễn chính xác bằng `double`. Ngược lại, `0.1 = 1/10` không có biểu diễn nhị phân hữu hạn, vì mẫu số chứa thừa số 5. Khi lưu trong `double`, nó được xấp xỉ bằng một số nhị phân gần nhất.

~~~java
System.out.println(0.5 + 0.25 == 0.75); // true
System.out.println(0.1 + 0.2 == 0.3);    // false
~~~

**Không phải mọi phép tính bằng double đều sai**, và **không phải cứ thấy nhiều chữ số ở kết quả là dữ liệu bị hỏng**. Các thuật toán số có thể sử dụng `double` rất hiệu quả khi đã định nghĩa sai số cho phép và lựa chọn phương pháp ổn định số học.

### 2.2. Số thập phân hữu hạn: BigDecimal

`BigDecimal` biểu diễn một số bằng **một số nguyên không chia tỷ lệ** (*unscaled value*) và một **scale** thập phân. Giá trị số học được hiểu là:

\[
value = unscaledValue \times 10^{-scale}
\]

Ví dụ:

| Biểu diễn | Unscaled value | Scale | Giá trị |
| --- | ---: | ---: | --- |
| `new BigDecimal("12.34")` | 1234 | 2 | 12.34 |
| `new BigDecimal("12.340")` | 12340 | 3 | 12.340 |
| `new BigDecimal("1200")` | 1200 | 0 | 1200 |
| `new BigDecimal("1.2E+3")` | 12 | -2 | 1200 |

Hai giá trị `12.34` và `12.340` bằng nhau về **giá trị số học**, nhưng khác **scale**. Scale có thể mang ý nghĩa biểu diễn của một giá, tỷ lệ, độ chính xác hiển thị hoặc điều kiện của schema.

`BigDecimal` hỗ trợ phép cộng, trừ và nhân thập phân chính xác khi không cố ý dùng một giới hạn độ chính xác gây làm tròn. Nhưng giá trị kết quả có thể có rất nhiều chữ số và tốn bộ nhớ; trong phép chia không kết thúc như `1/3`, phải xác định cách làm tròn hoặc phép chia sẽ báo lỗi.

### 2.3. Số nguyên của đơn vị nhỏ nhất

Một lựa chọn quan trọng cho tiền là **số nguyên đơn vị nhỏ nhất** của đồng tiền hoặc đơn vị nghiệp vụ:

- 12,34 đơn vị tiền có 2 chữ số thập phân có thể lưu thành `1234` đơn vị nhỏ nhất.
- Với một hệ thống chỉ xử lý tiền bằng đồng Việt Nam không có phần lẻ, có thể lưu số nguyên đồng.
- Không được mặc định mọi loại tiền đều có 2 chữ số thập phân; thang đo phải đến từ hợp đồng của đồng tiền/hệ thống.

Dùng `long` có lợi thế hiệu năng và so sánh chính xác, nhưng vẫn có giới hạn miền giá trị. Tổng tiền lớn hoặc phép nhân có thể **tràn long**; dùng `Math.addExact` / `Math.multiplyExact`, `BigInteger` hoặc kiểu số khác theo phạm vi dữ liệu.

## 3. Những hiện tượng dễ nhầm khi dùng double

### 3.1. So sánh bằng tuyệt đối

~~~java
double computed = 0.1 + 0.2;
boolean exactEquality = computed == 0.3; // false
~~~

Với đo lường gần đúng, so sánh bằng một **dung sai được chốt theo miền dữ liệu** thường phù hợp hơn:

~~~java
double expected = 0.3;
double actual = 0.1 + 0.2;
double absoluteTolerance = 1e-12;

boolean near = Double.isFinite(actual)
        && Math.abs(actual - expected) <= absoluteTolerance;
~~~

Một epsilon cố định không phù hợp với **mọi độ lớn giá trị**. Với các số rất lớn, có thể cần dung sai tương đối hoặc kết hợp dung sai tuyệt đối và tương đối:

\[
|a-b| \le \epsilon_{abs}+\epsilon_{rel}\max(|a|,|b|)
\]

Các hệ số phải được định nghĩa theo mức sai số đo lường hoặc yêu cầu thuật toán; không chọn một con số tùy ý chỉ để test chuyển sang PASS. Với tiền tệ có yêu cầu khớp **từng đơn vị nhỏ nhất**, cách tốt hơn là dùng biểu diễn chính xác thay vì cố bù sai số bằng epsilon.

### 3.2. Thứ tự cộng ảnh hưởng kết quả

Số dấu phẩy động có độ chính xác hữu hạn nên phép cộng **không có tính kết hợp tuyệt đối** khi tính bằng máy:

~~~java
double left = (1e16 + (-1e16)) + 1.0;    // 1.0
double right = 1e16 + ((-1e16) + 1.0);  // 0.0

System.out.println(left);   // 1.0
System.out.println(right);  // 0.0
~~~

Trong vế phải, `(-1e16) + 1.0` có thể làm mất `1.0` vì giá trị quá nhỏ so với độ lớn của `1e16` ở định dạng double. Kết quả cuối phụ thuộc thứ tự gộp.

Đây là rủi ro thực tế đối với `parallelStream()`, batch phân vùng hoặc tổng hợp phân tán: các worker có thể gộp các tổng con theo thứ tự khác nhau. Khi cần kết quả **byte-identical** hoặc khớp tiền chính xác, nên cộng các số tiền bằng số nguyên/`BigDecimal` trước khi làm tròn. Nếu dữ liệu khoa học phải dùng double, có thể cân nhắc cộng bù sai số (*compensated summation*), tổng hợp ổn định số học và quy tắc dung sai.

### 3.3. NaN, vô cực, âm zero và tràn

`double` và `float` có các giá trị đặc biệt:

| Trường hợp | Ví dụ Java | Tác động cần cân nhắc |
| --- | --- | --- |
| `NaN` (Not a Number) | `0.0 / 0.0` | Không phải giá trị đo thông thường; `NaN == NaN` là false |
| Dương vô cực | `1.0 / 0.0` | Có thể phát sinh từ phép chia cho 0 hoặc overflow |
| Âm vô cực | `-1.0 / 0.0` | Cần phân loại thay vì ghi vào KPI |
| Âm zero | `-0.0` | So sánh số học `-0.0 == 0.0` là true, nhưng biểu diễn bit khác |
| Tràn miền | Nhân các double rất lớn | Có thể sinh infinity, không giống tràn số nguyên |

Nên kiểm tra `Double.isFinite(value)` trước khi đưa số đo vào pipeline nếu hợp đồng chỉ chấp nhận giá trị hữu hạn. `BigDecimal` không biểu diễn NaN hoặc infinity theo định dạng của nó, nên khi chuyển từ `double` phải kiểm tra dữ liệu. Việc coi NaN là 0 hoặc loại bỏ nó sẽ thay đổi tổng và số lượng; phải có chính sách rõ ràng.

## 4. Tạo BigDecimal đúng cách

### 4.1. Cần tránh tạo từ double khi muốn giá trị thập phân gốc

~~~java
import java.math.BigDecimal;

BigDecimal bad = new BigDecimal(0.1);
BigDecimal good = new BigDecimal("0.1");
BigDecimal fromValueOf = BigDecimal.valueOf(0.1);

System.out.println(bad.toPlainString());
// 0.1000000000000000055511151231257827021181583404541015625

System.out.println(good.toPlainString());        // 0.1
System.out.println(fromValueOf.toPlainString()); // 0.1
~~~

`new BigDecimal(double)` tạo biểu diễn thập phân chính xác của **giá trị nhị phân đã được lưu** trong double, chứ không phải ký tự thập phân mà người nhập có ý định. `BigDecimal.valueOf(double)` sử dụng biểu diễn thập phân được tạo từ `Double.toString(double)` nên thường thích hợp hơn constructor từ double khi chỉ có một giá trị double; tuy nhiên nó **không đảo ngược các sai số của phép tính double trước đó** và không khôi phục chính xác dữ liệu gốc đã mất.

**Quy tắc:** nếu nguồn cung cấp số tiền dưới dạng chuỗi thập phân hoặc JSON number, hãy cấu hình parser lấy **giá trị thập phân trực tiếp từ token gốc** sang `BigDecimal` (hoặc đơn vị nguyên) thay vì đi qua `double`. Không sử dụng `String.format` trên một giá trị double đã sai rồi cho rằng dữ liệu được phục hồi.

### 4.2. Chuẩn hóa giá trị nhưng giữ đơn vị

Để yêu cầu số tiền có tối đa 2 chữ số sau dấu thập phân và không làm tròn ngầm:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("120.5")
        .setScale(2, RoundingMode.UNNECESSARY);

System.out.println(amount.toPlainString()); // 120.50
~~~

`RoundingMode.UNNECESSARY` buộc phép chuyển đổi không làm thay đổi giá trị; nếu nguồn có `120.505`, đoạn mã sẽ ném `ArithmeticException`. Đây là cách **phát hiện dữ liệu không đáp ứng hợp đồng**, không phải một quy tắc hợp lệ cho mọi nghiệp vụ: một số hệ thống thật sự cần làm tròn thuế/phí theo phương pháp được quy định.

### 4.3. Scale, equals và compareTo

~~~java
BigDecimal a = new BigDecimal("12.30");
BigDecimal b = new BigDecimal("12.300");

System.out.println(a.equals(b));     // false: khác scale
System.out.println(a.compareTo(b));  // 0: cùng giá trị số học
~~~

`BigDecimal.equals` xét cả unscaled value và scale, còn `compareTo` xét thứ tự số học. Điều này quan trọng khi dùng `HashSet`/`HashMap` và `TreeSet`/`TreeMap`: hai cấu trúc có thể xử lý việc “trùng giá trị” khác nhau nếu khóa là `BigDecimal` chưa chuẩn hóa scale.

- Nếu **định danh nghiệp vụ** là giá trị tiền đã thống nhất scale, chuẩn hóa scale trước khi dùng làm khóa.
- Nếu chỉ cần so giá trị số học, dùng `compareTo(...) == 0`.
- Không dùng `stripTrailingZeros()` thiếu kiểm soát rồi kỳ vọng scale/chuỗi hiển thị không đổi: ví dụ `new BigDecimal("1000.00").stripTrailingZeros()` có thể mang scale âm và dạng khoa học khi `toString()`.

Tránh dùng **giá tiền** làm khóa định danh đơn hàng: nhiều đơn hợp lệ có thể có cùng giá.

## 5. Chia, làm tròn và độ chính xác nghiệp vụ

### 5.1. Phép chia không luôn có đáp án thập phân hữu hạn

~~~java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = BigDecimal.valueOf(3);

// Nếu dùng one.divide(three), sẽ phát sinh ArithmeticException
// do kết quả 1/3 không có biểu diễn thập phân hữu hạn.
BigDecimal result = one.divide(
        three, 4, RoundingMode.HALF_UP);

System.out.println(result.toPlainString()); // 0.3333
~~~

Khi chuẩn hóa tỷ lệ, tính thuế, chia tổng cho số lượng hoặc chuyển đổi đơn vị, cần chốt rõ:

- **Scale đầu ra** hoặc **precision** trong `MathContext`.
- **RoundingMode** khi không biểu diễn được chính xác.
- **Vị trí làm tròn**: theo từng dòng, theo từng nhóm hay chỉ ở đầu ra cuối cùng.
- **Đơn vị**: tiền gốc, tiền lẻ, phần trăm, tỷ lệ từ 0 đến 1, số đo theo mili/giây, v.v.

`MathContext` điều khiển số chữ số có nghĩa, còn `setScale` điều khiển số chữ số sau dấu thập phân theo biểu diễn cố định. Không nên dùng hai khái niệm thay thế cho nhau mà không chốt mong muốn.

### 5.2. Chọn RoundingMode không phải sở thích kỹ thuật

| Chế độ | Ý nghĩa ở trường hợp cần làm tròn | Ví dụ ở 2 chữ số |
| --- | --- | --- |
| `HALF_UP` | Điểm giữa được làm tròn xa 0 | `1.005 -> 1.01` |
| `HALF_EVEN` | Điểm giữa về chữ số cuối chẵn | `1.005 -> 1.00` |
| `DOWN` | Cắt về phía 0 | `1.009 -> 1.00` |
| `UP` | Nếu có phần bị bỏ, làm tròn xa 0 | `1.001 -> 1.01` |
| `UNNECESSARY` | Không cho phép làm tròn | `1.005` sang scale 2 gây lỗi |

Các ví dụ trên giả định **đầu vào là BigDecimal từ chuỗi thập phân chính xác**, không phải double chứa xấp xỉ của `1.005`. Chế độ phù hợp cần theo **hợp đồng kế toán, thuế, sản phẩm hoặc đo lường**, không thể khẳng định một chế độ đúng cho mọi quốc gia, loại tiền hay doanh nghiệp.

### 5.3. Làm tròn từng dòng khác làm tròn ở tổng

Giả sử thuế được tính chính xác ở các giá trị trung gian là **0,015**, lặp trên ba dòng:

- Làm tròn mỗi dòng theo `HALF_UP` ở 2 chữ số: `0.02 + 0.02 + 0.02 = 0.06`.
- Cộng trước rồi làm tròn một lần: `0.015 + 0.015 + 0.015 = 0.045 -> 0.05`.

Hai kết quả **0.06** và **0.05** khác nhau, dù đều dùng `BigDecimal` và chế độ HALF_UP. Phép tính nào đúng phụ thuộc chính sách nghiệp vụ: thuế từng dòng hay thuế trên tổng hóa đơn. Không thể yêu cầu đầu ra giống nhau nếu đã thay **ranh giới làm tròn**.

Với tỷ lệ trung bình, thường giữ **tổng và số lượng** ở dạng chính xác, sau đó mới chia và làm tròn ở ranh giới công bố. Tuy nhiên, nếu dữ liệu nguồn đã là giá trị tiền được quyết toán từng dòng, phải sử dụng số tiền từng dòng đã được quyết toán hợp lệ.

## 6. Ví dụ Java 17: tổng hợp theo khu vực với BigDecimal

Giả sử một pipeline đã **xác thực schema, chuẩn hóa khu vực, khử bản sao theo orderId và loại đơn hủy**. Mỗi dòng còn lại là một đơn được tính một lần, có số tiền thập phân hữu hạn đúng đơn vị đã chốt trong hợp đồng.

Ta muốn tính `sum`, `count` và `average` theo từng `region`; với bộ dữ liệu:

| orderId | region | amount |
| --- | --- | ---: |
| DH01 | HCM | 0.10 |
| DH02 | HCM | 0.20 |
| DH03 | HCM | 1.25 |
| DH04 | HN | 0.30 |
| DH05 | HN | 2.50 |

Kết quả kỳ vọng:

| region | Tổng `sum` | `count` | Trung bình ở scale 2, HALF_UP |
| --- | ---: | ---: | ---: |
| HCM | 1.55 | 3 | 0.52 |
| HN | 2.80 | 2 | 1.40 |
| **Toàn bộ** | **4.35** | **5** | **0.87** |

Trong ví dụ, đơn vị tiền được giả định có **2 chữ số thập phân**, giá trị không âm và mỗi `orderId` là duy nhất trong tập đủ điều kiện. Kết quả tổng không phụ thuộc thứ tự cộng vì sử dụng số thập phân chính xác, chưa làm tròn giữa chừng.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;

public final class DecimalAggregation {
    private DecimalAggregation() {}

    public record Order(
            String orderId, String region, BigDecimal amount) {}

    public record Summary(BigDecimal sum, long count) {
        public Summary {
            Objects.requireNonNull(sum, "sum");
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }

        public Summary plus(Summary other) {
            return new Summary(
                    sum.add(other.sum()),
                    Math.addExact(count, other.count()));
        }

        public Optional<BigDecimal> average() {
            if (count == 0) return Optional.empty();
            return Optional.of(sum.divide(
                    BigDecimal.valueOf(count),
                    2, RoundingMode.HALF_UP));
        }
    }

    private static final Set<String> REGIONS = Set.of("HCM", "HN");
    private static final Summary ZERO =
            new Summary(BigDecimal.ZERO, 0);

    private static Order validate(Order o) {
        Objects.requireNonNull(o, "order");
        if (o.orderId() == null || o.orderId().isBlank()
                || o.region() == null
                || !REGIONS.contains(o.region())
                || o.amount() == null) {
            throw new IllegalArgumentException("Invalid order: " + o);
        }
        BigDecimal amount =
                o.amount().setScale(2, RoundingMode.UNNECESSARY);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return new Order(o.orderId(), o.region(), amount);
    }

    public static SortedMap<String, Summary> group(
            List<Order> input) {
        Objects.requireNonNull(input, "input");
        Set<String> ids = new HashSet<>();
        List<Order> clean = new ArrayList<>();

        for (Order raw : input) {
            Order o = validate(raw);
            if (!ids.add(o.orderId())) {
                throw new IllegalArgumentException(
                        "Duplicate orderId: " + o.orderId());
            }
            clean.add(o);
        }

        SortedMap<String, Summary> result = clean.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.reducing(
                                ZERO,
                                o -> new Summary(o.amount(), 1),
                                Summary::plus)));

        return Collections.unmodifiableSortedMap(result);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("DH01", "HCM", new BigDecimal("0.10")),
                new Order("DH02", "HCM", new BigDecimal("0.20")),
                new Order("DH03", "HCM", new BigDecimal("1.25")),
                new Order("DH04", "HN", new BigDecimal("0.30")),
                new Order("DH05", "HN", new BigDecimal("2.50")));

        SortedMap<String, Summary> groups = group(orders);
        groups.forEach((region, summary) -> System.out.println(
                region + " -> sum=" + summary.sum().toPlainString()
                + ", count=" + summary.count()
                + ", avg=" + summary.average()
                    .map(BigDecimal::toPlainString).orElse("N/A")));

        Summary all = groups.values().stream()
                .reduce(ZERO, Summary::plus);
        System.out.println("ALL -> sum=" + all.sum().toPlainString()
                + ", count=" + all.count()
                + ", avg=" + all.average()
                    .map(BigDecimal::toPlainString).orElse("N/A"));
    }
}
~~~

Kết quả:

~~~text
HCM -> sum=1.55, count=3, avg=0.52
HN -> sum=2.80, count=2, avg=1.40
ALL -> sum=4.35, count=5, avg=0.87
~~~

Trong code:

- `new BigDecimal("0.10")` giữ đúng số thập phân từ nguồn; không đi qua `double`.
- `setScale(2, UNNECESSARY)` xác nhận số tiền phù hợp quy tắc 2 chữ số, nhưng không làm tròn ngầm.
- `Summary.plus` chỉ **cộng tổng và số lượng**, chưa làm tròn trung bình; `average` chỉ chia khi `count > 0`.
- `Collectors.reducing` kết hợp các summary theo `region`; khi cộng chính xác, phép kết hợp không thay đổi kết quả giá trị dù chia dữ liệu thành các batch nhỏ.
- `Math.addExact` phát hiện số lượng vượt giới hạn `long`, thay vì tràn âm thầm.
- Việc kiểm tra `orderId` chống trùng ở phía trước chỉ **từ chối** đầu vào trùng; không tự xác định sự kiện nào cần giữ. Trong pipeline thật, cần khử bản sao theo khóa và version có thẩm quyền trước khi tính doanh thu.

Đoạn mã là ví dụ xử lý một danh sách hữu hạn; chưa thực hiện truy xuất dữ liệu, ghi sink, quản lý trạng thái streaming hay checkpoint. `BigDecimal` thích hợp khi cần giá trị thập phân có thể đối soát, nhưng với tập dữ liệu cực lớn, cần cân nhắc ngân sách bộ nhớ, throughput và hệ thống lưu trữ.

## 7. Tính trung bình và tỷ lệ từ tổng và số lượng

Trung bình từ `N` đơn vị quan sát hợp lệ:

\[
\overline{x} = \frac{\sum x_i}{N},\quad N>0
\]

Không được lấy trung bình đơn giản của các trung bình vùng nếu các vùng có số lượng khác nhau. Với bộ ví dụ:

\[
\overline{x}_{all}=\frac{1.55+2.80}{3+2}=0.87
\]

Còn trung bình **không trọng số** giữa hai trung bình vùng đã làm tròn là `(0.52 + 1.40)/2 = 0.96`, **không** phản ánh trung bình của năm đơn. Cần giữ cặp `(sum, count)` cho đến khi gộp xong.

Với tỷ lệ phần trăm, hãy xác định miền biểu diễn: `0.25` là tỷ lệ 25% nếu quy ước số đo từ 0 đến 1. Khi tính phần trăm, nhân 100 tại **ranh giới trình bày** và xác định scale/rounding; không nhân 100 hai lần khi một nhánh đã chuyển sang phần trăm.

### 7.1. Trung bình chưa xác định khi không có dữ liệu

Nếu `count = 0`, giá trị trung bình là **không xác định**, không phải 0. `Optional<BigDecimal>` trong ví dụ thể hiện sự khác biệt này; báo cáo có thể hiện `N/A` hoặc null theo schema.

Không được tự gán 0 cho dữ liệu bị thiếu trong tử số, vì một bản ghi thiếu giá trị và một giá trị số học bằng 0 có ý nghĩa khác nhau. Tương tự, phải đếm **những bản ghi thực sự đóng góp vào tổng**.

## 8. Phân biệt tính chính xác của số với tính chính xác của dữ liệu

Một phép cộng `BigDecimal` có thể hoàn toàn chính xác nhưng kết quả nghiệp vụ vẫn sai nếu pipeline:

- Cộng **bản sao** của cùng một đơn nhiều lần.
- Join một dòng fact với nhiều dòng dimension ngoài dự kiến, làm **nhân bản số tiền**.
- Lọc đơn hủy khỏi tổng nhưng vẫn đếm nó trong mẫu số trung bình.
- Cộng các số có **đơn vị khác nhau**, ví dụ VND với USD hoặc giây với mili giây.
- Lấy **giá trị mặc định** cho số tiền null khi hợp đồng không cho phép, làm sai số đo đầu vào.
- Đổi phiên bản tỷ giá hoặc bảng tham chiếu trong khi backfill dữ liệu lịch sử.
- Cộng giá trị từ nhiều phiên bản của cùng một thực thể mà không chốt trạng thái có thẩm quyền.

Để tạo chỉ số tin cậy, cần kiểm chứng **ngữ nghĩa và ranh giới dữ liệu** trước rồi mới chọn kiểu số. Một phép tính bằng double có thể đủ đúng cho bài toán cảm biến chấp nhận sai số; một phép tính bằng BigDecimal vẫn sai nếu chọn sai tập sự kiện.

### 8.1. SQL và JSON có thể làm mất lựa chọn chính xác

Ở SQL, các cột `DECIMAL(p,s)` hoặc `NUMERIC(p,s)` thường dùng cho số thập phân có precision và scale xác định. Một số cơ sở dữ liệu có hành vi làm tròn, báo lỗi hoặc cắt khi nhập giá trị vượt precision/scale; cần kiểm tra hợp đồng của DB cụ thể. Các kiểu `FLOAT`/`REAL` thường đại diện số dấu phẩy động nhị phân, không phù hợp cho so khớp tiền ở đơn vị nhỏ nhất.

Một API JSON có thể phát token `0.10` hoặc `0.1`; khi parse qua double, cả hai có thể trở thành cùng giá trị xấp xỉ và mất thông tin scale gốc. Nếu scale/đơn vị có ý nghĩa, hãy thiết kế schema rõ ràng và parser giữ được yêu cầu biểu diễn. Khi xuất kết quả, `BigDecimal.toPlainString()` giúp tránh ký hiệu khoa học trong những giao thức cần chuỗi thập phân thông thường, nhưng hệ thống nhận vẫn cần hiểu đúng **kiểu và đơn vị**.

Nếu một hệ thống dùng số nguyên đơn vị nhỏ nhất, không nên xuất trực tiếp số `1234` rồi để khách hàng tự đoán đó là 12,34 hay 1.234 đơn vị tiền. Ghi rõ đơn vị, scale và loại tiền.

## 9. Số và thời gian: đừng biến mốc thời gian chính xác thành double không có hợp đồng

Trong chương **Số và thời gian**, vấn đề số học còn xuất hiện khi đọc thời điểm và đo thời lượng. Các trường sau mang ý nghĩa khác nhau:

| Dữ liệu | Kiểu/biểu diễn nên cân nhắc | Lưu ý |
| --- | --- | --- |
| Thời điểm có mốc UTC | `Instant` hoặc cặp giây+nano | Tránh dùng giờ địa phương không có timezone để so thời điểm tuyệt đối |
| Ngày/giờ địa phương | `LocalDateTime` + `ZoneId` nếu cần quy đổi | Múi giờ và quy tắc DST ảnh hưởng việc quy đổi |
| Độ dài thời gian | `Duration`; hoặc số nguyên millis/micros/nanos theo đơn vị | Phải công bố đơn vị và kiểm soát overflow |
| Tỷ lệ/phần trăm thời gian xử lý | `BigDecimal` từ tổng và số lượng, hoặc double có dung sai | Phải quy định làm tròn và đơn vị |
| Timestamp số nguyên | Epoch seconds/millis/micros theo hợp đồng | Nhầm đơn vị có thể làm lệch thời điểm nhiều bậc độ lớn |

Ví dụ hai chuỗi:

~~~text
2026-11-29T09:15:00+07:00
2026-11-29T02:15:00Z
~~~

biểu diễn **cùng một thời điểm**. Sử dụng `OffsetDateTime.parse(...).toInstant()` để so sánh thời điểm thay vì so chuỗi chứa offset khác nhau.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;

Instant first = OffsetDateTime
        .parse("2026-11-29T09:15:00+07:00")
        .toInstant();
Instant second = Instant.parse("2026-11-29T02:15:00Z");

System.out.println(first.equals(second)); // true

Duration elapsed = Duration.between(
        Instant.parse("2026-11-29T02:15:00Z"),
        Instant.parse("2026-11-29T02:15:00.125Z"));

System.out.println(elapsed.toMillis()); // 125
~~~

Với số đo ở độ phân giải cao, tránh chuyển mọi mốc epoch sang `double` số giây rồi trừ nếu cần giữ chính xác tới nano giây. Gần các thời điểm hiện đại, một số `double` lớn không thể phân biệt mọi bước nano giây nhỏ. Giữ `Instant`/`Duration` hoặc cặp số nguyên giây+nano và chỉ chuyển thành số có độ chính xác theo hợp đồng lúc trình bày. `Duration.toNanos()` có thể tràn `long` với khoảng thời gian rất lớn: kiểm tra phạm vi trước khi chuyển.

Trong xử lý streaming theo **event time**, việc nhận sai đơn vị timestamp (giây thay vì mili giây) hoặc làm tròn sai ranh giới cửa sổ sẽ đặt sự kiện vào cửa sổ khác. Đây là lỗi hợp đồng dữ liệu, không thể giải quyết bằng cách tăng dung sai so sánh double.

## 10. Batch, streaming và phân tán: số học dưới retry và song song

### 10.1. Batch: đảm bảo cùng dữ liệu và cùng quy tắc tính

Trong batch, cùng snapshot nguồn có thể được chia thành nhiều phần và xử lý theo thứ tự khác nhau. Nếu cần tái lập chính xác số tiền, nên:

1. Chuẩn hóa đơn vị, kiểu số và scale trước khi tính.
2. Lọc và khử trùng theo cùng phiên bản quy tắc.
3. Cộng các giá trị thập phân chính xác hoặc đơn vị nguyên, giữ tổng/số lượng.
4. Chia và làm tròn tại cùng ranh giới trong hợp đồng.
5. Lưu `sourceSnapshot`, `calculationVersion`, `roundingMode` và thông tin đơn vị.

Với double, kết quả phân tán có thể khác một vài bit do thứ tự cộng, dù cùng tập giá trị. Nếu nghiệp vụ cho phép sai số, phải định nghĩa quy tắc kiểm chứng dung sai thay vì dùng `==` với kết quả của một lịch thực thi cụ thể.

### 10.2. Streaming: tổng, cập nhật, sửa và xóa

Một sự kiện giao dịch có thể đến nhiều lần do retry. Dùng `BigDecimal` không tự chống **cộng trùng**: nhận hai lần một đơn giá `0.10` sẽ tạo `0.20` nếu mỗi lần đều cộng. Cần khóa sự kiện, phiên bản hoặc quy tắc upsert và checkpoint nhất quán.

Nếu một đơn đã đóng góp `120.00` nay được đính chính thành `125.00`, không được cộng thêm `125.00` vào tổng trạng thái hiện hành. Phải rút lại giá trị cũ rồi áp giá trị mới:

\[
S_{\text{new}} = S_{\text{old}} - 120.00 + 125.00
\]

Nếu đơn chuyển khu vực, phải trừ khỏi nhóm cũ và cộng vào nhóm mới. Khi có cửa sổ event time, watermark và chính sách late event quyết định kết quả có thể điều chỉnh sau công bố hay không. Các phép trừ/cộng nên theo kiểu số và quy tắc chính xác đã chốt; nếu lần xử lý sau dùng precision/rounding khác, kết quả có thể lệch.

### 10.3. Phân tán: gộp các tổng con

Với các tập dữ liệu **không chồng lặp**, trạng thái tổng hợp `(sum, count)` có thể gộp bằng cách cộng từng thành phần:

\[
(S_1,N_1)\oplus(S_2,N_2)=(S_1+S_2,N_1+N_2)
\]

Khi cộng `BigDecimal` không làm tròn giữa các bước, kết quả **giá trị số học** của tổng không phụ thuộc thứ tự gộp. Tuy vậy, các kết quả có thể khác **biểu diễn scale** nếu nguồn/luật scale không đồng nhất, nên cần chuẩn hóa output schema nếu yêu cầu so JSON/byte giống nhau.

Với `double`, thứ tự gộp có thể làm đổi bit cuối, thậm chí sai số lớn khi các số gần triệt tiêu. Có thể dùng:

- Cộng có bù sai số như **Kahan/Neumaier summation** trên từng tập dữ liệu; cần đánh giá ảnh hưởng của bước merge các tổng con.
- Cây gộp cố định, thứ tự có tính xác định hoặc thuật toán tổng hợp ổn định.
- Dung sai so sánh kết quả phù hợp bản chất dữ liệu đo lường.
- Kiểu số thập phân/nguyên chính xác nếu miền dữ liệu đòi khớp tuyệt đối.

**Backpressure** và checkpoint giữ vai trò khác kiểu số: khi downstream chậm, điều tiết tốc độ để không làm mất dữ liệu; khi lỗi, phục hồi **cả vị trí đọc và trạng thái tổng hợp** nhất quán. Không cho rằng một tổng tính bằng `BigDecimal` an toàn nếu cùng bản ghi bị xử lý lặp hai lần.

## 11. Kiểm thử và đối soát

### 11.1. Ma trận kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| `double` cộng `0.1 + 0.2` | Nhận biết có thể là `0.30000000000000004` |
| `BigDecimal("0.1") + BigDecimal("0.2")` | Giá trị thập phân đúng bằng `0.3` |
| `new BigDecimal(0.1)` | Hiển thị biểu diễn của xấp xỉ nhị phân, không phải token gốc |
| `BigDecimal.valueOf(0.1)` | Có thể cho chuỗi `0.1` nhưng không khôi phục dữ liệu đã mất qua phép tính double |
| `12.30` so với `12.300` | `compareTo == 0`, `equals == false` |
| Chia `1 / 3` | Yêu cầu scale hoặc MathContext/rounding, không được giả định kết quả hữu hạn |
| Giá trị `1.005` | HALF_UP và HALF_EVEN có thể cho kết quả khác |
| Làm tròn 3 dòng `0.015` | Phân biệt làm tròn từng dòng với làm tròn một lần trên tổng |
| Tổng tiền theo vùng | HCM `1.55`, HN `2.80`, toàn bộ `4.35` |
| Trung bình từ sum/count | HCM `0.52`, HN `1.40`, toàn bộ `0.87` |
| Nhóm không có dữ liệu | Trung bình không xác định, không tự ghi 0 |
| Null/sai kiểu/NaN/infinity | Xử lý theo hợp đồng trước khi cộng |
| Thứ tự cộng thay đổi | Tổng decimal chính xác giữ giá trị; kết quả double có thể khác |
| Dữ liệu trùng hoặc join phình dòng | Phát hiện bằng số dòng/khóa và đối soát tổng |
| Một bản ghi sửa tiền trong stream | Rút đóng góp cũ, áp mới; không cộng thêm bản sửa như đơn mới |
| Retry hoặc rebalance | Không nhân đôi kết quả và trạng thái checkpoint |
| Timestamp offset khác cùng instant | So được bằng cùng `Instant` |
| Giây/mili giây trong epoch | Phải có đơn vị, không tự đoán từ độ dài số |

### 11.2. Các bất biến đáng kiểm tra

1. Với dữ liệu tiền đã chuẩn hóa và không trùng, **tổng toàn bộ bằng tổng các nhóm** theo cùng đơn vị và cùng tập điều kiện.
2. Đầu vào số `0` hợp lệ đóng góp vào **số lượng** dù tổng không tăng; null/missing không tự trở thành 0.
3. Sau một lần chuẩn hóa theo cùng contract version, giá trị tiền có scale đã chốt; lặp lại không làm thay đổi giá trị.
4. Chia để tính trung bình chỉ khi mẫu số dương; làm tròn theo đúng chế độ và ranh giới đã phê duyệt.
5. Không xuất `NaN`/infinity thành giá trị KPI hợp lệ nếu schema chỉ cho số hữu hạn.
6. Nếu chạy lại cùng snapshot với phép cộng decimal chính xác và quy tắc nhất quán, kết quả giá trị số học tương đương dù đổi số partition.
7. Nếu có điều chỉnh hoặc hủy, tổng mới bằng tổng cũ **trừ đóng góp cũ cộng đóng góp mới**; việc xử lý lại cùng event không làm tăng tổng thêm một lần.
8. Với dữ liệu thời gian, mọi phép đo phải quy đổi cùng đơn vị và thời điểm; không đánh đồng epoch seconds với milliseconds.

### 11.3. Kiểm thử Java minh họa

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

// Các câu lệnh này đặt trong phương thức test hoặc môi trường JShell.
if (new BigDecimal("0.1").add(new BigDecimal("0.2"))
        .compareTo(new BigDecimal("0.3")) != 0) {
    throw new AssertionError("Exact decimal sum mismatch");
}
if (new BigDecimal("12.30")
        .compareTo(new BigDecimal("12.300")) != 0) {
    throw new AssertionError("Numeric equality mismatch");
}
if (new BigDecimal("12.30")
        .equals(new BigDecimal("12.300"))) {
    throw new AssertionError("Scale distinction lost");
}

BigDecimal up = new BigDecimal("1.005")
        .setScale(2, RoundingMode.HALF_UP);
BigDecimal even = new BigDecimal("1.005")
        .setScale(2, RoundingMode.HALF_EVEN);
if (!up.equals(new BigDecimal("1.01"))
        || !even.equals(new BigDecimal("1.00"))) {
    throw new AssertionError("Wrong rounding contract");
}
~~~

Trong dự án thực, nên dùng JUnit, kiểm thử với dữ liệu từ parser JSON/DB thực, thêm ca overflow, giá trị âm, nhiều scale, phân vùng song song, late event và retry. Đoạn trên làm rõ các thuộc tính cần kiểm chứng, không thay thế kiểm tra học thuật hoặc kiểm thử tích hợp của toàn bộ hệ thống.

## 12. Bài tập thực hành và đáp án

Một pipeline nhận ba giao dịch hợp lệ có `amount` ở dạng **chuỗi thập phân**, lần lượt:

~~~text
"0.10", "0.20", "0.30"
~~~

Quy tắc nghiệp vụ: số tiền có tối đa 2 chữ số thập phân, không âm, không có bản sao, và cần tính tổng và trung bình theo ba giao dịch.

**Câu hỏi 1.** Có nên parse các chuỗi này sang `double` rồi cộng trước khi lưu báo cáo đối soát không?  
**Đáp án:** Không nên khi cần khớp chính xác. Parse trực tiếp sang `BigDecimal` hoặc số nguyên đơn vị nhỏ nhất. Nếu dùng double, có thể có xấp xỉ nhị phân không phù hợp với so sánh giá trị tiền tuyệt đối.

**Câu hỏi 2.** Tổng và trung bình chính xác là bao nhiêu?  
**Đáp án:** Tổng `0.60`; số lượng 3; trung bình `0.20`. Giữ `(sum=0.60,count=3)` làm trạng thái, không chỉ giữ trung bình.

**Câu hỏi 3.** Nếu lần xử lý đầu đã ghi giao dịch `"0.20"` và lần sau nhận lại sự kiện đó do retry, tổng phải là bao nhiêu?  
**Đáp án:** Vẫn `0.60` nếu hợp đồng mỗi giao dịch chỉ tính một lần. Cần dedup hoặc sink/state idempotent; dùng `BigDecimal` không tự tránh cộng trùng.

**Câu hỏi 4.** Ba phép tính thuế trung gian đều cho `0.015`, yêu cầu làm tròn theo từng dòng `HALF_UP` đến hai chữ số: tổng thuế là bao nhiêu?  
**Đáp án:** `0.06`. Nếu chính sách thay thành làm tròn **sau khi cộng**, tổng sẽ là `0.05`. Khác biệt là do **vị trí làm tròn**, không phải lỗi BigDecimal.

**Câu hỏi 5.** Khi một nhóm không có giao dịch, có được lấy trung bình bằng 0 không?  
**Đáp án:** Không mặc nhiên. `sum = 0, count = 0` nhưng trung bình không xác định; cần hiển thị null/N/A theo contract.

**Câu hỏi 6.** Nếu muốn tính chênh lệch giữa hai thời điểm có offset khác nhau, có nên lấy hai chuỗi ngày/giờ hoặc hai epoch double rồi trừ trực tiếp không?  
**Đáp án:** Nên parse về `Instant`, dùng `Duration`, xác định rõ đơn vị và yêu cầu độ phân giải. Tránh coi giờ địa phương hoặc timestamp thập phân gần đúng là định danh thời điểm chính xác.

Khi xử lý **số và thời gian**, hãy chọn kiểu số dựa trên **ngữ nghĩa và độ chính xác cần cam kết**: thập phân hữu hạn cần đối soát có thể dùng `BigDecimal`, số tiền ở đơn vị nhỏ nhất có thể dùng số nguyên, còn đo lường cho phép sai số có thể dùng `double` với thuật toán và dung sai phù hợp. Chốt thêm quy tắc parse, scale, làm tròn, đơn vị, tập dữ liệu được tổng hợp và cách xử lý retry. Khi những điều này được kiểm chứng, các bước nhóm, join, tổng hợp và xử lý batch/streaming/phân tán mới có thể cho kết quả đáng tin cậy.
