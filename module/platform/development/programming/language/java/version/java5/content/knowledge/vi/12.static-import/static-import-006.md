# Xung đột tên giữa các thành viên được nhập bằng static import

## 1. Bối cảnh và mục tiêu

`static import` được đưa vào từ Java 5 và vẫn hữu ích trong Java hiện đại: nó cho phép sử dụng **tên ngắn** của các thành viên `static` mà không phải viết tên lớp ở mỗi lần tham chiếu. Ví dụ, sau `import static java.lang.Math.PI;`, có thể viết `PI` thay cho `Math.PI`.

Tuy nhiên, khi một tệp nguồn nhập nhiều thành viên trùng tên, người đọc và trình biên dịch phải xác định **thành viên nào đang được tham chiếu**. Có trường hợp bị lỗi ngay ở khai báo `import`; có trường hợp chỉ lỗi khi sử dụng tên; và có trường hợp Java chọn hợp lệ một thành viên theo quy tắc phạm vi hoặc overload, dù lập trình viên tưởng đang gọi thành viên khác.

Sau bài này, bạn có thể:

- Phân biệt `import static Type.MEMBER;` và `import static Type.*;`.
- Phân tích xung đột tên của trường hằng, phương thức `static` và kiểu lồng nhau.
- Hiểu quy tắc **che khuất tên (shadowing)** và **giải quyết lời gọi overload**.
- Khắc phục xung đột bằng cách viết rõ tên lớp, thu hẹp import và đặt tên phương thức dễ hiểu.

## 2. Ôn lại hai dạng static import

| Dạng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Nhập tên cụ thể (*single-static-import*) | `import static java.lang.Math.PI;` | Nhập các thành viên `static` có tên `PI` mà chương trình có quyền truy cập. |
| Nhập theo nhu cầu (*static-import-on-demand*) | `import static java.lang.Math.*;` | Cho phép dùng các thành viên `static` có thể truy cập của `Math` theo tên ngắn khi cần. |

`import static` có thể áp dụng cho **trường `static`**, **phương thức `static`**, và **kiểu thành viên `static`** (chẳng hạn kiểu lồng nhau). Nó không biến thành viên instance thành `static` và không tạo bản sao của hằng hay phương thức.

Ví dụ một tệp Java hợp lệ:

```java
import static java.lang.Math.PI;
import static java.lang.Math.max;

public class Geometry {
    public static double circleArea(double radius) {
        return PI * radius * radius;
    }

    public static int larger(int left, int right) {
        return max(left, right);
    }
}
```

`PI` và `max` vẫn thuộc về `java.lang.Math`. Hai lệnh `import` chỉ giúp viết tên ngắn trong **tệp nguồn đang khai báo import**; chúng không tác động đến các tệp Java khác trong cùng package.

## 3. Xung đột tên trường: hai hằng có cùng tên

Hai lớp tiêu chuẩn `Math` và `StrictMath` đều có hằng `PI`. Xét tệp sau:

```java
import static java.lang.Math.PI;
import static java.lang.StrictMath.PI;

public class AmbiguousPi {
    public static double area(double radius) {
        return PI * radius * radius; // Lỗi biên dịch: PI mơ hồ
    }
}
```

Hai khai báo nhập một tên trường `PI` từ **hai lớp khác nhau**. Khi sử dụng `PI` không kèm tên lớp, trình biên dịch không thể chọn một trong hai trường. Điều này vẫn gây lỗi dù hai hằng có cùng giá trị toán học: **giá trị bằng nhau không giải quyết xung đột tên**.

Cách sửa dễ đọc nhất là chỉ rõ chủ sở hữu:

```java
public class ClearPi {
    public static double area(double radius) {
        return Math.PI * radius * radius;
    }
}
```

Nếu vẫn muốn dùng `PI` không kèm tên lớp, chỉ nhập tên đó từ **một nguồn rõ ràng**.

### Xung đột với hai import theo dấu `*`

```java
import static java.lang.Math.*;
import static java.lang.StrictMath.*;

public class AmbiguousWildcard {
    static double area(double radius) {
        return PI * radius * radius; // Lỗi: PI mơ hồ
    }
}
```

Hai import theo nhu cầu đều đưa `PI` vào phạm vi có thể tìm kiếm. Khi có ít nhất hai trường phù hợp mà không có khai báo có ưu tiên cao hơn, việc viết `PI` không xác định được chủ thể.

