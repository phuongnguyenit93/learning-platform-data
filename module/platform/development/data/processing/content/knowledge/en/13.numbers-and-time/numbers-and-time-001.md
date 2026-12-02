# Chọn kiểu số theo miền giá trị và độ chính xác

## 1. Vì sao chọn kiểu số là một quyết định của hợp đồng dữ liệu?

Trong module **DATA_PROCESSING**, dữ liệu đi qua các bước đọc, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc hệ thống batch/streaming phân tán. Mỗi bước đều có thể làm thay đổi **miền giá trị** hoặc **độ chính xác** cần thiết: một trường `quantity` nhỏ khi đọc có thể trở thành tổng số lượng rất lớn; `unitPrice` có hai chữ số thập phân có thể phải nhân số lượng, áp dụng tỷ lệ giảm giá và cộng hàng triệu dòng; timestamp có thể bắt đầu ở đơn vị millisecond nhưng đầu vào khác lại dùng microsecond.

Nếu chọn kiểu không phù hợp, chương trình có thể **biên dịch và chạy bình thường nhưng tạo số liệu sai**:

- `int` hoặc `long` tràn số khi cộng/tích vượt giới hạn.
- `double` không biểu diễn chính xác nhiều số thập phân như `0.1`, khiến so sánh và tổng tiền bị sai lệch.
- Ép `BigDecimal` về `double` làm mất độ chính xác dù giá trị ban đầu rất chính xác.
- Giá trị tiền được ghi bằng cent nhưng bị hiểu là đơn vị tiền chính.
- Epoch seconds bị đọc nhầm thành epoch milliseconds hoặc timestamp bị biến đổi theo timezone không đúng.
- Quy tắc làm tròn ở cấp dòng khác với làm tròn ở cấp tổng, khiến báo cáo không thể đối soát.
- Khóa nhóm `BigDecimal("1.0")` và `BigDecimal("1.00")` có thể tách thành hai nhóm nếu dùng `equals/hashCode` trực tiếp.

**Mục tiêu của bài học** là chọn kiểu dựa trên *ý nghĩa nghiệp vụ, miền giá trị, yêu cầu độ chính xác, phép toán và tổng số bản ghi sẽ xử lý* — không chỉ dựa vào giá trị nhỏ nhất/lớn nhất ở mẫu đầu vào.

Sau bài học, người học có thể:

1. Phân biệt số nguyên, số dấu phẩy động nhị phân và số thập phân chính xác trong Java.
2. Tính miền giá trị cần thiết cho trường đơn lẻ và các phép cộng/nhân/aggregate.
3. Dùng `Math.addExact`, `Math.multiplyExact`, `BigInteger` và `BigDecimal` để kiểm soát tràn số.
4. Thiết kế quy tắc `scale`, `precision`, `RoundingMode` và so sánh số theo hợp đồng.
5. Chuyển đổi dữ liệu từ CSV/JSON/JDBC mà không vô tình đánh mất thông tin.
6. Chọn cách lưu thời gian và thời lượng với `Instant`, `Duration`, `LocalDate` cùng đơn vị epoch đúng.
7. Tổng hợp theo Stream API, batch và streaming với kiểm thử số học, versioning và đối soát.

## 2. Bốn câu hỏi trước khi chọn kiểu số

Một trường `amount` hoặc `count` không được định nghĩa đầy đủ chỉ bằng tên.

| Câu hỏi | Ví dụ câu trả lời | Tác động |
| --- | --- | --- |
| **Giá trị thuộc miền nào?** | `quantity` là số nguyên dương 1–1.000.000 | Có thể dùng `int` cho từng dòng |
| **Cần chính xác tới mức nào?** | Tiền USD chính xác đến 0,01 USD | Dùng decimal hoặc số cent nguyên |
| **Sẽ thực hiện phép toán gì?** | Nhân giá với số lượng và cộng hàng triệu dòng | Kiểu kết quả có thể cần lớn/chính xác hơn kiểu nguồn |
| **Ý nghĩa của đơn vị và thời gian là gì?** | Giá là USD, timestamp là epoch millis UTC | Cần ghi đơn vị, không chỉ kiểu Java |

Một lựa chọn tốt phải thỏa **cả bốn** câu hỏi. Nếu một trường luôn là số nguyên nhưng tổng có thể rất lớn, vẫn có thể dùng `int` cho trường nguồn và `long` hoặc `BigInteger` cho bộ tích lũy.

### 2.1. Hợp đồng trường số nên có gì?

Ví dụ cho trường `unitPrice`:

~~~text
Tên: unitPrice
Ý nghĩa: đơn giá của một sản phẩm, chưa gồm thuế/phí
Kiểu nghiệp vụ: decimal chính xác
Miền: 0.00 .. 99999999.99
Currency: USD (ví dụ chỉ hỗ trợ USD)
Scale: 2; dữ liệu có nhiều hơn 2 chữ số có ý nghĩa -> lỗi
Cách ghi nguồn: chuỗi thập phân, không dùng floating point trung gian
Null: không chấp nhận
Rounding: không làm tròn khi parse; thao tác tính thuế có quy tắc riêng
~~~

Với `quantity`, cần xác nhận có cho phép 0, số âm, hàng trả lại, hay chỉ là số lượng đặt mua nguyên dương. Với `temperature`, cần nêu đơn vị °C, phạm vi chấp nhận, sai số thiết bị và việc có chấp nhận `NaN` hay không.

**Null không mặc nhiên bằng 0.** Một trường tiền bị thiếu có nghĩa “chưa biết” hoặc lỗi nguồn; tự thay bằng `0` có thể khiến dữ liệu sai đi vào báo cáo mà không bị phát hiện.

## 3. Các kiểu số trong Java: lựa chọn ban đầu

| Kiểu | Miền/độ chính xác | Trường hợp thường dùng | Rủi ro |
| --- | --- | --- | --- |
| `byte` | Số nguyên có dấu 8 bit: −128 đến 127 | Giao thức nhị phân, byte dữ liệu, cờ nhỏ | Dễ tràn; không phải “byte không dấu” |
| `short` | Số nguyên có dấu 16 bit: −32.768 đến 32.767 | Giao thức cũ, dữ liệu nhỏ có cam kết | Khó mở rộng, ít phù hợp tổng hợp |
| `int` | Số nguyên có dấu 32 bit: −2³¹ đến 2³¹−1 | Số lượng từng dòng, chỉ số trong phạm vi cho phép | Cộng/nhân có thể vượt 2.147.483.647 |
| `long` | Số nguyên có dấu 64 bit: −2⁶³ đến 2⁶³−1 | Bộ đếm lớn, cent nguyên, timestamp epoch đã nêu đơn vị | Vẫn có giới hạn và có thể overflow |
| `BigInteger` | Số nguyên độ dài tùy ý theo bộ nhớ/giới hạn thực thi | Số đếm cực lớn, ID số nguyên rất lớn, tích nguyên | Tốn CPU/RAM; phải giới hạn input |
| `float` | IEEE 754 binary32, khoảng 6–7 chữ số thập phân có ý nghĩa hữu ích | Phép đo chấp nhận sai số và tối ưu bộ nhớ | Sai số nhị phân, `NaN`, infinity |
| `double` | IEEE 754 binary64, khoảng 15–16 chữ số thập phân có ý nghĩa hữu ích | Phép đo, phân tích thống kê chấp nhận sai số | Không chính xác tuyệt đối với decimal, phép cộng phụ thuộc thứ tự |
| `BigDecimal` | Decimal có `unscaledValue × 10^{-scale}` và precision tùy biểu diễn | Giá, tiền, tỷ lệ cần chính xác theo quy tắc decimal | Cần chính sách scale/rounding, tốn chi phí hơn primitive |

