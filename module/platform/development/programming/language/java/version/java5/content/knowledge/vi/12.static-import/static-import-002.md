# Nhập một thành viên static cụ thể

## 1. Mục tiêu và bối cảnh

**Static import** là cú pháp được giới thiệu trong Java 5, cho phép tham chiếu trực tiếp đến **thành viên `static` có thể truy cập** của một kiểu mà không phải lặp lại tên lớp ở mỗi lần sử dụng. Trong Java hiện đại, cú pháp này vẫn hữu ích với hằng số toán học, hàm tiện ích, phương thức tạo tập hợp và các hàm kiểm tra trong mã kiểm thử.

Bài thuộc chương **Static import** của module **JAVA_VERSION_JAVA5**, tập trung vào thao tác **nhập một thành viên static cụ thể**. Ví dụ sử dụng những API chuẩn còn phù hợp hiện nay; các ví dụ cốt lõi có thể biên dịch bằng cú pháp từ Java 5.

Sau bài học, người đọc cần nắm được:

- Viết đúng `import static TenPackage.TenLop.tenThanhVien;`.
- Phân biệt việc nhập **trường static** và **phương thức static** theo tên.
- Hiểu rằng static import rút gọn tên ở mã nguồn, không tạo đối tượng hoặc thay đổi cách phương thức hoạt động.
- Biết xử lý trường hợp tên bị che khuất, xung đột, nhập phương thức có nhiều overload và yêu cầu về quyền truy cập.
- Chọn lọc những thành viên nên static import để mã vẫn rõ nguồn gốc.

## 2. Cú pháp single-static-import

Khai báo một thành viên theo mẫu:

~~~java
import static ten.package.TenKieu.tenThanhVien;
~~~

Trong đó:

| Thành phần | Ý nghĩa |
|---|---|
| `import static` | Khai báo nhập thành viên static |
| `ten.package.TenKieu` | Tên đầy đủ của lớp, interface hoặc kiểu chứa thành viên |
| `tenThanhVien` | Tên một trường static, phương thức static hoặc kiểu thành viên static có thể truy cập |
| Dấu `;` | Kết thúc khai báo import |

Ví dụ nhập **một hằng số**:

~~~java
import static java.lang.Math.PI;

public class CircleArea {
    public static void main(String[] args) {
        double radius = 3.0;
        double area = PI * radius * radius;
        System.out.println(area);
    }
}
~~~

Dòng `import static java.lang.Math.PI;` cho phép viết `PI` thay cho `Math.PI` trong phạm vi có thể sử dụng tên đó.

Ví dụ nhập **một tên phương thức**:

~~~java
import static java.lang.Math.max;

public class LargerValue {
    public static void main(String[] args) {
        int larger = max(10, 25);
        System.out.println(larger); // 25
    }
}
~~~

Dòng `import static java.lang.Math.max;` cho phép gọi `max(10, 25)` thay vì `Math.max(10, 25)`.

Điểm quan trọng: chữ `static` ở dòng import **không có nghĩa là khai báo một thành viên mới**. Nó chỉ cho phép trình biên dịch tìm thành viên đã tồn tại khi gặp tên ngắn trong tệp hiện tại.

## 3. So sánh cách gọi đầy đủ và cách gọi sau static import

Hai phiên bản dưới đây sử dụng cùng phương thức `Math.max`:

**Cách gọi với tên lớp:**

~~~java
public class ScoreWithoutStaticImport {
    public static void main(String[] args) {
        int highest = Math.max(75, 90);
        System.out.println(highest);
    }
}
~~~

**Cách gọi sau khi nhập thành viên cụ thể:**

~~~java
import static java.lang.Math.max;

public class ScoreWithStaticImport {
    public static void main(String[] args) {
        int highest = max(75, 90);
        System.out.println(highest);
    }
}
~~~

Hai cách đều trả về `90`. Lời gọi thứ hai vẫn dùng phương thức static trong `java.lang.Math`. Static import không làm phép tính nhanh hơn, không chuyển phương thức thành instance method và không ảnh hưởng cách `max` chọn giá trị lớn hơn.

Một trường hợp khác là hằng số:

~~~java
import static java.lang.Integer.MAX_VALUE;

public class CapacityLimit {
    public static void main(String[] args) {
        System.out.println(MAX_VALUE); // 2147483647
    }
}
~~~