**Đừng nhầm:** có hai import theo dấu `*` không có nghĩa là cả tệp chắc chắn lỗi. Xung đột được bộc lộ khi tên cụ thể bị tham chiếu và không thể phân giải; những tên chỉ tồn tại ở một nguồn vẫn có thể dùng bình thường.

## 4. Một import tên cụ thể có thể che khuất import dấu `*`

Quy tắc quan trọng của Java: **trường được nhập qua single-static-import che khuất trường cùng tên được nhập qua static-import-on-demand** trong cùng compilation unit.

```java
import static java.lang.Math.PI;
import static java.lang.StrictMath.*;

public class SelectedPi {
    static double area(double radius) {
        return PI * radius * radius; // Chọn Math.PI
    }
}
```

Ở đây không có lỗi nhập nhằng cho `PI`: khai báo `import static java.lang.Math.PI;` có ưu tiên khi cùng tên với `StrictMath.PI` được nhập theo `*`. Việc viết `PI` là hợp lệ, nhưng với người chỉ đọc thân phương thức, nguồn gốc hằng không hiển nhiên.

Quy tắc này áp dụng theo tên, **không phụ thuộc vị trí trước/sau của các dòng import**. Đổi chỗ hai lệnh không làm thay đổi cách phân giải.

Với phương thức `static`, quy tắc che khuất theo single-static-import còn phụ thuộc vào **chữ ký phương thức**; không nên suy diễn rằng cứ nhập riêng một tên là toàn bộ overload cùng tên từ import theo `*` đều bị loại.

## 5. Phương thức trùng tên: có thể overload, có thể mơ hồ

Đối với phương thức, Java còn xét **danh sách đối số**, kiểu tham số, khả năng chuyển kiểu và quy tắc chọn phương thức phù hợp nhất. Vì thế, hai import tên phương thức giống nhau không đương nhiên làm tệp lỗi.

Ví dụ dùng hai lớp chuẩn `Math` và `Integer`, cả hai đều cung cấp `max(int, int)`:

```java
import static java.lang.Math.max;
import static java.lang.Integer.max;

public class ImportedMax {
    static long maxOfLongs() {
        return max(10L, 20L); // Math.max(long, long)
    }

    static int maxOfInts() {
        // return max(10, 20); // Mơ hồ: hai phương thức max(int, int)
        return Math.max(10, 20); // Rõ ràng lớp cung cấp phương thức
    }
}
```

Trong `max(10L, 20L)`, `Integer.max(int, int)` không nhận hai đối số `long` vì Java không tự ép hẹp `long` thành `int` trong lời gọi phương thức. Một overload phù hợp của `Math.max` được chọn. Ngược lại, `max(10, 20)` có hai ứng viên `max(int, int)` từ các lớp không có quan hệ ưu tiên giải quyết xung đột, nên việc gọi tên ngắn là mơ hồ.

Ví dụ cho thấy **hai khả năng cùng tồn tại**:

1. Hai phương thức cùng tên, nhưng chỉ một phương thức áp dụng được với kiểu đối số: lời gọi có thể hợp lệ.
2. Hai phương thức cùng tên và cùng phù hợp ngang nhau: lời gọi có thể bị từ chối vì mơ hồ.

Không cần cố gắng né lỗi bằng cách ép kiểu đối số sang kiểu khác nếu ý định nghiệp vụ là gọi một phương thức cụ thể. Viết rõ `Math.max(...)` hoặc `Integer.max(...)` thường dễ đọc và an toàn hơn.

### Overload khác chữ ký chưa chắc gây xung đột

Giả sử một thư viện có `NumberFormatter.format(int)`, thư viện khác có `TextFormatter.format(String)`. Nhập cả hai tên `format` có thể vẫn hợp lệ: `format(7)` và `format("abc")` được phân giải theo kiểu đối số.

Điều cần kiểm tra là **tập phương thức có thể áp dụng tại mỗi lời gọi**, kể cả khi sau này thư viện bổ sung overload mới. Hai import từng hoạt động bình thường hôm nay có thể trở nên khó đọc hoặc mơ hồ khi API được mở rộng.

## 6. Thành viên khai báo tại chỗ có thể che khuất tên được import

Xung đột không chỉ đến từ hai dòng `import static`. Trường, biến cục bộ hoặc phương thức trong phạm vi gần hơn cũng có thể trùng với tên đã nhập.

