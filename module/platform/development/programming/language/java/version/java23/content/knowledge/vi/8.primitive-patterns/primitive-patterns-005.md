# `instanceof` giữa các kiểu số và tính biểu diễn chính xác

Java mở rộng `instanceof` để kiểm tra một giá trị primitive có thể chuyển sang một kiểu primitive khác mà không mất thông tin hay không. Đây là cách kiểm tra một phép chuyển kiểu số có an toàn với **giá trị cụ thể đang xét** hay không, trước khi dùng kết quả đã chuyển đổi.

**Trạng thái hiện tại: tính năng đã bị OpenJDK dừng phát triển.** JDK 27 (JEP 532, preview lần thứ năm) là phiên bản cuối cùng đã phát hành tính năng này. Trong thông báo ngày 2026-11-09, nhóm OpenJDK cho biết sẽ rút draft JEP 8393282 vốn dự kiến là preview lần thứ sáu và loại bỏ Primitive Patterns khỏi JDK 28, kể cả khi bật `--enable-preview`. Vì vậy, hãy xem cú pháp trong bài là kiến thức lịch sử/thử nghiệm để đọc hoặc duy trì mã JDK 23–27; ưu tiên các cách kiểm tra và chuyển đổi số ổn định được trình bày ở phần sau cho mã mới.

## Khuyến nghị cho mã mới

Không xây dựng mã mới dựa trên primitive `instanceof` patterns. Dùng API và phép kiểm tra ổn định theo từng cặp kiểu:

- `int` sang `byte`: kiểm tra `Byte.MIN_VALUE` và `Byte.MAX_VALUE` trước khi cast.
- `long` sang `int`: dùng `Math.toIntExact(value)` để phát hiện tràn miền.
- `BigDecimal` sang kiểu nguyên: dùng `intValueExact()`, `longValueExact()` hoặc `byteValueExact()` để từ chối phần lẻ và tràn miền.
- Chuyển đổi có `float`/`double`: xác định rõ chính sách với độ chính xác, phần lẻ, NaN, vô cực và negative zero; dùng helper được kiểm tra theo yêu cầu nghiệp vụ.

Các ví dụ cụ thể, gồm kiểm tra `int` sang `float`, `float` sang `int` và `long` sang `double`, nằm trong phần **Các phương án ổn định cho chuyển đổi số** bên dưới.

## 1. Trạng thái theo phiên bản Java

| Phiên bản | JEP | Trạng thái và điểm cần biết |
| --- | --- | --- |
| Java 23 | JEP 455 | Preview lần đầu. Mở rộng primitive type patterns, `instanceof` và `switch` cho các kiểu primitive. |
| Java 24 | JEP 488 | Preview lần hai. |
| Java 25 | JEP 507 | Preview lần ba. |
| Java 26 | JEP 530 | Preview lần bốn; điều chỉnh định nghĩa unconditional exactness và kiểm tra dominance trong `switch`. |
| Java 27 | JEP 532 | Preview lần năm và cũng là preview cuối cùng được phát hành. |
| 2026-11-09 | Quyết định OpenJDK | Ngừng phát triển; draft JEP 8393282 cho preview sáu bị rút; tính năng sẽ bị loại khỏi JDK 28, kể cả khi bật `--enable-preview`. |

Không có preview lần thứ sáu được phát hành. JDK 27 là bản cuối cùng có thể dùng để tái hiện thử nghiệm này; JDK 28 sẽ không còn hỗ trợ cú pháp Primitive Patterns và cờ `--enable-preview` cũng không khôi phục được tính năng. Mã nguồn phụ thuộc preview của các bản JDK trước không được bảo đảm biên dịch hoặc chạy trên bản JDK mới hơn.

Các phần tiếp theo mô tả ngữ nghĩa của preview cuối cùng trên JDK 27 để người đọc hiểu mã cũ và các quyết định thiết kế. Chúng không phải khuyến nghị đưa tính năng này vào dự án mới.

## 2. `instanceof` kiểm tra điều gì khi hai vế là kiểu số?

