# Kiểm thử biên số nguyên, số thực, NaN và vô cực

Khi kiểm tra mã xử lý số, các ca thông thường như `10`, `20` hay `3.5` chưa đủ để phát hiện lỗi. Lỗi thường xuất hiện ở ngay ranh giới kiểu dữ liệu, khi phép tính tràn hoặc hụt miền biểu diễn, khi số thực có giá trị đặc biệt, hoặc khi một phép ép kiểu âm thầm làm mất thông tin.

Primitive Patterns từng được preview từ Java 23 đến Java 27 để kiểm tra phép chuyển đổi số có bảo toàn thông tin hay không. Ngày 09/11/2026, nhóm phụ trách đặc tả Java thông báo dừng phát triển, rút JEP dự thảo cho preview lần thứ sáu và loại bỏ tính năng khỏi JDK 28, kể cả khi bật `--enable-preview`. Vì vậy, bài thực hành này tập trung vào các quy tắc số học Java và cách kiểm thử các hàm chuyển đổi bằng API ổn định. Các quy tắc về biên số nguyên, IEEE 754, `NaN` và vô cực vẫn áp dụng độc lập với Primitive Patterns. <https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html>

## 1. Lập danh sách giá trị biên

Một bộ kiểm thử tốt nên bao gồm giá trị ngay tại biên, giá trị gần nhất nằm bên trong và giá trị gần nhất nằm bên ngoài. Với số nguyên, ta có thể biểu diễn chính xác các giá trị kề biên bằng phép cộng/trừ 1. Với số thực, nên dùng `Math.nextUp` và `Math.nextDown` để lấy số biểu diễn kế tiếp thay vì tự chọn một epsilon tùy ý.

| Nhóm | Giá trị cần kiểm thử | Điều cần xác nhận |
| --- | --- | --- |
| `byte` | `Byte.MIN_VALUE`, `Byte.MAX_VALUE`, `MIN_VALUE - 1`, `MAX_VALUE + 1` | Hai đầu biên hợp lệ; hai giá trị ngoài biên bị từ chối trước khi ép kiểu |
| `int` | `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, số ngay dưới/trên hai biên | Chuyển `long` sang `int` không âm thầm tràn |
| `float` | `Float.MIN_VALUE`, `Float.MIN_NORMAL`, `Float.MAX_VALUE` | Phân biệt subnormal, normal và giá trị hữu hạn lớn nhất |
| `double` sang `float` | Giá trị biểu diễn chính xác, giá trị cần làm tròn, giá trị hụt/tràn miền | Kiểm tra cả độ chính xác lẫn miền biểu diễn |
| Số đặc biệt | `NaN`, `POSITIVE_INFINITY`, `NEGATIVE_INFINITY` | Không coi các giá trị này là số hữu hạn hoặc giá trị nguyên hợp lệ |
| Số 0 | `+0.0`, `-0.0` | Phân biệt bằng bit khi nghiệp vụ cần giữ dấu của số 0 |

## 2. Hiểu hành vi của phép ép kiểu trước khi viết test

Phép ép kiểu thu hẹp giữa các kiểu nguyên thủy trong Java không tự ném ngoại lệ khi mất dữ liệu. Vì vậy, nếu nghiệp vụ yêu cầu giá trị phải nằm trong miền đích, hãy kiểm tra trước khi ép kiểu.

### Số nguyên sang số nguyên nhỏ hơn

Phép ép `int` sang `byte` loại bỏ các bit cao, không kiểm tra miền:

```java
System.out.println((byte) 127);  // 127
System.out.println((byte) 128);  // -128
System.out.println((byte) 255);  // -1
```

`128` và `255` không nằm trong miền `byte`, nhưng phép ép kiểu vẫn trả về kết quả. Một hàm chuyển đổi có kiểm tra có thể trả về `Optional` để thể hiện trường hợp không hợp lệ:

```java
import java.util.Optional;

