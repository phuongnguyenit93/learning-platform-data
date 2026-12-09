# Đơn vị đo, miền giá trị và chuyển đổi kiểu tường minh

## 1. Kiểu dữ liệu cần mô tả ý nghĩa của giá trị

Một kiểu như int, long hoặc BigDecimal cho biết cách biểu diễn số trong chương trình. Nhưng chỉ biết một giá trị là số chưa đủ để hiểu nó có ý nghĩa gì.

Ví dụ các giá trị sau đều có thể được biểu diễn bằng số:

- 12 mét chiều dài.
- 12 giây thời gian.
- 12 kilogram khối lượng.
- 12 phần trăm.
- 12.000 đồng tiền thanh toán.

Nếu tất cả đều là double hoặc BigDecimal, compiler có thể cho phép cộng mét với giây hoặc truyền số tiền vào tham số khoảng cách. Chương trình vẫn biên dịch nhưng ý nghĩa nghiệp vụ sai.

Một hệ thống khai báo tốt cần mô tả được:

- **Đại lượng:** chiều dài, khối lượng, thời gian, nhiệt độ, tiền tệ hoặc tốc độ.
- **Đơn vị:** mét, kilomet, giây, kilogram, độ C hoặc VND.
- **Miền giá trị:** dương, không âm, trong khoảng, số chữ số tối đa hoặc tập giá trị được phép.
- **Quy tắc chuyển đổi:** đổi đơn vị, đổi kiểu biểu diễn, làm tròn hoặc chuẩn hóa theo quy tắc đã công bố.

Khi các thông tin này trở thành một phần của kiểu và schema, hệ thống có thể phát hiện nhiều lỗi sớm hơn, giảm phép chuyển đổi ngầm và làm rõ hợp đồng giữa các thành phần.

## 2. Phân biệt kiểu biểu diễn, đại lượng, đơn vị và miền giá trị

Các khái niệm này bổ sung cho nhau:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Kiểu biểu diễn | Lưu giá trị bằng dạng dữ liệu nào? | int, long, BigDecimal |
| Đại lượng (quantity) | Giá trị đo hoặc mô tả điều gì? | Chiều dài, thời gian, khối lượng |
| Đơn vị (unit) | Đại lượng được biểu diễn theo chuẩn nào? | m, km, s, kg |
| Miền giá trị (value domain) | Giá trị nào được phép? | Chiều dài không âm, số lượng từ 1 đến 500 |
| Quy tắc chuyển đổi | Đổi biểu diễn hoặc đơn vị như thế nào? | km sang m, chuỗi sang số thập phân |

Ví dụ một khoảng cách có thể được mô tả là:

~~~text
Quantity: length
Representation: decimal
Unit: kilometre
Domain: greater than or equal to zero
Conversion: 1 km = 1000 m
~~~

Chỉ khai báo kiểu decimal chưa thể hiện những ràng buộc này. Chỉ ghi chú đơn vị trong tên biến cũng chưa tạo ra kiểm tra ở compile time hoặc runtime.

## 3. Đại lượng và thứ nguyên

Trong đo lường, thứ nguyên (dimension) mô tả bản chất vật lý của đại lượng. Một số thứ nguyên cơ bản thường gặp:

- Chiều dài: L.
- Khối lượng: M.
- Thời gian: T.
- Dòng điện: I.
- Nhiệt độ nhiệt động: Θ.
- Lượng chất: N.
- Cường độ sáng: J.

Các đại lượng dẫn xuất được tạo bằng phép nhân hoặc chia:

| Đại lượng | Quan hệ | Thứ nguyên |
| --- | --- | --- |
| Diện tích | Chiều dài × chiều dài | L² |
| Thể tích | Chiều dài³ | L³ |
| Vận tốc | Chiều dài / thời gian | L/T |
| Gia tốc | Vận tốc / thời gian | L/T² |
| Khối lượng riêng | Khối lượng / thể tích | M/L³ |
| Lực | Khối lượng × gia tốc | M·L/T² |

Thứ nguyên giúp kiểm tra một biểu thức có hợp lý về mặt đo lường hay không. Ví dụ không thể cộng vận tốc với khối lượng vì hai đại lượng khác thứ nguyên.

## 4. Đơn vị khác với thứ nguyên

Hai đơn vị có thể đo cùng một đại lượng nhưng có thang đo khác nhau:

- Mét và kilomet đều đo chiều dài.
- Giây và giờ đều đo thời gian.
- Gram và kilogram đều đo khối lượng.

Ngược lại, hai đơn vị có thể dùng cùng kiểu số nhưng đo hai đại lượng khác nhau. 5 mét và 5 giây có cùng giá trị số nhưng không thể hoán đổi.

Một phép chuyển đổi đơn vị hợp lệ phải giữ nguyên đại lượng và thay đổi cách biểu diễn:

~~~text
2.5 km = 2500 m
90 min = 5400 s
3 kg = 3000 g
~~~

Không thể đổi mét sang giây bằng một hệ số. Muốn liên hệ hai đại lượng, cần một mô hình khác như vận tốc: thời gian = quãng đường / vận tốc.

## 5. Vì sao dùng primitive number dễ tạo lỗi?

Một API có thể nhận hai tham số cùng kiểu:

~~~java
double calculateTravelCost(double distance, double pricePerHour) {
    return distance * pricePerHour;
}
~~~

Chữ ký này cho phép truyền kilomet vào distance dù hàm mong đợi mét, hoặc truyền giá tiền theo kilomet vào tham số pricePerHour. Compiler không thể phân biệt.

Một ví dụ khác:

~~~java
double distanceKm = 12.5;
double distanceMeters = 800;

double total = distanceKm + distanceMeters;
~~~

Biểu thức hợp lệ về cú pháp nhưng sai đơn vị. Kết quả 812.5 không có ý nghĩa nếu chưa chuyển hai giá trị về cùng đơn vị.

Tên biến như distanceKm giúp người đọc hiểu hơn nhưng không bảo đảm mọi caller tuân thủ quy ước. Semantic type hoặc value object có thể đưa đơn vị vào chữ ký hàm.

## 6. Semantic type và value object

Thay vì truyền số trần, tạo kiểu riêng cho từng khái niệm:

~~~java
public record Length(BigDecimal metres) {
}

public record DurationValue(BigDecimal seconds) {
}

public record Mass(BigDecimal kilograms) {
}
~~~

Khi đó một hàm có thể yêu cầu:

~~~java
Money calculateShippingCost(Length distance, Mass packageMass) {
    // Apply a shipping policy.
}
~~~

Không thể vô tình truyền DurationValue vào vị trí Length nếu không có chuyển đổi hoặc ép kiểu rõ ràng.

Value object nên:

- Bất biến sau khi tạo.
- Kiểm tra null và miền giá trị ở constructor hoặc factory.
- Đặt tên thể hiện đại lượng và đơn vị chuẩn.
- Cung cấp phép toán có ý nghĩa.
- Không để lộ trạng thái mutable.
- Quy định rõ equality, comparison và rounding.

Một wrapper không tự động làm mọi phép toán an toàn. Nếu public constructor cho phép giá trị âm hoặc method trả về số trần, hợp đồng vẫn có thể bị phá vỡ. Cần đóng gói invariant và chỉ cung cấp thao tác hợp lệ.

## 7. Đơn vị chuẩn bên trong và đơn vị tại biên

Một chiến lược phổ biến là chọn một đơn vị chuẩn cho mỗi đại lượng trong domain:

| Đại lượng | Đơn vị chuẩn minh họa |
| --- | --- |
| Chiều dài | Mét |
| Khối lượng | Kilogram |
| Thời lượng | Giây hoặc nanosecond tùy độ chính xác |
| Nhiệt độ tuyệt đối | Kelvin |
| Góc | Radian |

Khi nhận dữ liệu, adapter chuyển từ đơn vị bên ngoài sang đơn vị chuẩn. Core lưu và tính toán theo quy tắc thống nhất. Khi trả dữ liệu, adapter chuyển sang đơn vị mà API hoặc người dùng yêu cầu.

~~~text
External input
  2.5 km
      |
      v
Explicit conversion
  2500 m
      |
      v
Domain calculation in canonical unit
      |
      v
Explicit output conversion
  8202.10 ft
~~~

Đơn vị chuẩn giảm số trường hợp cần xử lý trong core. Tuy nhiên, không có một đơn vị chuẩn chung cho mọi đại lượng; cần chọn theo domain và yêu cầu độ chính xác.

## 8. Chuyển đổi tuyến tính giữa các đơn vị

Với nhiều đơn vị đo, chuyển đổi có dạng nhân với hệ số:

\[
v_{target} = v_{source} \times factor
\]

Ví dụ:

\[
1\ km = 1000\ m
\]

\[
3.2\ km = 3.2 \times 1000 = 3200\ m
\]

Đổi ngược:

\[
v_{km} = \frac{v_m}{1000}
\]

Các hệ số nên được lưu dưới dạng hằng số có kiểu và độ chính xác phù hợp, không rải rác dưới dạng literal trong nhiều nơi.

Ví dụ bảng hệ số chiều dài:

| Đơn vị | Số mét tương đương |
| --- | ---: |
| Millimetre | 0.001 |
| Centimetre | 0.01 |
| Metre | 1 |
| Kilometre | 1000 |
| Inch | 0.0254 |
| Foot | 0.3048 |

Không nên dùng hệ số làm tròn tùy tiện như 1 foot = 0.3 m trong phép tính cần độ chính xác. Hãy dùng hệ số chính xác theo định nghĩa và chỉ làm tròn ở điểm được quy định.

## 9. Ví dụ value object cho chiều dài trong Java

Một kiểu Length có thể lưu nội bộ bằng mét:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

enum LengthUnit {
    METRE("1"),
    KILOMETRE("1000"),
    CENTIMETRE("0.01"),
    MILLIMETRE("0.001"),
    FOOT("0.3048");

    private final BigDecimal metresPerUnit;

    LengthUnit(String metresPerUnit) {
        this.metresPerUnit = new BigDecimal(metresPerUnit);
    }

    BigDecimal metresPerUnit() {
        return metresPerUnit;
    }
}

public record Length(BigDecimal metres) {
    public Length {
        Objects.requireNonNull(metres, "metres");
        if (metres.signum() < 0) {
            throw new IllegalArgumentException("Length cannot be negative");
        }
        metres = metres.stripTrailingZeros();
    }

    public static Length of(BigDecimal value, LengthUnit unit) {
        Objects.requireNonNull(value, "value");
        Objects.requireNonNull(unit, "unit");
        return new Length(value.multiply(unit.metresPerUnit()));
    }

    public BigDecimal in(
            LengthUnit unit,
            int scale,
            RoundingMode roundingMode) {
        return metres.divide(
            unit.metresPerUnit(),
            scale,
            roundingMode
        );
    }
}
~~~

Sử dụng:

~~~java
Length route = Length.of(new BigDecimal("2.5"), LengthUnit.KILOMETRE);