Trong Java thông thường, `instanceof` thường được dùng để kiểm tra quan hệ giữa các kiểu tham chiếu:

```java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

Trong preview cuối cùng được phát hành trên JDK 27, cú pháp cho phép kiểm tra khả năng chuyển đổi giữa hai kiểu số primitive:

```java
int value = 42;

if (value instanceof byte) {
    System.out.println("Có thể chuyển chính xác sang byte");
}

if (value instanceof byte smallValue) {
    System.out.println("Giá trị byte: " + smallValue);
}
```

Hai cách viết có mục đích khác nhau:

- `value instanceof byte` là **type comparison**. Kết quả là `boolean`; nó chỉ kiểm tra phép chuyển đổi có chính xác không và không thực hiện phép chuyển đổi để tạo ra một giá trị mới.
- `value instanceof byte smallValue` là **pattern matching**. Nếu phép chuyển đổi chính xác, biểu thức trả về `true` và biến pattern `smallValue` được khởi tạo bằng giá trị kiểu `byte` đã chuyển đổi.

Vì thế, `instanceof` trong trường hợp này không hỏi biến ban đầu có được khai báo là `byte` hay không. Nó hỏi giá trị hiện tại có thể được biểu diễn chính xác bằng `byte` hay không.

## 3. Thế nào là một phép chuyển đổi chính xác?

Một *testing conversion* là **exact** nếu phép chuyển đổi tạo ra kết quả mà không làm mất thông tin và không ném exception. Nếu có mất mát thông tin hoặc phép chuyển đổi thất bại, nó là *inexact* và phép kiểm tra `instanceof` cho kết quả `false`.

Mất thông tin có thể thuộc một hoặc nhiều dạng:

- **Magnitude:** độ lớn của giá trị thay đổi.
- **Precision:** các bit có nghĩa của giá trị bị làm tròn hoặc bị loại bỏ.
- **Range:** giá trị vượt khỏi miền biểu diễn của kiểu đích.
- **Sign:** dấu của giá trị bị thay đổi hoặc bị mất.

Điểm quan trọng là phép chuyển đổi được xét theo giá trị thực tế, không chỉ theo tên hoặc kích thước của hai kiểu. Một phép narrowing có thể chính xác với một giá trị nhỏ và không chính xác với một giá trị lớn hơn.

| Phép kiểm tra | Giá trị nguồn | Kết quả | Lý do |
| --- | --- | --- | --- |
| `int` sang `byte` | `10` | `true` | `10` nằm trong miền `byte` và giữ nguyên giá trị. |
| `int` sang `byte` | `1000` | `false` | Narrowing sẽ làm thay đổi độ lớn và biểu diễn dấu. |
| `int` sang `float` | `16_777_216` | `true` | Giá trị này biểu diễn chính xác được bằng `float`. |
| `int` sang `float` | `16_777_217` | `false` | `float` không biểu diễn chính xác được số nguyên này. |
| `float` sang `int` | `2.0f` | `true` | Không có phần lẻ và giá trị nằm trong miền `int`. |
| `float` sang `int` | `2.05f` | `false` | Chuyển sang `int` sẽ bỏ phần lẻ. |
| `float` sang `int` | `Float.NaN` hoặc vô cực | `false` | Chuyển sang kiểu nguyên làm mất thông tin. |
| `float` sang `int` | `-0.0f` | `false` | Dấu âm của zero sẽ bị mất. |
| `float` sang `double` | Mọi giá trị `float` | `true` | Widening này giữ nguyên giá trị, kể cả zero, vô cực và NaN. |

Với `int` sang `byte`, miền giá trị là từ `Byte.MIN_VALUE` đến `Byte.MAX_VALUE`, tức `-128` đến `127`. Với `int` sang `float`, chỉ kiểm tra miền số nguyên là chưa đủ; phải xét cả độ chính xác của định dạng dấu phẩy động.

## 4. Ví dụ: kiểm tra narrowing từ `int` sang `byte`

Ép kiểu thông thường giữa các primitive không ném `ClassCastException` khi giá trị bị tràn hoặc mất độ chính xác. Nó vẫn trả về một giá trị đã chuyển đổi, có thể khác giá trị đầu vào:

```java
int value = 2345323;
byte converted = (byte) value;

