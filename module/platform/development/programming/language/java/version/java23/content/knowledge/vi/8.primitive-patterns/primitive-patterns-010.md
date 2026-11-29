# Boxing, unboxing và trường hợp `null`

Boxing và unboxing là các phép chuyển đổi giữa kiểu nguyên thủy và lớp wrapper tương ứng. Chúng vẫn là quy tắc Java ổn định và xuất hiện thường xuyên trong collections, API nhận tham chiếu, biểu thức số học và pattern matching với kiểu tham chiếu. Điểm cần chú ý là wrapper là một reference nên có thể mang giá trị `null`, còn kiểu nguyên thủy không có giá trị `null`. Khi Java tự unbox một wrapper `null`, chương trình ném `NullPointerException`.

**Cần phân biệt wrapper patterns với Primitive Types in Patterns.** Pattern như `instanceof Integer i` kiểm tra một đối tượng `Integer`; nó không tự biến một `Long`, `Double` hay `null` thành `int`. Tính năng mở rộng pattern matching sang kiểu nguyên thủy từng ở trạng thái preview từ Java 23 đến Java 27, nhưng OpenJDK đã quyết định dừng phát triển và loại bỏ tính năng đó khỏi JDK 28. Vì vậy, nội dung áp dụng hiện nay tập trung vào boxing/unboxing chuẩn, reference patterns và xử lý `null` rõ ràng.

## 1. Tám cặp kiểu nguyên thủy và wrapper

Java có tám kiểu nguyên thủy không phải kiểu tham chiếu. Mỗi kiểu có một lớp wrapper tương ứng trong `java.lang`:

| Kiểu nguyên thủy | Wrapper | Phương thức lấy giá trị nguyên thủy |
|---|---|---|
| `boolean` | `Boolean` | `booleanValue()` |
| `byte` | `Byte` | `byteValue()` |
| `short` | `Short` | `shortValue()` |
| `char` | `Character` | `charValue()` |
| `int` | `Integer` | `intValue()` |
| `long` | `Long` | `longValue()` |
| `float` | `Float` | `floatValue()` |
| `double` | `Double` | `doubleValue()` |

Kiểu nguyên thủy lưu một giá trị thuộc miền giá trị của kiểu. Wrapper là một object bất biến có thể được truyền như một reference, lưu trong collection và nhận `null`. Wrapper không phải một primitive có thêm trạng thái rỗng; đó là hai loại giá trị có quy tắc kiểu khác nhau.

## 2. Boxing và unboxing

**Boxing** chuyển một giá trị nguyên thủy sang wrapper tương ứng. **Unboxing** lấy giá trị nguyên thủy từ wrapper tương ứng. Java thực hiện hai phép chuyển đổi này tường minh qua các phương thức như `Integer.valueOf` và `intValue`, hoặc tự động trong những ngữ cảnh được ngôn ngữ cho phép.

```java
final class BoxingExample {
    static void demonstrate() {
        int count = 42;

        // Boxing tường minh
        Integer boxedExplicitly = Integer.valueOf(count);

        // Autoboxing: compiler chèn phép boxing
        Integer boxedAutomatically = count;

        // Unboxing tường minh
        int first = boxedExplicitly.intValue();

        // Auto-unboxing: compiler chèn phép unboxing
        int second = boxedAutomatically;
    }
}
```

Các phép chuyển đổi thường xuất hiện ở những vị trí sau:

| Ngữ cảnh | Ví dụ | Chuyển đổi |
|---|---|---|
| Gán primitive cho wrapper | `Integer n = 10;` | Boxing |
| Gán wrapper cho primitive | `int n = boxed;` | Unboxing |
| Truyền primitive vào tham số wrapper | `acceptInteger(10);` với `acceptInteger(Integer)` | Boxing |
| Truyền wrapper vào tham số primitive | `acceptInt(boxed);` với `acceptInt(int)` | Unboxing |
| Tính toán số học với wrapper | `Integer total = boxed + 1;` | Unboxing để tính toán, sau đó boxing kết quả nếu cần |
| Dùng `Boolean` làm điều kiện | `if (enabled) { ... }` | Unboxing sang `boolean` |

Ví dụ collection cho thấy vì sao boxing vẫn xuất hiện dù cú pháp nhìn giống primitive:

```java
import java.util.ArrayList;
import java.util.List;

final class CollectionBoxingExample {
    static void demonstrate() {
        List<Integer> scores = new ArrayList<>();
        scores.add(95); // int 95 được boxing thành Integer

        int firstScore = scores.get(0); // Integer được unbox thành int
    }
}
```