Ở ví dụ này, `MAX_VALUE` là một trường `public static final` của `Integer`. Static import làm ngắn cách viết hằng số khi dùng nhiều lần; nó không tạo bản sao của trường và không đổi giá trị hằng.

### Khi nào rút gọn tên đem lại lợi ích?

Nếu một phép tính cần dùng cùng một tên nhiều lần, static import có thể khiến biểu thức dễ đọc:

~~~java
import static java.lang.Math.PI;
import static java.lang.Math.sqrt;

public class CircleMetrics {
    public static void main(String[] args) {
        double radius = 4.0;

        double circumference = 2.0 * PI * radius;
        double area = PI * radius * radius;
        double distance = sqrt(9.0 + 16.0);

        System.out.println(circumference);
        System.out.println(area);
        System.out.println(distance); // 5.0
    }
}
~~~

Mặc dù ví dụ này có **hai khai báo single-static-import**, mỗi dòng vẫn chỉ nhập **một tên cụ thể**: `PI` và `sqrt`. Người đọc có thể nhận biết nhanh các thành viên phụ thuộc mà không phải nhập toàn bộ thành viên của `Math`.

## 4. Import thông thường khác static import thế nào?

`import` và `import static` giải quyết hai nhu cầu khác nhau:

| Mục đích | Khai báo | Cách sử dụng |
|---|---|---|
| Dùng tên kiểu không kèm tên package | `import java.util.Collections;` | `Collections.emptyList()` |
| Gọi trực tiếp một phương thức static | `import static java.util.Collections.emptyList;` | `emptyList()` |
| Tham chiếu trực tiếp hằng static | `import static java.lang.Math.PI;` | `PI` |
| Gọi phương thức instance của đối tượng | Không dùng static import | `text.length()`, `list.size()` |

Ví dụ nhập kiểu `Collections`:

~~~java
import java.util.Collections;
import java.util.List;

public class RegularImport {
    public static void main(String[] args) {
        List<String> names = Collections.emptyList();
        System.out.println(names.size()); // 0
    }
}
~~~

Và nhập phương thức static `emptyList`:

~~~java
import static java.util.Collections.emptyList;
import java.util.List;

public class StaticMethodImport {
    public static void main(String[] args) {
        List<String> names = emptyList();
        System.out.println(names.size()); // 0
    }
}
~~~

`emptyList` là phương thức **generic static** của `Collections`. Việc static import không làm thay đổi kiểu trả về hoặc các quy tắc generic; trong ví dụ này, kết quả vẫn là `List<String>` rỗng và không thể thêm phần tử.

**Không nhầm:** `import java.lang.Math;` (không có `static`) chỉ nhập tên kiểu `Math`; khai báo ấy không cho phép viết `max(1, 2)` mà bỏ tên `Math`.

## 5. Static import một trường static cụ thể

Trường static là dữ liệu gắn với **lớp**, không phải từng instance. Những trường bất biến hoặc hằng số có tên rõ ràng là ứng viên thường gặp cho single-static-import.

Ví dụ:

~~~java
import static java.lang.Math.PI;

public class CylinderVolume {
    public static void main(String[] args) {
        double radius = 2.0;
        double height = 5.0;

        double volume = PI * radius * radius * height;
        System.out.println(volume);
    }
}
~~~

Khi sử dụng `PI`, trình biên dịch phân giải tên theo các quy tắc phạm vi và import. Nếu `PI` không bị che khuất bởi khai báo gần hơn, tên này trỏ tới `Math.PI`.

Với trường `public static final` tự định nghĩa, cách viết tương tự. Giả sử dự án có hai tệp:

**Tệp `src/main/java/example/config/RetryDefaults.java`:**

~~~java
package example.config;

public final class RetryDefaults {
    private RetryDefaults() {
        // Không tạo đối tượng tiện ích.
    }

    public static final int MAX_ATTEMPTS = 3;
}
~~~

**Tệp `src/main/java/example/app/RetryDemo.java`:**

~~~java
package example.app;

import static example.config.RetryDefaults.MAX_ATTEMPTS;

public class RetryDemo {
    public static void main(String[] args) {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            System.out.println("Lần thử: " + attempt);
        }
    }
}
~~~

Khi biên dịch, `MAX_ATTEMPTS` có cùng giá trị như `RetryDefaults.MAX_ATTEMPTS`. Cần chọn tên hằng đủ rõ để người đọc hiểu ý nghĩa, và không dùng static import tràn lan nếu tên lớp `RetryDefaults` mang ngữ cảnh quan trọng.