Trong Java, kiểu nguyên `int` và `long` có dấu. Một số API hỗ trợ thao tác unsigned trên bit pattern nhưng không biến kiểu `long` thành một giá trị nguyên không dấu thông dụng cho toàn bộ phép toán nghiệp vụ.

### 3.1. Quy tắc chọn nhanh

~~~mermaid
flowchart TD
    A["Xác định miền và đơn vị"] --> B{"Có phần thập phân?"}
    B -->|Không| C{"Vừa int kể cả khi tính toán?"}
    C -->|Có| D["int; tổng lớn dùng long khi cần"]
    C -->|Không| E{"Vừa long kể cả khi tổng/nhân?"}
    E -->|Có| F["long + kiểm tra overflow"]
    E -->|Không| G["BigInteger / thiết kế chia lô"]
    B -->|Có| H{"Cần decimal chính xác?"}
    H -->|Có| I["BigDecimal hoặc đơn vị nhỏ nhất bằng long"]
    H -->|Không| J["double/float + sai số/độ ổn định được công bố"]
    I --> K["Định nghĩa scale, rounding, currency"]
    J --> L["Kiểm tra NaN, infinity, sai số"]
~~~

Cây quyết định là hướng dẫn kỹ thuật, không phải thay thế hợp đồng. Một phép đo nhiệt độ có thể lưu ở **số nguyên milli-degree** nếu thiết bị và API đã cam kết đơn vị và ngưỡng đo; ngược lại một phép tính mô phỏng có thể dùng `double` khi sai số được chấp nhận.

## 4. Miền giá trị của trường khác miền giá trị của phép toán

Kiểu phù hợp cho giá trị đầu vào chưa chắc phù hợp cho kết quả biến đổi hoặc tổng hợp.

### 4.1. Cộng và nhân có thể tràn trước khi gán vào kiểu lớn

~~~java
int a = 1_500_000_000;
int b = 1_000_000_000;

long wrong = a + b;          // Phép cộng diễn ra ở int rồi mới gán long.
long correct = (long) a + b; // 2_500_000_000L
~~~

Trong Java, `int + int` cho kết quả kiểu `int`. Khi tràn, kết quả kiểu nguyên thông thường **wrap** theo bề rộng bit; không tự ném ngoại lệ.

Tương tự:

~~~java
int quantity = 100_000;
int unitPriceCents = 100_000;

long wrong = quantity * unitPriceCents;          // Nhân int trước khi gán.
long correct = (long) quantity * unitPriceCents; // 10_000_000_000L
~~~

### 4.2. Kiểm tra overflow một cách chủ động

~~~java
public class ExactArithmeticExample {
    public static void main(String[] args) {
        try {
            int count = Math.addExact(
                Integer.MAX_VALUE, 1
            );
            System.out.println(count);
        } catch (ArithmeticException ex) {
            System.out.println("COUNT_OVERFLOW");
        }

        long subtotalCents = Math.multiplyExact(
            100_000L, 100_000L
        );
        System.out.println(subtotalCents); // 10000000000

        long totalCents = Math.addExact(
            subtotalCents, 250L
        );
        System.out.println(totalCents); // 10000000250
    }
}
~~~

`Math.addExact`, `subtractExact`, `multiplyExact`, `toIntExact` và các phép toán exact tương ứng giúp biến lỗi tràn thành ngoại lệ cần xử lý. `LongStream.sum()` hoặc phép `+` trên `long` thông thường **không tự bảo đảm phát hiện overflow**.

Nếu nghiệp vụ cho phép giá trị vượt `long`, hãy chọn `BigInteger` hoặc `BigDecimal` theo việc có phần thập phân hay không:

~~~java
import java.math.BigInteger;

BigInteger total = new BigInteger("9223372036854775807")
    .add(BigInteger.ONE);

System.out.println(total); // 9223372036854775808
~~~

**Không đổi sang `double` chỉ vì số nguyên quá lớn.** `double` không biểu diễn chính xác mọi số nguyên lớn; mọi số nguyên có trị tuyệt đối không quá \(2^{53}\) có thể biểu diễn chính xác, nhưng các số nguyên lớn hơn mức này không đều có biểu diễn chính xác.

### 4.3. Tính giới hạn theo số bản ghi

Nếu một dòng có `quantity <= 1_000_000` và một batch tối đa 100 triệu dòng, tổng quantity có thể lên tới:

\[
10^6 \times 10^8 = 10^{14},
\]

vượt `int` nhưng còn trong `long`. Nếu không có giới hạn số dòng hoặc dữ liệu có thể được cộng dồn nhiều năm, phải dự phòng cho **miền của tổng tích lũy**, hoặc dùng bigint với giới hạn tài nguyên.

Khi tăng độ rộng kiểu ở đầu vào, cần cập nhật đồng thời **serializer, database column, schema contract, comparator và consumer**, không chỉ đổi chữ `int` thành `long` trong mã Java.

## 5. Vì sao float và double không phù hợp để tính tiền chính xác?

`float` và `double` dùng biểu diễn nhị phân. Nhiều phân số thập phân không thể biểu diễn chính xác bằng số bit hữu hạn.

~~~java
public class FloatingPointExample {
    public static void main(String[] args) {
        double result = 0.1 + 0.2;
        System.out.println(result);        // Thường in 0.30000000000000004
        System.out.println(result == 0.3); // false

        System.out.println(Double.isFinite(result)); // true
        System.out.println(Double.isNaN(Double.NaN)); // true
        System.out.println(Double.isInfinite(
            Double.POSITIVE_INFINITY)); // true
    }
}
~~~

Điều này không có nghĩa `double` luôn xấu. Nó phù hợp khi dữ liệu là **phép đo có sai số**, tính toán khoa học, mô hình hoặc phân tích thống kê đã có quy tắc dung sai và kiểm thử ổn định số.

### 5.1. Các giá trị đặc biệt

Các giá trị floating point có thể gồm:

- `NaN`: kết quả không phải một số theo ngữ nghĩa floating point.
- `+Infinity`, `-Infinity`: giá trị vô cực.
- `+0.0` và `-0.0`: có thể so bằng nhau với `==`, nhưng bit và một số phép toán liên quan khác nhau.
- Subnormal numbers: giá trị rất nhỏ với độ chính xác hiệu dụng giảm.