Generic type arguments phải là reference types, nên `List<int>` không hợp lệ; `List<Integer>` là cách biểu diễn chuẩn. Với xử lý số lượng lớn và thiên về số học, cân nhắc dùng `int[]`, `IntStream`, `LongStream` hoặc `DoubleStream` để giữ dữ liệu ở dạng primitive và tránh boxing không cần thiết. Nếu collection có thể chứa `null`, phép gán `int firstScore = scores.get(0)` cũng có thể ném `NullPointerException` khi unbox phần tử đó.

### Boxing không đảm bảo tạo object mới

Không nên dựa vào identity của wrapper sau boxing. Đặc tả đảm bảo một số kết quả boxing của constant expressions trong phạm vi quy định sẽ dùng reference có thể so sánh bằng `==`: `true`/`false`, ký tự có mã từ `0` đến `127`, và các giá trị nguyên từ `-128` đến `127`. Triển khai được phép cache thêm các giá trị khác. Do đó, cùng một giá trị số có thể dùng chung object trong một số trường hợp, nhưng chương trình không được giả định mọi phép boxing đều tạo object mới hoặc mọi wrapper có cùng giá trị đều có cùng identity.

```java
final class WrapperIdentityExample {
    public static void main(String[] args) {
        Integer a = 1000;
        Integer b = 1000;

        System.out.println(a.equals(b)); // true: so sánh giá trị
        System.out.println(a == b);      // Không dùng để so sánh giá trị số
    }
}
```

Hãy dùng `equals`, `Objects.equals` hoặc chuyển sang primitive sau khi đã bảo đảm reference không null. `==` giữa hai wrapper reference kiểm tra identity. Nếu một toán hạng của phép so sánh số học là primitive, Java có thể unbox wrapper; khi đó một wrapper `null` lại có thể gây `NullPointerException`.

## 3. Vì sao unboxing `null` gây `NullPointerException`?

Một wrapper có thể chứa reference `null`. Unboxing cần đọc giá trị primitive từ object wrapper, nhưng không có object để gọi phương thức tương ứng khi reference là `null`. Theo JLS §5.1.8, unboxing một reference `null` ném `NullPointerException`.

```java
final class UnboxingNullExample {
    public static void main(String[] args) {
        Integer quantity = null;

        int value = quantity;       // NullPointerException
        int next = quantity + 1;    // NullPointerException
        boolean positive = quantity > 0; // NullPointerException
    }
}
```

Lỗi không nhất thiết xuất hiện ở dòng có phép gán. Nó có thể phát sinh gián tiếp trong:

- Biểu thức số học hoặc so sánh số (`+`, `-`, `*`, `<`, `>=`, ...).
- Điều kiện `if`, `while` hoặc toán tử logic khi biểu thức có kiểu `Boolean`.
- Tham số phương thức hoặc constructor có kiểu primitive nhưng đối số là wrapper.
- Biểu thức điều kiện hoặc `switch` có quy tắc chuyển đổi khiến wrapper bị unbox.
- Đọc phần tử collection hoặc kết quả `Map.get` rồi gán thẳng vào biến primitive.

Ví dụ với `Boolean`:

```java
final class BooleanUnboxingExample {
    public static void main(String[] args) {
        Boolean enabled = null;

        if (enabled) { // Auto-unboxing sang boolean; ném NullPointerException
            System.out.println("Enabled");
        }
    }
}
```

Đây là lỗi runtime, không phải lỗi biên dịch. Compiler biết `Boolean` có thể được unbox thành `boolean`, nhưng không thể luôn biết giá trị reference tại thời điểm chạy có phải `null` hay không.

## 4. Xử lý null trước khi unboxing

Khi `null` có ý nghĩa nghiệp vụ, hãy xử lý trạng thái đó trước khi chuyển sang primitive. Nếu `null` biểu thị dữ liệu không hợp lệ, từ chối sớm bằng một thông báo rõ ràng. Nếu `null` biểu thị “không có giá trị”, chọn một cách biểu diễn vắng mặt phù hợp.

### Kiểm tra null và chọn giá trị mặc định

```java
static int quantityOrZero(Integer quantity) {
    if (quantity == null) {
        return 0;
    }
    return quantity; // Unboxing an toàn vì nhánh null đã được xử lý
}
```

Toán tử ba ngôi cũng có thể dùng sau khi kiểm tra:

```java
Integer supplied = null;
int quantity = supplied == null ? 0 : supplied;
```

