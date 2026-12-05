# Tính toán số thập phân với chính sách làm tròn rõ ràng

## 1. Bài toán thực hành tổng hợp

Một dịch vụ lập hóa đơn cần tính tổng tiền từ các dòng hàng, áp dụng chiết khấu, tính thuế theo một tỷ lệ được cấu hình và xuất số tiền cuối cùng. Các thao tác trông đơn giản nhưng dễ gây sai khác nếu chương trình dùng số thực nhị phân, làm tròn ở những bước không nhất quán hoặc để mỗi thành phần tự chọn độ chính xác.

Ví dụ yêu cầu cho bài thực hành:

- Mỗi dòng hàng có đơn giá thập phân và số lượng nguyên dương.
- Đơn giá đầu vào được biểu diễn tối đa 4 chữ số sau dấu thập phân.
- Đơn vị tiền minh họa có **2 chữ số thập phân**; đây là giả định của bài, không phải quy tắc cho mọi loại tiền.
- Giá trị phần trăm chiết khấu và thuế do caller cung cấp.
- **Chính sách bắt buộc:** cộng giá trị chính xác của các dòng rồi làm tròn subtotal một lần; tính chiết khấu từ subtotal và làm tròn; trừ chiết khấu; tính thuế trên số còn lại và làm tròn; cuối cùng cộng tiền chịu thuế với tiền thuế.
- Cả hai loại làm tròn tiền đều dùng `RoundingMode.HALF_UP`.
- Không cho số âm, phần trăm ngoài khoảng 0–100, số lượng bằng 0 hay chuỗi số không hợp lệ đi vào phép tính.
- Mọi kết quả tiền tệ xuất ra phải có đúng scale 2.

Lưu ý: chính sách thuế, thứ tự áp dụng chiết khấu và vị trí làm tròn khác nhau theo hợp đồng, sản phẩm và quy định pháp luật. Ví dụ này là **quy ước nghiệp vụ minh họa** để học cách viết chương trình xác định được kết quả; không được suy ra đó là chuẩn hóa đơn hay thuế áp dụng cho mọi quốc gia.

Mục tiêu kỹ thuật là vận dụng những nền tảng còn dùng trong Java hiện đại, đặc biệt là `BigDecimal`, enum `RoundingMode`, generic collections, kiểm tra dữ liệu và phép thử tự động. Các API cốt lõi này đều có trong Java 5.

## 2. Vì sao không dùng double để lưu tiền?

`double` và `float` dùng biểu diễn dấu phẩy động nhị phân. Nhiều phân số thập phân như 0.1 không có biểu diễn nhị phân hữu hạn, nên giá trị lưu được chỉ là một xấp xỉ.

~~~java
double a = 0.1;
double b = 0.2;

System.out.println(a + b);         // thường in 0.30000000000000004
System.out.println(a + b == 0.3);  // false
~~~

Điều này không có nghĩa `double` bị lỗi. Nó được thiết kế cho tính toán dấu phẩy động và có ưu điểm về tốc độ, vùng giá trị, thư viện toán học. Vấn đề là **không phù hợp làm biểu diễn mặc định cho tiền tệ cần quy tắc làm tròn thập phân có thể kiểm chứng**.

`BigDecimal` biểu diễn số bằng một số nguyên không scale và một số mũ scale thập phân. Một giá trị về mặt khái niệm bằng:

\[
\text{value}=\text{unscaledValue}\times 10^{-\text{scale}}
\]

Vì thế, chuỗi `"0.1"` có thể được giữ chính xác dưới dạng số thập phân, không phải giá trị gần đúng của `double`.

~~~java
import java.math.BigDecimal;

BigDecimal exact = new BigDecimal("0.1");
BigDecimal approximate = new BigDecimal(0.1);

System.out.println(exact.toPlainString());        // 0.1
System.out.println(approximate.toPlainString());  // nhiều chữ số do xấp xỉ nhị phân
~~~

**Quy tắc đầu tiên:** khi dữ liệu đầu vào có nghĩa là một số thập phân chính xác, tạo `BigDecimal` từ **chuỗi thập phân đã kiểm tra**, không tạo trực tiếp từ literal `double`.

## 3. Cách khởi tạo BigDecimal đúng và sai