BigDecimal metres = route.in(LengthUnit.METRE, 2, RoundingMode.UNNECESSARY);
BigDecimal feet = route.in(LengthUnit.FOOT, 3, RoundingMode.HALF_EVEN);
~~~

Giá trị nội bộ của route là 2500 mét. Đổi sang mét không cần làm tròn. Đổi sang foot có thể tạo số thập phân vô hạn hoặc dài hơn độ chính xác mong muốn, vì vậy caller phải chỉ định scale và rounding mode.

Ví dụ này chọn miền chiều dài không âm. Một số domain cho phép độ dời có dấu; khi đó nên dùng kiểu khác như SignedDistance hoặc Displacement thay vì nới lỏng invariant của Length.

## 10. Không phải mọi phép đổi đơn vị đều là nhân hệ số

Một số chuyển đổi có dạng affine, tức vừa nhân vừa cộng hoặc trừ một độ lệch. Nhiệt độ là ví dụ quan trọng.

Đổi nhiệt độ tuyệt đối:

\[
K = {}^\circ C + 273.15
\]

\[
{}^\circ F = {}^\circ C \times \frac{9}{5} + 32
\]

Vì vậy, không thể xử lý Celsius và Fahrenheit bằng cách chỉ nhân hệ số.

Ví dụ:

- 0 °C tương đương 273.15 K và 32 °F.
- 100 °C tương đương 373.15 K và 212 °F.

Đặc biệt cần phân biệt nhiệt độ tuyệt đối và độ chênh nhiệt độ:

- Chênh lệch 1 °C bằng chênh lệch 1 K.
- Chênh lệch 1 °F bằng chênh lệch 5/9 K.
- Khi chuyển nhiệt độ tuyệt đối, phải tính cả offset.

Không cộng một nhiệt độ tuyệt đối với một nhiệt độ tuyệt đối như thể chúng là hai khoảng cách. Cần định nghĩa phép toán theo ngữ nghĩa vật lý.

## 11. Kiểu riêng cho nhiệt độ tuyệt đối và chênh lệch nhiệt độ

Có thể biểu diễn hai khái niệm bằng hai kiểu:

~~~java
public record Temperature(BigDecimal kelvin) {
    public Temperature {
        Objects.requireNonNull(kelvin);
        if (kelvin.signum() < 0) {
            throw new IllegalArgumentException(
                "Absolute temperature cannot be below zero kelvin"
            );
        }
    }
}

public record TemperatureDelta(BigDecimal kelvinDifference) {
    public TemperatureDelta {
        Objects.requireNonNull(kelvinDifference);
    }
}
~~~

Các phép toán có ý nghĩa:

- Temperature + TemperatureDelta → Temperature.
- Temperature - Temperature → TemperatureDelta.
- TemperatureDelta + TemperatureDelta → TemperatureDelta.
- Temperature + Temperature không phải phép cộng thông thường hợp lệ.

Thiết kế kiểu giúp ngăn một số biểu thức sai ngay ở compile time. Miền giá trị tuyệt đối cũng được kiểm tra khi tạo object.

## 12. Đơn vị dẫn xuất và phép toán có thứ nguyên

Khi nhân hoặc chia đại lượng, đơn vị cũng phải được kết hợp:

\[
speed = \frac{length}{duration}
\]

\[
area = length \times length
\]

\[
density = \frac{mass}{volume}
\]

Ví dụ:

~~~text
100 km / 2 h = 50 km/h
~~~

Nếu đổi đơn vị:

~~~text
50 km/h
= 50 × 1000 m / 3600 s
≈ 13.8889 m/s
~~~

Một API đo lường tổng quát có thể mô hình hóa Unit, Quantity và phép toán thứ nguyên. Trong ứng dụng nghiệp vụ nhỏ, value object riêng cho Length, DurationValue và Speed thường đủ rõ. Trong hệ thống khoa học hoặc kỹ thuật có nhiều đơn vị dẫn xuất, thư viện đo lường chuyên dụng giúp tránh tự triển khai đại số đơn vị.

## 13. Thư viện đo lường và JSR 385

Java có hệ sinh thái thư viện cho Units of Measurement. JSR 385 định nghĩa Units of Measurement API; các implementation như Indriya cung cấp khả năng biểu diễn đơn vị, quantity và chuyển đổi.

Những thư viện này hữu ích khi ứng dụng phải xử lý:

- Nhiều hệ đơn vị.
- Đơn vị dẫn xuất và phép toán thứ nguyên.
- Chuyển đổi phức tạp.
- Kiểm tra tương thích đơn vị.
- Định dạng và parsing đại lượng.

Không nên tự viết một engine đơn vị tổng quát nếu domain chỉ có vài loại đại lượng đơn giản. Ngược lại, không nên duy trì hàng trăm hệ số và phép đổi rải rác nếu ứng dụng có nhiều đại lượng khoa học. Hãy chọn mức abstraction theo độ phức tạp thực tế.

## 14. Miền giá trị là một phần của kiểu

Đơn vị cho biết giá trị đo cái gì; miền giá trị cho biết giá trị nào hợp lệ.

Ví dụ:

| Kiểu domain | Miền giá trị |
| --- | --- |
| PositiveQuantity | Lớn hơn 0 |
| NonNegativeLength | Lớn hơn hoặc bằng 0 |
| Percentage | Từ 0 đến 100 |
| Probability | Từ 0 đến 1 |
| Age | Từ 0 đến giới hạn nghiệp vụ |
| PortNumber | Từ 1 đến 65535 |
| PageSize | Từ 1 đến mức tối đa được hỗ trợ |
| TemperatureKelvin | Không âm |

