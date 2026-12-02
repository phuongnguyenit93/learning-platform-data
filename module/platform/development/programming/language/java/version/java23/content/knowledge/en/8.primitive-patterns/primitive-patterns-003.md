# Bài toán kiểm tra chuyển đổi số trước khi ép kiểu

Khi làm việc với dữ liệu số, một phép ép kiểu có thể biên dịch và chạy thành công nhưng vẫn làm thay đổi giá trị. Ví dụ, ép `int` lớn sang `byte` có thể làm mất các bit cao; ép `double` sang `int` có thể bỏ phần thập phân hoặc đưa giá trị vượt miền về giới hạn của `int`. Những thay đổi này thường không phát sinh exception, vì vậy lỗi có thể lan sang các phép tính và nghiệp vụ phía sau.

Trong nhóm cải tiến ngôn ngữ được giới thiệu quanh Java 23, JEP 455 đề xuất dùng `instanceof` và pattern matching để kiểm tra một phép chuyển đổi primitive có chính xác hay không trước khi nhận giá trị đã chuyển đổi. Tuy nhiên, tính năng này vẫn ở trạng thái preview qua JDK 27 và OpenJDK đã thông báo ngừng phát triển, rút preview lần tiếp theo và loại bỏ tính năng khỏi JDK 28. Bài học hiện hành vì thế tập trung vào cách kiểm tra miền giá trị và độ chính xác bằng Java chuẩn; phần primitive patterns chỉ được trình bày để nhận diện lịch sử và giới hạn sử dụng.

## 1. Vì sao phải kiểm tra trước khi ép kiểu?

Java phân biệt chuyển đổi mở rộng (*widening primitive conversion*) và chuyển đổi thu hẹp (*narrowing primitive conversion*). Chuyển đổi mở rộng thường đưa giá trị sang kiểu có miền biểu diễn rộng hơn, còn chuyển đổi thu hẹp có thể loại bỏ thông tin.

| Chuyển đổi | Ví dụ | Rủi ro cần chú ý |
| --- | --- | --- |
| `int` → `long` | `long n = value;` | Mọi giá trị `int` đều được biểu diễn chính xác trong `long`. |
| `float` → `double` | `double n = value;` | Giá trị `float` được giữ nguyên khi biểu diễn bằng `double`. |
| `int` → `float` | `float n = value;` | Có thể mất các bit có nghĩa thấp vì `float` chỉ có độ chính xác hữu hạn. |
| `long` → `float` hoặc `double` | `double n = value;` | Có thể mất độ chính xác dù đây là chuyển đổi mở rộng. |
| `int` → `byte`, `short`, `char` | `(byte) value` | Có thể mất bit cao, đổi dấu hoặc thay đổi độ lớn. |
| `long` → `int` | `(int) value` | Có thể mất bit cao và làm giá trị đổi dấu. |
| `float` hoặc `double` → kiểu nguyên | `(int) value` | Phần thập phân bị bỏ; NaN, vô cực và giá trị ngoài miền có quy tắc chuyển đổi riêng. |
| `double` → `float` | `(float) value` | Có thể mất độ chính xác, tràn thành vô cực hoặc hụt xuống 0. |

Tên gọi “mở rộng” không đồng nghĩa với “luôn chính xác”. Chẳng hạn, một số nguyên `int` lớn có thể không biểu diễn chính xác bằng `float`. Khi yêu cầu nghiệp vụ là giữ nguyên giá trị, phải xét tính chính xác của từng phép chuyển đổi, không chỉ nhìn tên kiểu đích.

### Một phép ép kiểu có thể làm thay đổi dữ liệu mà không báo lỗi

```java
int source = 2_345_323;
byte result = (byte) source;

System.out.println(result); // 107
```

`byte` chỉ có miền từ `-128` đến `127`. Khi ép một số nguyên sang kiểu nguyên hẹp hơn, Java giữ lại các bit thấp theo kích thước kiểu đích. Giá trị `2_345_323` vì thế trở thành `107`; chương trình không nhận được `ClassCastException` hay `ArithmeticException`.

Chuyển từ số thực sang số nguyên cũng có thể gây bất ngờ:

```java
System.out.println((int) 2.95);             // 2: bỏ phần lẻ về phía 0
System.out.println((int) Double.NaN);      // 0
System.out.println((int) Double.POSITIVE_INFINITY); // 2147483647
```

Khi ép `float` hoặc `double` sang `int`/`long`, Java bỏ phần lẻ theo hướng về 0; NaN chuyển thành 0; giá trị quá lớn hoặc quá nhỏ được đưa về giới hạn của kiểu nguyên trung gian. Nếu đích cuối là `byte`, `short` hoặc `char`, kết quả còn trải qua bước thu hẹp tiếp theo. Vì phép ép kiểu primitive không tự ném exception khi mất thông tin, kiểm tra phải diễn ra trước phép ép kiểu.

## 2. “Chuyển đổi an toàn” có nghĩa gì?

Với bài toán kiểm tra trước khi ép kiểu, có thể dùng tiêu chí: phép chuyển đổi chỉ được chấp nhận nếu kết quả giữ nguyên thông tin cần bảo toàn và không tạo ra giá trị ngoài miền hợp lệ.

Thông tin có thể bị mất theo nhiều cách:

- **Mất độ lớn:** giá trị sau chuyển đổi cách xa giá trị ban đầu, ví dụ `1000` thành `-24` khi ép `int` sang `byte`.
- **Mất độ chính xác:** các bit có nghĩa thấp bị làm tròn, ví dụ `int` lớn chuyển sang `float`.
- **Mất miền biểu diễn:** giá trị vượt giới hạn kiểu đích, có thể bị cắt bit, bão hòa hoặc tràn thành vô cực tùy loại chuyển đổi.
- **Mất dấu:** kết quả có thể đổi dấu; một số chuyển đổi số thực còn phải quan tâm đến `-0.0` và `+0.0`.
- **Mất phần lẻ:** `2.95` chuyển sang `int` thành `2`, không phải một phép làm tròn đến số nguyên gần nhất.

Điều kiện kiểm tra phụ thuộc vào kiểu nguồn và kiểu đích. Với số nguyên sang số nguyên hẹp hơn, cần kiểm tra miền. Với số thực sang số nguyên, cần kiểm tra giá trị hữu hạn, phần lẻ và miền. Với số thập phân cần bảo toàn chính xác, nên giữ dữ liệu ở dạng `BigDecimal` đến khi thực hiện chuyển đổi cuối cùng.

## 3. Kiểm tra miền trước khi ép kiểu bằng Java ổn định

Đây là cách áp dụng được trên các phiên bản Java hiện hành mà không phụ thuộc preview. Ví dụ, chuyển `int` sang `byte` chỉ khi giá trị nằm trong miền của `byte`:

```java
static byte toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        throw new ArithmeticException("Value does not fit in byte: " + value);
    }
    return (byte) value;
}

public static void main(String[] args) {
    System.out.println(toByteExact(100));
    // toByteExact(200) ném ArithmeticException
}
```

Các kiểu nguyên có sẵn hằng số miền, nên không cần ghi cứng các con số giới hạn:

| Kiểu | Giá trị nhỏ nhất | Giá trị lớn nhất |
| --- | ---: | ---: |
| `byte` | `Byte.MIN_VALUE` (`-128`) | `Byte.MAX_VALUE` (`127`) |
| `short` | `Short.MIN_VALUE` (`-32768`) | `Short.MAX_VALUE` (`32767`) |
| `char` | `Character.MIN_VALUE` (`0`) | `Character.MAX_VALUE` (`65535`) |
| `int` | `Integer.MIN_VALUE` | `Integer.MAX_VALUE` |
| `long` | `Long.MIN_VALUE` | `Long.MAX_VALUE` |

`char` là kiểu nguyên không dấu 16 bit, vì vậy khi chuyển từ `int` sang `char`, cần kiểm tra `value >= Character.MIN_VALUE` và `value <= Character.MAX_VALUE`. Điều kiện chỉ kiểm tra miền; nếu nghiệp vụ có thêm ràng buộc như mã ký tự hợp lệ, phải kiểm tra ràng buộc đó riêng.