```java
import static java.lang.Math.PI;

public class ShadowedPi {
    private static final double PI = 3.0;

    static void printValues() {
        double PI = 2.0;

        System.out.println(PI);           // 2.0: biến cục bộ
        System.out.println(ShadowedPi.PI); // 3.0: trường của lớp
        System.out.println(Math.PI);       // Hằng PI trong java.lang.Math
    }
}
```

Ví dụ này **không nhất thiết là lỗi biên dịch**. Java tìm tên dựa trên phạm vi và quy tắc shadowing, nên `PI` trong thân phương thức chỉ đến biến cục bộ `2.0`. Vấn đề thực tế là **người đọc có thể tưởng đó là `Math.PI`**, dẫn tới sai logic.

Khi một thành viên được dùng trong tính toán quan trọng hoặc có tên phổ biến như `PI`, `MAX_VALUE`, `EMPTY`, `DEFAULT`, nên ưu tiên cách gọi có tên lớp để thể hiện nguồn gốc.

## 7. Kiểu lồng nhau cũng có thể xung đột ở ngay dòng import

`static import` còn có thể nhập kiểu thành viên. Xét hai lớp trong package `example`, mỗi lớp có một kiểu lồng nhau tên `Token`:

**Tệp `example/First.java`**

```java
package example;

public class First {
    public static class Token {}
}
```

**Tệp `example/Second.java`**

```java
package example;

public class Second {
    public static class Token {}
}
```

**Tệp `app/BadImports.java`**

```java
package app;

import static example.First.Token;
import static example.Second.Token; // Lỗi biên dịch ngay tại các import

public class BadImports {}
```

Hai single-static-import cùng nhập **hai kiểu khác nhau** có tên đơn `Token`. Theo Java Language Specification, đây là xung đột kiểu gây **lỗi ở cấp khai báo import**, ngay cả khi thân lớp `BadImports` không sử dụng `Token`.

Cách dùng rõ ràng là nhập hai lớp chứa kiểu và viết tên lồng nhau đầy đủ:

```java
package app;

import example.First;
import example.Second;

public class GoodImports {
    private final First.Token first = new First.Token();
    private final Second.Token second = new Second.Token();
}
```

Lưu ý phân biệt: quy tắc lỗi ở dòng `import` nêu trên áp dụng với **hai kiểu thành viên khác nhau có cùng tên đơn** được nhập theo dạng cụ thể. Không nên áp dụng máy móc quy tắc này cho **hai phương thức** trùng tên, vì việc phân giải phương thức còn xét overload.

## 8. So sánh các tình huống và cách sửa

| Tình huống | Kết quả thường gặp | Cách xử lý rõ ràng |
| --- | --- | --- |
| Nhập riêng `Math.PI` và `StrictMath.PI`, rồi dùng `PI` | Tên trường mơ hồ tại chỗ tham chiếu. | Dùng `Math.PI` hoặc chỉ nhập một trường. |
| Nhập `Math.*` và `StrictMath.*`, rồi dùng `PI` | Tên trường mơ hồ tại chỗ tham chiếu. | Thu hẹp import, ghi rõ lớp. |
| Nhập riêng `Math.PI` và `StrictMath.*` | `PI` được phân giải về `Math.PI`. | Giữ import rõ ràng hoặc dùng `Math.PI` tại chỗ quan trọng. |
| Nhập riêng `Math.max` và `Integer.max`, gọi `max(10, 20)` | Lời gọi mơ hồ giữa các phương thức tương ứng. | Viết `Math.max(10, 20)`. |
| Nhập riêng hai phương thức `format` có tham số khác nhau | Có thể phân giải được bằng kiểu đối số. | Duy trì nếu thật sự rõ nghĩa; xem xét lại khi overload thay đổi. |
| Biến cục bộ `PI` trùng tên nhập từ `Math` | Biến cục bộ được sử dụng theo phạm vi. | Đổi tên biến, dùng `Math.PI` nếu muốn hằng chuẩn. |
| Nhập riêng hai kiểu thành viên cùng tên `Token` từ hai chủ sở hữu | Lỗi ở khai báo import. | Dùng `First.Token`, `Second.Token`. |

## 9. Nguyên tắc thiết kế mã Java hiện đại

### Giữ static import ở những vị trí làm mã dễ đọc hơn

