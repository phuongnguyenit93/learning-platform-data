# Tiêu chí sử dụng static import trong mã kiểm thử và mã tính toán dễ đọc

`static import` cho phép sử dụng **thành viên `static`** của một lớp hoặc interface mà không phải lặp lại tên kiểu ở mỗi lần gọi. Tính năng này có từ Java 5 và **vẫn được dùng trong Java hiện đại**, đặc biệt trong mã kiểm thử có nhiều câu lệnh assertion và trong một số công thức toán học có tên hàm quen thuộc.

Ví dụ, thay vì viết `Math.sqrt(value)`, ta có thể `import static java.lang.Math.sqrt;` rồi gọi `sqrt(value)`. Cả hai cách đều gọi **cùng một phương thức**. Điểm cần quyết định là cách nào giúp người đọc nhận ra hành vi nhanh hơn, ít nhầm lẫn hơn và dễ bảo trì khi mã phát triển.

Bài thuộc chương **Static import** của module `JAVA_VERSION_JAVA5`, tập trung vào tiêu chí áp dụng cho **mã kiểm thử và mã tính toán**, trong bối cảnh kiến thức Java 5 vẫn hữu ích hiện nay. Ví dụ kiểm thử sử dụng JUnit Jupiter (JUnit 5), còn ví dụ tính toán sử dụng Java Standard Library.

## 1. Cú pháp và phạm vi tác dụng

Có hai hình thức chính:

```java
import static java.lang.Math.PI;    // Nhập riêng một trường static
import static java.lang.Math.sqrt;  // Nhập riêng một phương thức static
// import static java.lang.Math.*;  // Nhập các thành viên static có thể truy cập
```

Sau đó có thể gọi:

```java
double radius = 3.0;
double circumference = 2 * PI * radius;
double side = sqrt(9.0);
```

So sánh:

| Cú pháp | Khi sử dụng | Người đọc nhìn thấy |
| --- | --- | --- |
| `Math.sqrt(x)` | Không dùng static import | Kiểu sở hữu phương thức và tên phương thức |
| `import static java.lang.Math.sqrt;` rồi `sqrt(x)` | Dùng single-static-import | Tên phương thức ngắn, nguồn gốc nằm ở đầu tệp |
| `import static java.lang.Math.*;` rồi `sqrt(x)` | Dùng static-import-on-demand | Tên ngắn nhưng khó biết chính xác những tên nào được đưa vào phạm vi |

`static import` chỉ đưa **tên các thành viên static có thể truy cập** vào phạm vi phân giải tên của tệp nguồn. Nó **không** biến phương thức thành phương thức thực thể, không thay đổi quyền truy cập `private`/`protected`, không tạo thêm đối tượng, và không làm chương trình chạy nhanh hơn. Trình biên dịch vẫn liên kết lời gọi tới thành viên phù hợp theo quy tắc Java.

Phân biệt hai cú pháp:

```java
import java.util.Collections;               // Import kiểu Collections
import static java.util.Collections.emptyList; // Import phương thức static
```

`import` thông thường giúp dùng tên kiểu ngắn hơn; `import static` giúp dùng tên thành viên `static` ngắn hơn. Chỉ dùng static import cho thành viên có quyền truy cập hợp lệ từ tệp hiện tại.

## 2. Tiêu chí đầu tiên: tên ngắn có còn rõ nghĩa tại chỗ gọi không?

Mục tiêu chính của static import là **giảm nhiễu cú pháp**. Nó phát huy tác dụng khi:

1. Tên phương thức/hằng số tự diễn đạt được việc đang làm, ví dụ `assertEquals`, `assertThrows` hoặc `PI` trong công thức toán.
2. Ngữ cảnh xung quanh đủ rõ để người đọc không cần thường xuyên tra xem phương thức thuộc lớp nào.
3. Trong một đoạn mã có nhiều lần dùng cùng một nhóm phương thức; bỏ tiền tố giúp nhìn thấy **logic chính**.
4. Tệp nguồn không có nhiều tên trùng hoặc các thư viện cùng cung cấp phương thức có chữ ký gần giống nhau.
5. Việc nhập tên ngắn không che giấu một hành vi quan trọng như tạo tài nguyên, thao tác hệ thống, ghi dữ liệu hay tác động ngoài dự kiến.