| Cách làm | Ý nghĩa | Khuyến nghị |
| --- | --- | --- |
| `new BigDecimal("12.34")` | Đúng chính xác 12.34. | Ưu tiên cho dữ liệu thập phân nhập từ API, file hoặc database. |
| `BigDecimal.valueOf(1234, 2)` | Unscaled 1234, scale 2, đúng 12.34. | Hữu ích khi đã có số nguyên đơn vị nhỏ nhất. |
| `BigDecimal.valueOf(0.1)` | Dựa trên chuỗi biểu diễn của `double`. | Hợp lý khi nguồn thực sự là `double`, nhưng không sửa được sai số đã tích lũy trước đó. |
| `new BigDecimal(0.1)` | Lấy chính xác giá trị nhị phân gần 0.1 đang nằm trong `double`. | Tránh cho dữ liệu tiền tệ. |
| `new BigDecimal("1,234.56")` | Không phải chuỗi thập phân hợp lệ cho constructor này. | Chuẩn hóa định dạng ở biên API trước khi parse. |

Các hằng thường dùng:

~~~java
BigDecimal zero = BigDecimal.ZERO;
BigDecimal one = BigDecimal.ONE;
BigDecimal ten = BigDecimal.TEN;

BigDecimal price = new BigDecimal("19.99");
BigDecimal quantity = BigDecimal.valueOf(3L);
BigDecimal lineAmount = price.multiply(quantity); // 59.97
~~~

`BigDecimal` là immutable: `add`, `multiply`, `divide`, `setScale` trả đối tượng giá trị mới; chúng không thay đổi instance ban đầu.

~~~java
BigDecimal total = BigDecimal.ZERO;
total.add(new BigDecimal("10.00"));        // không cập nhật total
total = total.add(new BigDecimal("10.00")); // đúng
~~~

## 4. Phân biệt scale và precision

`scale()` là số chữ số bên phải dấu thập phân trong cách biểu diễn; `precision()` là số chữ số có nghĩa trong unscaled value.

~~~java
BigDecimal x = new BigDecimal("123.4500");

System.out.println(x.scale());     // 4
System.out.println(x.precision()); // 7
~~~

Để trình bày một số tiền với 2 chữ số thập phân, dùng `setScale(2, mode)`:

~~~java
import java.math.RoundingMode;

BigDecimal raw = new BigDecimal("12.345");
BigDecimal money = raw.setScale(2, RoundingMode.HALF_UP);

System.out.println(money.toPlainString()); // 12.35
~~~

Làm tròn **scale** không giống làm tròn theo **precision**. Chẳng hạn `MathContext(4, HALF_EVEN)` giữ tối đa bốn chữ số có nghĩa, không có nghĩa là giữ bốn chữ số sau dấu thập phân.

~~~java
import java.math.MathContext;

BigDecimal value = new BigDecimal("12345.678");
MathContext context = new MathContext(4, RoundingMode.HALF_EVEN);

System.out.println(value.round(context).toPlainString()); // 12350
~~~

Đối với tính tiền, chính sách cần xác định scale của **đơn vị tiền đầu ra** và vị trí làm tròn. Không mặc định `MathContext.DECIMAL64` là chính sách tiền tệ: nó giới hạn precision và sử dụng `HALF_EVEN`, không bảo đảm scale 2.

## 5. RoundingMode và ý nghĩa của chính sách

Java 5 bổ sung enum `java.math.RoundingMode`. Những chế độ quan trọng:

| Chế độ | Quy tắc |
| --- | --- |
| `UP` | Làm tròn ra xa 0 khi có phần cần bỏ khác 0. |
| `DOWN` | Cắt bớt phần lẻ theo hướng về 0. |
| `CEILING` | Làm tròn về phía dương vô cực. |
| `FLOOR` | Làm tròn về phía âm vô cực. |
| `HALF_UP` | Trường hợp đúng nửa đơn vị, làm tròn ra xa 0. |
| `HALF_DOWN` | Trường hợp đúng nửa đơn vị, làm tròn về 0. |
| `HALF_EVEN` | Trường hợp đúng nửa đơn vị, chọn kết quả có chữ số cuối chẵn. |
| `UNNECESSARY` | Không cho phép phải làm tròn; ném `ArithmeticException` nếu không thể biểu diễn chính xác ở scale yêu cầu. |

Ví dụ với scale 2:

| Giá trị đầu vào | HALF_UP | HALF_EVEN | DOWN |
| --- | ---: | ---: | ---: |
| 2.345 | 2.35 | 2.34 | 2.34 |
| 2.355 | 2.36 | 2.36 | 2.35 |
| -2.345 | -2.35 | -2.34 | -2.34 |

`HALF_UP` thường dễ giải thích cho người dùng; `HALF_EVEN` giúp giảm xu hướng lệch do làm tròn trường hợp giữa trong nhiều phép tính. Không có một chế độ đúng cho mọi bài toán. Hãy chọn theo hợp đồng, quy tắc nghiệp vụ hoặc quy định liên quan, rồi giữ nhất quán trong cả hệ thống.