Ví dụ:

~~~java
double x = Double.parseDouble("NaN");

if (!Double.isFinite(x)) {
    throw new IllegalArgumentException("Non-finite metric");
}
~~~

Không đưa `NaN` hoặc infinity vào dashboard, grouping key hay aggregate một cách mặc định. `Double.NaN == Double.NaN` là `false` theo toán tử `==`, trong khi các lớp wrapper và comparator có quy tắc riêng; điều này có thể gây kết quả không ngờ trong `HashMap`, `TreeMap`, `sorted` hoặc `max`.

### 5.2. Sai số và tính kết hợp

Về số học thực:

\[
(a+b)+c=a+(b+c).
\]

Với floating point có làm tròn, **hai biểu thức trên có thể cho kết quả khác nhau**. Ví dụ với `double`:

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

Trong xử lý song song/phân tán, dữ liệu được gom theo thứ tự khác nhau có thể dẫn đến sai số khác nhau. Một số phép tổng floating point sử dụng kỹ thuật bù sai số, nhưng **không biến kết quả thành số thập phân chính xác tuyệt đối** hoặc bảo đảm tính bất biến với mọi thứ tự tính.

Nếu yêu cầu kết quả khoa học chấp nhận sai số, cần ghi rõ dung sai tuyệt đối/tương đối, số chữ số có ý nghĩa và quy tắc tái lập. Nếu yêu cầu doanh thu chính xác đến cent, ưu tiên `BigDecimal` hoặc số cent nguyên.

## 6. BigDecimal: biểu diễn số thập phân và quy tắc scale

`BigDecimal` lưu một số thập phân bằng **hệ số nguyên không scale** và `scale`. Với `12.50`, có thể hình dung:

\[
12.50 = 1250 \times 10^{-2}.
\]

`precision` là số chữ số có ý nghĩa trong hệ số decimal; `scale` mô tả số chữ số bên phải dấu thập phân (có thể âm). Chúng **không đồng nghĩa**.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class DecimalBasics {
    public static void main(String[] args) {
        BigDecimal amount = new BigDecimal("12.50");

        System.out.println(amount.scale());     // 2
        System.out.println(amount.precision()); // 4

        BigDecimal a = new BigDecimal("1.0");
        BigDecimal b = new BigDecimal("1.00");

        System.out.println(a.equals(b));             // false
        System.out.println(a.compareTo(b) == 0);     // true

        BigDecimal rounded = new BigDecimal("1.235")
            .setScale(2, RoundingMode.HALF_UP);
        System.out.println(rounded); // 1.24
    }
}
~~~

### 6.1. Tạo BigDecimal từ chuỗi chính xác

**Nên:**

~~~java
BigDecimal price = new BigDecimal("19.90");
BigDecimal quantity = BigDecimal.valueOf(3);
BigDecimal subtotal = price.multiply(quantity); // 59.70
~~~

**Tránh khi muốn đúng decimal gốc:**

~~~java
BigDecimal inexact = new BigDecimal(0.1);
// Giá trị thể hiện chính xác phép xấp xỉ nhị phân của double 0.1.
~~~

`BigDecimal.valueOf(0.1)` thường cho `0.1` vì dùng biểu diễn thập phân của `Double.toString`, nhưng **không phục hồi dữ liệu thập phân gốc** nếu đã mất độ chính xác ở một bước `double` trước đó. Phương án an toàn là parse **trực tiếp từ chuỗi token decimal** hoặc từ kiểu decimal chính xác do thư viện nguồn hỗ trợ.

### 6.2. equals khác compareTo: tác động đến grouping và dedup

~~~java
import java.math.BigDecimal;
import java.util.HashSet;
import java.util.Set;

Set<BigDecimal> values = new HashSet<>();
values.add(new BigDecimal("1.0"));
values.add(new BigDecimal("1.00"));

System.out.println(values.size()); // 2
~~~

Hai phần tử có giá trị số học bằng nhau nhưng khác scale. Vì `HashSet` dùng `equals/hashCode`, chúng là hai phần tử khác nhau. `Collectors.groupingBy(p -> p.amount())` cũng có thể tạo hai group khác nhau vì lý do tương tự.

Nếu hợp đồng yêu cầu xem `1.0` và `1.00` là cùng giá trị tiền, hãy chuẩn hóa scale trước khi tạo khóa, ví dụ `setScale(2, RoundingMode.UNNECESSARY)` khi giá trị có thể biểu diễn với hai chữ số mà **không cần làm tròn**.

Không dùng `stripTrailingZeros()` cho mọi dữ liệu mà không xét hậu quả: phương thức có thể trả `scale` âm (chẳng hạn biểu diễn dạng lũy thừa), ảnh hưởng serialization và equality nếu xử lý không nhất quán. **Quy tắc canonicalization phải được công bố theo từng trường.**

### 6.3. Phân biệt chính sách nhận dữ liệu và làm tròn

Giả sử hệ thống chấp nhận tiền với hai chữ số thập phân:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal exactCents(String text) {
    BigDecimal value = new BigDecimal(text);
    return value.setScale(2, RoundingMode.UNNECESSARY);
}
~~~

Hàm này chấp nhận `"12.5"` và đưa về `12.50`; nó cũng chấp nhận `"12.500"` vì giá trị có thể biểu diễn với scale 2 mà không làm tròn. Nhưng nó **từ chối** `"12.501"` vì sẽ cần loại bỏ thông tin số học.

Nếu hợp đồng nguồn yêu cầu **cú pháp đúng hai chữ số** (không phải giá trị biểu diễn được với hai chữ số), hãy kiểm tra cú pháp trước khi parse. Đó là hai chính sách khác nhau.

### 6.4. RoundingMode và thời điểm làm tròn

| Mode | Ý nghĩa ngắn | Khi dùng |
| --- | --- | --- |
| `UNNECESSARY` | Không cho phép mất chữ số có ý nghĩa | Validate dữ liệu cần exact |
| `HALF_UP` | Khi đúng giữa, làm tròn xa 0 | Một số quy tắc tài chính/hiển thị cụ thể |
| `HALF_EVEN` | Khi đúng giữa, chọn chữ số cuối chẵn | Giảm độ lệch khi làm tròn lặp lại trong các bối cảnh phù hợp |
| `DOWN` | Cắt phần thừa về 0 | Chỉ dùng khi hợp đồng quy định |
| `UP` | Làm tròn xa 0 khi có phần lẻ | Chỉ dùng khi hợp đồng quy định |
| `FLOOR` / `CEILING` | Hướng về −∞ / +∞ | Chú ý khác nhau với giá trị âm |

Lựa chọn mode không đủ; **làm tròn lúc nào** cũng quan trọng:

- Làm tròn tiền của **từng dòng hóa đơn** rồi cộng.
- Cộng các giá trị độ chính xác cao rồi làm tròn **một lần ở tổng hóa đơn**.
- Tính thuế trên từng nhóm mặt hàng hoặc trên tổng đơn.