System.out.println(converted); // 107
```

Nếu dùng `instanceof`, có thể kiểm tra trước:

```java
static void printAsByteIfExact(int value) {
    if (value instanceof byte smallValue) {
        System.out.println(value + " biểu diễn chính xác bằng byte: " + smallValue);
    } else {
        System.out.println(value + " không biểu diễn chính xác bằng byte");
    }
}
```

Gọi phương thức:

```java
printAsByteIfExact(42);
printAsByteIfExact(1000);
```

Kết quả:

```text
42 biểu diễn chính xác bằng byte: 42
1000 không biểu diễn chính xác bằng byte
```

Khi pattern khớp, `smallValue` đã là `byte`; không cần ép kiểu lần nữa. Khi không khớp, thân `if` không chạy và không có giá trị bị tràn nào được đưa vào nhánh xử lý.

## 5. Ví dụ: kiểm tra độ chính xác khi chuyển giữa số nguyên và số thực

### `int` sang `float`

`float` có độ chính xác hữu hạn. Các số nguyên nhỏ có thể được biểu diễn chính xác, nhưng khi giá trị tăng, khoảng cách giữa hai giá trị `float` biểu diễn được cũng tăng.

```java
static void printAsFloatIfExact(int value) {
    if (value instanceof float converted) {
        System.out.println(value + " -> float chính xác: " + converted);
    } else {
        System.out.println(value + " không biểu diễn chính xác bằng float");
    }
}

printAsFloatIfExact(16_777_216);
printAsFloatIfExact(16_777_217);
```

`16_777_216` biểu diễn chính xác được bằng `float`; `16_777_217` thì không. Dù mọi giá trị `int` đều nằm trong miền độ lớn mà `float` có thể chứa, `float` không có đủ độ chính xác để biểu diễn mọi số nguyên `int`.

### `float` sang `int`

```java
static void printAsIntIfExact(float value) {
    if (value instanceof int wholeNumber) {
        System.out.println(value + " -> int chính xác: " + wholeNumber);
    } else {
        System.out.println(value + " không biểu diễn chính xác bằng int");
    }
}

printAsIntIfExact(2.0f);
printAsIntIfExact(2.05f);
printAsIntIfExact(Float.NaN);
printAsIntIfExact(Float.POSITIVE_INFINITY);
printAsIntIfExact(-0.0f);
```

Phép chuyển `float` sang kiểu nguyên thông thường bỏ phần thập phân theo quy tắc làm tròn về zero, đồng thời có quy tắc riêng cho NaN, vô cực và giá trị ngoài miền. Vì vậy, chỉ các giá trị có thể chuyển sang `int` mà vẫn giữ nguyên toàn bộ thông tin mới khớp pattern. Zero dương có thể chuyển chính xác thành `int` zero; zero âm không khớp vì dấu âm bị mất.

## 6. `long` sang `double`: nằm trong miền chưa chắc đã chính xác

`double` có miền biểu diễn rất rộng, nhưng không biểu diễn chính xác được mọi số nguyên `long`. Ví dụ:

```java
static void printAsDoubleIfExact(long value) {
    if (value instanceof double converted) {
        System.out.println(value + " -> double chính xác: " + converted);
    } else {
        System.out.println(value + " không biểu diễn chính xác bằng double");
    }
}

printAsDoubleIfExact(9_007_199_254_740_992L);
printAsDoubleIfExact(9_007_199_254_740_993L);
```

`9_007_199_254_740_992` là \(2^{53}\), có thể biểu diễn chính xác bằng `double`. Số kế tiếp không thể biểu diễn chính xác; khi chuyển sang `double`, nó bị làm tròn về một giá trị lân cận. Một số giá trị lớn hơn \(2^{53}\) vẫn có thể biểu diễn chính xác nếu chúng nằm đúng tại một điểm biểu diễn được, vì vậy không nên dùng quy tắc đơn giản kiểu “mọi số lớn hơn \(2^{53}\) đều sai”. `instanceof` kiểm tra chính giá trị đang xét.

## 7. Một chương trình tổng hợp

Các phương thức sau có thể đặt trong cùng một lớp để quan sát nhiều trường hợp:

```java
public class NumericInstanceofDemo {
    static void asByte(int value) {
        if (value instanceof byte converted) {
            System.out.println("int -> byte: " + value + " -> " + converted);
        } else {
            System.out.println("int -> byte: " + value + " is inexact");
        }
    }