Không nhầm `DOWN` với `FLOOR` cho số âm: DOWN hướng về 0, còn FLOOR hướng về âm vô cực.

## 6. Vị trí làm tròn quan trọng ngang chế độ làm tròn

Hai chiến lược sau có thể cho tổng khác nhau:

**A — Làm tròn từng dòng:** làm tròn `unitPrice × quantity` của mỗi dòng trước khi cộng.

**B — Cộng giá trị chính xác rồi làm tròn subtotal:** giữ tích của từng dòng ở precision thập phân chính xác, cộng lại, sau đó làm tròn một lần.

Với hai dòng có giá trị thô 0.335:

~~~text
Chính sách A:
  round(0.335, 2, HALF_UP) = 0.34
  round(0.335, 2, HALF_UP) = 0.34
  subtotal = 0.68

Chính sách B:
  exact subtotal = 0.335 + 0.335 = 0.670
  round(0.670, 2, HALF_UP) = 0.67
~~~

Chênh lệch là 0.01. Cả hai cách đều có thể hợp lệ trong những hệ thống khác nhau, nhưng **không được trộn lẫn** nếu muốn kết quả tái lập được.

Trong bài này, chọn chính sách B cho subtotal. Kế tiếp, chiết khấu và thuế **được làm tròn riêng tại các ranh giới đã xác định**. Một hệ thống thực tế phải ghi rõ thứ tự thao tác, nguồn tính thuế, quy tắc phân bổ làm tròn và cách xử lý hoàn tiền trong tài liệu nghiệp vụ.

## 7. Hợp đồng dữ liệu và các bất biến

Bài toán dùng các trường:

| Trường | Kiểu | Điều kiện |
| --- | --- | --- |
| Đơn giá một dòng | `BigDecimal` | Không âm, đầu vào tối đa 4 chữ số phần lẻ theo hợp đồng ví dụ. |
| Số lượng | `int` | Lớn hơn 0. |
| Tỷ lệ chiết khấu | `BigDecimal` | Từ 0 đến 100, đơn vị phần trăm. |
| Tỷ lệ thuế | `BigDecimal` | Từ 0 đến 100 theo bài toán minh họa. |
| Scale tiền | `int` | 2 cho ví dụ; cấu hình qua policy. |
| Rounding mode | `RoundingMode` | `HALF_UP` cho toàn bộ các ranh giới làm tròn tiền. |

Các công thức:

\[
\begin{aligned}
\text{subtotal} &= \operatorname{roundMoney}\left(\sum_i \text{price}_i\cdot\text{qty}_i\right)\\
\text{discount} &= \operatorname{roundMoney}(\text{subtotal}\cdot r_d/100)\\
\text{taxable} &= \text{subtotal}-\text{discount}\\
\text{tax} &= \operatorname{roundMoney}(\text{taxable}\cdot r_t/100)\\
\text{total} &= \text{taxable}+\text{tax}
\end{aligned}
\]

Trong ví dụ này, `taxable` và `total` vẫn được đưa qua policy để bảo đảm scale đầu ra đúng 2.

Các bất biến cần kiểm tra:

- `subtotal = discount + taxable`.
- `total = taxable + tax`.
- `subtotal`, `discount`, `taxable`, `tax` và `total` đều có scale 2.
- Không có thành phần âm trong bài toán chỉ nhận đơn giá/tỷ lệ không âm.
- Một tập input và một phiên bản policy phải tạo kết quả xác định, không phụ thuộc timezone hoặc locale của server.

## 8. Thiết kế lớp DecimalPolicy

Thay vì rải `setScale(2, HALF_UP)` ở mọi nơi, tập trung quy tắc làm tròn vào một value object bất biến:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class DecimalPolicy {
    private final int scale;
    private final RoundingMode rounding;

    public DecimalPolicy(int scale, RoundingMode rounding) {
        if (scale < 0 || scale > 4) {
            throw new IllegalArgumentException("Unsupported money scale");
        }
        if (rounding == null) {
            throw new IllegalArgumentException("Rounding mode is required");
        }
        this.scale = scale;
        this.rounding = rounding;
    }

    public BigDecimal money(BigDecimal raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Amount is required");
        }
        return raw.setScale(scale, rounding);
    }

    public BigDecimal percentOf(BigDecimal base,
                                BigDecimal percent) {
        if (base == null || percent == null) {
            throw new IllegalArgumentException("Value is required");
        }
        // Chia 100 chính xác bằng cách dời dấu thập phân.
        BigDecimal exact = base.multiply(percent).movePointLeft(2);
        return money(exact);
    }
}
~~~