Các quy tắc này có thể cho kết quả khác nhau. Không thay đổi thời điểm rounding chỉ để tối ưu pipeline nếu chưa đối soát với hợp đồng nghiệp vụ.

### 6.5. Division và MathContext

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal avg = new BigDecimal("10.00")
    .divide(BigDecimal.valueOf(3), 2, RoundingMode.HALF_UP);

System.out.println(avg); // 3.33
~~~

`BigDecimal.divide(divisor)` không có rounding có thể ném `ArithmeticException` khi thương có biểu diễn decimal vô hạn như `1/3`. Vì vậy cần scale và `RoundingMode`, hoặc `MathContext` với precision đã được công bố.

`MathContext.DECIMAL128` cung cấp precision decimal 34 chữ số theo context, nhưng **không tự là chính sách tiền tệ đúng cho mọi doanh nghiệp**. BigDecimal mặc định có thể tính với precision không giới hạn trong phạm vi tài nguyên; phép chia không kết thúc vẫn cần một quy tắc cụ thể.

## 7. Số nguyên đơn vị nhỏ nhất hay BigDecimal cho tiền?

Hai cách biểu diễn phổ biến đều có thể chính xác **nếu hợp đồng được giữ đúng**.

### 7.1. Long lưu cents

Nếu tiền chỉ có hai chữ số decimal và miền tổng không vượt `long`, có thể dùng `long amountCents`:

~~~java
long unitPriceCents = 1_990L;
long quantity = 3L;
long subtotalCents =
    Math.multiplyExact(unitPriceCents, quantity);

System.out.println(subtotalCents); // 5970 (cent)
~~~

Ưu điểm: phép cộng/nhân nguyên, dữ liệu gọn và dễ dùng với máy tính. Nhược điểm: mọi nơi phải biết đơn vị cent; số lượng currency có đơn vị nhỏ nhất khác nhau; tính tỷ lệ, thuế hoặc chuyển đổi tiền tệ có thể đòi decimal và làm tròn.

Không chọn `long cents` một cách máy móc cho mọi loại tiền; có currency không dùng 2 chữ số phần thập phân, và một số nghiệp vụ lưu số thập phân ở độ chính xác khác đơn vị tiền mặt.

### 7.2. BigDecimal kèm currency

Một mô hình rõ nghĩa có thể dùng `record Money(String currency, BigDecimal amount)`. Phép cộng chỉ được thực hiện khi currency khớp; nếu không, cần tỷ giá chuyển đổi có thời điểm hiệu lực, nguồn tỷ giá và quy tắc làm tròn.

~~~java
import java.math.BigDecimal;
import java.util.Objects;

record Money(String currency, BigDecimal amount) {
    Money {
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(amount, "amount");
    }

    Money add(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(currency, amount.add(other.amount()));
    }
}
~~~

Ví dụ này chỉ minh họa kiểm tra currency, **chưa** áp dụng chính sách scale và validity. Với pipeline doanh thu, nên nhóm theo `(customerId, currency)`, không tạo `Map<customerId, BigDecimal>` nếu đầu vào có cả USD và EUR.

## 8. Parse, validate và chuyển đổi kiểu từ nguồn dữ liệu

Một nguồn CSV có thể chứa chuỗi `"12.50"`; JSON chứa token số `12.50`; JDBC có cột `DECIMAL(18,2)`. Điều quan trọng là **không vô tình đi qua kiểu trung gian mất chính xác**.

| Nguồn | Cách đọc nên cân nhắc | Điều cần kiểm tra |
| --- | --- | --- |
| CSV / TSV | Parse chuỗi decimal thành `BigDecimal` | Dấu phân cách, encoding, ký hiệu âm, độ dài, locale của nguồn |
| JSON | Cấu hình parser giữ decimal dưới dạng `BigDecimal` hoặc đọc token decimal nguyên văn | Không ép token vào `double` trước khi validate |
| JDBC `DECIMAL` / `NUMERIC` | `ResultSet.getBigDecimal(...)` | Precision, scale, null và giới hạn của cột |
| JDBC `BIGINT` | `ResultSet.getLong(...)` và `wasNull()` nếu nullable | `getLong` trả 0 cho SQL NULL nếu không kiểm tra `wasNull()` |
| Message broker | Giải mã theo schema version và numeric logical type | Đơn vị cent/major unit, schema compatibility |
| Dịch vụ bên ngoài | Contract JSON/OpenAPI/Avro/Protobuf | Có hỗ trợ decimal thật hay đang truyền double/float |

Ví dụ khi đọc JDBC:

~~~java
import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;

static BigDecimal readRequiredAmount(ResultSet rs)
        throws SQLException {
    BigDecimal amount = rs.getBigDecimal("amount");
    if (amount == null) {
        throw new IllegalArgumentException("Missing amount");
    }
    return amount;
}
~~~

**Không nên đặt tên kiểu là “NUMBER” rồi tự đoán đơn vị.** Hợp đồng cần ghi là cents nguyên, USD decimal, tỷ lệ phần trăm theo `0..100` hay tỷ lệ theo `0..1`. Ví dụ `discountRate=15` có thể có nghĩa 15% hoặc 15 lần, tùy hợp đồng; sai đơn vị gây sai số lớn hơn bất kỳ lỗi làm tròn nào.

### 8.1. Nhập liệu có quá nhiều chữ số hoặc số mũ quá lớn

`BigDecimal` hỗ trợ giá trị decimal độ chính xác lớn; điều này không có nghĩa mọi chuỗi đầu vào đều an toàn để parse và xử lý không giới hạn. Một giá trị như `1e1000000` hoặc chuỗi hàng triệu chữ số có thể làm tiêu tốn tài nguyên khi format, nhân, chia hoặc lưu.

Cần giới hạn:

- Độ dài token/chuỗi trước khi parse.
- Precision, scale và exponent cho phép theo schema.
- Giá trị tối thiểu/tối đa và số lượng phép toán tích lũy.
- Kích thước batch, timeout và bộ nhớ của producer/consumer.
- Chỉ số `invalid_numeric_count`, `overflow_count`, `precision_rejected_count`.

Lỗi parse nên đi vào nhánh `REJECTED/QUARANTINE` theo chính sách dữ liệu; lỗi quá tải hạ tầng cần được phân biệt để có cơ chế retry, backpressure hoặc dừng phù hợp.

## 9. Ví dụ Java 17: từ trường nguồn đến tổng hợp có độ chính xác

Bài toán: nguồn gửi **`unitPrice` dạng chuỗi decimal**, **`quantity` dạng số nguyên**, **`eventTime` dạng ISO-8601 UTC**. Mỗi dòng là một giao dịch đã được khử trùng lặp theo `eventId` ở bước trước. Ta cần tính `lineTotal` rồi nhóm theo **`(customerId, currency, businessDate)`**, sử dụng múi giờ kinh doanh đã được công bố.