Một lưu ý kỹ thuật: **`static` không đồng nghĩa với bất biến**. Một trường `public static` có thể thay đổi được cũng có thể được nhập nếu truy cập hợp lệ, nhưng điều này dễ che khuất trạng thái dùng chung. Với mã mới, ưu tiên đóng gói trường biến động và cấp quyền đọc/ghi bằng API rõ ràng; static import không phải công cụ quản lý trạng thái.

## 6. Static import một phương thức static cụ thể

Khi phương thức được khai báo `static` và có quyền truy cập phù hợp, có thể nhập **tên phương thức**:

~~~java
import static java.lang.Math.abs;

public class Difference {
    public static void main(String[] args) {
        int expected = 20;
        int actual = 17;

        int difference = abs(expected - actual);
        System.out.println(difference); // 3
    }
}
~~~

Cách viết `abs(expected - actual)` không thay đổi đối số và không cần khởi tạo `Math`.

### Một tên phương thức có thể có nhiều overload

`Math.max` cung cấp nhiều chữ ký, ví dụ nhận hai `int` hoặc hai `double`. Khi nhập cụ thể tên `max`, các overload có thể truy cập của tên này đều được xem xét khi gọi; **không có cú pháp nhập riêng một chữ ký như `max(int, int)`**.

~~~java
import static java.lang.Math.max;

public class ImportedOverloads {
    public static void main(String[] args) {
        int largerInt = max(3, 8);
        double largerDouble = max(2.5, 7.5);

        System.out.println(largerInt);    // 8
        System.out.println(largerDouble); // 7.5
    }
}
~~~

Trình biên dịch vẫn áp dụng các quy tắc chọn phương thức overload như khi gọi `Math.max(...)`. Việc nhập tên `max` không tự tạo overload và không bảo đảm mọi tập đối số đều hợp lệ.

### Có thể nhập phương thức static generic

~~~java
import static java.util.Collections.emptyList;
import java.util.List;

public class EmptyNames {
    public static void main(String[] args) {
        List<String> names = emptyList();
        System.out.println(names.isEmpty()); // true
    }
}
~~~

Đây là ví dụ hữu ích trong code thao tác collections. Static import giữ nguyên tính generic của `emptyList` và không tạo các phần tử mới.

## 7. Vị trí khai báo và phạm vi hiệu lực

Một khai báo static import nằm ở phần đầu **compilation unit** (thường là một tệp `.java`), sau `package` nếu có và trước mọi khai báo kiểu ở cấp cao nhất:

~~~java
package example;

import static java.lang.Math.PI;
import static java.lang.Math.sqrt;

public class Geometry {
    public static double hypotenuse(double a, double b) {
        return sqrt(a * a + b * b);
    }

    public static double circleArea(double r) {
        return PI * r * r;
    }
}
~~~

Dòng static import áp dụng cho **tệp nguồn đang chứa khai báo**, không tự động áp dụng cho mọi tệp cùng package hoặc các lớp khác trong dự án.

Cần tránh những cách viết sai:

~~~java
// Sai: import phải đứng ngoài thân class.
// public class Example {
//     import static java.lang.Math.PI;
// }

// Sai: thiếu tên thành viên cuối cùng.
// import static java.lang.Math;

// Sai: import một phương thức instance.
// import static java.lang.String.length;

// Sai: thêm dấu ngoặc gọi hàm vào phần import.
// import static java.lang.Math.max();
~~~

`String.length()` là phương thức instance, nên vẫn gọi trên một `String` cụ thể, ví dụ `"Java".length()`. Static import chỉ áp dụng cho thành viên static có thể truy cập (và một số kiểu thành viên static), không biến một phương thức instance thành static.

### Java tự nhập `java.lang` nhưng không tự nhập các thành viên của nó

Java cho phép viết `Math.max(1, 2)` mà không khai báo `import java.lang.Math;`, vì `java.lang` được nhập ngầm. Tuy vậy, để viết chỉ `max(1, 2)`, vẫn cần:

~~~java
import static java.lang.Math.max;
~~~

Quy tắc này cũng áp dụng cho hằng `PI` và các thành viên static khác trong `java.lang`.

## 8. Quyền truy cập vẫn được kiểm tra