static Optional<Byte> toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return Optional.empty();
    }
    return Optional.of((byte) value);
}
```

Với `long` sang `int`, dùng `Math.toIntExact` nếu muốn nhận `ArithmeticException` khi giá trị vượt miền `int`:

```java
int id = Math.toIntExact(longId);
```

API này kiểm tra tràn miền. Nó không thay thế các kiểm tra nghiệp vụ khác như ID phải dương hay phải tồn tại.

Phép cộng, trừ, nhân và đổi dấu trên `int`/`long` cũng có thể tràn mà không tự ném ngoại lệ. Khi kết quả phải nằm trong miền kiểu, dùng các phương thức kiểm tra như `Math.addExact`, `Math.subtractExact`, `Math.multiplyExact` và `Math.negateExact`:

```java
int next = Math.addExact(current, 1);
long total = Math.multiplyExact(unitPrice, quantity);
```

Các phương thức này ném `ArithmeticException` khi kết quả không biểu diễn được. Kiểm thử cả `MAX_VALUE + 1` và `MIN_VALUE - 1`; chỉ thử tràn theo một chiều sẽ bỏ sót lỗi ở chiều còn lại.

### Số thực sang số nguyên

Phép ép `double` hoặc `float` sang kiểu nguyên làm tròn về 0, tức bỏ phần thập phân. Các giá trị đặc biệt được chuyển như sau:

| Giá trị nguồn | Ép sang `int` |
| --- | ---: |
| `12.9d` | `12` |
| `-12.9d` | `-12` |
| `Double.NaN` | `0` |
| `Double.POSITIVE_INFINITY` | `Integer.MAX_VALUE` |
| `Double.NEGATIVE_INFINITY` | `Integer.MIN_VALUE` |
| Số hữu hạn lớn hơn `Integer.MAX_VALUE` | `Integer.MAX_VALUE` |
| Số hữu hạn nhỏ hơn `Integer.MIN_VALUE` | `Integer.MIN_VALUE` |

Hành vi này được quy định trong JLS về narrowing primitive conversion. Do đó, không dùng `(int) value` để xác nhận rằng một giá trị là số nguyên hợp lệ; hãy kiểm tra hữu hạn, miền giá trị và phần thập phân trước.

### `double` sang `float`

Phép ép từ `double` sang `float` làm tròn theo quy tắc IEEE 754. Kết quả có thể mất độ chính xác, thành vô cực nếu tràn miền, hoặc thành số 0 nếu hụt miền. `NaN` vẫn thành `NaN`, còn vô cực giữ nguyên dấu.

```java
float rounded = (float) 0.1d;
float overflow = (float) (Double.MAX_VALUE);
float underflow = (float) (Double.MIN_VALUE);

System.out.println(rounded);  // Giá trị float gần nhất với 0.1d
System.out.println(overflow); // Infinity
System.out.println(underflow); // 0.0
```

Nếu cần kiểm tra giá trị có thể biểu diễn chính xác bằng `float`, phải chuyển ngược về `double` và so sánh biểu diễn, thay vì chỉ so sánh gần đúng.

## 3. Nhận biết `NaN`, vô cực, subnormal và signed zero

Các API `Float` và `Double` cung cấp những phương thức kiểm tra đã ổn định:

```java
Double.isFinite(value);    // false với NaN và ±Infinity
Double.isNaN(value);       // chỉ true với NaN
Double.isInfinite(value);  // true với +Infinity hoặc -Infinity

Float.isFinite(value);
Float.isNaN(value);
Float.isInfinite(value);
```

`NaN` có một số tính chất dễ làm điều kiện kiểm tra sai:

```java
double value = Double.NaN;

