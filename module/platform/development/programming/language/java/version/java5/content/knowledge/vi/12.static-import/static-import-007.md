# Tương tác với phương thức nạp chồng

Trong Java, **static import** cho phép gọi một phương thức `static` bằng tên ngắn mà không cần lặp lại tên lớp sở hữu. Tính năng này xuất hiện từ Java 5 và vẫn hữu ích trong Java hiện đại, đặc biệt với những phương thức tiện ích như `Math.max`, `Objects.requireNonNull` và các hàm tạo dữ liệu trong mã kiểm thử.

Khi một lớp có nhiều phương thức `static` **cùng tên nhưng khác danh sách tham số** (method overloading), static import có thể đưa **cả nhóm overload** đó vào phạm vi sử dụng. Trình biên dịch vẫn lựa chọn phiên bản cần gọi dựa trên **kiểu đối số và các quy tắc tra cứu tên/nạp chồng của Java**. Static import không tạo một thuật toán chọn phương thức mới.

**Mục tiêu:** hiểu static import tương tác với overloaded methods như thế nào; phân biệt tra cứu tên và chọn overload; dự đoán được kết quả khi có widening, boxing, varargs và `null`; nhận biết xung đột khi import từ nhiều lớp; và áp dụng cách viết rõ ràng, dễ bảo trì.

> Phạm vi: bài học tập trung vào cơ chế từ Java 5 còn dùng đến hiện nay. Một số API được giới thiệu sau Java 5, chẳng hạn các overload nhận `Supplier` của `Objects.requireNonNull`, được sử dụng để minh họa các tình huống thực tế trên JDK hiện đại.

## 1. Static import một tên phương thức sẽ đưa những gì vào phạm vi?

Xét các overload của `java.lang.Math.max`:

```java
// Các chữ ký public static tiêu biểu trong Math:
// int max(int a, int b)
// long max(long a, long b)
// float max(float a, float b)
// double max(double a, double b)
```

Nếu không dùng static import, mỗi lời gọi phải có tên lớp:

```java
int largerInt = Math.max(5, 9);
long largerLong = Math.max(5L, 9L);
double largerDouble = Math.max(2.5, 7.25);
```

Khi dùng **single-static-import**:

```java
import static java.lang.Math.max;

public class MathExample {
    public static void main(String[] args) {
        int largerInt = max(5, 9);
        long largerLong = max(5L, 9L);
        double largerDouble = max(2.5, 7.25);

        System.out.println(largerInt);    // 9
        System.out.println(largerLong);   // 9
        System.out.println(largerDouble); // 7.25
    }
}
```

Dòng `import static java.lang.Math.max;` cho phép sử dụng **tất cả overload `max` có thể truy cập** từ kiểu `Math`. Nó không chọn trước overload `int` hoặc `double`. Mỗi lời gọi `max(...)` vẫn được phân giải tại thời điểm biên dịch.

### Hai dạng static import

| Khai báo | Thành viên được đưa vào phạm vi | Điều cần nhớ |
| --- | --- | --- |
| `import static java.lang.Math.max;` | Các thành viên static tên `max` có thể truy cập, gồm những overload của `max` | Thường dễ truy vết hơn |
| `import static java.lang.Math.*;` | Các thành viên static có thể truy cập của `Math`, gồm các phương thức và hằng như `PI` | Tiện trong ngữ cảnh toán học dày đặc, nhưng dễ đưa nhiều tên vào phạm vi |

Static import không biến phương thức instance thành phương thức static, không import constructor và không thay đổi quyền truy cập của thành viên `private`. Các khai báo này chỉ có tác dụng **trong compilation unit chứa import**; không làm thay đổi mã đã định nghĩa trong lớp `Math`.

## 2. Hai bước khác nhau: tra cứu tên và chọn overload

Khi gặp `max(5, 9)`, trình biên dịch phải thực hiện hai việc liên quan:

1. **Tra cứu tên:** xác định những khai báo phương thức tên `max` có thể được xét từ vị trí lời gọi, kể cả các thành viên hiện diện trong lớp/phạm vi hiện tại và những static import thích hợp.
2. **Phân giải overload:** trong nhóm phương thức được xét, tìm phương thức áp dụng được và cụ thể nhất cho **kiểu tĩnh của đối số**.

Static import tác động vào bước thứ nhất; **các quy tắc overloading thông thường** điều khiển bước thứ hai. Thứ tự các dòng `import static` ở đầu tệp không phải thứ tự ưu tiên lựa chọn overload.

### Ba giai đoạn tìm phương thức áp dụng được

Đối với các lời gọi phương thức thông thường, Java lần lượt xét:

| Giai đoạn | Dạng áp dụng | Chuyển đổi đáng chú ý |
| --- | --- | --- |
| 1. Strict, fixed arity | Số đối số khớp các tham số thường; tham số varargs có thể được xem như một mảng | Widening primitive (`int` → `long`) và widening reference (`String` → `Object`), không boxing |
| 2. Loose, fixed arity | Chỉ xét khi giai đoạn 1 không có ứng viên áp dụng | Cho phép thêm boxing/unboxing phù hợp |
| 3. Variable arity | Chỉ xét khi hai giai đoạn trước không tìm được phương thức áp dụng | Cho phép đóng gói các đối số cuối thành mảng varargs |

Tại **giai đoạn đầu tiên tìm được phương thức áp dụng**, trình biên dịch xác định phương thức **cụ thể nhất**. Nếu có nhiều ứng viên không chọn được một ứng viên duy nhất, lời gọi bị báo **ambiguous method call**. Java không chuyển sang giai đoạn sau để giải quyết một sự mơ hồ ở giai đoạn hiện tại.

Đây là quy tắc của Java nói chung, không có một quy tắc nạp chồng riêng dành cho static import.

## 3. Các overload của cùng một phương thức sau static import

Ví dụ này chỉ dùng một static import:

```java
import static java.lang.Math.max;

public class PickMax {
    public static void main(String[] args) {
        int a = max(3, 8);        // max(int, int)
        long b = max(3, 8L);      // max(long, long)
        float c = max(3, 8.5f);   // max(float, float)
        double d = max(3, 8.5);   // max(double, double)

        System.out.println(a); // 8
        System.out.println(b); // 8
        System.out.println(c); // 8.5
        System.out.println(d); // 8.5
    }
}
```

Trong biểu thức `max(3, 8L)`, `3` có kiểu `int` và `8L` có kiểu `long`. Overload `max(long, long)` áp dụng sau khi widening `int` thành `long`. Tương tự, `max(3, 8.5f)` dùng overload `float`.

**Kiểu trả về không phải cách thông thường để chọn overload.** Ví dụ:

```java
import static java.lang.Math.max;

class ReturnTypeExample {
    static void demo() {
        long result = max(3, 8);  // Chọn max(int, int), sau đó nới int -> long
        System.out.println(result); // 8
    }
}
```

Việc gán kết quả vào `long` không ép trình biên dịch chọn `max(long, long)`. Để yêu cầu overload nhận `long`, cần dùng đối số `long`: `max(3L, 8L)` hoặc ép kiểu thích hợp.

### Kiểu tĩnh khác với kiểu đối tượng lúc chạy

Overloading thường được quyết định **khi biên dịch**, kể cả khi lời gọi dùng static import:

```java
// File: demo/util/Descriptions.java
package demo.util;

public final class Descriptions {
    private Descriptions() { }

    public static String describe(Object value) {
        return "Object";
    }

    public static String describe(String value) {
        return "String";
    }
}
```

```java
// File: demo/DescribeDemo.java
package demo;

import static demo.util.Descriptions.describe;

public class DescribeDemo {
    public static void main(String[] args) {
        Object first = "hello";
        String second = "hello";

        System.out.println(describe(first));       // Object
        System.out.println(describe(second));      // String
        System.out.println(describe((String) first)); // String
    }
}
```

`first` trỏ tới một chuỗi ở thời điểm chạy nhưng có **kiểu khai báo `Object`**. Vì thế lời gọi `describe(first)` chọn overload nhận `Object`. Static import không biến cơ chế này thành dynamic dispatch theo kiểu runtime của đối tượng.

## 4. Import các phương thức cùng tên từ nhiều lớp

Java cho phép hai khai báo **single-static-import** nhập cùng một tên từ những lớp khác nhau **khi các thành viên cùng tên là phương thức**. Khi các overload có tham số khác nhau, lời gọi có thể chọn phương thức thích hợp.

Giả sử có hai tiện ích:

```java
// File: demo/util/NumberRenderer.java
package demo.util;

public final class NumberRenderer {
    private NumberRenderer() { }

    public static String render(int number) {
        return "number:" + number;
    }
}
```

```java
// File: demo/util/TextRenderer.java
package demo.util;

public final class TextRenderer {
    private TextRenderer() { }

    public static String render(String text) {
        return "text:" + text;
    }
}
```

Và tệp sử dụng:

```java
// File: demo/RenderDemo.java
package demo;

import static demo.util.NumberRenderer.render;
import static demo.util.TextRenderer.render;

public class RenderDemo {
    public static void main(String[] args) {
        System.out.println(render(12));     // number:12
        System.out.println(render("hello")); // text:hello
    }
}
```