Hợp đồng của ví dụ:

- Chỉ nhận `USD`; đơn giá không âm, có thể biểu diễn chính xác ở scale 2.
- `quantity` là số nguyên dương tối đa `Integer.MAX_VALUE`.
- `eventId` và `customerId` không trống.
- `eventTime` là ISO-8601 UTC và parse được thành `Instant`.
- `lineTotal` là `unitPrice × quantity`, chưa cộng thuế/phí/giảm giá.
- Kết quả đếm mỗi record đã qua dedup đúng một lần.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class AccurateAggregationExample {

    record RawSale(
        String eventId, String customerId, String currency,
        String unitPriceText, long quantity, String eventTimeText
    ) {}

    record Sale(
        String eventId, String customerId, String currency,
        BigDecimal unitPrice, int quantity, Instant eventTime
    ) {
        BigDecimal lineTotal() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    record GroupKey(
        String customerId, String currency, LocalDate businessDate
    ) {}

    record Summary(long count, BigDecimal total) {
        Summary combine(Summary other) {
            return new Summary(
                Math.addExact(count, other.count()),
                total.add(other.total())
            );
        }
    }

    static String required(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return value;
    }

    static Sale parse(RawSale raw) {
        Objects.requireNonNull(raw, "raw");
        String eventId = required(raw.eventId(), "eventId");
        String customerId = required(raw.customerId(), "customerId");
        String currency = required(raw.currency(), "currency");
        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException("Only USD is supported");
        }
        if (raw.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        int quantity = Math.toIntExact(raw.quantity());

        BigDecimal price = new BigDecimal(
            required(raw.unitPriceText(), "unitPriceText")
        ).setScale(2, RoundingMode.UNNECESSARY);
        if (price.signum() < 0) {
            throw new IllegalArgumentException("Negative unitPrice");
        }

        Instant eventTime = Instant.parse(
            required(raw.eventTimeText(), "eventTimeText")
        );
        return new Sale(
            eventId, customerId, currency, price, quantity, eventTime
        );
    }

    static Map<GroupKey, Summary> aggregate(
            List<Sale> sales, ZoneId businessZone) {
        return sales.stream().collect(Collectors.toMap(
            sale -> new GroupKey(
                sale.customerId(),
                sale.currency(),
                sale.eventTime().atZone(businessZone).toLocalDate()
            ),
            sale -> new Summary(1L, sale.lineTotal()),
            Summary::combine
        ));
    }

    public static void main(String[] args) {
        List<RawSale> raw = List.of(
            new RawSale("e-1", "c-1", "USD", "19.90", 2,
                "2026-11-30T17:30:00Z"),
            new RawSale("e-2", "c-1", "USD", "7.25", 1,
                "2026-11-30T18:00:00Z"),
            new RawSale("e-3", "c-2", "USD", "5.00", 3,
                "2026-11-30T19:00:00Z")
        );

        List<Sale> sales = raw.stream()
            .map(AccurateAggregationExample::parse)
            .toList();

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Map<GroupKey, Summary> totals = aggregate(sales, zone);

        System.out.println(totals.get(
            new GroupKey("c-1", "USD", LocalDate.of(2026, 12, 1))
        )); // Summary[count=2, total=47.05]

        System.out.println(totals.get(
            new GroupKey("c-2", "USD", LocalDate.of(2026, 12, 1))
        )); // Summary[count=1, total=15.00]

        BigDecimal grandTotal = totals.values().stream()
            .map(Summary::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println(grandTotal); // 62.05
    }
}
~~~

### 9.1. Những điểm cần lưu ý

1. **Không qua `double`:** giá đọc từ chuỗi sang `BigDecimal`; phép nhân với quantity không tạo sai số nhị phân của floating point.
2. **Không âm thầm làm tròn:** `setScale(2, UNNECESSARY)` từ chối giá không thể biểu diễn chính xác với hai chữ số.
3. **Kiểm tra lượng:** `Math.toIntExact` không cho `long` quá lớn bị thu hẹp âm thầm.
4. **Múi giờ:** `Instant` được đổi sang `LocalDate` theo `Asia/Ho_Chi_Minh`; cùng sự kiện có thể thuộc ngày khác theo UTC.
5. **Khóa nhóm:** kết quả có cả `currency` và `businessDate`; không cộng lẫn tiền tệ hoặc ngày.
6. **Tổng hợp:** `Summary.combine` cộng count bằng `Math.addExact` và cộng total bằng `BigDecimal`, thích hợp cho tính toán partial theo nhóm.
7. **Không bao gồm dedup:** ví dụ giả định `eventId` đã được dedup; broker replay cần cơ chế idempotency riêng để không cộng lại.
8. **Giới hạn bộ nhớ:** `toList()` giữ sales trong RAM, và `toMap` giữ summary theo số khóa. Với nguồn lớn, đọc theo lô/cursor hoặc dùng state store/aggregation phân tán.

Trong hệ thống thật, `BigDecimal` không tự giới hạn max precision hoặc max amount; tầng validate phải kiểm tra giới hạn schema và nghiệp vụ. Nếu số lượng record rất lớn, phải phân biệt **bộ nhớ cho hàng đầu vào** với **bộ nhớ O(K) cho số nhóm**.

## 10. Tổng hợp số nguyên và số thập phân trong Stream API

### 10.1. Đếm và tổng số lượng

Nếu trường `quantity` là `int`, `mapToInt(...).sum()` có thể tràn nếu tổng vượt `int`. Một phương án là chuyển từng giá trị lên `long` trước khi tính:

~~~java
long totalQuantity = sales.stream()
    .mapToLong(Sale::quantity)
    .sum();
~~~

Tuy nhiên, tổng trên `long` cũng có thể tràn. Nếu phải **phát hiện** tràn, dùng:

~~~java
long checkedTotalQuantity = sales.stream()
    .mapToLong(Sale::quantity)
    .reduce(0L, Math::addExact);
~~~

Với tập cực lớn không có giới hạn phù hợp cho `long`, có thể tổng hợp bằng `BigInteger` sau khi xác định ngân sách tài nguyên.

### 10.2. SUM theo nhóm bằng BigDecimal

~~~java
Map<String, BigDecimal> totalByCustomer = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            Sale::lineTotal,
            BigDecimal::add
        )
    ));
~~~

Đoạn này **chỉ an toàn nếu tất cả sales cùng currency và cùng phạm vi thời gian** hoặc đó thật sự là hợp đồng báo cáo. Ví dụ đầy đủ ở mục 9 nhóm theo cả ba chiều để tránh cộng lẫn.

### 10.3. Average đúng khi xử lý nhiều partition

Nếu một worker xử lý 2 đơn tổng 10.00 USD và worker khác xử lý 8 đơn tổng 160.00 USD, trung bình đúng là:

\[
\frac{10.00+160.00}{2+8}=17.00\ \mathrm{USD}.
\]

Không lấy trung bình hai trung bình cục bộ bằng nhau về trọng số:

\[
\frac{(10/2)+(160/8)}{2}=12.50,
\]

vì số bản ghi của hai worker khác nhau.

Để merge, hãy mang **`sum` và `count`** làm partial aggregates; chỉ `divide(..., scale, RoundingMode)` sau bước gộp cuối. Nếu làm tròn average ở từng worker trước khi gộp, kết quả có thể lệch.

### 10.4. SUM, COUNT và các phép gộp khác có yêu cầu khác nhau

| Phép tổng hợp | State có thể dùng | Điều cần kiểm tra |
| --- | --- | --- |
| `COUNT` | `long` hoặc `BigInteger` | Overflow, retry/duplicate |
| `SUM(amount)` | `BigDecimal` hoặc cents nguyên kiểm tra overflow | Currency, scale, nguồn tiền |
| `AVG(amount)` | `(sum, count)`, chia ở cuối | Scale/rounding của thương |
| `MIN/MAX` | Giá trị ứng viên và tie-breaker nếu trả record | Null, comparator, loại tiền |
| `Variance` | Thuật toán thống kê ổn định và state phù hợp | Cancellation error, thứ tự merge, yêu cầu sai số |
| `DISTINCT COUNT` | Set chính xác hoặc sketch xấp xỉ | High cardinality, collision/hash, sai số nếu xấp xỉ |
| `Top-K` | Summary theo key + thuật toán chọn | Không nhầm top-K đầu vào với top-K sau aggregate |

Các collector có thể giữ nhiều state khi số lượng khóa lớn; chọn kiểu số đúng không tự khắc phục vấn đề cardinality hoặc hot key.

## 11. Số và thời gian: không nhầm timestamp với thời lượng hoặc đơn vị

Trong chương **Số và thời gian**, lựa chọn kiểu số còn liên quan trực tiếp đến dữ liệu thời gian.

### 11.1. Instant, LocalDate, Duration và epoch

| Ý nghĩa | Kiểu Java nên cân nhắc | Lưu ý |
| --- | --- | --- |
| Thời điểm trên timeline | `Instant` | Mốc UTC độc lập timezone hiển thị |
| Ngày kinh doanh | `LocalDate` + quy tắc `ZoneId` | Không suy ngày địa phương từ UTC nếu báo cáo theo vùng |
| Thời gian địa phương chưa gắn vùng | `LocalDateTime` | Không tự xác định một thời điểm duy nhất khi có DST |
| Khoảng thời gian | `Duration` | Phân biệt duration với calendar period |
| Chu kỳ theo lịch | `Period` | Một tháng không cố định số giây |
| Unix epoch seconds/millis | `long` có tên đơn vị rõ | Sai units có thể cho ngày hoàn toàn khác |

Ví dụ:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.LocalDate;

long epochSeconds = 1_764_548_200L; // Chỉ là dữ liệu ví dụ.
Instant fromSeconds = Instant.ofEpochSecond(epochSeconds);
Instant fromMillis = Instant.ofEpochMilli(epochSeconds);

// Hai kết quả khác nhau vì đơn vị khác nhau.
System.out.println(fromSeconds);
System.out.println(fromMillis);

Instant eventTime = Instant.parse("2026-11-30T17:30:00Z");
LocalDate localDay = eventTime
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate();
System.out.println(localDay); // 2026-12-01
~~~

Một số hệ thống truyền timestamp bằng **microseconds** hoặc **nanoseconds**; không tự dùng `ofEpochMilli` khi chưa biết đơn vị. `Instant` lưu giây và thành phần nanosecond; việc chuyển từ epoch microseconds/nanoseconds cần tách đúng phần nguyên/phần dư, bảo đảm phép tính với giá trị âm và giới hạn miền.

### 11.2. Độ chính xác timestamp và dữ liệu đến muộn

- Database có thể lưu timestamp đến microsecond, còn một số nguồn cung cấp millisecond hoặc second.
- Làm tròn/cắt timestamp có thể khiến hai sự kiện khác nhau có cùng thời điểm, ảnh hưởng dedup, chọn latest và join theo thời gian.
- So sánh event time phải được công bố cùng đơn vị và quy tắc tie-breaker.
- Cửa sổ `[10:00,10:05)` dùng cận trái gồm, cận phải không gồm; xử lý timestamp ở ngưỡng phải chính xác.
- Trong streaming, **event time** khác **processing time**; watermark và late-event policy không thể được thay thế bằng `Instant.now()`.

Nếu dữ liệu có cả `eventTime` và `ingestTime`, hãy giữ hai trường riêng. Không cộng trừ epoch rồi gọi kết quả là duration nếu đơn vị chưa được chuyển đổi phù hợp.

### 11.3. Duration thay vì phép trừ mơ hồ

~~~java
import java.time.Duration;
import java.time.Instant;

Instant started = Instant.parse("2026-11-29T09:00:00Z");
Instant finished = Instant.parse("2026-11-29T09:01:30Z");

Duration elapsed = Duration.between(started, finished);
System.out.println(elapsed.toSeconds()); // 90
~~~

`Duration.between` biểu diễn khoảng thời gian thực giữa hai thời điểm; một khoảng thời gian lịch như “thêm một tháng” cần xử lý theo calendar/zone phù hợp, không mặc định là 30 ngày hay 2.592.000 giây.

## 12. Batch, streaming và tính tái lập của phép tính số

### 12.1. Batch: cố định phạm vi và kiểm tra totals

Với batch từ file hoặc truy vấn, cần có snapshot/manifest và bản ghi lỗi rõ ràng. Nếu parser thay cách đọc decimal hoặc schema từ cents sang major units, kết quả cần được **đối soát trước khi đánh dấu hoàn tất**.

Một quy trình có thể là:

~~~mermaid
flowchart LR
    A["Nguồn: CSV / JDBC / Collection / Event"] --> B["Parse + xác nhận units"]
    B --> C["Validate range/scale/null"]
    C --> D["Normalize numeric + eventTime"]
    D --> E["Dedup + business rules"]
    E --> F["Map: BigDecimal / checked integer"]
    F --> G["Group + aggregate"]
    G --> H["Reconcile + sink"]
    C --> X["Quarantine + reason"]
    F --> X
~~~

Các chỉ số nên theo dõi:

- `records_read`, `invalid_numeric`, `records_deduplicated`, `records_aggregated`.
- `min_value`, `max_value`, `out_of_range_count`, `overflow_count`.
- `scale_rejected_count`, `rounding_applied_count`, `non_finite_count`.
- `total_amount_by_currency`, `count_by_group`, `sum_partial_vs_global`.
- `timestamp_unit_errors`, `late_event_count`, `schemaVersion`, `numericPolicyVersion`.

Đối với tiền, kiểm tra đẳng thức `sum(lineTotal)` trước và sau grouping **theo currency và cùng tập record hợp lệ**; lưu thông tin nguồn và policy version để tái hiện.

### 12.2. Streaming: state, window và idempotency