    static void asFloat(int value) {
        if (value instanceof float converted) {
            System.out.println("int -> float: " + value + " -> " + converted);
        } else {
            System.out.println("int -> float: " + value + " is inexact");
        }
    }

    static void asInt(float value) {
        if (value instanceof int converted) {
            System.out.println("float -> int: " + value + " -> " + converted);
        } else {
            System.out.println("float -> int: " + value + " is inexact");
        }
    }

    static void asDouble(long value) {
        if (value instanceof double converted) {
            System.out.println("long -> double: " + value + " -> " + converted);
        } else {
            System.out.println("long -> double: " + value + " is inexact");
        }
    }

    public static void main(String[] args) {
        asByte(42);
        asByte(1000);
        asFloat(16_777_216);
        asFloat(16_777_217);
        asInt(2.0f);
        asInt(2.05f);
        asInt(Float.NaN);
        asInt(-0.0f);
        asDouble(9_007_199_254_740_992L);
        asDouble(9_007_199_254_740_993L);
    }
}
```

## 8. Không dùng phép round-trip đơn giản để tự kiểm tra mọi phép chuyển đổi

Một cách kiểm tra thường được nghĩ tới là chuyển giá trị từ kiểu nguồn sang kiểu đích rồi ép ngược về kiểu nguồn để so sánh. Cách này không luôn phát hiện được mất mát thông tin.

Ví dụ, `Integer.MAX_VALUE` (`2_147_483_647`) chuyển sang `float` thành `2_147_483_648.0f`. Khi chuyển giá trị `float` này ngược về `int`, kết quả lại là `Integer.MAX_VALUE` do quy tắc chuyển đổi và giới hạn miền `int`. Hai đầu round-trip bằng nhau, nhưng phép chuyển `int` sang `float` ban đầu đã mất độ chính xác.

JLS định nghĩa một *exactly promoted type* để so sánh giá trị nguồn và giá trị sau chuyển đổi trong một kiểu đủ khả năng biểu diễn cả hai. Quy tắc này tránh việc mất mát ở phép chuyển đổi đầu tiên bị che khuất bởi một phép chuyển đổi ngược cũng mất thông tin. Khi sử dụng `instanceof`, hãy để ngôn ngữ thực hiện kiểm tra exactness; không tự thay thế bằng phép round-trip chung chung.

## 9. Exact và unconditionally exact không phải cùng một khái niệm

- **Exact:** phép chuyển đổi của một giá trị cụ thể không mất thông tin và không ném exception. Một phép narrowing có thể exact với giá trị này nhưng inexact với giá trị khác.
- **Type-based unconditionally exact:** phép chuyển đổi luôn exact với mọi giá trị thuộc kiểu nguồn. Ví dụ, chuyển `byte` sang `int` hoặc `float` sang `double`.
- **Value-based unconditionally exact:** kiểu chuyển đổi có thể mất thông tin nói chung, nhưng compiler biết một constant expression cụ thể sẽ chuyển đổi chính xác. Ví dụ, literal `42` sang `byte`.

Unconditional exactness được dùng trong các kiểm tra compile-time như dominance giữa các pattern trong `switch`. Với câu lệnh `if (value instanceof TargetType)`, điều cần hiểu trước hết là exactness của giá trị thực tế tại thời điểm chạy.

## 10. Quyết định ngừng phát triển và tình trạng sau JDK 27

Ngày 2026-11-09, Angelos Bimpoudis thông báo trên danh sách Amber spec-experts rằng OpenJDK đã quyết định **ngừng phát triển Primitive Types in Patterns, `instanceof`, and `switch`**. Draft JEP [8393282](https://openjdk.org/jeps/8393282), vốn dự kiến mô tả preview lần thứ sáu, sẽ bị rút. Tính năng sẽ bị loại bỏ khỏi JDK 28 và không còn khả dụng trong bản phát hành đó, ngay cả khi chạy với `--enable-preview`.

Lý do được nêu là dự án Valhalla đang nghiên cứu một hướng mới cho số học Java, bao gồm khả năng có các kiểu số do người dùng định nghĩa. Những kiểu số mới cần phối hợp với quy tắc chuyển đổi số chính xác; khi thiết kế số học này còn đang phát triển, OpenJDK cho rằng chưa phù hợp để chốt định nghĩa exact numeric conversion hiện tại.

Thông báo cũng đề cập kế hoạch phát triển **Constant Patterns** như một tính năng riêng. Thiết kế đó dự kiến mang một phần hỗ trợ primitive vào `switch` và cho phép dùng constant patterns lồng trong record patterns. Đây không phải lời xác nhận rằng phép kiểm tra exact numeric conversion trong `instanceof` sẽ được giữ lại; không nên xem Constant Patterns là bản thay thế tương đương cho Primitive Patterns.

Hệ quả thực tế:

- JDK 27/JEP 532 là bản preview cuối cùng đã phát hành; chỉ dùng nó để tái hiện, nghiên cứu hoặc bảo trì thử nghiệm cũ.
- Không bắt đầu tính năng mới dựa trên `value instanceof byte` hoặc primitive type patterns.
- Không lập kế hoạch nâng cấp sang JDK 28 với giả định `--enable-preview` sẽ tiếp tục hỗ trợ cú pháp này.
- Với mã cần vòng đời dài, dùng các phép kiểm tra miền, độ chính xác và API chuyển đổi đã ổn định.

## 11. Các phương án ổn định cho chuyển đổi số

Các phương án dưới đây dùng Java đã ổn định và không phụ thuộc Primitive Patterns. Chọn cách kiểm tra theo cặp kiểu và yêu cầu nghiệp vụ; không có một phép cast chung nào tự bảo đảm mọi dạng exactness.

### `int` sang `byte`: kiểm tra miền trước khi ép kiểu

```java
static boolean fitsByte(int value) {
    return value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE;
}