Chỉ dùng giá trị mặc định khi nghiệp vụ thực sự xem “không có dữ liệu” tương đương với giá trị đó. Không tự động biến `null` thành `0`, `false` hoặc một giá trị sentinel nếu điều đó làm mất ý nghĩa khác biệt giữa “không biết”, “không được cung cấp” và “giá trị bằng không”.

### Từ chối null ngay tại biên API

Nếu phương thức yêu cầu bắt buộc một giá trị, hãy kiểm tra rõ ràng:

```java
import java.util.Objects;

final class RequireNonNullExample {
    static int increment(Integer value) {
        int actual = Objects.requireNonNull(value, "value must not be null");
        return actual + 1;
    }
}
```

`Objects.requireNonNull` trả về reference nếu khác null và ném `NullPointerException` với thông báo đã chọn nếu null. Sau phép kiểm tra, việc gán sang `int` thực hiện unboxing an toàn. Cách này làm hợp đồng phương thức dễ hiểu hơn so với để lỗi xuất hiện ở một phép tính xa phía dưới.

### Dùng Boolean một cách tường minh

Nếu `Boolean` có ba trạng thái nghiệp vụ (`true`, `false`, `null`), hãy xử lý đủ cả ba:

```java
static void process(Boolean approved) {
    if (Boolean.TRUE.equals(approved)) {
        System.out.println("Approved");
    } else if (Boolean.FALSE.equals(approved)) {
        System.out.println("Rejected");
    } else {
        System.out.println("No decision supplied");
    }
}
```

`Boolean.TRUE.equals(approved)` và `Boolean.FALSE.equals(approved)` không unbox `approved`, nên an toàn với null. Nếu null có nghĩa giống false trong nghiệp vụ, có thể chỉ dùng `Boolean.TRUE.equals(approved)`; hãy ghi rõ ý nghĩa đó trong tên biến hoặc tài liệu API.

### Dùng OptionalInt khi kết quả int có thể vắng mặt

Với một phương thức trả về một kết quả `int` có thể không tồn tại, `OptionalInt` là kiểu chuyên biệt đã ổn định từ Java 8:

```java
import java.util.OptionalInt;

final class OptionalIntExample {
    static OptionalInt findPort(String name) {
        if ("http".equals(name)) {
            return OptionalInt.of(80);
        }
        return OptionalInt.empty();
    }

    public static void main(String[] args) {
        int port = findPort("http").orElse(8080);
        System.out.println(port);
    }
}
```

`OptionalInt` biểu diễn hai trạng thái có/không có một giá trị `int`, không cần dùng `Integer null` làm tín hiệu vắng mặt. Tương tự, Java cung cấp `OptionalLong` và `OptionalDouble`. `OptionalInt` chủ yếu phù hợp làm kiểu trả về khi thực sự cần biểu diễn “không có kết quả”; bản thân biến `OptionalInt` cũng không nên là `null`.

## 5. Boxing, unboxing và pattern matching ổn định

Pattern matching với kiểu tham chiếu là cơ chế ổn định và hữu ích để kiểm tra wrapper mà không phải cast thủ công. Pattern `instanceof` được hoàn tất trong Java 16; pattern matching cho `switch` được hoàn tất trong Java 21.

### `instanceof` với wrapper pattern

```java
final class WrapperPatternExample {
    static int readInteger(Object value, int fallback) {
        if (value instanceof Integer number) {
            return number; // number khác null; unboxing an toàn
        }
        return fallback;
    }
}
```

Nếu `value` là `null`, biểu thức `value instanceof Integer number` trả về `false`; nó không ném `NullPointerException` và không khởi tạo biến pattern `number`. Nếu khớp, `number` là một reference `Integer` khác null. Khi `return number` chuyển sang kiểu trả về `int`, Java unbox reference đó an toàn.

Wrapper pattern kiểm tra kiểu runtime của object. Ví dụ, một object chứa `Long` không khớp `Integer`, kể cả khi giá trị của nó nằm trong miền `int`. Không có chuyển đổi số ngầm từ `Long` sang `Integer` trong reference type pattern:

```java
Object value = Long.valueOf(42L);

if (value instanceof Integer number) {
    // Không chạy: object thực tế là Long
}
```

Nếu muốn chấp nhận nhiều kiểu số, hãy viết rõ từng trường hợp và chính sách chuyển đổi, bao gồm xử lý tràn số:

```java
final class ExplicitNumberConversionExample {
    static int toInt(Object value) {
        if (value instanceof Integer number) {
            return number;
        }
        if (value instanceof Long number) {
            return Math.toIntExact(number);
        }
        throw new IllegalArgumentException("Expected Integer or in-range Long");
    }
}
```