Single-static-import không bỏ qua `public`, `protected`, phạm vi package hoặc `private`. Nó chỉ giúp truy cập tên ngắn khi thành viên vốn đã **được phép truy cập từ vị trí hiện tại**.

Ví dụ `RetryDefaults.MAX_ATTEMPTS` là `public static final` và lớp `RetryDefaults` cũng là `public`, nên tệp ở package khác có thể nhập thành viên đó. Nếu đổi trường sang `private`, tệp `RetryDemo` không thể static import trường.

Không nên đổi trạng thái của trường từ `private` sang `public` chỉ để thuận tiện cho static import. Hãy ưu tiên một API có hợp đồng rõ:

~~~java
package example.config;

public final class RetryDefaults {
    private RetryDefaults() {
    }

    private static final int MAX_ATTEMPTS = 3;

    public static int defaultMaxAttempts() {
        return MAX_ATTEMPTS;
    }
}
~~~

Ở tệp khác, có thể nhập phương thức:

~~~java
import static example.config.RetryDefaults.defaultMaxAttempts;
~~~

Và gọi `defaultMaxAttempts()` nếu đây là API được chủ đích công khai. Trong dự án thực tế, việc chọn API phụ thuộc vào yêu cầu ổn định và đóng gói; static import không thay thế thiết kế API.

## 9. Khi tên nhập bị che khuất

Static import cho phép dùng tên ngắn, nhưng tên ngắn có thể **trùng với biến, trường hoặc phương thức khác** trong phạm vi đang viết.

Ví dụ một biến cục bộ có cùng tên với hằng đã nhập:

~~~java
import static java.lang.Math.PI;

public class ShadowedPi {
    public static void main(String[] args) {
        double PI = 3.0; // Biến cục bộ che khuất tên PI nhập vào.

        System.out.println(PI);      // 3.0
        System.out.println(Math.PI); // 3.141592653589793
    }
}
~~~

Trong thân `main`, tên đơn `PI` dùng biến cục bộ. Nếu muốn chắc chắn đọc đúng hằng của thư viện, hãy viết rõ `Math.PI`.

Điều này đặc biệt có ý nghĩa trong các hàm lớn hoặc sau khi bổ sung một khai báo mới, vì ý nghĩa của tên ngắn có thể thay đổi.

### Trùng tên giữa các thành viên được nhập

Giả sử mã đồng thời cần các hằng `Integer.MAX_VALUE` và `Long.MAX_VALUE`. Nếu cố static import cả hai rồi sử dụng tên ngắn `MAX_VALUE`, mã dễ gặp xung đột/không phân giải được tên đúng mục đích.

Cách viết rõ ràng hơn:

~~~java
public class NumericLimits {
    public static void main(String[] args) {
        int intLimit = Integer.MAX_VALUE;
        long longLimit = Long.MAX_VALUE;

        System.out.println(intLimit);
        System.out.println(longLimit);
    }
}
~~~

Nếu hai thành viên có tên giống nhau và xuất hiện trong cùng ngữ cảnh, tên lớp giúp người đọc biết chính xác giá trị nào đang được sử dụng. Khi cần thay đổi hoặc thêm import, nên kiểm tra lại từng tên ngắn có khả năng xung đột.

Với các phương thức overload cùng tên ở nhiều lớp, quy tắc phân giải phương thức có thể phức tạp. Hãy dùng `TenLop.tenPhuongThuc(...)` ở vị trí dễ gây hiểu nhầm; không cần cố static import mọi hàm tiện ích.

## 10. Vì sao chọn nhập một thành viên thay vì nhập tất cả?

Có hai dạng cú pháp dễ bị nhầm:

~~~java
// Nhập một tên cụ thể:
import static java.lang.Math.max;

// Nhập các thành viên static đủ điều kiện từ một kiểu:
import static java.lang.Math.*;
~~~

Cả hai đều hợp lệ, nhưng ý nghĩa về **khả năng đọc và bảo trì** khác nhau.

| Tiêu chí | Nhập một thành viên | Nhập tất cả bằng `*` |
|---|---|---|
| Phụ thuộc thể hiện ở đầu tệp | Rõ ràng: chỉ tên `max` | Khó nhìn ra đang dùng thành viên nào |
| Có thể dùng tên `PI` mà không thêm import riêng | Không | Có |
| Dễ xác định nguồn gốc tên ngắn | Thường dễ hơn | Dễ nhầm khi nhiều lớp có tên gần giống |
| Khi một lớp thêm thành viên static mới | Tập tên nhập được chỉ định rõ | Có thể thay đổi việc phân giải tên ở một số ngữ cảnh |
| Phù hợp với bài toán chỉ dùng vài thành viên | Có | Thường không cần thiết |