Giới hạn `scale` từ 0 đến 4 là lựa chọn của bài tập, **không phải giới hạn của BigDecimal hay của tiền tệ nói chung**. Hệ thống thực tế phải có policy cho từng loại đơn vị, quy định làm tròn khác nhau ở từng giai đoạn nếu cần và hỗ trợ lưu vết phiên bản policy.

`movePointLeft(2)` tương đương phép chia đúng cho 100 theo hệ thập phân, vì 100 là lũy thừa của 10. Ví dụ không cần chia bằng dấu phẩy động, không cần tạo một giá trị `double` trung gian.

## 9. Capstone: chương trình tính hóa đơn đầy đủ

Đoạn mã sau có thể đặt trong file `InvoiceDemo.java`, dùng cú pháp và API tương thích Java 5. Để mã tự chứa, policy được đặt thành nested class thay vì phụ thuộc vào file của mục trước.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Arrays;
import java.util.List;

public final class InvoiceDemo {
    private InvoiceDemo() {
    }

    public static final class Policy {
        private final int scale;
        private final RoundingMode rounding;

        public Policy(int scale, RoundingMode rounding) {
            if (scale < 0 || scale > 4 || rounding == null) {
                throw new IllegalArgumentException("Invalid money policy");
            }
            this.scale = scale;
            this.rounding = rounding;
        }

        public BigDecimal money(BigDecimal input) {
            return input.setScale(scale, rounding);
        }

        public BigDecimal percentage(BigDecimal base,
                                     BigDecimal rate) {
            // exact percent, sau đó chỉ làm tròn một lần
            BigDecimal exact = base.multiply(rate).movePointLeft(2);
            return money(exact);
        }
    }

    public static final class Line {
        private final BigDecimal unitPrice;
        private final int quantity;