Nếu tất cả đều là int hoặc BigDecimal, mỗi caller phải nhớ kiểm tra lại. Value object có thể đóng gói điều kiện để mọi nơi dùng cùng một quy tắc.

## 15. Tạo kiểu cho miền giá trị trong Java

Ví dụ số lượng dương:

~~~java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than zero"
            );
        }
    }
}
~~~

Ví dụ phần trăm từ 0 đến 100:

~~~java
public record Percentage(BigDecimal value) {
    public Percentage {
        Objects.requireNonNull(value);
        if (value.compareTo(BigDecimal.ZERO) < 0
                || value.compareTo(new BigDecimal("100")) > 0) {
            throw new IllegalArgumentException(
                "Percentage must be between 0 and 100"
            );
        }
    }

    public static Percentage ofPercent(BigDecimal value) {
        return new Percentage(value);
    }
}
~~~

Kiểu Percentage này lưu theo thang 0 đến 100. Nếu một API hoặc thuật toán dùng tỷ lệ từ 0 đến 1, hãy đặt kiểu riêng như Fraction hoặc Probability. Không dùng cùng một BigDecimal cho hai quy ước rồi dựa vào tên biến.

## 16. Percentage và fraction không cùng thang biểu diễn

Hai giá trị:

- 25%.
- 0.25 dưới dạng fraction.

có thể biểu diễn cùng tỷ lệ nhưng không có cùng giá trị số.

Chuyển đổi:

\[
fraction = \frac{percentage}{100}
\]

\[
percentage = fraction \times 100
\]

Một lỗi thường gặp là lấy 25 rồi nhân trực tiếp với 100 để tính phần trăm, trong khi 25 đã là giá trị theo thang phần trăm. Tên kiểu và factory method nên thể hiện thang:

~~~java
public record Fraction(BigDecimal value) {
    public Fraction {
        Objects.requireNonNull(value);
        if (value.compareTo(BigDecimal.ZERO) < 0
                || value.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException(
                "Fraction must be between zero and one"
            );
        }
    }

    public static Fraction ofDecimal(BigDecimal value) {
        return new Fraction(value);
    }
}

Percentage percent = Percentage.ofPercent(new BigDecimal("25"));
Fraction fraction = Fraction.ofDecimal(new BigDecimal("0.25"));
~~~

Không nên cung cấp constructor public không phân biệt đơn vị đầu vào. Dùng factory method có tên nói rõ cách hiểu.

## 17. Phân biệt chuyển đổi kiểu và kiểm tra miền giá trị

Chuyển đổi kiểu (type conversion) thay đổi cách biểu diễn hoặc kiểu tĩnh của dữ liệu. Validation kiểm tra dữ liệu có được phép trong domain hay không.

Ví dụ:

- Chuỗi "42" có thể parse thành integer 42.
- Integer 42 có thể chuyển sang long.
- Giá trị 42 có thể không hợp lệ nếu miền chỉ cho phép 1 đến 10.

Ba thao tác này khác nhau:

~~~text
"42" --parse--> 42L --domain validation--> Accepted

"500" --parse--> 500L --domain validation--> Rejected
~~~

Parse thành công không chứng minh giá trị hợp lệ. Cast thành công về mặt cú pháp cũng không chứng minh giá trị không bị mất dữ liệu.

## 18. Chuyển đổi số trong Java: widening và narrowing

Java cho phép một số phép widening primitive conversion:

~~~java
int count = 10;
long larger = count;
double approximate = larger;
~~~

Chuyển int sang long không làm mất giá trị. Chuyển long sang double có thể mất độ chính xác với số nguyên rất lớn vì double chỉ biểu diễn chính xác mọi số nguyên trong một phạm vi hữu hạn.

Narrowing conversion có thể mất dữ liệu:

~~~java
long value = 130;
byte narrowed = (byte) value;
~~~

Phép cast có thể cho kết quả khác 130 do tràn miền byte. Không nên dùng cast như một phép validation.

Với BigDecimal:

~~~java
BigDecimal amount = new BigDecimal("12.75");
int exact = amount.intValueExact();
~~~

intValueExact ném ArithmeticException nếu có phần thập phân khác 0 hoặc giá trị không biểu diễn được bằng int. Đây là lựa chọn phù hợp khi mất dữ liệu là không được phép.

## 19. Parsing dữ liệu ngoài phải tường minh

Dữ liệu từ JSON, CSV, form hoặc message thường bắt đầu dưới dạng chuỗi hoặc kiểu JSON. Adapter nên parse theo một hợp đồng xác định:

~~~java
BigDecimal parseDecimal(String raw) {
    return new BigDecimal(raw);
}
~~~

Không nên dùng NumberFormat mặc định của máy nếu format có thể thay đổi theo locale. Ví dụ:

- 1,234 có thể có nghĩa một nghìn hai trăm ba mươi bốn.
- 1,234 cũng có thể có nghĩa một phẩy hai ba bốn.

API machine-to-machine thường nên dùng quy tắc số không phụ thuộc locale, chẳng hạn dấu chấm làm dấu thập phân và không có dấu phân nhóm. UI có thể format theo locale khi hiển thị, nhưng khi gửi dữ liệu phải tuân theo schema API.

Parsing nên báo lỗi rõ nếu chuỗi không hợp lệ, có đơn vị không được hỗ trợ hoặc chứa ký tự thừa.

## 20. Làm tròn là một quyết định nghiệp vụ

Một phép chuyển đổi có thể tạo kết quả thập phân vô hạn hoặc vượt số chữ số được lưu:

\[
1 / 3 = 0.333333\ldots
\]