System.out.println(value == value); // false
System.out.println(value < 0.0d);   // false
System.out.println(value > 0.0d);   // false
System.out.println(value != value); // true
```

Không phát hiện `NaN` bằng cách so sánh với chính nó trong mã nghiệp vụ; dùng `Double.isNaN` hoặc `Float.isNaN`. Các phép so sánh `<`, `>`, `<=`, `>=` với `NaN` đều không cho kết quả `true`, vì vậy một chuỗi `if` kiểm tra khoảng có thể vô tình rơi xuống nhánh cuối mà không phân biệt `NaN`.

Vô cực có thể xuất hiện khi phép tính dấu phẩy động tràn miền hoặc chia một số hữu hạn khác 0 cho số 0. Hãy kiểm tra `isFinite` nếu đầu vào nghiệp vụ chỉ chấp nhận giá trị hữu hạn. Nếu cần phân biệt dấu, dùng `isInfinite` và so sánh với `Double.POSITIVE_INFINITY` hoặc `Double.NEGATIVE_INFINITY`.

`Float.MIN_VALUE` và `Double.MIN_VALUE` là số dương subnormal nhỏ nhất khác 0, không phải số normal nhỏ nhất. Các giá trị normal nhỏ nhất là `Float.MIN_NORMAL` và `Double.MIN_NORMAL`. Test nên bao gồm cả hai vùng vì độ chính xác tương đối và khoảng cách giữa các số biểu diễn thay đổi đáng kể gần 0.

Java cũng có hai giá trị zero dấu dương và âm. Chúng so sánh bằng nhau bằng `==`, nhưng có bit dấu khác nhau:

```java
double positiveZero = +0.0d;
double negativeZero = -0.0d;

System.out.println(positiveZero == negativeZero); // true
System.out.println(Double.doubleToRawLongBits(positiveZero)
        == Double.doubleToRawLongBits(negativeZero)); // false
System.out.println(1.0d / positiveZero); // Infinity
System.out.println(1.0d / negativeZero); // -Infinity
```

Nếu hệ thống cần bảo toàn dấu zero, hãy kiểm tra bit bằng `doubleToRawLongBits` hoặc `floatToRawIntBits`. Nếu nghiệp vụ coi hai giá trị zero là tương đương, hãy ghi rõ chính sách đó trong hàm chuyển đổi và test.

## 4. Viết các hàm chuyển đổi có hợp đồng rõ ràng

Các hàm dưới đây dùng API Java ổn định, không cần bật preview. Hợp đồng được chọn như sau:

- Chuyển `int` sang `byte`: chỉ nhận giá trị nằm trong miền `byte`.
- Chuyển `double` sang `int`: chỉ nhận số hữu hạn, nguyên, nằm trong miền `int`; từ chối `NaN`, vô cực, phần thập phân và `-0.0` vì kiểu `int` không thể giữ dấu âm của zero.
- Chuyển `double` sang `float`: chấp nhận `NaN` và vô cực nếu kết quả vẫn thuộc cùng loại giá trị; với giá trị khác, yêu cầu chuyển ngược về `double` phải khôi phục đúng bit ban đầu. NaN payload không được bảo toàn bởi hàm ví dụ này.

```java
import java.util.Optional;
import java.util.OptionalInt;

static Optional<Byte> toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return Optional.empty();
    }
    return Optional.of((byte) value);
}

static OptionalInt toIntExact(double value) {
    boolean negativeZero = value == 0.0d
            && Double.doubleToRawLongBits(value)
            == Double.doubleToRawLongBits(-0.0d);

    if (!Double.isFinite(value)
            || negativeZero
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)) {
        return OptionalInt.empty();
    }

    return OptionalInt.of((int) value);
}

static Optional<Float> toFloatExact(double value) {
    if (Double.isNaN(value)) {
        return Optional.of(Float.NaN);
    }

    float converted = (float) value;
    long originalBits = Double.doubleToRawLongBits(value);
    long roundTripBits = Double.doubleToRawLongBits((double) converted);

    if (originalBits != roundTripBits) {
        return Optional.empty();
    }
    return Optional.of(converted);
}
```

`Math.rint` trả về số nguyên gần nhất dưới dạng `double`, với trường hợp hòa thì chọn số chẵn. So sánh `value != Math.rint(value)` giúp phát hiện phần thập phân mà không tự đặt epsilon. Kiểm tra `Double.isFinite` trước khi ép kiểu để không nhận nhầm `NaN` hoặc vô cực thành giá trị nguyên biên. Việc từ chối `-0.0` là chính sách nghiêm ngặt để không làm mất bit dấu; nếu nghiệp vụ coi `-0.0` và `+0.0` như nhau, có thể bỏ điều kiện `negativeZero` và bổ sung test phản ánh chính sách đó.

## 5. Bộ kiểm thử biên tự chạy không cần thư viện ngoài

Tạo file `NumericBoundaryTest.java`. Dùng Java `assert` để kiểm tra các trường hợp biên; lệnh chạy phải có `-ea` để bật assertions.

```java
import java.util.Optional;
import java.util.OptionalInt;