Hai phương thức đều có tên `render`, nhưng một nhận `int`, một nhận `String`. Hai lời gọi có thể chọn overload từ lớp phù hợp mà không cần tên lớp trong biểu thức.

Tuy nhiên, **static import không gắn bí danh (alias)** cho từng phương thức. Nếu hai lớp cung cấp những overload đều áp dụng cho cùng một lời gọi mà không có lựa chọn cụ thể nhất duy nhất, trình biên dịch sẽ báo mơ hồ.

### Tình huống trùng chữ ký từ nhiều nguồn

Ví dụ bổ sung lớp thứ ba:

```java
// File: demo/util/OtherTextRenderer.java
package demo.util;

public final class OtherTextRenderer {
    private OtherTextRenderer() { }

    public static String render(String text) {
        return "other:" + text;
    }
}
```

Nếu cùng import hai phương thức `render(String)`:

```java
import static demo.util.TextRenderer.render;
import static demo.util.OtherTextRenderer.render;

// Trong thân một phương thức:
// render("hello"); // LỖI BIÊN DỊCH: hai phương thức render(String)
//                  // từ hai lớp, không có lựa chọn duy nhất.

String result = demo.util.TextRenderer.render("hello");
```

Các ví dụ được trình bày như những tệp độc lập; những dòng `import` phải nằm ở phần đầu tệp Java tương ứng, trước khai báo lớp. Khi cần thể hiện rõ chủ sở hữu, gọi `TextRenderer.render(...)` hoặc dùng tên đầy đủ của lớp.

Không nên tạo API dựa trên hai static import có cùng tên và chỉ khác nơi khai báo: việc thêm một overload ở một lớp thư viện có thể khiến mã sử dụng đang biên dịch tốt trở nên mơ hồ sau khi cập nhật dependency.

## 5. `null` có thể làm lời gọi overload mơ hồ

`null` có thể chuyển thành nhiều kiểu tham chiếu không liên quan, nên những phương thức cùng tên với các tham số tham chiếu khác nhau có thể xung đột. Đây là vấn đề thường gặp ngay trong các API chuẩn.

`java.util.Objects` có các overload (trên JDK hiện đại):

```java
// <T> T requireNonNull(T obj)
// <T> T requireNonNull(T obj, String message)
// <T> T requireNonNull(T obj, Supplier<String> messageSupplier)
```

Khi static import:

```java
import static java.util.Objects.requireNonNull;

public class NullOverloadExample {
    public static void main(String[] args) {
        String code = "A-100";

        requireNonNull(code);                    // overload một tham số
        requireNonNull(code, "code is required"); // overload có String
        requireNonNull(code, () -> "missing code"); // overload có Supplier<String>

        // requireNonNull(code, null);
        // LỖI BIÊN DỊCH: tham số thứ hai có thể là String hoặc Supplier<String>.

        requireNonNull(code, (String) null); // Chọn overload String
    }
}
```

`String` và `Supplier<String>` không có quan hệ kiểu con; cùng một chữ `null` khớp cả hai. Vì vậy lời gọi có đối số thứ hai là `null` **không có ứng viên cụ thể nhất duy nhất**, kể cả khi chỉ có một dòng `import static`.

Chủ ý thực tế nên là truyền thông điệp rõ ràng hoặc truyền supplier, thay vì dùng `null` cho thông điệp. Ép kiểu chỉ là cách minh họa việc lựa chọn overload; nó không khiến một API nhận `null` trở nên tốt hơn.

> `requireNonNull(T, Supplier<String>)` được thêm sau Java 5, còn static import và overloading vẫn theo cùng nguyên tắc ngôn ngữ. Đây là ví dụ hợp lệ cho Java hiện đại.

## 6. Khi tên phương thức ở lớp hiện tại trùng tên static import

Các phương thức khai báo ở lớp/phạm vi hiện tại cũng tham gia **quy tắc tra cứu tên**. Không nên nghĩ rằng cứ có `import static` thì Java sẽ gom tất cả phương thức trong mọi lớp vào một nhóm và luôn chọn overload có chuyển đổi đối số ngắn nhất.

Xét:

```java
import static java.lang.Math.max;

public class LocalMethodExample {
    static long max(long a, long b) {
        return a + b; // Chỉ để phân biệt nguồn phương thức trong ví dụ.
    }

    public static void main(String[] args) {
        System.out.println(max(2, 3));      // 5: gọi phương thức của lớp hiện tại
        System.out.println(Math.max(2, 3)); // 3: gọi Math.max(int, int)
    }
}
```