Trong streaming, phép cộng có thể được áp dụng nhiều lần cho cùng sự kiện vì retry, rebalance hoặc replay. Kể cả khi `BigDecimal` cho phép tính chính xác, **tổng vẫn sai nếu cộng cùng giao dịch hai lần**.

Cần:

1. Dùng khóa `eventId` hoặc khóa idempotency đã xác minh để dedup theo đúng phạm vi nghiệp vụ.
2. Chuẩn hóa đơn vị và số học **trước khi đưa vào keyed state**.
3. Lưu `sum` và `count` theo khóa/cửa sổ, nêu rõ event time và timezone.
4. Với correction/refund, định nghĩa thao tác cập nhật state hoặc retract, không mặc định cộng mọi sự kiện.
5. Chỉ checkpoint/commit nguồn khi kết quả cần thiết đã được ghi bền vững theo cơ chế hệ thống.
6. Quản lý TTL, allowed lateness và watermark để không làm mất dữ liệu đến muộn.
7. Khi thay đổi precision/rounding policy, có kế hoạch migration state, backfill và so sánh số liệu.

**Phép cộng `BigDecimal` không có rounding trung gian** có tính kết hợp về mặt giá trị decimal cho các toán hạng hữu hạn trong phạm vi tài nguyên; nhưng nếu từng worker áp dụng `setScale` hoặc `MathContext` ở thời điểm khác nhau, kết quả partial có thể khác. Trong hệ phân tán, phải thống nhất **thời điểm làm tròn** giữa các worker.

### 12.3. Float/double trong xử lý phân tán

Khi dữ liệu thực sự cần `double` cho phép đo, hệ thống nên công bố:

- Dung sai sai số tuyệt đối/tương đối, cách xử lý NaN/infinity.
- Có yêu cầu bit-for-bit reproducibility hay chỉ cần nằm trong tolerance.
- Cách sum/average, cân nhắc compensated summation và pairwise aggregation.
- Quy tắc checkpoint để retry không cộng trùng.
- Cách so sánh kết quả sau scale-out/repartition khi thứ tự cộng thay đổi.

Nếu bài toán yêu cầu kết quả bit-for-bit cố định, cần phương pháp hợp nhất/thứ tự tính có kiểm soát hoặc thuật toán số đặc thù; `parallelStream()` không tự bảo đảm điều đó.

### 12.4. Backpressure và ngân sách tài nguyên

Kiểu `BigDecimal`/`BigInteger` có thể xử lý số lớn nhưng không có nghĩa tài nguyên vô hạn. Với input chứa chuỗi dài, số mũ lớn hoặc quá nhiều nhóm, CPU/RAM/state có thể tăng mạnh. Cần kết hợp giới hạn schema, độ dài field, số bản ghi mỗi lô, số key, kích thước state, timeout và backpressure.

## 13. Lỗi thiết kế thường gặp

**Dùng `double` cho giá rồi chuyển sang `BigDecimal`.** Sai số đã tồn tại trước khi chuyển, không tự biến mất.

**Dùng `int` để chứa tổng số lượng.** Giá trị từng dòng vừa int nhưng tổng có thể vượt int.

**Nhân hai `int` rồi gán sang `long`.** Tràn xảy ra trong phép nhân int trước khi mở rộng kiểu.

**Quên đơn vị.** Cent bị hiểu là USD, milliseconds bị hiểu là seconds, phần trăm `15` bị hiểu là hệ số `15.0` thay vì `0.15`.

**Làm tròn sau mỗi phép toán một cách tùy tiện.** Tổng của nhiều giá trị đã làm tròn có thể khác tổng làm tròn một lần theo hợp đồng.

**Group bằng BigDecimal chưa canonical.** `1.0` và `1.00` có thể là hai key khác nhau do `equals/hashCode`.

**Không kiểm tra NaN/infinity.** Chỉ số thống kê có thể trở thành không hữu hạn và làm hỏng aggregate hoặc sort.

**Trộn currency.** Tổng USD + EUR không có nghĩa nghiệp vụ khi chưa có tỷ giá và thời điểm hiệu lực.

**Coi null là zero.** Dữ liệu chưa biết bị âm thầm biến thành số thực sự.

**Quên duplicate/replay.** Phép tính số học đúng nhưng cộng nhiều lần cho cùng một sự kiện.

**Đặt default timezone từ runtime.** Nhiều worker có thể tính businessDate khác nhau; phải dùng `ZoneId` rõ ràng.

**Chỉ kiểm thử mẫu nhỏ.** Overflow, cardinality lớn và scale bất thường có thể chỉ xuất hiện khi chạy lâu hoặc gặp input độc hại.

## 14. Ma trận kiểm thử miền giá trị và độ chính xác

| Ca kiểm thử | Đầu vào / tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | `int` cộng vượt `Integer.MAX_VALUE` | `Math.addExact` phát hiện overflow |
| T02 | `int * int` rồi gán `long` | Test cho thấy lỗi overflow trước khi widening |
| T03 | `(long) int * int` | Kết quả rộng chính xác khi còn vừa long |
| T04 | `long` cộng vượt giới hạn | Dùng `Math.addExact` hoặc `BigInteger` theo hợp đồng |
| T05 | `0.1+0.2` với `double` | Không giả định bằng đúng `0.3` |
| T06 | `0.10+0.20` với `BigDecimal` | Giá trị decimal chính xác `0.30` |
| T07 | `new BigDecimal(0.1)` | Chỉ ra khác với `new BigDecimal("0.1")` |
| T08 | `BigDecimal("1.0")` và `BigDecimal("1.00")` | `compareTo==0`, `equals==false` |
| T09 | `12.50` và `12.500` với scale 2 exact | Cùng giá trị `12.50`; quy tắc cú pháp nếu có test riêng |
| T10 | `12.501` với scale 2 `UNNECESSARY` | Từ chối vì cần làm tròn |
| T11 | `1.235` làm tròn scale 2 `HALF_UP` | `1.24` |
| T12 | `1/3` không quy tắc rounding | Nêu được `ArithmeticException` và cách chọn scale/mode |
| T13 | `NaN` hoặc infinity từ nguồn | Phát hiện non-finite, không mặc định đưa vào aggregate |
| T14 | Null amount | Quarantine/lỗi dữ liệu, không tự thành 0 |
| T15 | USD và EUR trong cùng tập | Nhóm/tổng riêng theo currency |
| T16 | `quantity` rất lớn so với int | `Math.toIntExact` từ chối hoặc chọn long theo hợp đồng |
| T17 | Dữ liệu JSON/CSV decimal | Không qua `double` trung gian |
| T18 | Giá trị có exponent/precision vượt schema | Bị giới hạn, không gây tiêu hao tài nguyên vô hạn |
| T19 | Epoch seconds đọc nhầm millis | Test phát hiện đơn vị thời gian sai |
| T20 | Event UTC 17:30 ở Việt Nam | `businessDate` là ngày hôm sau |
| T21 | Event đến muộn ở ranh giới window | Gán theo event time; late policy xác định |
| T22 | Batch mẫu 3 sales ở mục 9 | Nhóm c-1 `47.05`, c-2 `15.00`, tổng `62.05` |
| T23 | Hai worker có số bản ghi khác nhau | AVG được tính từ sum/count, không lấy average của average |
| T24 | Broker phát lại cùng eventId | Không cộng trùng tổng dù kiểu tiền chính xác |
| T25 | Scale/rounding khác nhau giữa các worker | Phát hiện lệch policy, không xuất kết quả hỗn hợp |
| T26 | Input cực lớn và nhiều nhóm | Có cơ chế giới hạn RAM/state/backpressure và cảnh báo |