        public Line(BigDecimal unitPrice, int quantity) {
            if (unitPrice == null || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid unit price");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
            if (unitPrice.scale() > 4 || unitPrice.precision() > 13) {
                throw new IllegalArgumentException("Price exceeds input limits");
            }
            this.unitPrice = unitPrice;
            this.quantity = quantity;
        }

        public BigDecimal exactAmount() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public static final class Totals {
        public final BigDecimal subtotal;
        public final BigDecimal discount;
        public final BigDecimal taxable;
        public final BigDecimal tax;
        public final BigDecimal total;

        private Totals(BigDecimal subtotal, BigDecimal discount,
                       BigDecimal taxable, BigDecimal tax,
                       BigDecimal total) {
            this.subtotal = subtotal;
            this.discount = discount;
            this.taxable = taxable;
            this.tax = tax;
            this.total = total;
        }
    }

    private static void checkPercent(String name, BigDecimal value) {
        BigDecimal hundred = new BigDecimal("100");
        if (value == null || value.signum() < 0
                || value.compareTo(hundred) > 0
                || value.scale() > 4) {
            throw new IllegalArgumentException("Invalid " + name);
        }
    }

    public static Totals calculate(List<Line> lines,
                                   BigDecimal discountRate,
                                   BigDecimal taxRate,
                                   Policy policy) {
        if (lines == null || lines.isEmpty() || policy == null) {
            throw new IllegalArgumentException("Missing invoice data");
        }
        checkPercent("discountRate", discountRate);
        checkPercent("taxRate", taxRate);

        BigDecimal rawSubtotal = BigDecimal.ZERO;
        for (Line line : lines) {
            if (line == null) {
                throw new IllegalArgumentException("Null invoice line");
            }
            rawSubtotal = rawSubtotal.add(line.exactAmount());
        }

        // Ranh giới 1: tổng chính xác rồi làm tròn subtotal.
        BigDecimal subtotal = policy.money(rawSubtotal);
        // Ranh giới 2: làm tròn tiền chiết khấu.
        BigDecimal discount = policy.percentage(
                subtotal, discountRate);
        BigDecimal taxable = policy.money(subtotal.subtract(discount));
        // Ranh giới 3: làm tròn tiền thuế sau chiết khấu.
        BigDecimal tax = policy.percentage(taxable, taxRate);
        BigDecimal total = policy.money(taxable.add(tax));

        return new Totals(subtotal, discount, taxable, tax, total);
    }

    private static void expect(String label,
                               String expected,
                               BigDecimal actual) {
        BigDecimal wanted = new BigDecimal(expected);
        if (!wanted.equals(actual)) {
            throw new AssertionError(label + ": expected "
                    + wanted.toPlainString() + " but got "
                    + actual.toPlainString());
        }
    }

    public static void main(String[] args) {
        Policy policy = new Policy(2, RoundingMode.HALF_UP);
        List<Line> lines = Arrays.asList(
                new Line(new BigDecimal("9.99"), 2),
                new Line(new BigDecimal("39.99"), 1));

        Totals result = calculate(
                lines,
                new BigDecimal("10"),
                new BigDecimal("8.25"),
                policy);

        expect("subtotal", "59.97", result.subtotal);
        expect("discount", "6.00", result.discount);
        expect("taxable", "53.97", result.taxable);
        expect("tax", "4.45", result.tax);
        expect("total", "58.42", result.total);

        System.out.println("subtotal=" + result.subtotal.toPlainString());
        System.out.println("discount=" + result.discount.toPlainString());
        System.out.println("taxable=" + result.taxable.toPlainString());
        System.out.println("tax=" + result.tax.toPlainString());
        System.out.println("total=" + result.total.toPlainString());
    }
}
~~~

Điểm đáng chú ý:

- `Line` và `Policy` là immutable: các field `final`, không có setter; `BigDecimal` cũng immutable.
- `List<Line>` tận dụng generics, giảm cast sai kiểu.
- `RoundingMode` là enum, tránh các hằng số `BigDecimal.ROUND_*` kiểu `int` đã lỗi thời trong Java hiện đại.
- `rawSubtotal` được cộng chính xác trước khi gọi `policy.money`.
- Các bước chiết khấu và thuế chỉ nhận giá trị đã làm tròn từ bước trước, đúng theo hợp đồng bài học.
- `expect` dùng `equals` có chủ đích để kiểm tra **cả giá trị lẫn scale** của output; phần sau sẽ giải thích vì sao trong so sánh số học thông thường nên dùng `compareTo`.

### 9.1. Kết quả

~~~text
subtotal=59.97
discount=6.00
taxable=53.97
tax=4.45
total=58.42
~~~

Giải thích:

~~~text
subtotal = 9.99 × 2 + 39.99 × 1 = 59.97
discount exact = 59.97 × 10 / 100 = 5.997
discount rounded = 6.00
taxable = 59.97 - 6.00 = 53.97
tax exact = 53.97 × 8.25 / 100 = 4.452525
tax rounded = 4.45
total = 53.97 + 4.45 = 58.42
~~~

Không có phép chuyển đổi sang `double` trong đường đi tính toán.

## 10. Phép chia phải khai báo cách làm tròn

`BigDecimal.divide(BigDecimal)` yêu cầu kết quả thập phân có thể biểu diễn chính xác. Các phân số vô hạn tuần hoàn trong hệ thập phân sẽ gây `ArithmeticException` nếu không cung cấp quy tắc làm tròn.

~~~java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

// Có thể ném ArithmeticException: 1/3 không hữu hạn thập phân.
// BigDecimal invalid = one.divide(three);

BigDecimal rounded = one.divide(
        three, 4, RoundingMode.HALF_UP);

System.out.println(rounded.toPlainString()); // 0.3333
~~~

Nếu kết quả phải **chính xác tuyệt đối**, sử dụng phép chia không chỉ định làm tròn và xử lý exception như lỗi quy tắc dữ liệu, hoặc dùng `RoundingMode.UNNECESSARY` để xác minh phép chia có thể biểu diễn đúng ở scale đã chọn.

~~~java
BigDecimal exact = new BigDecimal("1")
        .divide(new BigDecimal("8"));
System.out.println(exact.toPlainString()); // 0.125

BigDecimal mustBeExact = new BigDecimal("12.30")
        .setScale(2, RoundingMode.UNNECESSARY); // hợp lệ
~~~

Không tự chọn `HALF_UP` cho mọi phép chia. Tỷ lệ phân bổ, giá đơn vị, thuế và số liệu khoa học có thể yêu cầu scale hoặc chế độ khác nhau. Chính sách phải được mô tả theo ngữ nghĩa nghiệp vụ.

## 11. Phân bổ phần dư: chia 10.00 cho ba đối tượng

Khi phân bổ một số tiền cố định cho nhiều đối tượng, phép chia và làm tròn độc lập có thể khiến tổng phần phân bổ khác số tiền gốc:

~~~text
10.00 / 3 = 3.33333...
round(3.33333..., 2, HALF_UP) = 3.33
3.33 + 3.33 + 3.33 = 9.99  // thiếu 0.01
~~~

Một chính sách thường dùng là làm việc trên số nguyên **đơn vị nhỏ nhất** rồi phát phần dư theo thứ tự cố định:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;

public final class MoneyAllocator {
    public static List<BigDecimal> allocate(BigDecimal amount,
                                             int recipients) {
        if (amount == null || amount.signum() < 0
                || recipients <= 0) {
            throw new IllegalArgumentException("Invalid allocation");
        }

        // Không tự làm tròn số tiền đầu vào khi phân bổ.
        BigDecimal normalized = amount.setScale(
                2, RoundingMode.UNNECESSARY);
        long cents = normalized.movePointRight(2).longValueExact();

        long base = cents / recipients;
        long extra = cents % recipients;
        List<BigDecimal> shares = new ArrayList<BigDecimal>();

        for (int i = 0; i < recipients; i++) {
            long units = base + (i < extra ? 1L : 0L);
            shares.add(BigDecimal.valueOf(units, 2));
        }
        return shares;
    }
}
~~~

Kết quả:

~~~text
allocate(10.00, 3) = [3.34, 3.33, 3.33]
sum = 10.00
~~~

Trong bài toán này, thứ tự người nhận xác định ai được cộng phần dư. Muốn công bằng qua nhiều kỳ, có thể thay đổi điểm bắt đầu phân bổ theo một quy tắc minh bạch, nhưng tổng từng kỳ vẫn phải được bảo toàn.

Ví dụ chỉ nhận amount không âm và đơn vị tiền có 2 chữ số thập phân. `longValueExact()` từ chối số lượng cent vượt giới hạn `long`; đây là hành vi chủ ý để tránh overflow. Nếu nghiệp vụ cho phép số tiền cực lớn hoặc giá trị âm (hoàn tiền), cần chính sách và kiểu biểu diễn phù hợp trước khi mở rộng.

## 12. Phân tích chuỗi số từ API, file và người dùng

Định dạng thập phân là một phần của hợp đồng dữ liệu. Ví dụ với API dùng dấu chấm làm dấu thập phân, có thể yêu cầu:

- Không có dấu phân cách hàng nghìn.
- Không có khoảng trắng đầu/cuối.
- Không dùng dấu cộng/trừ cho đơn giá không âm.
- Không dùng scientific notation như `1E5`.
- Tối đa 9 chữ số phần nguyên và 4 chữ số phần lẻ.

Ví dụ parser đơn giản cho hợp đồng đó:

~~~java
public static BigDecimal parseUnitPrice(String text) {
    if (text == null
            || !text.matches("(0|[1-9][0-9]{0,8})(\\.[0-9]{1,4})?")) {
        throw new IllegalArgumentException("Invalid decimal input");
    }
    return new BigDecimal(text);
}
~~~

Đây là quy tắc input của ví dụ, không phải regex tổng quát cho mọi ngôn ngữ và mọi sản phẩm. Nếu UI cho phép `1.234,56` theo locale, lớp giao diện phải parse bằng định dạng locale đã định, sau đó chuyển thành `BigDecimal` chính xác trước khi gọi domain service. Không âm thầm dựa vào default locale của server.

Nếu đọc từ JSON, database hoặc dịch vụ khác, cần thống nhất dạng serialization và ý nghĩa scale. Không chuyển qua `double` trên đường đi chỉ vì một framework mặc định xử lý JSON number bằng số thực nhị phân.

Với hệ thống nhiều tenant hoặc nhận input không tin cậy, giới hạn cả độ dài chuỗi, số chữ số, scale và độ lớn số. `BigDecimal` có thể tiêu thụ nhiều CPU/bộ nhớ nếu kẻ gọi gửi giá trị hoặc số mũ cực lớn.

## 13. So sánh BigDecimal: equals và compareTo

`BigDecimal.equals()` yêu cầu cùng **giá trị và scale**:

~~~java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));             // false
System.out.println(a.compareTo(b) == 0);     // true
~~~