`Math.toIntExact` ném `ArithmeticException` nếu `long` nằm ngoài miền `int`; điều này tránh âm thầm cắt mất bit như phép cast `(int) longValue`.

### Pattern switch và nhãn `case null`

Với pattern switch trên một selector kiểu tham chiếu, có thể xử lý null bằng nhãn `case null`:

```java
final class WrapperSwitchExample {
    static String describe(Object value) {
        return switch (value) {
            case null -> "missing";
            case Integer number -> "Integer: " + number;
            case Long number -> "Long: " + number;
            default -> "other type";
        };
    }
}
```

Đây là cách dùng pattern switch ổn định từ Java 21. Nhánh `case null` xử lý reference null trước khi các type patterns chạy. Pattern `case Integer number` chỉ khớp object `Integer` khác null; nếu cần primitive, có thể unbox biến `number` bên trong nhánh đó.

Một điểm dễ nhầm: `default` không tự động bắt `null`. Nếu selector là null và switch không có nhãn `case null`, switch ném `NullPointerException`, kể cả khi đã có `default` hoặc một type pattern rộng như `case Object obj`. Có thể viết `case null, default` để gộp null và mọi giá trị còn lại vào cùng một nhánh khi nghiệp vụ không cần phân biệt chúng.

Với selector kiểu `Byte`, `Short`, `Character` hoặc `Integer` trong cú pháp switch hằng số truyền thống, Java unbox selector để xét giá trị primitive. Nếu selector là `null`, switch ném `NullPointerException`. Khi cần phân biệt null, hãy dùng pattern switch có `case null` hoặc kiểm tra null trước switch.

## 6. Các lỗi so sánh wrapper thường gặp

Hai biểu thức trông gần giống nhau nhưng có ngữ nghĩa khác nhau:

```java
final class WrapperComparisonExample {
    static void demonstrate() {
        Integer left = 1000;
        Integer right = 1000;

        boolean sameReference = left == right; // So sánh identity
        boolean sameValue = left.equals(right); // So sánh giá trị wrapper
        boolean equalsPrimitive = left == 1000; // Unboxing left rồi so sánh số
    }
}
```

`left == right` so sánh hai reference. Kết quả không phải phép so sánh giá trị số và không được dựa vào cache wrapper để làm cho nó đúng. `left.equals(right)` so sánh giá trị nhưng sẽ ném `NullPointerException` nếu `left` null. `Objects.equals(left, right)` là lựa chọn null-safe khi cần so sánh hai wrapper.

```java
import java.util.Objects;

final class NullSafeComparisonExample {
    static boolean compare(Integer left, Integer right) {
        return Objects.equals(left, right); // null-safe
    }
}
```

Ngược lại, `left == 0`, `left > 0` hoặc `left + 1` cần unbox `left` và ném `NullPointerException`. Hãy xem xét kiểu của cả hai toán hạng và ngữ cảnh chuyển đổi thay vì chỉ nhìn cú pháp `==`.

## 7. Primitive Patterns: trạng thái thực tế sau Java 27

Java 23 giới thiệu Primitive Types in Patterns, `instanceof`, and `switch` dưới dạng preview qua JEP 455. Mục tiêu là mở rộng pattern matching để làm việc với primitive types và các chuyển đổi giữa primitive với reference types. Tính năng tiếp tục được preview qua các JDK sau:

| JDK | JEP | Trạng thái tại bản phát hành |
|---|---|---|
| Java 23 | [JEP 455](https://openjdk.org/jeps/455) | Preview lần 1 |
| Java 24 | [JEP 488](https://openjdk.org/jeps/488) | Preview lần 2 |
| Java 25 | [JEP 507](https://openjdk.org/jeps/507) | Preview lần 3 |
| Java 26 | [JEP 530](https://openjdk.org/jeps/530) | Preview lần 4 |
| Java 27 | [JEP 532](https://openjdk.org/jeps/532) | Preview lần 5 |

Ngày 09/11/2026, nhóm OpenJDK thông báo dừng phát triển Primitive Types in Patterns, `instanceof`, and `switch`; bản draft JEP 8393282 dự kiến làm preview lần 6 sẽ bị rút và tính năng sẽ bị loại khỏi JDK 28, kể cả khi bật `--enable-preview`. Vì vậy:

- Không xem primitive patterns là tính năng Java ổn định.
- Không đưa cú pháp primitive pattern từ các bản preview vào mã mới cần nâng cấp qua JDK 28.
- Không giả định `--enable-preview` của JDK 28 sẽ giữ lại tính năng này.
- Dùng wrapper reference patterns, `case null`, kiểm tra null và chuyển đổi số tường minh như các phần trước.

JEP 455–532 vẫn có giá trị để hiểu lịch sử thiết kế và mã thử nghiệm cũ. Chúng không phải hướng dẫn triển khai hiện hành. Thông báo rút tính năng cũng đề cập một hướng thiết kế khác là Constant Patterns; đây là công việc thiết kế riêng, không phải một API ổn định thay thế mà ứng dụng có thể sử dụng ngay.

## 8. Hướng dẫn áp dụng

- Dùng primitive khi giá trị luôn hiện diện và không cần biểu diễn trạng thái thiếu.
- Dùng wrapper khi API, collection hoặc mô hình dữ liệu cần reference type hay cần biểu diễn null có chủ đích.
- Kiểm tra null trước mọi phép toán, điều kiện hoặc lời gọi có thể tự unbox wrapper.
- Dùng `Objects.requireNonNull` nếu null vi phạm hợp đồng; dùng giá trị mặc định chỉ khi nghiệp vụ xác định rõ cách thay thế.
- Dùng `Boolean.TRUE.equals(value)` khi chỉ cần biết trạng thái true và muốn null được xem là không true; kiểm tra đủ ba trạng thái nếu null có ý nghĩa riêng.
- Dùng `OptionalInt`, `OptionalLong` hoặc `OptionalDouble` cho kết quả primitive có thể vắng mặt ở API trả về.
- Dùng `instanceof Integer number` hoặc pattern switch trên wrapper để kiểm tra object; nhớ rằng pattern này không chuyển đổi mọi loại `Number` sang primitive.
- Dùng `Objects.equals` hoặc `equals` để so sánh wrapper theo giá trị; không dùng `==` giữa hai wrapper để so sánh số.
- Dùng `IntStream`, `LongStream`, `DoubleStream` hoặc mảng primitive trong pipeline tính toán chuyên về số để tránh boxing không cần thiết.
- Xem Primitive Types in Patterns là preview đã bị rút khỏi lộ trình JDK 28, không phải nền tảng cho mã mới.

## Kết luận

Boxing và unboxing tiếp tục là một phần ổn định của Java, nhưng wrapper có thể null và unboxing null luôn gây `NullPointerException`. Pattern matching ổn định với wrapper giúp kiểm tra kiểu và loại trừ null một cách rõ ràng; pattern switch còn cho phép xử lý null bằng `case null`. Primitive Patterns từng được preview từ Java 23 đến Java 27 nhưng đã bị OpenJDK dừng phát triển và lên kế hoạch loại khỏi JDK 28. Với mã hiện đại, hãy giữ ranh giới primitive/reference rõ ràng, xử lý null trước khi unboxing và dùng các pattern tham chiếu đã ổn định.

## Tài liệu tham khảo

- [Java Language Specification, Java SE 27 — §5.1.7 Boxing Conversion và §5.1.8 Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html#jls-5.1.7)
- [Java Language Specification, Java SE 27 — §15.20.2 The `instanceof` Operator](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.20.2)
- [Oracle Java 27 — Pattern Matching with `switch`, mục Null case Labels](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html)
- [Oracle Java 27 — Type Patterns](https://docs.oracle.com/en/java/javase/27/language/type-patterns.html)
- [JEP 394 — Pattern Matching for `instanceof` (Final)](https://openjdk.org/jeps/394)
- [JEP 441 — Pattern Matching for `switch` (Final)](https://openjdk.org/jeps/441)
- [JEP 455 — Primitive Types in Patterns, `instanceof`, and `switch` (Preview)](https://openjdk.org/jeps/455)
- [JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)](https://openjdk.org/jeps/488)
- [JEP 507 — Primitive Types in Patterns, `instanceof`, and `switch` (Third Preview)](https://openjdk.org/jeps/507)
- [JEP 530 — Primitive Types in Patterns, `instanceof`, and `switch` (Fourth Preview)](https://openjdk.org/jeps/530)
- [JEP 532 — Primitive Types in Patterns, `instanceof`, and `switch` (Fifth Preview)](https://openjdk.org/jeps/532)
- [OpenJDK Amber Spec Experts — Withdrawing the Primitive Patterns Preview Feature, 9 November 2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html)
- [OpenJDK / Inside Java — Withdrawing the Primitive Patterns Preview Feature, 11 November 2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)
- [Java SE API — `OptionalInt`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalInt.html)