### 14.1. Bất biến đối soát

Với các record đã qua validate và dedup, trong cùng currency và phạm vi:

\[
\operatorname{SUM}_{\text{all records}}(\mathrm{lineTotal})
=
\sum_{\text{group}}\operatorname{SUM}_{\text{group}}(\mathrm{lineTotal}).
\]

Nếu mỗi record chỉ thuộc đúng một nhóm:

\[
N_{\mathrm{validAfterDedup}}
=
\sum_{\text{group}}\mathrm{count}(\text{group}).
\]

Đẳng thức thứ nhất cần tính với **cùng chính sách rounding và cùng biểu diễn decimal**. Với `double`, sai số floating point và thứ tự thực thi có thể đòi kiểm tra bằng tolerance thay vì so bằng bit. Nếu một record được gán vào nhiều cửa sổ hopping, bất biến đếm phải dựa trên số lần **gán bản ghi vào nhóm/cửa sổ**, không phải số record gốc.

## 15. Bài tập vận dụng: doanh thu và thời gian từ nhiều nguồn

Một doanh nghiệp có các nguồn:

- File CSV ghi `unitPrice` dưới dạng chuỗi decimal, `quantity` dạng số nguyên.
- JDBC có trường `discountRate` theo tỷ lệ phần trăm và `amount` kiểu `DECIMAL(18,2)`.
- Topic sự kiện có `eventId`, `eventTimeEpochMillis`, có thể phát lại khi consumer restart.
- Bảng tỷ giá có phiên bản và thời điểm hiệu lực.

**Yêu cầu:**

1. Thiết kế schema với loại dữ liệu/đơn vị/precision/scale/min-max cho mọi trường, bao gồm currency và timezone.
2. Chọn `int`, `long`, `BigInteger`, `BigDecimal` hoặc `double` cho từng trường và giải thích bằng miền giá trị lẫn phép toán tiếp theo.
3. Tính `lineTotal = unitPrice × quantity`; áp dụng `discountRate` theo chính sách tỷ lệ được công bố; chỉ làm tròn ở bước đã chọn.
4. Nhóm doanh thu theo `(customerId, currency, businessDate)` bằng Stream API; cộng bằng `BigDecimal`.
5. Đề xuất cách kiểm tra overflow của count và quantity; giải thích lý do không dùng `double` để “nới giới hạn” số nguyên.
6. Chuyển `eventTimeEpochMillis` sang `Instant` và ngày kinh doanh theo `Asia/Ho_Chi_Minh`.
7. Thiết kế dedup/idempotency trước khi cộng vào window state; định nghĩa late-event handling và checkpoint.
8. Viết test cho sai đơn vị cents, tỷ lệ 15% biểu diễn `15` vs `0.15`, null, giá âm, `NaN`, precision quá lớn và rounding ở ranh giới.

**Gợi ý:** nên giữ `BigDecimal` cho giá và tỷ lệ, `int/long` cho quantity tùy miền, `long` với `Math.addExact` cho count trong phạm vi cam kết, `Instant` cho thời điểm. Đối với phép nhân với tỷ lệ, xác định `rate = percent / 100` khi dữ liệu lưu theo đơn vị phần trăm, sau đó xác định scale/rounding **tại cấp dòng hoặc cấp đơn** theo hợp đồng. Nếu dùng tỷ giá, cần `exchangeRateId` hoặc snapshot để chạy lại ra cùng kết quả.

### 15.1. Bài tập nhỏ

Từ dữ liệu ở mục 9:

1. Tính `19.90 × 2 = 39.80`, `7.25 × 1 = 7.25`, `5.00 × 3 = 15.00`.
2. Nhóm theo khách hàng/ngày địa phương và chứng minh c-1 có tổng 47.05 USD.
3. Kiểm tra tổng toàn bộ là 62.05 USD.
4. Thêm giá `"1.001"`: bộ parse dùng `UNNECESSARY` phải từ chối.
5. Thử `"12.500"`: xác định rõ chính sách chỉ kiểm giá trị exact hoặc còn yêu cầu cú pháp decimal.
6. Thay `eventTime` từ millisecond sang second nhưng không đổi tên trường, rồi giải thích hậu quả và cách schema version ngăn lỗi.

## 16. Checklist trước khi triển khai

- [ ] Mỗi trường số có đơn vị, miền giá trị, null policy và yêu cầu chính xác rõ ràng.
- [ ] Kiểu đầu ra của phép nhân/cộng/aggregate đủ lớn, có kiểm soát overflow.
- [ ] Tiền và decimal cần exact không đi qua `float/double` không có chủ đích.
- [ ] Có quy tắc scale, precision, rounding mode và **thời điểm** làm tròn.
- [ ] `BigDecimal` được tạo từ token decimal chính xác và canonicalized đúng trước khi làm khóa.
- [ ] `NaN`, infinity, giá trị âm, số mũ lớn và null được xử lý theo hợp đồng.
- [ ] Không cộng lẫn currency, tỷ lệ phần trăm hoặc đơn vị đo khác nhau.
- [ ] Cột database, JSON schema, serializer và Java type thống nhất miền giá trị.
- [ ] Timestamp có đơn vị epoch hoặc định dạng ISO-8601 công bố; businessDate có timezone cố định.
- [ ] Aggregate phân tán giữ sum/count phù hợp; không làm tròn partial sai thời điểm.
- [ ] Có dedup, xử lý replay/correction, window/TTL, checkpoint và backpressure khi streaming.
- [ ] Đã kiểm thử ca biên số học, đối soát tổng tiền và phiên bản numeric policy.

**Kết luận:** Chọn kiểu số đúng là một phần của **hợp đồng dữ liệu**, không chỉ là quyết định cú pháp Java. `int/long` phù hợp với số nguyên trong miền đã chứng minh, `BigInteger` xử lý miền nguyên lớn, `float/double` phục vụ tính toán chấp nhận sai số, còn `BigDecimal` hoặc số nguyên đơn vị nhỏ nhất hỗ trợ decimal chính xác khi có quy tắc scale và rounding. Trong DATA_PROCESSING, phép đọc, chuyển đổi, join, grouping và aggregate cần bảo toàn đơn vị, phát hiện overflow, tránh dữ liệu trùng và đối soát qua batch, streaming và hệ phân tán để kết quả có thể kiểm chứng và tái lập.