### Dùng `Math.toIntExact` cho `long` sang `int`

JDK đã cung cấp phương thức ổn định `Math.toIntExact(long)` từ Java 8. Phương thức trả về `int` nếu giá trị vừa miền và ném `ArithmeticException` nếu bị tràn:

```java
long id = 2_000_000_000L;
int compactId = Math.toIntExact(id);

long tooLarge = 3_000_000_000L;
int invalid = Math.toIntExact(tooLarge); // ArithmeticException
```

Nên dùng phương thức này thay vì tự ép `(int) id` khi hợp đồng của chương trình yêu cầu từ chối giá trị không biểu diễn được. Tên `toIntExact` thể hiện rõ ý định bảo toàn giá trị.

### Kiểm tra `double` sang `int`

Để chuyển `double` sang `int` mà không mất phần lẻ hoặc tràn miền, cần kiểm tra ít nhất bốn điều kiện:

1. Giá trị phải hữu hạn (`Double.isFinite`), loại NaN và hai vô cực.
2. Giá trị phải nằm trong miền `Integer.MIN_VALUE` đến `Integer.MAX_VALUE`.
3. Giá trị phải là số nguyên (`value == Math.rint(value)`).
4. Nếu yêu cầu bảo toàn cả dấu của số 0 theo tiêu chí chính xác nghiêm ngặt, cần từ chối `-0.0`, vì chuyển sang kiểu nguyên sẽ không còn dấu âm.

```java
static int toIntExactFromDouble(double value) {
    boolean negativeZero = Double.doubleToRawLongBits(value)
            == Double.doubleToRawLongBits(-0.0d);

    if (!Double.isFinite(value)
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)
            || negativeZero) {
        throw new ArithmeticException(
                "Value cannot be converted exactly to int: " + value);
    }

    return (int) value;
}

public static void main(String[] args) {
    System.out.println(toIntExactFromDouble(42.0));
    // toIntExactFromDouble(42.75) bị từ chối vì có phần lẻ
    // toIntExactFromDouble(1e20) bị từ chối vì vượt miền int
    // toIntExactFromDouble(Double.NaN) bị từ chối
}
```

Kiểm tra `negativeZero` là lựa chọn nghiêm ngặt khi dấu của số 0 mang ý nghĩa trong miền dữ liệu. Nếu nghiệp vụ định nghĩa `-0.0` tương đương `0`, có thể bỏ riêng điều kiện đó. Không nên thay `Math.rint` bằng `(int) value == value`: phép ép sang `int` trong biểu thức kiểm tra đã có thể làm mất phần lẻ hoặc bão hòa trước khi điều kiện được đánh giá.

## 4. Dữ liệu thập phân: dùng các phép chuyển đổi `Exact`

Khi dữ liệu đến từ tiền tệ, số đo, tỷ lệ hoặc đầu vào dạng chuỗi thập phân, `BigDecimal` cho phép giữ biểu diễn thập phân và kiểm tra việc chuyển sang kiểu nguyên. Các phương thức `intValueExact`, `longValueExact`, `shortValueExact` và `byteValueExact` ném `ArithmeticException` nếu có phần lẻ khác 0 hoặc giá trị vượt miền kiểu đích.

```java
import java.math.BigDecimal;

BigDecimal quantity = new BigDecimal("125.00");
int count = quantity.intValueExact(); // 125

BigDecimal fractional = new BigDecimal("125.25");
int invalid = fractional.intValueExact(); // ArithmeticException
```

`125.00` được chấp nhận vì giá trị số không có phần lẻ khác 0; `125.25` bị từ chối vì chuyển sang `int` sẽ làm mất phần lẻ. Tương tự, `new BigDecimal("3000000000").intValueExact()` bị từ chối vì vượt miền `int`.