public class NumericBoundaryTest {
    static Optional<Byte> toByteExact(int value) {
        if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
            return Optional.empty();
        }
        return Optional.of((byte) value);
    }

    static OptionalInt toIntExact(double value) {
        boolean negativeZero = value == 0.0d
                && Double.doubleToRawLongBits(value)
                == Double.doubleToRawLongBits(-0.0d);

        if (!Double.isFinite(value)
                || negativeZero
                || value < Integer.MIN_VALUE
                || value > Integer.MAX_VALUE
                || value != Math.rint(value)) {
            return OptionalInt.empty();
        }
        return OptionalInt.of((int) value);
    }

    static Optional<Float> toFloatExact(double value) {
        if (Double.isNaN(value)) {
            return Optional.of(Float.NaN);
        }
        float converted = (float) value;
        if (Double.doubleToRawLongBits(value)
                != Double.doubleToRawLongBits((double) converted)) {
            return Optional.empty();
        }
        return Optional.of(converted);
    }

    static void expectArithmeticException(Runnable operation) {
        try {
            operation.run();
        } catch (ArithmeticException expected) {
            return;
        }
        throw new AssertionError("Expected ArithmeticException");
    }

    public static void main(String[] args) {
        if (!NumericBoundaryTest.class.desiredAssertionStatus()) {
            throw new IllegalStateException("Run with -ea to enable assertions");
        }

        // int -> byte: hai đầu biên hợp lệ, ngoài biên bị từ chối.
        assert toByteExact(Byte.MIN_VALUE).orElseThrow() == Byte.MIN_VALUE;
        assert toByteExact(Byte.MAX_VALUE).orElseThrow() == Byte.MAX_VALUE;
        assert toByteExact(Byte.MIN_VALUE - 1).isEmpty();
        assert toByteExact(Byte.MAX_VALUE + 1).isEmpty();

        // long -> int: Math.toIntExact giữ biên và ném lỗi ngoài biên.
        assert Math.toIntExact((long) Integer.MIN_VALUE) == Integer.MIN_VALUE;
        assert Math.toIntExact((long) Integer.MAX_VALUE) == Integer.MAX_VALUE;
        expectArithmeticException(() -> Math.toIntExact((long) Integer.MIN_VALUE - 1));
        expectArithmeticException(() -> Math.toIntExact((long) Integer.MAX_VALUE + 1));
        assert Integer.MAX_VALUE + 1 == Integer.MIN_VALUE; // phép cộng thường bị wrap-around
        expectArithmeticException(() -> Math.addExact(Integer.MAX_VALUE, 1));
        expectArithmeticException(() -> Math.addExact(Integer.MIN_VALUE, -1));
        expectArithmeticException(() -> Math.multiplyExact(Integer.MAX_VALUE, 2));

        // double -> int: biên, giá trị kề biên, phần lẻ và số đặc biệt.
        assert toIntExact((double) Integer.MIN_VALUE).orElseThrow() == Integer.MIN_VALUE;
        assert toIntExact((double) Integer.MAX_VALUE).orElseThrow() == Integer.MAX_VALUE;
        assert toIntExact(Math.nextDown((double) Integer.MIN_VALUE)).isEmpty();
        assert toIntExact(Math.nextUp((double) Integer.MAX_VALUE)).isEmpty();
        assert toIntExact(123.0d).orElseThrow() == 123;
        assert toIntExact(-123.0d).orElseThrow() == -123;
        assert toIntExact(123.75d).isEmpty();
        assert toIntExact(-123.75d).isEmpty();
        assert toIntExact(Double.NaN).isEmpty();
        assert toIntExact(Double.POSITIVE_INFINITY).isEmpty();
        assert toIntExact(Double.NEGATIVE_INFINITY).isEmpty();
        assert toIntExact(+0.0d).orElseThrow() == 0;
        assert toIntExact(-0.0d).isEmpty();

        // double -> float: exact round-trip, rounding, underflow và overflow.
        assert toFloatExact((double) Float.MAX_VALUE).orElseThrow() == Float.MAX_VALUE;
        assert toFloatExact(Math.nextUp((double) Float.MAX_VALUE)).isEmpty();
        assert toFloatExact((double) Float.MIN_VALUE).orElseThrow() == Float.MIN_VALUE;
        assert toFloatExact(Math.nextDown((double) Float.MIN_VALUE)).isEmpty();
        assert toFloatExact((double) 0.1f).orElseThrow() == 0.1f;
        assert toFloatExact(0.1d).isEmpty();
        assert Float.isNaN(toFloatExact(Double.NaN).orElseThrow());
        assert toFloatExact(Double.POSITIVE_INFINITY).orElseThrow()
                == Float.POSITIVE_INFINITY;
        assert toFloatExact(Double.NEGATIVE_INFINITY).orElseThrow()
                == Float.NEGATIVE_INFINITY;
        float negativeZero = toFloatExact(-0.0d).orElseThrow();
        assert Float.floatToRawIntBits(negativeZero)
                == Float.floatToRawIntBits(-0.0f);
        assert toFloatExact((double) Float.MAX_VALUE * 2.0d).isEmpty();
        assert toFloatExact((double) Float.MIN_VALUE / 2.0d).isEmpty();

        // IEEE 754: NaN, vô cực, subnormal và signed zero.
        double nan = Double.NaN;
        assert Double.isNaN(nan);
        assert !Double.isFinite(nan);
        assert !(nan == nan);
        assert !(nan < 0.0d);
        assert !(nan > 0.0d);
        assert Double.isInfinite(Double.POSITIVE_INFINITY);
        assert Double.isInfinite(Double.NEGATIVE_INFINITY);
        assert !Double.isFinite(Double.POSITIVE_INFINITY);
        assert Double.isFinite(Double.MIN_VALUE);
        assert Double.MIN_VALUE > 0.0d;
        assert Double.MIN_VALUE < Double.MIN_NORMAL;
        assert Float.MIN_VALUE > 0.0f;
        assert Float.MIN_VALUE < Float.MIN_NORMAL;
        assert Math.nextUp(0.0d) == Double.MIN_VALUE;
        assert Math.nextDown(0.0d) == -Double.MIN_VALUE;
        assert Float.MIN_VALUE / 2.0f == 0.0f;
        assert Double.MIN_VALUE / 2.0d == 0.0d;
        assert Float.isInfinite(Float.MAX_VALUE * 2.0f);
        assert Double.isInfinite(Double.MAX_VALUE * 2.0d);
        assert +0.0d == -0.0d;
        assert Double.doubleToRawLongBits(+0.0d)
                != Double.doubleToRawLongBits(-0.0d);

        // Ép kiểu thông thường không phải phép xác thực dữ liệu.
        assert (int) Double.NaN == 0;
        assert (int) Double.POSITIVE_INFINITY == Integer.MAX_VALUE;
        assert (int) Double.NEGATIVE_INFINITY == Integer.MIN_VALUE;
        assert (int) 12.9d == 12;
        assert (int) -12.9d == -12;
        assert (byte) 128 == -128;

        System.out.println("All numeric boundary checks passed.");
    }
}
```

Biên dịch và chạy bằng JDK hiện hành, không cần cờ preview:

```bash
javac -d out NumericBoundaryTest.java
java -ea -cp out NumericBoundaryTest
```

Kết quả mong đợi:

```text
All numeric boundary checks passed.
```

Nếu một điều kiện không đúng, chương trình dừng tại assertion tương ứng và chỉ ra dòng kiểm tra thất bại. Có thể chuyển các điều kiện này thành `assertEquals`, `assertTrue`, `assertFalse` và `assertThrows` trong JUnit nếu dự án đã dùng JUnit; giữ nguyên các ca biên và chính sách chuyển đổi.

## 6. Những lỗi thường gặp khi kiểm thử số thực

- **Dùng `==` để phát hiện NaN:** luôn dùng `Float.isNaN` hoặc `Double.isNaN`.
- **Cho rằng vô cực là giá trị hữu hạn lớn nhất:** `Float.MAX_VALUE` và `Double.MAX_VALUE` là hữu hạn; `POSITIVE_INFINITY` lớn hơn chúng và `isFinite` trả về `false`.
- **Chỉ kiểm thử giá trị lớn nhất:** thêm giá trị ngay trước/sau biên bằng `Math.nextDown` và `Math.nextUp`.
- **Dùng epsilon cố định cho mọi phép so sánh:** độ lớn của một ULP thay đổi theo độ lớn của số. Dùng `Math.ulp` hoặc `nextUp`/`nextDown` khi mục tiêu là kiểm thử lân cận biểu diễn; chỉ dùng tolerance khi hợp đồng nghiệp vụ cho phép sai số.
- **Bỏ qua subnormal:** `MIN_VALUE` là subnormal nhỏ nhất, trong khi `MIN_NORMAL` là normal nhỏ nhất. Hai nhóm có hành vi độ chính xác khác nhau gần 0.
- **Giả định ép kiểu sẽ báo lỗi:** narrowing conversion thường trả về một giá trị đã bị làm tròn, bão hòa hoặc cắt bit. Phải kiểm tra trước nếu cần từ chối dữ liệu.
- **Không xác định chính sách cho `-0.0`:** so sánh số học coi `-0.0` và `+0.0` bằng nhau, nhưng một số phép toán và biểu diễn bit phân biệt chúng.
- **Kiểm thử chỉ bằng ví dụ happy path:** luôn có test hợp lệ, ngoài miền, đúng biên, ngay ngoài biên và giá trị đặc biệt.

## 7. Liên hệ với Primitive Patterns và trạng thái hiện tại

Primitive Patterns ở JDK 27 từng cho phép viết phép kiểm tra exact conversion ngay trong pattern, gồm trường hợp chuyển từ số thực sang số nguyên và xử lý `NaN`, vô cực, signed zero. JEP 532 là preview lần thứ năm. Sau thông báo rút tính năng ngày 09/11/2026, không viết test mới phụ thuộc vào cú pháp đó cho sản phẩm cần nâng cấp lên JDK 28. Nếu cần duy trì một nhánh thử nghiệm chỉ chạy JDK 27, hãy cô lập mã preview, cố định toolchain và runtime ở JDK 27, đồng thời đánh dấu rõ đây là kiểm thử tương thích lịch sử.

Đối với mã hiện hành, hãy kiểm thử các hàm chuyển đổi ổn định như ví dụ trên. Kiểm thử không chỉ xác nhận kết quả thành công; nó còn phải xác nhận dữ liệu không hợp lệ bị từ chối theo đúng hợp đồng. Khi thay đổi chính sách về signed zero, NaN payload hoặc làm tròn, cập nhật cả hàm và các ca kiểm thử tương ứng.

## Tài liệu tham khảo

- [Java Language Specification, Java SE 26 — Chapter 5: Conversions and Contexts](https://docs.oracle.com/javase/specs/jls/se26/html/jls-5.html): narrowing primitive conversions, hành vi ép kiểu số nguyên và số thực.
- [Java Language Specification, Java SE 26 — Chapter 4: Types, Values, and Variables](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html): kiểu dấu phẩy động, IEEE 754, NaN, vô cực và subnormal.
- [Float — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Float.html): `isFinite`, `isNaN`, `isInfinite`, `MIN_VALUE`, `MIN_NORMAL` và chuyển đổi bit.
- [Double — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Double.html): các phép kiểm tra giá trị đặc biệt, `MIN_VALUE`, `MIN_NORMAL` và raw bit representation.
- [Math — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html): `toIntExact`, `rint`, `nextUp`, `nextDown` và `ulp`.
- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): tài liệu lịch sử về primitive patterns trong Java 27.
- [Withdrawing the Primitive Patterns preview feature — Amber spec-experts, 09/11/2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html): thông báo dừng phát triển và loại bỏ tính năng khỏi JDK 28.