Ở lời gọi không có tên lớp, phương thức `max` khai báo trong `LocalMethodExample` được xét qua tra cứu thành viên của lớp hiện tại. Static import không bảo đảm `Math.max(int, int)` được đưa vào cùng một nhóm để cạnh tranh trực tiếp với `LocalMethodExample.max(long, long)`. Trình biên dịch chọn phương thức của lớp hiện tại và chuyển `int` sang `long` cho hai tham số.

Trong mã sản phẩm, **tránh dùng tên trùng nhau với các utility đã static import nếu hai phương thức biểu diễn hai ý nghĩa khác nhau**. Nếu có nguy cơ hiểu nhầm, viết tên lớp đầy đủ tại vị trí gọi:

```java
int highest = Math.max(2, 3);
```

Việc bổ sung một phương thức trùng tên vào lớp hiện tại có thể làm thay đổi cách tra cứu lời gọi không có qualifier sau này. Điều này có thể xảy ra ngay cả khi các dòng static import vẫn giữ nguyên.

## 7. Static import và overload có varargs

Một phương thức static có varargs vẫn có thể được import theo tên:

```java
import static java.lang.String.format;
import java.util.Locale;

class FormatExample {
    static void run() {
        String one = format("Ticket %d", 25);
        String two = format(Locale.US, "%.2f", 12.5);

        System.out.println(one); // Ticket 25
        System.out.println(two); // 12.50
    }
}
```

Hai overload phổ biến là:

```java
// String.format(String format, Object... args)
// String.format(Locale locale, String format, Object... args)
```

Static import cho phép gọi cả hai; kiểu của **đối số đầu tiên** quyết định overload phù hợp trong tình huống này. Trong khi đó, phần `Object...` vẫn tuân thủ các quy tắc varargs thông thường, bao gồm khả năng đóng gói một mảng và boxing các giá trị nguyên thủy.

Ví dụ về việc chọn overload fixed arity trước variable arity khi cả hai cùng là static:

```java
// File: demo/util/Audit.java
package demo.util;

public final class Audit {
    private Audit() { }

    public static String audit(Object event) {
        return "one event";
    }

    public static String audit(Object... events) {
        return "many: " + events.length;
    }
}
```

```java
// File: demo/AuditDemo.java
package demo;

import static demo.util.Audit.audit;

public class AuditDemo {
    public static void main(String[] args) {
        System.out.println(audit("login"));      // one event
        System.out.println(audit("login", "logout")); // many: 2
        System.out.println(audit(new Object[] {"login"})); // many: 1
    }
}
```

Lời gọi `audit("login")` có overload `audit(Object)` phù hợp theo dạng fixed arity, nên không cần xét overload `audit(Object...)` theo dạng variable arity. Lời gọi truyền mảng `Object[]` lại có thể chọn overload varargs ngay ở dạng fixed arity, vì tham số thật của nó là `Object[]`.

**Static import không làm thay đổi thứ tự xét fixed arity, boxing/unboxing và variable arity.** Những tình huống này nên được cân nhắc khi đặt tên và nạp chồng API tiện ích.

## 8. Một số lỗi và hiểu nhầm khi static import các overload

| Tình huống | Điều xảy ra | Cách xử lý |
| --- | --- | --- |
| Nghĩ `import static Math.max;` chỉ nhập một overload | Mọi overload `max` có thể truy cập đều được import | Xác định theo kiểu đối số của từng lời gọi |
| Dùng `import static Math.*;` trong nhiều tệp tiện ích | Dễ phát sinh tên trùng hoặc khó nhận ra lớp sở hữu | Chỉ import các tên cần thiết hoặc viết `Math.max(...)` |
| Import các phương thức cùng tên từ hai lớp | Có thể chọn được overload hoặc bị mơ hồ | Đặt tên rõ nghĩa, dùng tên lớp khi có xung đột |
| Truyền `null` cho tham số có nhiều overload tham chiếu | Lời gọi có thể không biên dịch | Truyền đối số có kiểu rõ ràng; chỉ ép kiểu nếu có chủ ý |
| Dựa vào kiểu biến nhận kết quả để chọn overload | Thường vẫn chọn dựa trên kiểu đối số | Đổi/ép kiểu đối số thay vì đổi kiểu biến kết quả |
| Nghĩ static import làm mất khả năng gọi tên lớp đầy đủ | Vẫn gọi được `Math.max(...)` | Dùng qualifier ở đoạn mã cần rõ nguồn |
| Nghĩ static import thay đổi runtime dispatch | Overload được chọn lúc biên dịch | Phân biệt overload với override |
| Thêm overload mới mà không kiểm tra caller | Có thể thay đổi overload được chọn hoặc tạo mơ hồ | Kiểm tra các lời gọi quan trọng khi thay đổi API |