Nếu dữ liệu gốc là chuỗi thập phân, hãy tạo `BigDecimal` trực tiếp từ chuỗi. Tránh tạo `new BigDecimal(double)` khi cần giữ đúng giá trị thập phân người dùng nhập, vì `double` đã lưu một giá trị nhị phân gần đúng. Nếu nghiệp vụ cho phép làm tròn, hãy quy định rõ chính sách trước khi chuyển đổi, ví dụ:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal price = new BigDecimal("12.75");
int rounded = price.setScale(0, RoundingMode.HALF_UP).intValueExact();
// rounded == 13
```

Làm tròn là quy tắc nghiệp vụ riêng; không nên dùng nó để che giấu việc một phép chuyển đổi đáng lẽ phải bị từ chối.

## 5. Khi cần giới hạn giá trị thay vì từ chối

Có những nghiệp vụ muốn ép giá trị vào một khoảng cho phép. Ví dụ, thanh tiến trình luôn nằm trong `0..100`, hoặc mức âm lượng phải nằm trong một khoảng xác định. Đây là *clamping* (giới hạn/bão hòa), khác với chuyển đổi chính xác.

Từ Java 21, `Math.clamp` cung cấp cách giới hạn giá trị:

```java
long requested = 3_000_000_000L;
int bounded = Math.clamp(requested, Integer.MIN_VALUE, Integer.MAX_VALUE);
// bounded == Integer.MAX_VALUE
```

`Math.clamp` chủ động thay giá trị vượt miền bằng cận gần nhất. Dùng nó khi yêu cầu nghiệp vụ là giới hạn, không dùng nó để xác nhận rằng giá trị ban đầu có thể chuyển đổi chính xác. Nếu dữ liệu vượt miền phải được xem là lỗi, dùng `Math.toIntExact` hoặc kiểm tra miền rồi ném exception.

## 6. Primitive patterns trong Java 23 và trạng thái hiện nay

JEP 455 giới thiệu *Primitive Types in Patterns, instanceof, and switch* dưới dạng preview trong Java 23. Ý tưởng là cho phép kiểm tra một phép chuyển đổi primitive theo tiêu chí chính xác ngay trong `instanceof` hoặc pattern của `switch`. Đây là cú pháp preview mang tính lịch sử/thử nghiệm; nó chưa từng trở thành tính năng Java ổn định và đã có quyết định rút khỏi JDK.

Ví dụ sau chỉ minh họa cú pháp từng xuất hiện trong các bản preview, không phải cú pháp nên dùng trong mã nguồn hiện hành:

```java
int input = 100;

if (input instanceof byte value) {
    System.out.println("Giá trị byte hợp lệ: " + value);
} else {
    System.out.println("Không thể chuyển chính xác sang byte");
}
```

Với cơ chế này, `input instanceof byte value` kiểm tra xem giá trị `input` có thể chuyển sang `byte` mà không mất thông tin hay không. Nếu phép kiểm tra thành công, biến pattern `value` chứa giá trị đã chuyển đổi. Ví dụ `100` được chấp nhận, còn `200` và `2345323` bị từ chối. Cách kiểm tra này khác với ép kiểu `(byte) input`, vốn vẫn tạo ra một giá trị sau khi cắt bit.

### Vòng đời preview của tính năng

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 23 | JEP 455 | Preview lần đầu |
| Java 24 | JEP 488 | Preview lần hai |
| Java 25 | JEP 507 | Preview lần ba |
| Java 26 | JEP 530 | Preview lần bốn |
| Java 27 | JEP 532 | Preview lần năm và là lần preview cuối cùng được phát hành |
| Java 28 | Draft JEP 8393282 (đã rút) | Preview lần sáu bị hủy; tính năng sẽ bị gỡ và không còn khả dụng trong JDK 28, kể cả khi bật `--enable-preview` |

Theo quyết định OpenJDK công bố ngày **09/11/2026**, JDK 27/JEP 532 là bản phát hành cuối cùng có Primitive Patterns dưới dạng preview. Draft JEP **8393282**, dự kiến đưa tính năng vào preview lần thứ sáu, đã bị rút. Primitive Patterns sẽ bị gỡ khỏi JDK 28 và không thể bật lại bằng `--enable-preview`. Vì vậy, đoạn lệnh dưới đây chỉ dành cho việc tái hiện hoặc thử nghiệm mã lịch sử trên JDK 27, không phải hướng dẫn thiết lập cho JDK 28 trở lên:

```bash
javac --enable-preview --release 27 PrimitiveCastPreview.java
java --enable-preview PrimitiveCastPreview
```

Thông báo cũng giải thích việc dừng phát triển có liên quan đến hướng thiết kế số học đang tiếp tục tiến hóa trong Project Valhalla: việc chốt định nghĩa exact numeric conversion hiện tại có thể quá sớm khi các kiểu số do người dùng định nghĩa vẫn đang được nghiên cứu. Do đó, hãy xem cú pháp Primitive Patterns là lịch sử/thử nghiệm, không đưa nó vào mã nguồn mới hoặc thư viện cần hỗ trợ JDK 28 trở lên. Đối với ứng dụng cần kiểm tra chuyển đổi số, tiếp tục dùng các API ổn định và kiểm tra miền tường minh ở các phần trước, chẳng hạn `Math.toIntExact`, các phương thức `BigDecimal.*ValueExact`, `Double.isFinite` và so sánh với `MIN_VALUE`/`MAX_VALUE` trước khi ép kiểu.

## 7. Phân biệt primitive patterns với pattern matching cho object

Pattern matching cho kiểu tham chiếu đã ổn định từ Java 16. Ví dụ:

```java
Object input = Integer.valueOf(42);