Ngược lại, tiền tố lớp có thể là **thông tin có giá trị**:

```java
long start = System.nanoTime();
int rounded = Math.round(3.6f);
```

`System.nanoTime()` nói rõ đang đọc một đồng hồ đo thời gian; `Math.round(...)` nói rõ thao tác làm tròn thuộc thư viện toán. Dạng `nanoTime()` hoặc `round(...)` có thể kém rõ hơn nếu tệp đang có nhiều hàm tiện ích và phương thức cùng tên.

**Quy tắc thực dụng:** đánh giá cách lời gọi hiện ra **ở nơi sử dụng**, chứ không chỉ xét số ký tự tiết kiệm ở dòng `import`.

## 3. Mã kiểm thử: nơi static import thường giúp đọc tốt hơn

Trong test, điều cần nhìn nhanh nhất thường là **đầu vào, kỳ vọng và điều kiện kiểm chứng**. Những lời gọi `Assertions.assertEquals(...)`, `Assertions.assertTrue(...)` hoặc `Assertions.assertThrows(...)` lặp lại hàng chục lần có thể khiến test dài mà không mang thêm thông tin.

### 3.1. Ví dụ với JUnit Jupiter

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    @Test
    void calculatesPriceAfterDiscount() {
        assertEquals(800, DiscountCalculator.apply(1000, 20));
        assertEquals(1000, DiscountCalculator.apply(1000, 0));
    }

    @Test
    void rejectsInvalidPercentage() {
        assertThrows(
            IllegalArgumentException.class,
            () -> DiscountCalculator.apply(1000, 101)
        );
    }

    static final class DiscountCalculator {
        static int apply(int amount, int percent) {
            if (amount < 0 || percent < 0 || percent > 100) {
                throw new IllegalArgumentException("Invalid discount");
            }
            return amount * (100 - percent) / 100;
        }
    }
}
```

Ở đây, hai import tường minh cho biết tệp sử dụng đúng `assertEquals` và `assertThrows`. Các dòng assertion thể hiện rõ **kết quả mong đợi** và **hành vi được kiểm tra**; người đọc tập trung vào mục tiêu của test.

Để so sánh, cách viết không có static import cũng đúng:

```java
org.junit.jupiter.api.Assertions.assertEquals(
    800, DiscountCalculator.apply(1000, 20)
);
```

Trong lớp test có nhiều assertion, dạng ngắn thường dễ quét mắt hơn. Với test chỉ có một assertion, quyết định phụ thuộc vào chuẩn viết code của dự án; không nhất thiết phải dùng static import bằng mọi giá.

JUnit Jupiter là thư viện kiểm thử bên ngoài JDK. Các dòng import ở ví dụ trên yêu cầu dự án đã khai báo dependency JUnit phù hợp. Cú pháp static import là tính năng của ngôn ngữ Java, độc lập với việc dùng framework kiểm thử nào.

### 3.2. Import cụ thể hay ký tự `*` trong test?

Hai cách sau đều hợp lệ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
// Hoặc:
// import static org.junit.jupiter.api.Assertions.*;
```

So sánh để lựa chọn:

| Tiêu chí | Nhập từng thành viên | Nhập `*` |
| --- | --- | --- |
| Biết chính xác API dùng trong tệp | Rõ ngay trong phần import | Cần đọc các lời gọi bên dưới |
| Thêm assertion mới | Có thể cần thêm dòng import | Không cần thêm import |
| Rà soát xung đột tên | Dễ phát hiện nguồn của từng tên | Phải chú ý hơn nếu có nhiều thư viện |
| Tệp test có nhiều assertion | Vẫn ổn, IDE thường tự quản lý | Có thể thuận tiện nếu thống nhất quy ước |