Nếu hệ thống cắt hoặc làm tròn mà không có quy tắc, các thành phần có thể cho kết quả khác nhau.

Các chính sách thường gặp:

- HALF_UP: làm tròn về phía gần nhất, trường hợp giữa thì xa zero.
- HALF_EVEN: trường hợp giữa làm tròn về chữ số chẵn gần nhất.
- DOWN: bỏ phần dư theo hướng về zero.
- FLOOR: làm tròn về âm vô cùng.
- CEILING: làm tròn về dương vô cùng.
- UNNECESSARY: yêu cầu phép tính chính xác; ném lỗi nếu phải làm tròn.

Chính sách được chọn phụ thuộc domain và quy định nghiệp vụ. Không nên chọn HALF_UP hoặc HALF_EVEN chỉ vì đó là mặc định quen thuộc.

## 21. BigDecimal và scale

BigDecimal biểu diễn số thập phân chính xác theo giá trị và scale, nhưng equality có chi tiết dễ gây nhầm:

~~~java
new BigDecimal("1.0").equals(new BigDecimal("1.00")) // false
new BigDecimal("1.0").compareTo(new BigDecimal("1.00")) == 0 // true
~~~

equals so sánh cả scale; compareTo so sánh giá trị số. Value object cần quyết định equality theo ngữ nghĩa domain.

Không nên tạo BigDecimal từ double nếu cần giữ số thập phân người dùng nhập:

~~~java
new BigDecimal(0.1)
~~~

có thể chứa biểu diễn gần đúng của binary floating point. Nên dùng:

~~~java
new BigDecimal("0.1")
~~~

hoặc BigDecimal.valueOf(double) khi giá trị double đã được chấp nhận theo hợp đồng phù hợp.

## 22. Tiền tệ là miền giá trị đặc biệt

Money không chỉ là một số. Nó gồm ít nhất:

- Giá trị.
- Mã tiền tệ.
- Quy tắc độ chính xác hoặc minor unit.
- Chính sách rounding.

Ví dụ 100 USD và 100 VND không thể cộng trực tiếp nếu chưa có quy tắc quy đổi. Mỗi currency có quy tắc số chữ số thập phân và nghiệp vụ riêng.

Một kiểu tối thiểu:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
~~~

Phép cộng nên yêu cầu cùng currency:

~~~java
public Money add(Money other) {
    if (!currency.equals(other.currency)) {
        throw new IllegalArgumentException("Currency mismatch");
    }
    return new Money(amount.add(other.amount), currency);
}
~~~

Không tự động quy đổi tiền tệ trong phép cộng. Chuyển đổi ngoại tệ cần tỷ giá, nguồn tỷ giá, thời điểm hiệu lực, chiều quy đổi và rounding policy.

## 23. Currency conversion không giống đổi đơn vị vật lý

1 km luôn tương đương 1000 m theo định nghĩa. Nhưng 1 USD đổi được bao nhiêu VND phụ thuộc thị trường, nguồn tỷ giá và thời điểm.

Một kết quả quy đổi tiền cần giữ thông tin:

~~~java
public record ExchangeRate(
    Currency base,
    Currency quote,
    BigDecimal rate,
    Instant observedAt,
    String provider) {
}
~~~

Quy đổi phải xác định:

- Base currency và quote currency.
- Chiều nhân hay chia.
- Thời điểm lấy tỷ giá.
- Tỷ giá mua, bán hay tham chiếu.
- Phí hoặc spread có áp dụng không.
- Scale và rounding của kết quả.

Do tỷ giá là dữ liệu bên ngoài có thời gian, việc lấy rate thuộc application shell. Core có thể tính kết quả thuần khi nhận rate snapshot rõ ràng làm input.

## 24. Thời điểm và thời lượng là hai kiểu khác nhau

Một thời điểm (point in time) và một khoảng thời gian (duration) không thể thay thế nhau:

- Instant biểu diễn một thời điểm trên timeline.
- Duration biểu diễn khoảng thời gian giữa hai thời điểm.
- LocalDate biểu diễn ngày lịch không kèm múi giờ.
- LocalDateTime biểu diễn ngày giờ địa phương nhưng không xác định duy nhất một instant nếu thiếu zone/offset.
- ZonedDateTime mang thông tin múi giờ.

Ví dụ:

~~~java
Instant startedAt = Instant.parse("2026-03-01T10:00:00Z");
Instant finishedAt = Instant.parse("2026-03-01T10:05:30Z");
Duration elapsed = Duration.between(startedAt, finishedAt);
~~~

elapsed là 5 phút 30 giây. Không nên cộng một Duration vào một số nguyên rồi giả định đó là thời điểm nếu chưa quy định đơn vị.

## 25. Ngày lịch không luôn bằng 24 giờ

Một ngày lịch trong múi giờ có thể có 23 hoặc 25 giờ khi chuyển đổi giờ mùa hè. Vì vậy:

- "Thêm 24 giờ" là phép cộng duration.
- "Ngày mai cùng giờ địa phương" là phép tính lịch theo timezone.

Hai ý định này khác nhau.

Nếu hợp đồng nói thời hạn là 48 giờ, dùng Duration. Nếu nói hết hạn vào 9 giờ sáng ngày kế tiếp theo giờ Việt Nam, cần LocalDate/LocalTime và ZoneId phù hợp.

Không lưu LocalDateTime rồi tự coi nó là UTC hoặc một instant mà không có quy tắc. Cần yêu cầu offset hoặc timezone tại ranh giới dữ liệu nếu ý nghĩa là một thời điểm toàn cầu.

## 26. Đơn vị dữ liệu: bit, byte và tiền tố SI/IEC