Ví dụ chỉ cần một phép tìm giá trị lớn nhất:

~~~java
import static java.lang.Math.max;
~~~

Khai báo này diễn đạt trực tiếp phụ thuộc. Đa số mã ứng dụng thông thường sẽ dễ đọc hơn nếu dùng import cụ thể hoặc viết đầy đủ `Math.max`.

Cú pháp wildcard có thể hợp lý trong một số lớp kiểm thử hoặc thư viện dùng rất nhiều thành viên static của cùng một kiểu, nhưng không phải lựa chọn mặc định cho mọi tệp.

**Lưu ý:** static import không kéo mọi phương thức instance hay tất cả phương thức trong package vào phạm vi sử dụng; nó chỉ liên quan tới thành viên static hợp lệ của kiểu được nêu.

## 11. Chọn static import hay giữ tên lớp?

Không có quy tắc “càng ít chữ càng tốt”. Hãy cân nhắc độ rõ ràng của mỗi tên:

| Tình huống | Cách viết thường hợp lý | Lý do |
|---|---|---|
| Công thức toán học dùng `PI` nhiều lần | `import static java.lang.Math.PI;` | `PI` là hằng nổi tiếng, ít mơ hồ |
| Phương thức `max` xuất hiện lẻ tẻ | `Math.max(a, b)` | Tên lớp cung cấp ngữ cảnh ngay tại nơi gọi |
| Nhiều lời gọi `abs` trong đoạn tính toán ngắn | `import static java.lang.Math.abs;` | Giảm lặp nhưng vẫn rõ mục đích |
| Phương thức kiểm thử `assertEquals`, `assertTrue` | Static import từng tên từ thư viện test đang dùng | Cú pháp test ngắn, dễ đọc |
| Nhiều thư viện có phương thức `parse` hoặc `create` | `TenLop.parse(...)` | Tránh khó xác định nguồn gốc |
| Hằng nội bộ tên chung như `DEFAULT`, `TIMEOUT` | Cân nhắc giữ `TenLop.DEFAULT` | Tên lớp giúp hiểu phạm vi của giá trị |

Trong các dự án Java hiện đại, static import thường phát huy hiệu quả nhất khi tên thành viên **ngắn, đặc trưng và quen thuộc trong ngữ cảnh hiện tại**. Với API ít quen thuộc, tên lớp thường giúp người mới đọc mã tốt hơn.

## 12. Ví dụ thực tế: xử lý khoảng cách và giới hạn

Ví dụ sau minh họa cách dùng ba **single-static-import** từ `java.lang.Math` trong một tiện ích độc lập. Mỗi dòng import chỉ nêu một tên.

~~~java
import static java.lang.Math.abs;
import static java.lang.Math.max;
import static java.lang.Math.min;

public class BoundedOffset {
    public static int clamp(int value, int lower, int upper) {
        if (lower > upper) {
            throw new IllegalArgumentException("Khoảng giới hạn không hợp lệ");
        }
        return max(lower, min(value, upper));
    }

    public static int differenceFromTarget(int actual, int target) {
        return abs(actual - target);
    }

    public static void main(String[] args) {
        System.out.println(clamp(15, 0, 10));       // 10
        System.out.println(clamp(-3, 0, 10));       // 0
        System.out.println(differenceFromTarget(7, 10)); // 3
    }
}
~~~

Tại đây:

1. `min(value, upper)` đảm bảo không vượt quá cận trên.
2. `max(lower, ...)` đảm bảo không nhỏ hơn cận dưới.
3. `abs(actual - target)` lấy độ lớn chênh lệch số nguyên.

Đây là ví dụ đơn giản dùng số nhỏ để minh họa cú pháp. Trong mã xử lý số nguyên bất kỳ, phép trừ `actual - target` có thể tràn `int` trước khi gọi `abs`; phải thiết kế riêng nếu bài toán yêu cầu xử lý chính xác mọi giá trị nguyên. Cảnh báo này đến từ quy tắc số học Java, **không phải** do static import.