**Khuyến nghị mặc định:** ưu tiên **import tường minh** các assertion thường dùng. Có thể dùng `*` cho test khi quy ước của dự án cho phép, phạm vi tên rõ ràng và không có xung đột gây khó hiểu. Đây là quyết định về khả năng đọc và bảo trì, không phải khác biệt về hiệu năng.

### 3.3. Khi test dùng nhiều thư viện assertion

Nhiều thư viện có thể cùng cung cấp tên như `assertThat`. Chẳng hạn AssertJ và Hamcrest có các API tương tự nhau nhưng cách diễn đạt và kiểu đối số không giống nhau. Nhập tĩnh các phương thức cùng tên từ nhiều nguồn có thể làm lời gọi **mơ hồ** hoặc khiến người đọc khó xác định thư viện đang sử dụng.

Nếu một test buộc phải kết hợp nhiều thư viện:

- Ưu tiên nhất quán **một phong cách assertion chính** trong cùng lớp test.
- Chỉ static import các tên thực sự rõ nghĩa và không gây nhầm lẫn.
- Với lời gọi dễ nhầm, dùng tên lớp đầy đủ hoặc tên kiểu được import thường:

```java
// Ví dụ minh họa khi dự án có AssertJ:
org.assertj.core.api.Assertions.assertThat(actual)
    .isEqualTo(expected);
```

Cần có dependency tương ứng để ví dụ AssertJ biên dịch. Cách viết có tiền tố hữu ích khi sự xuất hiện của nhiều thư viện làm mất tính rõ ràng của lời gọi ngắn.

## 4. Mã tính toán: ưu tiên công thức dễ đọc và đơn vị rõ ràng

Trong mã tính toán, người đọc thường muốn đối chiếu biểu thức Java với công thức toán học. Static import có ích khi các tên toán học đã quen thuộc, chẳng hạn `PI`, `sqrt` hoặc `hypot`.

### 4.1. Ví dụ tính chu vi hình tròn và khoảng cách

```java
import static java.lang.Math.PI;
import static java.lang.Math.hypot;

public final class Geometry {
    private Geometry() {
    }

    public static double circumference(double radius) {
        if (!Double.isFinite(radius) || radius < 0) {
            throw new IllegalArgumentException("Invalid radius");
        }
        return 2 * PI * radius;
    }

    public static double distance(
            double x1, double y1, double x2, double y2) {
        return hypot(x2 - x1, y2 - y1);
    }

    public static void main(String[] args) {
        System.out.println(circumference(2.0));
        System.out.println(distance(0.0, 0.0, 3.0, 4.0)); // 5.0
    }
}
```

`2 * PI * radius` gần với ký hiệu toán học `2πr`. `hypot(dx, dy)` diễn đạt phép tính khoảng cách Euclid trong hai chiều; người đọc không phải lặp tiền tố `Math`. Nếu nhóm đang quen dùng `Math.hypot(...)` và muốn thấy nguồn gốc hàm tại điểm gọi, cách viết có tiền tố vẫn hoàn toàn hợp lý.

Giữ các thao tác **kiểm tra đầu vào** và xử lý trường hợp biên rõ ràng. Việc rút ngắn lời gọi không được làm mất thông tin về đơn vị (mét, pixel, radian), giới hạn miền xác định hay yêu cầu độ chính xác.

### 4.2. Khi các tên chung như `min`, `max` khó phân biệt

```java
import static java.lang.Math.max;
import static java.lang.Math.min;

public final class BoundedValue {
    public static int clamp(int value, int lower, int upper) {
        if (lower > upper) {
            throw new IllegalArgumentException("Invalid bounds");
        }
        return min(max(value, lower), upper);
    }
}
```