### Khi nào nên static import?

Static import thường giúp đọc mã nhanh hơn khi phương thức **được sử dụng nhiều, tên đủ đặc trưng và nguồn dễ nhận ra từ ngữ cảnh**:

```java
import static java.util.Objects.requireNonNull;

final class AccountService {
    void update(String accountId) {
        requireNonNull(accountId, "accountId");
        // Phần còn lại của nghiệp vụ.
    }
}
```

Với các phương thức có tên phổ biến như `get`, `create`, `open`, `parse` hoặc `render`, việc viết rõ tên lớp thường giúp người đọc biết ngay nguồn phương thức và tránh phải lần ngược các dòng import.

Trong mã kiểm thử Java, static import các hàm assertion thường rất dễ đọc; tuy nhiên, vẫn cần để ý các overload nhận primitive, object hoặc thông điệp lỗi, vì phiên bản được chọn có thể ảnh hưởng đến cách so sánh và thông báo khi kiểm thử thất bại.

## 9. Bài tập dự đoán kết quả

### Bài 1: Các overload của `Math.max`

```java
import static java.lang.Math.max;

class ExerciseOne {
    static void run() {
        System.out.println(max(2, 7L));
        System.out.println(max(2.0f, 7));
        System.out.println(max(2, 7));
    }
}
```

**Đáp án:** lần lượt là `7` (overload `long`), `7.0` (overload `float`), `7` (overload `int`). Kiểu trả về tương ứng là `long`, `float`, `int`.

### Bài 2: Phương thức nào được gọi?

Cho hai lớp `NumberRenderer` và `TextRenderer` ở phần 4:

```java
import static demo.util.NumberRenderer.render;
import static demo.util.TextRenderer.render;

// Trong thân phương thức:
String a = render(10);
String b = render("10");
String c = render(null);
```

**Đáp án:** `a` là `"number:10"`; `b` là `"text:10"`; `c` là `"text:null"` vì `null` không thể chuyển thành primitive `int`, còn `render(String)` áp dụng được. Những dòng import trên phải nằm ở đầu compilation unit hợp lệ; cách trình bày tách rời chỉ phục vụ bài tập.

### Bài 3: Lời gọi mơ hồ

```java
import static java.util.Objects.requireNonNull;

class ExerciseThree {
    static void run() {
        String id = "A12";
        requireNonNull(id, "required");     // (A)
        requireNonNull(id, () -> "required"); // (B)
        // requireNonNull(id, null);        // (C)
    }
}
```

**Đáp án:** (A) dùng overload `String`; (B) dùng overload `Supplier<String>`; (C) lỗi biên dịch vì `null` tương thích với cả hai loại tham số. Có một dòng static import không có nghĩa chỉ có một overload được import.

### Bài 4: Thành viên của lớp hiện tại

```java
import static java.lang.Math.max;

class ExerciseFour {
    static long max(long x, long y) {
        return x + y;
    }

    static void run() {
        System.out.println(max(4, 6));
        System.out.println(Math.max(4, 6));
    }
}
```

**Đáp án:** in `10` rồi `6`. Lời gọi đầu sử dụng phương thức `max` của lớp hiện tại; lời gọi sau chỉ rõ `Math.max(int, int)`. Không nên trộn hai ý nghĩa “cộng” và “lấy giá trị lớn nhất” dưới cùng tên `max` trong mã thật.

## 10. Ghi nhớ

- Một **single-static-import** theo tên phương thức mang vào phạm vi các overload có thể truy cập cùng tên; không phải chỉ một phiên bản chữ ký.
- Static import điều khiển **khả năng sử dụng tên ngắn**; quy tắc tra cứu tên và chọn overload vẫn là quy tắc chung của Java.
- Overloading chủ yếu xét **kiểu tĩnh của đối số** và chọn ở giai đoạn áp dụng đầu tiên; thứ tự import và kiểu biến nhận kết quả không phải tiêu chí chọn overload.
- Hai nguồn có phương thức cùng tên có thể tạo xung đột, đặc biệt khi tham số cùng chữ ký hoặc khi dùng `null`.
- Thành viên trong lớp hiện tại có thể ảnh hưởng việc tra cứu lời gọi không có qualifier. Khi cần chắc chắn về nguồn, viết `TênLớp.phươngThức(...)`.
- Ưu tiên static import cho phương thức tiện ích có tên rõ ràng; kiểm tra lại những lời gọi nạp chồng khi thêm overload hoặc cập nhật thư viện.