Trong hệ thống phần mềm, các đơn vị dung lượng và tốc độ cũng dễ bị nhầm:

- bit (b) khác byte (B); 1 byte = 8 bit.
- kB theo SI là 1000 byte.
- KiB theo IEC là 1024 byte.
- MB và MiB cũng khác nhau.
- Mb/s là megabit mỗi giây; MB/s là megabyte mỗi giây.

Ví dụ:

~~~text
100 Mb/s = 12.5 MB/s
1 MiB = 1,048,576 bytes
1 MB = 1,000,000 bytes
~~~

Nếu API nhận tốc độ mạng nhưng đặt tên bandwidthMbps trong khi caller truyền MB/s, lỗi có thể gây tính toán sai đáng kể. Tên kiểu và đơn vị phải được ghi rõ.

## 27. Góc: đơn vị có ý nghĩa dù thứ nguyên toán học đặc biệt

Trong toán học, radian có thể được xem là đại lượng không thứ nguyên vì nó là tỷ số giữa độ dài cung và bán kính. Nhưng trong ứng dụng, độ và radian vẫn có ý nghĩa khác nhau:

\[
180^\circ = \pi\ rad
\]

Nếu API nhận double angle, caller có thể truyền độ vào hàm mong đợi radian. Một kiểu Angle hoặc tên phương thức rõ ràng giúp ngăn lỗi:

~~~java
Angle angle = Angle.ofDegrees(new BigDecimal("90"));
double radians = angle.toRadians();
~~~

Không nên dựa vào việc đơn vị có thứ nguyên vật lý hay không để quyết định có cần semantic type.

## 28. Kiểu đơn vị ghép và rate

Một rate có thể biểu diễn lượng này trên một đơn vị khác:

- Giá trên kilomet.
- Request trên giây.
- Byte trên giây.
- Lượng nhiên liệu trên 100 kilomet.

Ví dụ 8 lít/100 km là mức tiêu thụ nhiên liệu. Nếu lưu chỉ số 8 dưới kiểu generic decimal, code có thể nhầm với 8 lít/giờ.

Có thể tạo value object riêng:

~~~java
public record FuelConsumption(BigDecimal litresPer100Km) {
}

public record DataRate(BigDecimal bytesPerSecond) {
}
~~~

Với domain có nhiều phép toán rate, có thể mô hình hóa tử số và mẫu số bằng quantity type tổng quát. Với ứng dụng nhỏ, kiểu chuyên biệt thường dễ hiểu hơn một generic unit engine tự viết.

## 29. SQL: kiểu cột và constraint không tự mang đủ ngữ nghĩa đơn vị

Database có thể khai báo:

~~~sql
CREATE TABLE shipment (
    id BIGINT PRIMARY KEY,
    distance_km DECIMAL(12, 3) NOT NULL,
    weight_kg DECIMAL(12, 3) NOT NULL,
    CHECK (distance_km >= 0),
    CHECK (weight_kg >= 0)
);
~~~

Kiểu DECIMAL và CHECK constraint bảo vệ biểu diễn số và miền giá trị. Nhưng database vẫn không hiểu distance_km là chiều dài và weight_kg là khối lượng theo một hệ đơn vị nếu schema không thể hiện quy ước đó.

Tên cột có hậu tố đơn vị giúp đọc dễ hơn. Có thể bổ sung comment, domain type, enum unit hoặc bảng metadata khi hệ thống cần nhiều đơn vị.

Nếu cho phép người dùng chọn đơn vị, lưu cả value và unit:

~~~sql
CREATE TABLE measurements (
    id BIGINT PRIMARY KEY,
    quantity_type VARCHAR(40) NOT NULL,
    numeric_value DECIMAL(24, 9) NOT NULL,
    unit_code VARCHAR(16) NOT NULL
);
~~~

Ứng dụng phải xác thực unit_code tương thích với quantity_type. Không cho phép lưu "5 kg" dưới quantity_type = LENGTH.

## 30. JSON và API schema nên truyền đơn vị ra sao?

Một payload chỉ có số:

~~~json
{
  "distance": 12.5
}
~~~

không cho biết 12.5 là mét, kilomet hay mile.

Hợp đồng tường minh:

~~~json
{
  "distance": {
    "value": "12.5",
    "unit": "km"
  }
}
~~~

Hoặc nếu API cố định một đơn vị:

~~~json
{
  "distanceMeters": 12500
}
~~~

Hai cách đều có thể hợp lệ. Cách thứ nhất linh hoạt hơn nhưng cần validate unit. Cách thứ hai đơn giản cho consumer nhưng đơn vị phải được giữ cố định và tài liệu hóa.

Với giá trị decimal cần độ chính xác, biểu diễn chuỗi thập phân trong JSON có thể tránh việc client dùng binary floating point làm thay đổi giá trị. Hợp đồng phải quy định định dạng, dấu thập phân và miền chữ số.

## 31. Schema có thể mô tả miền giá trị

Một schema request có thể mô tả:

- Kiểu số.
- Giá trị tối thiểu/tối đa.
- Độ dài chuỗi.
- Pattern.
- Enum.
- Trường bắt buộc.
- Cấu trúc lồng nhau.

Ví dụ JSON Schema:

~~~json
{
  "type": "object",
  "properties": {
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 500
    },
    "distance": {
      "type": "object",
      "properties": {
        "value": {
          "type": "number",
          "minimum": 0
        },
        "unit": {
          "type": "string",
          "enum": ["m", "km", "mi"]
        }
      },
      "required": ["value", "unit"],
      "additionalProperties": false
    }
  },
  "required": ["quantity", "distance"]
}
~~~