if (input instanceof Integer value) {
    System.out.println(value + 1);
}
```

Đoạn code trên kiểm tra object có thực sự là một `Integer` hay không và lấy giá trị bên trong. Nó không kiểm tra xem một `Long`, `Double` hoặc `Number` có thể chuyển chính xác thành `int` hay không. Đây là hai câu hỏi khác nhau:

- `object instanceof Integer value`: kiểm tra kiểu runtime của object và thực hiện pattern matching cho kiểu tham chiếu.
- `input instanceof byte value` với `input` là biến primitive: kiểm tra phép chuyển đổi primitive theo tính năng preview Primitive Patterns; cú pháp này không phải tính năng Java ổn định.

Nếu API nhận `Number`, hãy xác định chính sách chuyển đổi cho từng loại dữ liệu thay vì gọi `number.intValue()` một cách mặc định. `Number.intValue()` có thể cắt phần lẻ hoặc mất miền giá trị tùy lớp triển khai. Với `Long`, dùng `Math.toIntExact(longValue)`; với `BigDecimal`, dùng `intValueExact()`; với `Double`, kiểm tra hữu hạn, phần lẻ và miền trước khi ép kiểu.

## 8. Chọn cách kiểm tra theo yêu cầu nghiệp vụ

| Yêu cầu | Cách phù hợp |
| --- | --- |
| `long` sang `int`, phải giữ nguyên giá trị | `Math.toIntExact(value)` |
| `int` sang `byte`, `short` hoặc `char` | Kiểm tra `MIN_VALUE`/`MAX_VALUE` của kiểu đích rồi mới ép kiểu |
| `double` sang `int`, phải là số nguyên và nằm trong miền | Kiểm tra `Double.isFinite`, phần lẻ và miền; sau đó mới ép kiểu |
| `BigDecimal` sang kiểu nguyên, không cho mất phần lẻ hoặc tràn miền | `intValueExact`, `longValueExact`, `shortValueExact` hoặc `byteValueExact` |
| Giá trị vượt miền phải được giới hạn vào cận | `Math.clamp` với cận được nghiệp vụ quy định |
| Cần làm tròn số thập phân | Chọn `RoundingMode` rõ ràng rồi mới chuyển đổi exact |
| Chỉ cần biết object có đúng kiểu wrapper hay không | Pattern matching cho kiểu tham chiếu, chẳng hạn `instanceof Integer value` |

Đừng nhầm ba hành vi: **kiểm tra chính xác** (từ chối nếu mất thông tin), **làm tròn** (thay đổi giá trị theo quy tắc được chọn) và **giới hạn** (đưa giá trị vượt miền về cận). Mỗi hành vi giải quyết một yêu cầu khác nhau; chọn nhầm sẽ làm thay đổi kết quả nghiệp vụ dù chương trình vẫn chạy bình thường.

Một lưu ý khác: hãy kiểm tra tràn ngay tại phép tính tạo ra giá trị. Nếu hai biến `int` đã nhân với nhau và bị tràn trước khi gán sang `long`, ép kết quả sang `long` sau đó không khôi phục được dữ liệu:

```java
int a = 100_000;
int b = 100_000;