Khi kiểm tra hai số tiền có bằng nhau **về mặt số học**, dùng `compareTo() == 0`. Khi muốn xác minh hợp đồng output có đúng scale 2, dùng `equals()` với expected scale 2 hoặc kiểm tra thêm `scale()`.

Không trộn tùy tiện `HashSet<BigDecimal>` (dùng `equals`) với `TreeSet<BigDecimal>` (dùng natural order/`compareTo`) nếu ứng dụng mong chúng phân nhóm số theo cùng một tiêu chí. Hai collection có thể nhận hai kết quả khác nhau đối với 2.0 và 2.00.

`stripTrailingZeros()` có thể làm thay đổi scale, thậm chí tạo scale âm cho số như 1000. Đừng gọi nó trước khi serialize số tiền nếu đầu ra phải giữ đúng hai chữ số thập phân.

## 14. Kiểm thử giá trị biên và property của phép tính

Ngoài happy path, cần kiểm tra:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Subtotal 0.335 + 0.335, HALF_UP scale 2 | Theo chính sách tổng trước: 0.67, không phải 0.68. |
| 2.345 ở scale 2, HALF_UP | 2.35. |
| 2.345 ở scale 2, HALF_EVEN | 2.34. |
| 2.355 ở scale 2, HALF_EVEN | 2.36. |
| -2.345 ở scale 2, HALF_UP | -2.35, minh họa rounding của số âm. |
| 1 chia 3 không chỉ định làm tròn | `ArithmeticException`. |
| 1 chia 3, scale 2, HALF_UP | 0.33. |
| Đơn giá âm, số lượng 0 | Từ chối tại validation. |
| Chiết khấu ngoài khoảng 0–100 | Từ chối. |
| Không có dòng hoặc có dòng null | Từ chối. |
| Chiết khấu 100% | Taxable và total bằng 0.00 theo chính sách bài học. |
| Phân bổ 10.00 cho ba người | Tổng các phần phải bằng 10.00. |
| Chuỗi `"0.10"` | Parse chính xác, không qua `double`. |
| Chuỗi `"1E9"` hoặc `"1,23"` | Bị từ chối bởi parser ví dụ. |