Biểu thức `min(max(value, lower), upper)` khá ngắn và dễ đọc với người quen công thức giới hạn giá trị. Nhưng trong một lớp còn có `max` hoặc `min` phục vụ nghiệp vụ khác, hai tên ngắn có thể gây khó phân biệt. Khi đó viết:

```java
return Math.min(Math.max(value, lower), upper);
```

Tiền tố `Math` ngay trong biểu thức thể hiện rõ thư viện thực hiện phép toán. Giữ cả hai phương án trong bộ công cụ, rồi chọn cách phù hợp với ngữ cảnh và quy ước codebase.

### 4.3. Static import không quyết định độ chính xác số học

Hai lời gọi này hoàn toàn tương đương về thuật toán:

```java
// Với import static java.lang.Math.sqrt;
double a = sqrt(2.0);
double b = Math.sqrt(2.0);
```

`static import` không làm thay đổi kiểu `double`, quy tắc làm tròn hoặc các vấn đề số thực. Khi nghiệp vụ cần tính tiền chính xác theo hệ thập phân, hãy chọn kiểu dữ liệu và quy tắc làm tròn thích hợp (thường là `BigDecimal` hoặc số nguyên biểu diễn đơn vị nhỏ nhất); không dựa vào sự ngắn gọn của biểu thức toán để quyết định kiểu dữ liệu.

## 5. Năm câu hỏi trước khi thêm static import

| Câu hỏi | Nếu câu trả lời là “có” | Quyết định thường phù hợp |
| --- | --- | --- |
| Tên ngắn có ý nghĩa rõ trong ngữ cảnh không? | `assertEquals` trong test, `PI` trong công thức | Cân nhắc static import |
| Có nhiều lần dùng cùng một API không? | Nhiều phép kiểm tra trong cùng test class | Static import giúp giảm lặp |
| Tiền tố kiểu có mang thông tin hữu ích không? | `System.nanoTime`, `Objects.requireNonNull` trong mã nghiệp vụ | Giữ tiền tố nếu dễ hiểu hơn |
| Có thành viên cùng tên từ nhiều nguồn không? | Nhiều `assertThat`, nhiều hàm `max` | Dùng tên lớp để tránh mơ hồ |
| Nhóm có chuẩn import rõ ràng không? | IDE và formatter áp dụng quy tắc ổn định | Tuân theo chuẩn chung, tránh thay đổi không cần thiết |

Hãy tự đọc một đoạn code **không mở phần import**: nếu khó đoán `when(...)`, `of(...)`, `get(...)` hoặc `valueOf(...)` thuộc API nào và mang tác dụng gì, tiền tố tên lớp thường giúp ích. Các tên ngắn kiểu này không mặc nhiên phù hợp cho static import chỉ vì chúng là `static`.

## 6. Các xung đột tên và cách giải quyết

Java phân giải lời gọi dựa trên những khai báo nhìn thấy được và kiểu đối số. Một static import có thể đưa thêm ứng viên vào tập tên cần xét. Khi các tên nhập vào trùng nhau, hoặc mã hiện tại có thành viên cùng tên, kết quả có thể khó hiểu hoặc trình biên dịch báo lời gọi mơ hồ.

### 6.1. Hai lớp cùng có phương thức `max`

`Math.max(int, int)` và `Integer.max(int, int)` đều tồn tại trong Java hiện đại. Nhập tên `max` từ cả hai lớp rồi gọi `max(4, 7)` có thể gây xung đột khi phân giải. Trong trường hợp này, hãy thể hiện chủ sở hữu:

```java
int selected = Math.max(4, 7);
// Hoặc:
int selectedFromInteger = Integer.max(4, 7);
```

**Không nên cố rút ngắn mọi lời gọi.** Một lời gọi đủ điều kiện (`Type.method(...)`) là cách sửa rõ ràng nhất khi tên bị tranh chấp.

### 6.2. Tên hàm nghiệp vụ giống hàm thư viện