Schema kiểm tra cấu trúc và miền giá trị cơ bản. Quy tắc tương thích giữa quantity type và unit có thể cần validation nghiệp vụ bổ sung. Không nên cho rằng chỉ khai báo enum unit là đã bảo đảm mọi tổ hợp đại lượng/đơn vị hợp lệ.

## 32. Chuyển đổi tại ranh giới hệ thống

Một kiến trúc có thể phân chia trách nhiệm:

~~~text
JSON / CSV / SQL / Message
          |
          v
Parsing and structural validation
          |
          v
Explicit unit/type conversion
          |
          v
Domain value objects
          |
          v
Business rules
          |
          v
Output mapping and serialization
~~~

Adapter chịu trách nhiệm chuyển từ kiểu bên ngoài sang kiểu domain. Domain không nên nhận chuỗi "12.5 km" rồi tự parse ở mọi nơi.

Tương tự, khi trả API, adapter chuyển domain value về schema công bố. Nếu API cố định đơn vị mét, adapter luôn xuất mét; nếu API hỗ trợ nhiều đơn vị, adapter xuất cả value và unit.

## 33. Không dùng tên biến để thay thế hợp đồng kiểu

Tên như amountInCents, distanceKm hoặc timeoutMs hữu ích, nhưng không đủ nếu nhiều module trao đổi dữ liệu.

Một kiểu riêng có thể làm rõ:

~~~java
public record Timeout(Duration value) {
    public Timeout {
        Objects.requireNonNull(value);
        if (value.isNegative() || value.isZero()) {
            throw new IllegalArgumentException(
                "Timeout must be positive"
            );
        }
    }
}
~~~

Hàm:

~~~java
Response callService(Endpoint endpoint, Timeout timeout) {
    // Execute request with an explicit duration.
}
~~~

Caller không thể truyền một số nguyên không rõ đơn vị vào timeout. Factory method có thể hỗ trợ:

~~~java
Timeout timeout = new Timeout(Duration.ofMillis(500));
~~~

Đây là cách biểu diễn đơn vị ở cấp domain thay vì quy ước ngầm trong tên biến.

## 34. Null, Optional và miền giá trị

Giá trị null thường bị nhầm với số 0 hoặc giá trị mặc định:

- Không có số đo.
- Đã đo và kết quả bằng 0.
- Không áp dụng.
- Chưa biết.

Đây là các trạng thái khác nhau. Không nên thay mọi null bằng 0 nếu 0 có ý nghĩa nghiệp vụ.

Có thể dùng Optional ở API Java phù hợp, hoặc một kiểu trạng thái rõ hơn:

~~~java
public sealed interface MeasurementResult
        permits Measured, NotMeasured, NotApplicable {
}

public record Measured(Length value)
        implements MeasurementResult {
}

public record NotMeasured(String reason)
        implements MeasurementResult {
}

public record NotApplicable()
        implements MeasurementResult {
}
~~~

Một kiểu như vậy giúp consumer xử lý đầy đủ trạng thái thay vì đoán ý nghĩa của null.

## 35. Chuyển đổi phải bảo toàn invariant

Sau khi chuyển đổi, giá trị vẫn phải nằm trong miền hợp lệ:

- Chiều dài không âm vẫn không âm sau chuyển đổi.
- Số lượng nguyên không được biến thành phân số.
- Tiền không được vượt độ chính xác cho phép.
- Nhiệt độ tuyệt đối không thấp hơn giới hạn vật lý của domain.
- Tốc độ không được chia cho duration bằng zero.

Một phép đổi có thể tạo giá trị ngoài miền do rounding hoặc do input sai. Phải kiểm tra sau chuyển đổi nếu invariant có thể bị ảnh hưởng.

Không nên âm thầm clamp giá trị:

~~~java
int safe = Math.max(0, input);
~~~

nếu nghiệp vụ cần từ chối dữ liệu âm. Clamp chỉ phù hợp khi đó là quy tắc đã công bố, ví dụ giới hạn thanh âm lượng trong UI.

## 36. Schema evolution khi thay đổi đơn vị

Thay đổi đơn vị của một field là thay đổi hợp đồng, ngay cả khi kiểu dữ liệu vẫn là number.

Ví dụ phiên bản đầu trả:

~~~json
{
  "distance": 12.5
}
~~~

Consumer hiểu là kilomet. Nếu server đổi sang mét mà giữ nguyên tên và kiểu, consumer sẽ diễn giải sai mà không có lỗi parse.

Các cách quản lý:

- Đặt tên field có đơn vị như distanceMeters.
- Gửi value và unit tường minh.
- Version schema khi thay đổi quy ước.
- Giữ adapter tương thích cho consumer cũ.
- Không thay đổi default unit mà không thông báo.

Tương tự, thay đổi scale tiền, quy tắc làm tròn hoặc thang percentage cũng có thể là breaking change dù JSON vẫn hợp lệ.

## 37. Kiểm thử chuyển đổi đơn vị

Các test nên bao gồm:

1. Chuyển đổi xuôi và ngược giữa các đơn vị tương thích.
2. Giá trị zero và giá trị biên.
3. Số thập phân có nhiều chữ số.
4. Quy tắc rounding ở trường hợp giữa.
5. Chuyển đổi nhiệt độ tuyệt đối và delta.
6. Đơn vị không tương thích phải bị từ chối.
7. Đơn vị không biết hoặc sai mã phải bị từ chối.
8. Overflow hoặc narrowing conversion phải phát hiện được.
9. Parsing theo locale và format API.
10. Serialization giữ nguyên đơn vị và scale theo hợp đồng.