Các bất biến nên được kiểm tra với nhiều input hợp lệ:

~~~java
if (totals.subtotal.compareTo(
        totals.discount.add(totals.taxable)) != 0) {
    throw new AssertionError("Subtotal invariant violated");
}

if (totals.total.compareTo(
        totals.taxable.add(totals.tax)) != 0) {
    throw new AssertionError("Total invariant violated");
}

if (totals.total.scale() != 2) {
    throw new AssertionError("Output scale is not 2");
}
~~~

Đoạn code `totals` tham chiếu object kết quả từ ví dụ `InvoiceDemo`. Trong dự án thực tế, chuyển các kiểm tra thành unit tests và property-based tests; không cần giữ assert thủ công trong đường xử lý request production.

## 15. Sai lầm thường gặp trong tính toán thập phân

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| `new BigDecimal(0.1)` | Đưa xấp xỉ nhị phân vào nghiệp vụ thập phân. | Dùng `new BigDecimal("0.1")` hoặc unscaled integer. |
| Dùng `double` ở bước trung gian | Sai số trước khi làm tròn kết quả. | Giữ `BigDecimal` xuyên suốt. |
| Không chỉ định rounding mode khi chia vô hạn | Ném `ArithmeticException` bất ngờ. | Định nghĩa scale/mode rõ ràng tại phép chia. |
| Làm tròn mọi dòng rồi lại làm tròn subtotal dù hợp đồng yêu cầu tổng trước | Kết quả lệch so với chính sách. | Xác định ranh giới làm tròn bằng văn bản và code. |
| Dùng `MathContext` thay `setScale` mà không hiểu precision | Kết quả sai số chữ số phần lẻ. | Chọn cách làm tròn theo ý nghĩa nghiệp vụ. |
| Dùng `equals` để so sánh số học | 2.0 khác 2.00 dù giá trị bằng nhau. | Dùng `compareTo` cho số học. |
| Chia rồi làm tròn từng phần khi phân bổ | Tổng phân bổ không bằng số gốc. | Phân bổ phần dư trên đơn vị nhỏ nhất. |
| Nhầm `DOWN` và `FLOOR` | Sai với số âm. | Kiểm tra hướng làm tròn và test số âm. |
| Serialize số tiền qua `double` | Mất độ chính xác hoặc scale. | Truyền decimal string hoặc kiểu decimal chuẩn của hệ thống. |
| Mặc định mọi loại tiền có scale 2 | Sai quy ước của một số đơn vị tiền/điểm. | Chọn policy theo đơn vị và hợp đồng. |
| Đổi rounding policy mà không version | Hai dịch vụ có thể tính khác cùng đơn hàng. | Version hóa chính sách và kiểm thử tương thích. |
| Dùng `RoundingMode.UNNECESSARY` cho mọi phép tính | Exception ở bước thực sự cần làm tròn. | Dùng để **xác nhận exactness**, không thay thế policy làm tròn. |

## 16. Vận hành an toàn trong hệ thống thực tế

Các phép tính tiền thường đi qua nhiều service và tầng lưu trữ. Để có kết quả nhất quán:

1. **Chuẩn hóa contract:** quy định đơn vị tiền, scale, parser, thứ tự discount/tax, rounding mode và nơi làm tròn.
2. **Dùng chung policy:** các service và batch jobs phải sử dụng cùng logic hoặc cùng thông số đã version hóa.
3. **Kiểm tra nguồn dữ liệu:** nếu database dùng DECIMAL/NUMERIC, tránh map trường tiền sang `double`. Chọn kiểu truy xuất decimal thích hợp.
4. **Kiểm tra đầu vào:** giới hạn giá trị, scale, chữ số, số dòng và số lượng để tránh overflow nghiệp vụ hoặc tài nguyên quá lớn.
5. **Ghi dấu vết:** lưu policy version, input đã chuẩn hóa và các thành phần subtotal/discount/tax/total khi cần audit.
6. **Không tính lại bằng chính sách mới:** khi xuất lại chứng từ lịch sử, giữ giá trị đã xác nhận và policy tương ứng.
7. **Kiểm thử chéo:** gửi cùng bộ input qua API, batch, service và database để so sánh kết quả.
8. **Xử lý concurrency ở tầng giao dịch:** `BigDecimal` immutable không có nghĩa một tổng tiền dùng chung được cập nhật an toàn bởi nhiều thread. Nếu nhiều request cùng sửa invoice, cần transaction/locking/optimistic concurrency tại tầng dữ liệu.

Không sử dụng `BigDecimal` để thay thế kiểm soát tính hợp lệ của nghiệp vụ. Một phép tính chính xác về số học vẫn có thể sai nếu áp dụng nhầm tỷ lệ thuế, ngày hiệu lực, loại tiền hoặc thứ tự chiết khấu.

## 17. Bài tập mở rộng

**Bài 1 — Thay rounding policy.** Chạy lại ví dụ với `RoundingMode.HALF_EVEN`. Tạo bộ dữ liệu có trường hợp đúng nửa đơn vị để quan sát khác biệt với HALF_UP. Giải thích vì sao cùng mode không nhất thiết tạo khác biệt trên mọi input.

**Bài 2 — Chính sách dòng hàng.** Tạo `LineRoundingPolicy` làm tròn từng dòng trước khi cộng. Kiểm thử hai dòng 0.335 và so sánh subtotal 0.68 với 0.67 của chính sách bài học.

**Bài 3 — Loại tiền khác scale.** Đổi policy sang scale 0, kiểm tra số tiền đầu ra không có chữ số thập phân. Giải thích vì sao không chỉ thay số chữ số hiển thị mà còn thay ranh giới làm tròn nghiệp vụ.

**Bài 4 — Phân bổ chiết khấu.** Phân bổ một khoản discount tổng cho nhiều dòng hàng bằng đơn vị nhỏ nhất. Đảm bảo tổng phần phân bổ bằng khoản discount gốc, không phát sinh phần dư bị mất.

**Bài 5 — Refund.** Thiết kế quy tắc giá trị âm và điều chỉnh thuật toán phân bổ để xử lý hoàn tiền một cách rõ ràng. Bổ sung test kiểm tra hướng làm tròn và tổng phần phân bổ.

**Bài 6 — API boundary.** Viết parser nhận decimal string với giới hạn số chữ số/scale. Kiểm thử input gồm `"19.9900"`, `"19.99999"`, `"1E9"`, dấu phân cách hàng nghìn, khoảng trắng và số âm.

**Bài 7 — Regression theo policy version.** Tạo bảng golden cases gồm input, policy, các kết quả trung gian và output. Dùng bảng này so sánh hai phiên bản triển khai để phát hiện thay đổi ngoài ý muốn.

## 18. Ghi nhớ

Tính toán số thập phân cần **hai yếu tố độc lập**: biểu diễn chính xác bằng `BigDecimal` và **chính sách làm tròn được viết rõ**. Không đưa `double` vào đường đi tính tiền; tạo decimal từ chuỗi hoặc số nguyên đơn vị nhỏ nhất, giữ phép cộng/nhân chính xác cho đến các ranh giới làm tròn đã chọn. Dùng enum `RoundingMode`, `setScale` và `divide` với quy tắc rõ ràng; phân biệt scale và precision, `equals` và `compareTo`, và bảo toàn tổng khi phân bổ phần dư. Trong hệ thống thật, version hóa policy, kiểm thử từng ranh giới và đối chiếu số liệu giữa các service.

### Tài liệu tham khảo

- [Java SE API — BigDecimal](https://docs.oracle.com/javase/8/docs/api/java/math/BigDecimal.html): decimal arithmetic, scale, precision, division và các phép làm tròn.
- [Java SE API — RoundingMode](https://docs.oracle.com/javase/8/docs/api/java/math/RoundingMode.html): định nghĩa đầy đủ các chế độ làm tròn.
- [Java SE API — MathContext](https://docs.oracle.com/javase/8/docs/api/java/math/MathContext.html): giới hạn precision và rounding mode cho phép toán.
- [Java SE API — java.util.Currency](https://docs.oracle.com/javase/8/docs/api/java/util/Currency.html): thông tin currency metadata; không thay thế chính sách làm tròn nghiệp vụ.