Giả sử trong lớp có phương thức `max(...)` dành cho một quy tắc nghiệp vụ đặc thù. Nếu đồng thời static import `Math.max`, người duy trì phải xem xét kỹ kiểu và phạm vi các khai báo để biết lời gọi không đủ điều kiện thực sự chọn phương thức nào.

Cách làm dễ đọc hơn:

```java
int mathematicalMaximum = Math.max(left, right);
int policyMaximum = PolicyLimits.maxAllowed(left, right);
```

Cách gọi có tên kiểu cho biết rõ đây là phép toán số học hay quy tắc hạn mức. Nếu API nghiệp vụ nằm trong cùng lớp, hãy đặt tên đủ diễn đạt thay vì cố đặt trùng `max`.

### 6.3. Import `*` không có nghĩa là ghi đè thành viên lớp khác

`import static SomeType.*;` không sao chép mã, không thay đổi phương thức nào ở `SomeType` và không ảnh hưởng đến thành viên của một lớp khác. Nó chỉ thay đổi việc **có thể gọi thành viên `static` bằng tên ngắn nào tại tệp nguồn**. Nếu tên trở nên mơ hồ, có thể dùng lời gọi có tiền tố kiểu ngay tại vị trí sử dụng.

## 7. Phân biệt static import với các cơ chế khác

| Cơ chế | Ví dụ | Bản chất |
| --- | --- | --- |
| Import kiểu | `import java.util.List;` | Dùng tên kiểu `List` thay cho tên đầy đủ |
| Static import thành viên | `import static java.lang.Math.PI;` | Dùng tên `PI` thay cho `Math.PI` |
| Gọi phương thức thực thể | `text.trim()` | Cần đối tượng `text`; không thể static import `trim` |
| Gọi phương thức static bình thường | `Math.sqrt(16)` | Truy cập thành viên qua tên kiểu |
| Override/đa hình | `service.execute()` | Chọn hành vi theo kiểu đối tượng; không liên quan static import |

Một số API khai báo các hằng số hoặc nested type `static`, và những thành viên có thể truy cập cũng nằm trong phạm vi của static import. Tuy nhiên, với kiểu lồng hoặc hằng số dễ gây nhầm lẫn, viết tên kiểu sở hữu sẽ làm ý nghĩa rõ hơn. Ví dụ `TimeUnit.SECONDS` thường dễ nhận ra hơn một tên `SECONDS` đứng riêng trong nhiều ngữ cảnh.

## 8. Ví dụ so sánh trước và sau khi chỉnh mã

### 8.1. Test có nhiều assertion

**Cách viết có tiền tố:**

```java
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.Test;

class NameValidatorTest {
    @Test
    void trimsAndRejectsBlankNames() {
        Assertions.assertEquals("Mai", NameValidator.normalize(" Mai "));
        Assertions.assertThrows(
            IllegalArgumentException.class,
            () -> NameValidator.normalize("   ")
        );
    }

    static final class NameValidator {
        static String normalize(String name) {
            if (name == null || name.trim().isEmpty()) {
                throw new IllegalArgumentException("Name is blank");
            }
            return name.trim();
        }
    }
}
```

**Cách viết với static import:** chỉ cần đổi hai dòng import và hai lời gọi, hành vi kiểm thử không thay đổi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

// Trong phương thức test:
assertEquals("Mai", NameValidator.normalize(" Mai "));
assertThrows(
    IllegalArgumentException.class,
    () -> NameValidator.normalize("   ")
);
```

Nếu tên `assertEquals`, `assertThrows` quá quen thuộc với nhóm phát triển, cách thứ hai cho phép tập trung vào kỳ vọng của test. Đoạn rút gọn ở trên minh họa **phần thay đổi** trong cùng ngữ cảnh lớp test, không phải một tệp Java độc lập.

### 8.2. Mã tính toán nhỏ cần chọn lọc

Không nhất thiết import mọi thành viên `Math` khi chỉ có một biểu thức:

```java
// Rõ nguồn gốc, không thêm import:
double width = Math.hypot(dx, dy);
```

Khi trong cùng lớp có nhiều công thức hình học, một nhóm tên cụ thể có thể làm phần thân hàm gọn hơn:

```java
import static java.lang.Math.PI;
import static java.lang.Math.hypot;
import static java.lang.Math.sqrt;