### Round-trip property

Với một đại lượng và hai đơn vị tương thích:

\[
convert(convert(x, A, B), B, A) \approx x
\]

Kết quả có thể chỉ xấp xỉ nếu phép chuyển đổi làm tròn. Test cần định nghĩa tolerance hoặc rounding policy; không nên assert equality tuyệt đối khi domain không bảo đảm điều đó.

### Kiểm tra thứ nguyên

Với thư viện unit-aware, kiểm tra phép cộng giữa hai quantity khác thứ nguyên phải thất bại. Với value object tự viết, thiết kế API sao cho không có method nhận đại lượng sai kiểu.

## 38. Ví dụ hoàn chỉnh: nhận khoảng cách từ API và tính phí vận chuyển

Payload:

~~~json
{
  "distance": {
    "value": "2.5",
    "unit": "km"
  },
  "packageMass": {
    "value": "1.2",
    "unit": "kg"
  }
}
~~~

DTO ở ranh giới:

~~~java
public record QuantityRequest(String value, String unit) {
}

public record ShippingRequest(
        QuantityRequest distance,
        QuantityRequest packageMass) {
}
~~~

Adapter parse và chuyển đổi:

~~~java
Length parseLength(QuantityRequest request) {
    BigDecimal value = new BigDecimal(request.value());
    LengthUnit unit = switch (request.unit()) {
        case "m" -> LengthUnit.METRE;
        case "km" -> LengthUnit.KILOMETRE;
        case "cm" -> LengthUnit.CENTIMETRE;
        default -> throw new IllegalArgumentException(
            "Unsupported length unit"
        );
    };
    return Length.of(value, unit);
}
~~~

Domain policy:

~~~java
public Money calculateShipping(
        Length distance,
        Mass packageMass,
        ShippingPolicy policy) {
    return policy.priceFor(distance, packageMass);
}
~~~

Trong ví dụ, parser không chấp nhận một unit bất kỳ; nó chỉ ánh xạ mã được hỗ trợ sang kiểu unit. Domain policy nhận Length và Mass đã được chuẩn hóa. Nếu cần mở rộng mile hoặc pound, chỉ adapter và bảng chuyển đổi có kiểm soát phải được cập nhật; các quy tắc tính phí vẫn làm việc với kiểu domain.

## 39. Anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách thay thế |
| --- | --- | --- |
| Dùng double cho mọi đại lượng | Trộn đơn vị và mất chính xác | Semantic type/value object |
| Dựa vào tên biến có hậu tố đơn vị | Caller có thể truyền nhầm | Kiểu riêng hoặc quantity type |
| Cộng hai giá trị khác đơn vị | Kết quả vô nghĩa | Chuẩn hóa về cùng unit trước |
| Coi currency như unit vật lý cố định | Bỏ qua tỷ giá và thời điểm | Money + ExchangeRate snapshot |
| Dùng cast để kiểm tra miền | Tràn hoặc mất dữ liệu | Exact conversion và validation |
| Làm tròn ở nhiều tầng | Sai lệch tích lũy | Một rounding policy rõ |
| Dùng LocalDateTime như instant | Sai khi thiếu zone/offset | Instant hoặc ZonedDateTime phù hợp |
| Nhầm MB với MiB | Sai dung lượng/tốc độ | Dùng mã unit rõ |
| Đổi default unit mà không version | Consumer hiểu sai giá trị | Version schema hoặc unit field |
| Dùng null thay cho nhiều trạng thái | Không rõ zero/chưa biết/không áp dụng | Kiểu kết quả tường minh |
| Viết thư viện unit tổng quát cho domain nhỏ | Tăng độ phức tạp không cần thiết | Value object chuyên biệt |

## 40. Checklist thiết kế kiểu và schema có đơn vị

Khi thêm một đại lượng vào hệ thống, hãy xác định:

- Đại lượng thuộc loại nào?
- Đơn vị được nhận và trả là gì?
- Domain có một đơn vị chuẩn không?
- Giá trị có thể âm, zero hoặc null không?
- Giới hạn min/max và độ chính xác là gì?
- Có phép toán nào hợp lệ giữa các đại lượng?
- Chuyển đổi có tuyến tính hay có offset?
- Có cần rounding không, và áp dụng ở tầng nào?
- Giá trị có phụ thuộc locale, timezone hoặc tỷ giá không?
- API/DB/schema biểu diễn unit tường minh hay cố định?
- Parsing và validation được thực hiện ở boundary nào?
- Thay đổi unit có cần version schema không?
- Có test round-trip, dimension compatibility và edge cases không?

## Kết luận

Đơn vị đo, thứ nguyên và miền giá trị là một phần của ý nghĩa dữ liệu. Khi chỉ dùng primitive number, chương trình khó phân biệt mét với giây, phần trăm với fraction, tiền với số lượng hoặc thời điểm với thời lượng. Semantic type và value object đưa những khác biệt đó vào hợp đồng của chương trình; schema và database constraint bổ sung kiểm tra ở ranh giới lưu trữ và trao đổi.

Chuyển đổi cần được thực hiện tường minh, giữ nguyên invariant và có chính sách độ chính xác rõ ràng. Đổi đơn vị vật lý có thể dùng hệ số xác định; nhiệt độ cần xử lý offset; currency cần tỷ giá có thời điểm; thời gian cần phân biệt instant với duration và ngày lịch. Khi domain type, schema, parser và adapter cùng thống nhất quy ước, engine và compiler có thể giúp phát hiện nhiều lỗi trước khi chúng trở thành sai lệch nghiệp vụ.