`import static java.util.Objects.requireNonNull;`, `import static java.util.Comparator.comparing;` hoặc nhập các assertion trong unit test thường tạo được câu lệnh ngắn, dễ hiểu khi nguồn gốc đã rõ từ ngữ cảnh. Không nên nhập hàng loạt `*` từ các utility class có nhiều tên chung, bởi nguy cơ xung đột tăng khi dự án và thư viện phát triển.

Ví dụ hợp lý:

```java
import static java.util.Objects.requireNonNull;

public final class UserService {
    public String normalize(String userId) {
        String id = requireNonNull(userId, "userId");
        return id.trim();
    }
}
```

Khi xung đột xuất hiện, các bước xử lý phù hợp gồm:

1. **Đọc thông báo lỗi và xác định tên mơ hồ:** đó là trường, phương thức hay kiểu lồng nhau?
2. **Kiểm tra tất cả nơi khai báo cùng tên:** gồm import riêng, import `*` và khai báo gần vị trí dùng.
3. **Viết tường minh lớp sở hữu ngay tại chỗ dùng:** chẳng hạn `Math.PI`, `Math.max(...)`, `First.Token`.
4. **Xóa import không cần thiết hoặc thay `*` bằng tên cụ thể:** giảm số ứng viên và giúp code review dễ kiểm tra.
5. **Tránh tạo overload chỉ khác nhau theo những kiểu dễ gây nhập nhằng:** đặc biệt khi method nhận `null`, boxing hoặc varargs; việc thêm overload có thể ảnh hưởng cách phân giải lời gọi.

Java **không hỗ trợ alias import** theo cú pháp `import static ... as alias`. Nếu cần phân biệt hai thành viên cùng tên, hãy ghi rõ tên lớp hoặc thiết kế wrapper/định danh có ý nghĩa nghiệp vụ.

## 10. Tự kiểm tra

**Câu 1.** Có `import static java.lang.Math.*;` và `import static java.lang.StrictMath.*;`. Viết `PI` có chắc hợp lệ không?

**Đáp án:** Không. `PI` có ở cả hai nguồn và tham chiếu tên ngắn bị mơ hồ nếu không có khai báo khác che khuất.

**Câu 2.** Thay `import static java.lang.Math.*;` bằng `import static java.lang.Math.PI;`, giữ `import static java.lang.StrictMath.*;`. `PI` tham chiếu hằng nào?

**Đáp án:** `Math.PI`. Import tên cụ thể che khuất hằng cùng tên đến từ import dấu `*`.

**Câu 3.** Nếu nhập hai phương thức tên `max` từ `Math` và `Integer`, có phải mọi lời gọi `max(...)` đều lỗi không?

**Đáp án:** Không. `max(10, 20)` mơ hồ do cả hai có `max(int, int)`, nhưng `max(10L, 20L)` chọn được overload nhận `long` của `Math`.

**Câu 4.** Tại sao hai import tên phương thức trùng nhau có thể được chấp nhận, trong khi hai import kiểu lồng nhau `Token` từ hai lớp khác nhau bị lỗi ngay ở import?

**Đáp án:** Phương thức được phân giải theo chữ ký và kiểu đối số tại lời gọi; hai kiểu khác nhau cùng tên đơn từ hai single-static-import tạo xung đột tên kiểu được JLS cấm ngay ở khai báo.

**Câu 5.** Nếu trong phương thức có biến cục bộ tên `PI`, nên sửa thế nào để dùng đúng hằng của `Math`?

**Đáp án:** Gọi `Math.PI` tường minh; đồng thời cân nhắc đổi tên biến cục bộ để tránh hiểu nhầm.

## Ghi nhớ

Xung đột `static import` được giải quyết theo **loại thành viên**, **phạm vi khai báo**, **hình thức import** và, với phương thức, **quy tắc chọn overload**. Có lỗi xuất hiện ngay tại import kiểu; lỗi khác chỉ xuất hiện khi gọi tên ngắn; một số tên vẫn biên dịch nhưng tham chiếu thành viên khác dự kiến. Khi có nhiều nguồn trùng tên, cách sửa bền vững nhất là **ghi rõ tên lớp sở hữu** và chỉ nhập những thành viên thực sự giúp mã dễ đọc.

### Tài liệu tham khảo

- [Java Language Specification, `7.5.3 — Single-Static-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.3).
- [Java Language Specification, `7.5.4 — Static-Import-on-Demand Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.4).
- [Java Language Specification, `6.4.1 — Shadowing](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4.1).
- [Java Language Specification, `15.12.2 — Method Signature Selection](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2).