// Các công thức trong cùng tệp:
double circumference = 2 * PI * radius;
double diagonal = hypot(width, height);
double root = sqrt(discriminant);
```

Không nên chỉ nhìn vào số lượng import. Hãy đánh giá liệu người đọc có hiểu **vai trò của mỗi hàm** khi nó xuất hiện giữa nhiều phép tính và API khác hay không.

## 9. Bài tập ứng dụng

### Bài 1: Chọn cách viết dễ đọc hơn

Một test có 12 lần gọi `Assertions.assertEquals` và `Assertions.assertThrows`, không có thư viện assertion khác. Bạn sẽ chọn cách nào?

**Gợi ý:** static import **hai phương thức dùng thực tế** thường giúp giảm nhiễu và vẫn rõ xuất xứ. Nhập `*` cũng có thể chấp nhận được nếu đó là quy ước của dự án.

### Bài 2: Xử lý tên trùng trong mã tính toán

Trong một lớp chứa cả phép toán thuần túy và hàm nghiệp vụ có tên `min`, có nên tiếp tục dùng tên `min(...)` không có tiền tố ở khắp nơi?

**Gợi ý:** không nên dựa vào người đọc phải tra kiểu và overload ở mọi lời gọi. Dùng `Math.min(...)` cho phép toán số học; đặt tên phương thức nghiệp vụ cụ thể như `minimumAllowedAmount(...)`.

### Bài 3: Static import có làm kết quả thay đổi không?

So sánh:

```java
double x = Math.sqrt(25);
```

và:

```java
import static java.lang.Math.sqrt;
// Trong phương thức:
double x = sqrt(25);
```

**Đáp án:** cả hai đều cho `x == 5.0` và cùng dùng `Math.sqrt`. Sự khác biệt chỉ là cách viết trong mã nguồn, với điều kiện không có xung đột tên làm thay đổi quá trình phân giải lời gọi.

## 10. Checklist khi review static import

- **Mã kiểm thử:** ưu tiên static import cho những assertion phổ biến và rõ nghĩa như `assertEquals`, `assertThrows`; giữ nhất quán thư viện assertion trong cùng tệp.
- **Mã tính toán:** cân nhắc static import cho `PI`, `sqrt`, `hypot` khi chúng giúp công thức dễ hiểu; dùng `Math.method(...)` nếu tiền tố làm rõ ý nghĩa hơn.
- **Tránh mơ hồ:** xem xét các tên ngắn phổ biến như `of`, `valueOf`, `min`, `max`, `assertThat` khi có nhiều nguồn cung cấp.
- **Ưu tiên import cụ thể:** chọn `import static Type.member;` khi chỉ dùng vài thành viên; dùng `*` có chủ đích và theo quy ước dự án.
- **Không kỳ vọng cải thiện hiệu năng:** static import chỉ là cú pháp ở thời điểm biên dịch, không thay đổi thuật toán, dữ liệu, độ chính xác hay cơ chế đồng thời.
- **Giữ biểu thức có ý nghĩa:** tên kiểu, đơn vị, quy tắc kiểm tra và ngoại lệ phải đủ rõ để mã dễ bảo trì, dù dùng tên ngắn hay tên đầy đủ.

**Nguyên tắc xuyên suốt:** static import tốt khi giúp người đọc tập trung vào ý nghĩa của phép kiểm thử hoặc công thức mà **không phải đoán nguồn gốc hành vi**. Sử dụng có chọn lọc sẽ làm mã Java hiện đại gọn và rõ; sử dụng tràn lan có thể khiến tên trở nên khó phân biệt.