Nếu người đọc không quen công thức hoặc cần thấy rõ nguồn gốc từng phép toán, có thể giữ `Math.max`, `Math.min` và `Math.abs`. Sự lựa chọn chỉ ảnh hưởng cách đọc mã.

## 13. Bài tập tự kiểm tra

### Bài 1 — Thay tên lớp bằng import cụ thể

Cho đoạn mã:

~~~java
public class Circle {
    public static void main(String[] args) {
        double r = 2.0;
        double area = Math.PI * r * r;
        System.out.println(area);
    }
}
~~~

**Yêu cầu:** thêm **một** static import để có thể thay `Math.PI` bằng `PI`.

**Gợi ý lời giải:**

~~~java
import static java.lang.Math.PI;

public class Circle {
    public static void main(String[] args) {
        double r = 2.0;
        double area = PI * r * r;
        System.out.println(area);
    }
}
~~~

### Bài 2 — Dự đoán kết quả với phương thức overload

~~~java
import static java.lang.Math.max;

public class OverloadCheck {
    public static void main(String[] args) {
        System.out.println(max(5, 9));
        System.out.println(max(1.25, 2.75));
    }
}
~~~

**Đáp án:** in ra `9` và `2.75`. Một dòng `import static ...max;` cho phép gọi những overload khả dụng cùng tên, không phải chỉ một chữ ký.

### Bài 3 — Giải thích tên bị che khuất

~~~java
import static java.lang.Integer.MAX_VALUE;

public class ShadowCheck {
    public static void main(String[] args) {
        int MAX_VALUE = 10;
        System.out.println(MAX_VALUE);
        System.out.println(Integer.MAX_VALUE);
    }
}
~~~

**Đáp án:** dòng đầu in `10` vì biến cục bộ `MAX_VALUE` che khuất hằng đã nhập; dòng sau in `2147483647` nhờ dùng tên lớp để chỉ rõ nguồn gốc.

### Bài 4 — Sửa khai báo import sai

Xem các dòng độc lập:

~~~java
// A
// import static java.lang.Math;

// B
// import static java.lang.Math.sqrt();

// C
// import static java.lang.Math.sqrt;

// D
// import java.lang.Math;
~~~

**Đáp án:** `C` là khai báo static import một thành viên đúng. `A` thiếu tên thành viên, `B` không được viết dấu ngoặc của lời gọi phương thức trong import; `D` là import kiểu hợp lệ nhưng không cho phép gọi `sqrt(...)` mà bỏ tên `Math`.

### Bài 5 — Quyết định có nên static import

Một tệp Java sử dụng `Math.max` đúng một lần và một thư viện tự viết có phương thức `max` khác. Nên viết `max(a, b)` sau static import hay `Math.max(a, b)`?

**Gợi ý:** ưu tiên `Math.max(a, b)` trong trường hợp này. Tên lớp phân biệt phương thức chuẩn của Java với phương thức tự viết, còn lợi ích rút gọn chỉ xuất hiện một lần. Không phải mọi tên static đều cần được nhập.

### Bài 6 — Viết phương thức tiện ích sử dụng một static import

**Yêu cầu:** định nghĩa `largerOfThree(int a, int b, int c)` chỉ với một dòng static import cho `Math.max`.

**Gợi ý lời giải:**

~~~java
import static java.lang.Math.max;

public class LargerOfThree {
    static int largerOfThree(int a, int b, int c) {
        return max(max(a, b), c);
    }

    public static void main(String[] args) {
        System.out.println(largerOfThree(7, 12, 4)); // 12
    }
}
~~~

## 14. Ghi nhớ

**`import static fully.qualified.Type.member;` nhập một tên thành viên static cụ thể** vào phạm vi sử dụng của tệp Java. Có thể nhập trường static như `Math.PI`, phương thức static như `Math.max` hoặc phương thức generic như `Collections.emptyList`. Khi tên nhập là phương thức có nhiều overload, các overload cùng tên phù hợp vẫn được xem xét theo quy tắc chọn phương thức của Java.

Static import chỉ hỗ trợ **cách viết tên trong mã nguồn**. Nó không tạo đối tượng, không thay đổi hành vi phương thức, không vượt quyền truy cập và không có hiệu lực cho các tệp khác. Trong Java hiện đại, dùng single-static-import khi tên rút gọn thật sự tăng khả năng đọc; nếu nguồn gốc dễ nhầm, hãy giữ cách gọi `TenLop.tenThanhVien`.