static byte toByteExact(int value) {
    if (!fitsByte(value)) {
        throw new ArithmeticException("value does not fit in byte");
    }
    return (byte) value;
}
```

### `long` sang `int`: dùng API exact có sẵn

```java
long value = 123L;
int converted = Math.toIntExact(value);
```

`Math.toIntExact` trả về `int` nếu giá trị nằm trong miền `int`, nếu không sẽ ném `ArithmeticException`. Với `BigDecimal`, dùng `intValueExact()`, `longValueExact()` hoặc `byteValueExact()` khi cần chuyển sang kiểu nguyên mà không chấp nhận phần lẻ hay tràn miền.

### `int` sang `float`: kiểm tra lại bằng kiểu nguyên rộng hơn

Mọi giá trị `int` đều nằm trong miền độ lớn của `float`, nhưng không phải mọi số nguyên `int` đều có đủ bit chính xác trong `float`. Vì giá trị sau cast vẫn là số nguyên và nằm an toàn trong miền `long`, có thể kiểm tra như sau:

```java
static boolean convertsIntToFloatExactly(int value) {
    float converted = (float) value;
    return (long) converted == value;
}
```

### `float` sang `int`: kiểm tra hữu hạn, miền, phần lẻ và dấu zero

```java
import java.util.OptionalInt;