long wrong = (long) (a * b); // phép nhân int đã tràn trước khi ép sang long
long correct = (long) a * b; // mở rộng trước khi nhân
long checked = Math.multiplyExact((long) a, (long) b); // phát hiện nếu tích vượt miền long
```

Chọn kiểu đủ rộng trước khi tính hoặc dùng các phép toán `Math.*Exact` khi cần phát hiện overflow. Kiểm tra ép kiểu ở cuối không thể sửa một giá trị đã sai từ bước tính trước đó.

## 9. Quy trình áp dụng trong mã nguồn

Khi xử lý một giá trị số từ file, API, cơ sở dữ liệu hoặc thông điệp mạng, có thể áp dụng trình tự sau:

1. Xác định kiểu nguồn thực tế và kiểu đích cần dùng; phân biệt primitive với wrapper object.
2. Xác định nghiệp vụ muốn giữ nguyên giá trị, làm tròn hay giới hạn vào một khoảng.
3. Chọn phép kiểm tra phù hợp: kiểm tra miền, kiểm tra hữu hạn và phần lẻ, hoặc dùng phương thức `Exact` của JDK.
4. Chỉ thực hiện cast sau khi điều kiện đã đạt; nếu không đạt, trả lỗi hoặc xử lý theo chính sách nghiệp vụ.
5. Kiểm thử các giá trị ở hai biên, ngay ngoài biên, số âm, số có phần lẻ, NaN và vô cực nếu kiểu nguồn là số thực.
6. Nếu phép tính trước đó có thể overflow, kiểm tra ngay phép tính bằng `Math.addExact`, `subtractExact`, `multiplyExact` hoặc chọn kiểu lưu trữ đủ rộng.

Trong mã sản phẩm, ưu tiên API ổn định và biểu đạt rõ chính sách dữ liệu. Primitive Patterns từng là một hướng thử nghiệm để đưa kiểm tra chính xác vào cú pháp pattern matching, nhưng đã có quyết định ngừng phát triển và loại bỏ tính năng này khỏi JDK 28. Các quy tắc về miền kiểu, độ chính xác, `Math.toIntExact`, `BigDecimal.*ValueExact` và kiểm tra tường minh vẫn hữu ích độc lập với preview đó.

## 10. Tài liệu tham khảo

- [JEP 455: Primitive Types in Patterns, instanceof, and switch (Preview)](https://openjdk.org/jeps/455) — giới thiệu tính năng trong Java 23.
- [JEP 488: Primitive Types in Patterns, instanceof, and switch (Second Preview)](https://openjdk.org/jeps/488) — lần preview thứ hai trong Java 24.
- [JEP 507: Primitive Types in Patterns, instanceof, and switch (Third Preview)](https://openjdk.org/jeps/507) — lần preview thứ ba trong Java 25.
- [JEP 530: Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530) — lần preview thứ tư trong Java 26.
- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532) — lần preview thứ năm trong JDK 27.
- [Withdrawing the Primitive Patterns preview feature — thư điện tử Amber Spec Experts, 09/11/2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html) — xác nhận JEP 532/JDK 27 là preview cuối đã phát hành, draft JEP 8393282 bị rút và tính năng bị gỡ khỏi JDK 28 kể cả khi bật `--enable-preview`.
- [Java SE 27: Safe Casting with `instanceof` and `switch`](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html) — mô tả khái niệm exact conversion trong preview.
- [Java Language Specification, Chapter 5: Conversions and Contexts](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-5.html) — quy tắc chuyển đổi mở rộng, thu hẹp và ép kiểu primitive.
- [Math (Java SE 27): `toIntExact` và `clamp`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html) — API ổn định để kiểm tra overflow hoặc giới hạn miền.
- [BigDecimal (Java SE 27): `intValueExact`, `longValueExact`, `shortValueExact`, `byteValueExact`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html) — chuyển đổi số thập phân có kiểm tra mất thông tin.