static OptionalInt toIntExactly(float value) {
    if (!Float.isFinite(value)) {
        return OptionalInt.empty();
    }

    // Chuyển -0.0f sang int sẽ làm mất dấu âm.
    if (Float.floatToRawIntBits(value) == Float.floatToRawIntBits(-0.0f)) {
        return OptionalInt.empty();
    }

    double widened = value; // float -> double là widening chính xác
    if (widened < Integer.MIN_VALUE || widened > Integer.MAX_VALUE) {
        return OptionalInt.empty();
    }
    if (widened != Math.rint(widened)) {
        return OptionalInt.empty();
    }

    return OptionalInt.of((int) value);
}
```

### `long` sang `double`: so sánh giá trị nhị phân chính xác

```java
import java.math.BigDecimal;
import java.math.BigInteger;

static boolean convertsLongToDoubleExactly(long value) {
    double converted = (double) value;
    BigInteger exactInteger = new BigDecimal(converted).toBigIntegerExact();
    return exactInteger.equals(BigInteger.valueOf(value));
}
```

Constructor `BigDecimal(double)` tạo giá trị thập phân chính xác tương ứng với giá trị nhị phân của `double`; `toBigIntegerExact()` xác nhận nó không có phần lẻ. Cách này tránh bẫy round-trip đơn giản, đặc biệt ở gần `Long.MAX_VALUE`.

### Nguyên tắc lựa chọn

- Với chuyển đổi số nguyên thuần túy, kiểm tra giới hạn hoặc dùng API `*Exact` như `Math.toIntExact` và các phương thức exact của `BigDecimal`.
- Với số thực dấu phẩy động, xác định rõ có chấp nhận làm tròn, phần lẻ, NaN, vô cực và negative zero hay không.
- Nếu yêu cầu là giữ nguyên giá trị chính xác, kiểm tra cả miền lẫn độ chính xác; không chỉ cast rồi so sánh ngược.
- Viết helper có tên thể hiện điều kiện nghiệp vụ, chẳng hạn `toIntExactly`, để quy tắc được kiểm tra và tái sử dụng.

## 12. Biên dịch và chạy lại preview cuối cùng trên JDK 27

Chỉ dùng các lệnh này khi cần tái hiện thử nghiệm lịch sử. Cần cả `javac` và `java` thuộc JDK 27; cờ `--enable-preview` phải được bật ở cả hai giai đoạn:

```bash
javac --enable-preview --release 27 NumericInstanceofDemo.java
java --enable-preview NumericInstanceofDemo
```

Không thể dùng JDK 25 để biên dịch mã preview của Java 27. Quan trọng hơn, **JDK 28 sẽ loại bỏ Primitive Patterns theo quyết định của OpenJDK**; các lệnh trên không phải hướng dẫn nâng cấp và không hoạt động để khôi phục tính năng trên JDK 28, kể cả khi thêm `--enable-preview`.

## Tài liệu tham khảo

- [JEP 532 – Primitive Types in Patterns, `instanceof`, and `switch` (Fifth Preview)](https://openjdk.org/jeps/532): preview cuối cùng được phát hành trong Java 27.
- [Thông báo OpenJDK ngày 2026-11-09 – Withdrawing the Primitive Patterns preview feature](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html): quyết định ngừng phát triển, rút draft JEP 8393282 và loại bỏ tính năng khỏi JDK 28.
- [Draft JEP 8393282](https://openjdk.org/jeps/8393282): draft cho preview lần thứ sáu, đã được thông báo sẽ rút.
- [Oracle Java 27 – Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): lịch sử JEP 455, 488, 507, 530 và 532.
- [Oracle Java 27 – Safe Casting with `instanceof` and `switch`](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html): ví dụ kiểm tra chuyển đổi primitive có an toàn hay không.
- [Java Language Specification, Java SE 27 Preview – §5.7.1 Exactness of Testing Conversions](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html#jls-5.7.1): định nghĩa exactness và cách đánh giá mất thông tin.
- [Java Language Specification, Java SE 27 Preview – §5.7.2 Unconditionally Exact Testing Conversions](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html#jls-5.7.2): type-based và value-based unconditional exactness.
- [Java Language Specification, Java SE 27 Preview – §15.20.2 The `instanceof` Operator](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html#jls-15.20.2): quy tắc type comparison và pattern matching.
- [Oracle Java 27 – Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): cách biên dịch, chạy và giới hạn tương thích của preview feature.
