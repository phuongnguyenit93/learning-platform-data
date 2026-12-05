# Cú pháp static import cho trường và phương thức

## 1. Static import là gì và vì sao vẫn hữu ích?

`Static import` được đưa vào Java 5 để cho phép mã nguồn dùng **tên ngắn của thành viên `static`** thuộc một kiểu khác, thay vì phải lặp lại tên lớp ở mỗi lần truy cập. Tính năng này vẫn có giá trị trong Java hiện đại, nhất là khi gọi các hàm toán học, dùng các hằng có tên rõ nghĩa hoặc viết mã kiểm thử với các phương thức assertion.

Ví dụ, với một phương thức `static` trong `java.lang.Math`:

```java
double radius = 3.0;
double area = Math.PI * radius * radius;
int larger = Math.max(10, 20);
```

Ta có thể khai báo static import và viết:

```java
import static java.lang.Math.PI;
import static java.lang.Math.max;

public class Calculation {
    public static void main(String[] args) {
        double radius = 3.0;
        double area = PI * radius * radius;
        int larger = max(10, 20);

        System.out.println(area);
        System.out.println(larger); // 20
    }
}
```

`PI` vẫn là trường của `Math` và `max` vẫn là phương thức của `Math`. Static import chỉ giúp trình biên dịch **phân giải tên không kèm tên kiểu**; nó không sao chép trường, tạo phương thức mới hay chuyển một phương thức instance thành `static`.

Bài học này tập trung vào cách viết static import cho **trường** và **phương thức**, cách dùng trong lời gọi Java thông thường và những tình huống dễ nhầm khi có tên trùng nhau.

Sau bài học, bạn có thể:

- Viết đúng cú pháp static import tường minh và dạng nhập theo yêu cầu bằng `*`.
- Phân biệt nhập kiểu thông thường với nhập thành viên `static`.
- Gọi trường `static` và các overload của phương thức `static` bằng tên đơn.
- Giải quyết xung đột tên và biết khi nào nên giữ cách gọi có tên lớp.
- Thiết kế code dễ đọc, chỉ sử dụng kỹ thuật vẫn phù hợp trong Java hiện đại.

## 2. Hai dạng cú pháp static import

Java hỗ trợ hai dạng khai báo tại đầu tệp mã nguồn:

```java
import static ten.goi.day.du.CuaKieu.tenThanhVien;
import static ten.goi.day.du.CuaKieu.*;
```

Trong đó:

- `ten.goi.day.du.CuaKieu` xác định kiểu khai báo thành viên cần nhập, ví dụ `java.lang.Math`. Trong phần lớn tình huống, hãy viết tên kiểu đầy đủ tại khai báo import.
- `tenThanhVien` là tên một trường `static` hoặc nhóm phương thức `static` cùng tên có thể truy cập từ vị trí đang viết mã.
- `*` mang nghĩa nhập các **thành viên `static` có thể truy cập** theo yêu cầu khi phân giải tên; không phải cú pháp để gọi tất cả phương thức.

| Dạng | Ví dụ | Tác dụng |
| --- | --- | --- |
| Single-static-import | `import static java.lang.Math.PI;` | Có thể dùng `PI` trực tiếp |
| Single-static-import | `import static java.lang.Math.max;` | Có thể gọi `max(...)` trực tiếp |
| Static-import-on-demand | `import static java.lang.Math.*;` | Có thể dùng các thành viên `static` phù hợp của `Math` bằng tên ngắn |

Dấu chấm phẩy `;` kết thúc **khai báo import**. Không thêm cặp ngoặc gọi hàm hay danh sách tham số vào import.

```java
import static java.lang.Math.max;          // ĐÚNG
import static java.lang.Math.PI;           // ĐÚNG
import static java.lang.Math.*;            // ĐÚNG

// import static java.lang.Math.max(int, int); // SAI: import không mang chữ ký
// import static java.lang.Math.PI();          // SAI: trường không phải lời gọi
```

Một khai báo import theo tên đơn `max` cho phép truy cập **mọi overload `static` có thể truy cập với tên đó**, không phải chỉ một chữ ký cụ thể.

### 2.1. Vị trí của khai báo

Static import thuộc **phần đầu của đơn vị biên dịch**: sau `package` nếu có và trước các khai báo lớp, interface hoặc enum:

```java
package com.example.geometry;

import java.util.List;              // import kiểu thông thường
import static java.lang.Math.PI;    // import một trường static
import static java.lang.Math.max;   // import phương thức static

public class GeometryTools {
    public static double area(double radius) {
        return PI * radius * radius;
    }

    public static int larger(int first, int second) {
        return max(first, second);
    }
}
```

Import thông thường và static import có thể cùng xuất hiện trong một tệp. Không viết `import static` ở giữa phương thức, bên trong khối lệnh hoặc sau khi đã bắt đầu khai báo lớp. Các IDE thường nhóm hai loại import riêng để dễ theo dõi, nhưng đây là quy ước trình bày, không phải cơ chế thực thi khác.

## 3. Static import một trường

Trường `static` thuộc về lớp hoặc interface khai báo nó, không thuộc về một instance riêng lẻ. Nếu trường đó có thể truy cập, static import cho phép dùng tên trường trực tiếp.

```java
import static java.lang.Integer.MAX_VALUE;
import static java.lang.Math.PI;

public class ImportedFieldsDemo {
    public static void main(String[] args) {
        System.out.println(MAX_VALUE); // 2147483647
        System.out.println(PI);        // 3.141592653589793
    }
}
```

Điểm cần phân biệt:

- `Integer.MAX_VALUE` là hằng số `public static final int`.
- `Math.PI` là hằng số `public static final double`.
- Static import **không bắt buộc trường phải là `final`**. Điều kiện cốt lõi ở đây là thành viên `static` được phép truy cập.
- Static import không làm thay đổi kiểu, giá trị, khả năng gán hoặc quy tắc đồng bộ hóa của trường.

Chẳng hạn `System.out` là một trường `static` và có thể được nhập:

```java
import static java.lang.System.out;

public class OutputDemo {
    public static void main(String[] args) {
        out.println("Hello from Java"); // out chính là System.out
    }
}
```

Ở đây, `out` là **trường `static` của `System`**. Ngược lại, `println(...)` là **phương thức instance của đối tượng `PrintStream`**, được gọi thông qua `out`. Không được suy ra rằng `println` có thể được static import chỉ vì lời gọi thường bắt đầu bằng `System.out`.

Trong mã ứng dụng, cách viết `System.out.println(...)` thường rõ ý hơn `out.println(...)`. Ví dụ trên chỉ làm rõ quy tắc ngôn ngữ.

### 3.1. Dùng trường `static` từ kiểu do ứng dụng khai báo

Giả sử có một lớp cung cấp giới hạn dùng chung:

**Tệp `com/example/config/AppLimits.java`**

```java
package com.example.config;

public final class AppLimits {
    public static final int MAX_BATCH_SIZE = 100;
    public static final int DEFAULT_RETRY_COUNT = 3;

    private AppLimits() {
    }
}
```

**Tệp `com/example/service/BatchService.java`**

```java
package com.example.service;

import static com.example.config.AppLimits.MAX_BATCH_SIZE;

public class BatchService {
    public boolean isAcceptable(int size) {
        return size >= 0 && size <= MAX_BATCH_SIZE;
    }
}
```

Trường cần được phép truy cập từ lớp sử dụng; ở hai package khác nhau như trên, `public` cho phép import thành viên đó. Static import không vượt qua các quy tắc `private`, package-private hoặc các quy tắc truy cập khác.

Việc dùng hằng đặt tên tốt giúp ngữ nghĩa rõ ràng hơn số trực tiếp rải rác trong biểu thức, nhưng nếu tên `MAX_BATCH_SIZE` không thể hiểu nếu thiếu `AppLimits`, hãy cân nhắc giữ `AppLimits.MAX_BATCH_SIZE` để xác định rõ nguồn cấu hình.

## 4. Static import một phương thức

Static import được dùng rất thường xuyên với các phương thức tiện ích thuần tính toán:

```java
import static java.lang.Math.max;
import static java.lang.Math.min;

public class RangeDemo {
    public static int clamp(int value, int lower, int upper) {
        if (lower > upper) {
            throw new IllegalArgumentException("lower must not exceed upper");
        }
        return max(lower, min(value, upper));
    }

    public static void main(String[] args) {
        System.out.println(clamp(12, 0, 10)); // 10
        System.out.println(clamp(-5, 0, 10)); // 0
        System.out.println(clamp(6, 0, 10));  // 6
    }
}
```

Cả `min` và `max` vẫn là phương thức `static` của `Math`. Khi đọc biểu thức `max(lower, min(value, upper))`, người đọc hiểu trực tiếp phép giới hạn trong khoảng.

### 4.1. Import theo tên phương thức, không theo chữ ký overload

`Math.max` có các overload nhận `int`, `long`, `float` và `double`. Một import đủ dùng:

```java
import static java.lang.Math.max;

public class OverloadImportDemo {
    public static void main(String[] args) {
        int biggerInt = max(7, 15);
        long biggerLong = max(7L, 15L);
        double biggerDouble = max(7.5, 15.25);

        System.out.println(biggerInt);    // 15
        System.out.println(biggerLong);   // 15
        System.out.println(biggerDouble); // 15.25
    }
}
```

Trình biên dịch chọn overload bằng **các quy tắc phân giải phương thức** thông thường dựa trên kiểu đối số và các chữ ký có thể áp dụng. Static import chỉ đưa tên `max` vào phạm vi tìm kiếm, không quyết định thay compiler overload nào được chọn.

### 4.2. Static import không biến phương thức instance thành phương thức tĩnh

```java
String name = "Java";
int count = name.length(); // length() là phương thức instance của String
```

Không thể thay `name.length()` thành `length()` chỉ bằng static import. Muốn gọi phương thức instance, vẫn cần một đối tượng thích hợp.

Ví dụ đối chiếu:

| Biểu thức | Thành viên được gọi | Có thể static import để bỏ tên kiểu? |
| --- | --- | --- |
| `Math.abs(-5)` | Phương thức `static` `abs` | Có: `import static java.lang.Math.abs;` |
| `Math.PI` | Trường `static` `PI` | Có |
| `Integer.parseInt("42")` | Phương thức `static` `parseInt` | Có |
| `"abc".length()` | Phương thức instance `length` | Không |
| `System.out.println("ok")` | `println` là phương thức instance của `PrintStream` | Không; chỉ trường `System.out` là `static` |

## 5. Single-static-import và dạng `*` nên dùng thế nào?

Khi chỉ cần một vài tên, **import tường minh** thường là lựa chọn dễ đọc:

```java
import static java.lang.Math.PI;
import static java.lang.Math.sqrt;
```

Khi thực sự cần nhiều thành viên có chung ý nghĩa, cú pháp theo yêu cầu có thể làm mã ngắn hơn:

```java
import static java.lang.Math.*;

public class DistanceDemo {
    public static double distance(double x, double y) {
        return sqrt(pow(x, 2) + pow(y, 2));
    }

    public static double circleArea(double radius) {
        return PI * pow(radius, 2);
    }
}
```

Trong ví dụ, `sqrt`, `pow` và `PI` đều đến từ `Math`. Dạng `*` không “chạy” hay “tải” tất cả phương thức của lớp tại thời điểm import; nó mở rộng **các tên được xét khi biên dịch**. Tuy nhiên, danh sách tên được phép xuất hiện có thể rộng hơn nhu cầu thực tế và làm tăng rủi ro xung đột khi code thay đổi.

| Tiêu chí | Import một thành viên | Import dạng `*` |
| --- | --- | --- |
| Ví dụ | `import static java.lang.Math.sqrt;` | `import static java.lang.Math.*;` |
| Dễ thấy tên được dùng từ đâu | Thường rõ hơn | Có thể phải kiểm tra lớp nguồn |
| Viết thêm phương thức cùng lớp | Cần import nếu tên mới | Có thể gọi ngay nếu không xung đột |
| Rủi ro xung đột tên | Giới hạn ở các tên đã nhập | Phụ thuộc nhiều tên có thể được đưa vào phạm vi |
| Ảnh hưởng hiệu năng lúc chạy | Không có khác biệt vốn có do cách import | Không có khác biệt vốn có do cách import |

Đối với code nghiệp vụ, chỉ nhập những tên được sử dụng thường giúp reviewer đọc dễ hơn. Trong các tệp test có nhiều lời gọi khẳng định kết quả từ cùng một thư viện, static import có thể giúp kịch bản kiểm thử ngắn gọn; nếu dùng thư viện ngoài JDK, dự án vẫn phải khai báo dependency bình thường vì import không cài đặt thư viện.

## 6. Trùng tên và cách phân giải

Static import tạo điều kiện dùng tên đơn, nhưng các tên đơn có thể trùng với trường, biến cục bộ, phương thức hoặc thành viên nhập từ kiểu khác.

### 6.1. Thành viên hoặc biến gần nơi dùng che tên đã import

```java
import static java.lang.Math.PI;

public class PiDemo {
    private static final double PI = 3.0;

    public static void main(String[] args) {
        System.out.println(PI);      // 3.0: trường của PiDemo
        System.out.println(Math.PI); // 3.141592653589793
    }
}
```

`PI` khai báo ngay trong lớp che tên `PI` được static import trong cách phân giải trường. Việc Java cho phép static import không có nghĩa mọi tham chiếu `PI` đều chỉ về `Math.PI`.

Trong phạm vi phương thức, biến cục bộ cùng tên có thể tiếp tục che các tên trường:

```java
import static java.lang.Math.PI;

public class LocalNameDemo {
    public static void main(String[] args) {
        double PI = 3.14;
        System.out.println(PI);      // 3.14: biến cục bộ
        System.out.println(Math.PI); // giá trị từ Math
    }
}
```

Nếu ý nghĩa nghiệp vụ hoặc nguồn của một tên quan trọng, cách ghi đầy đủ `Math.PI` là rõ ràng và đáng tin cậy hơn việc suy đoán tên đơn đang chỉ tới khai báo nào.

### 6.2. Hai static import đưa vào cùng một tên trường

Ví dụ sau mô tả **lỗi khi sử dụng tên mơ hồ**:

```java
import static java.lang.Integer.MAX_VALUE;
import static java.lang.Long.MAX_VALUE;

public class AmbiguousFieldDemo {
    public static void main(String[] args) {
        // System.out.println(MAX_VALUE); // LỖI: tên trường mơ hồ
        System.out.println(Integer.MAX_VALUE);
        System.out.println(Long.MAX_VALUE);
    }
}
```

`Integer.MAX_VALUE` có kiểu `int`; `Long.MAX_VALUE` có kiểu `long`. Nếu code chỉ viết `MAX_VALUE`, không có cơ sở xác định trường được chọn. Cách an toàn là gọi kèm tên kiểu hoặc chỉ nhập tên thật sự cần dùng khi không có xung đột.

Tương tự, các phương thức `static` có cùng tên từ nhiều kiểu khác nhau có thể tạo tập overload khó hiểu hoặc dẫn đến lời gọi mơ hồ. Đừng dựa vào static import để che giấu nguồn của những phương thức có ý nghĩa khác nhau chỉ vì tên trùng.

### 6.3. Truy cập theo tên kiểu luôn là lựa chọn rõ nghĩa

Không cần xóa static import chỉ vì một lời gọi muốn dùng tên đầy đủ:

```java
import static java.lang.Math.max;

public class ExplicitCallDemo {
    public static void main(String[] args) {
        int first = max(4, 9);
        int second = Math.max(4, 9);
        System.out.println(first == second); // true
    }
}
```

Bạn có thể dùng cú pháp rút gọn cho biểu thức quen thuộc và cú pháp `TênLớp.tênThànhViên` ở vị trí cần nhấn mạnh ý nghĩa, hoặc đơn giản bỏ static import nếu tệp chỉ gọi một lần.

## 7. Những giới hạn cần nắm

### 7.1. Chỉ nhập thành viên có thể truy cập

Static import chịu cùng nguyên tắc khả năng truy cập như khi viết tên đầy đủ. Không thể nhập trường `private static` của một lớp khác chỉ bằng cách thêm `import static`.

```java
package demo;

public final class Secrets {
    private static final String INTERNAL_TOKEN = "hidden";
}
```

Ở một tệp khác, khai báo `import static demo.Secrets.INTERNAL_TOKEN;` sẽ không hợp lệ vì `INTERNAL_TOKEN` là trường `private`. Static import không thay đổi phạm vi truy cập.

### 7.2. Không thể import các thành viên instance

Nếu một phương thức hoặc trường thuộc đối tượng, hãy tạo hoặc nhận đối tượng và truy cập qua đối tượng đó. Câu lệnh `import static` chỉ áp dụng cho thành viên `static` có thể truy cập (và theo ngôn ngữ Java còn có thể nhập kiểu thành viên `static` trong trường hợp thích hợp; bài này tập trung vào trường và phương thức).

### 7.3. Import không tạo đối tượng hoặc thực thi phương thức

Khai báo:

```java
import static java.lang.Math.random;
```

không tự gọi `random()`. Phương thức chỉ được gọi khi mã thực thi lời gọi tương ứng, chẳng hạn:

```java
double probabilitySample = random();
```

Quy tắc khởi tạo lớp, đánh giá biểu thức, ngoại lệ, luồng và khả năng nhìn thấy dữ liệu vẫn tuân theo Java thông thường. Static import chỉ liên quan tới cách mã nguồn tham chiếu thành viên.

### 7.4. Không thay đổi quy tắc chữ ký hoặc phạm vi kiểu

Java phân giải lời gọi phương thức theo kiểu đối số như trước. Việc import `Integer.parseInt` không khiến `parseInt(123)` hợp lệ, vì overload `parseInt` cần đối số kiểu phù hợp. Tương tự, `import static` không cho phép truy cập một phương thức `static` không được phép gọi từ phạm vi hiện tại.

## 8. Ví dụ tổng hợp có thể biên dịch

Ví dụ sau dùng các thành viên `static` từ hai nhóm tiện ích JDK: hằng số `PI`, phương thức `max` và `min` của `Math`; các phép toán đều vẫn phù hợp trên Java hiện đại.

```java
import static java.lang.Math.PI;
import static java.lang.Math.max;
import static java.lang.Math.min;

public class StaticImportExample {
    static double circleArea(double radius) {
        if (radius < 0) {
            throw new IllegalArgumentException("radius must be >= 0");
        }
        return PI * radius * radius;
    }

    static int clamp(int value, int lower, int upper) {
        if (lower > upper) {
            throw new IllegalArgumentException("Invalid range");
        }
        return max(lower, min(value, upper));
    }

    public static void main(String[] args) {
        System.out.println(circleArea(2.0)); // 12.566370614359172
        System.out.println(clamp(15, 0, 10)); // 10
        System.out.println(clamp(-3, 0, 10)); // 0
    }
}
```

Nếu bỏ ba dòng static import, phần thân phương thức có thể viết `Math.PI`, `Math.max(...)` và `Math.min(...)` với cùng ý nghĩa. Tùy độ dài và khả năng nhận diện tên, cả hai cách đều có thể là lựa chọn tốt trong code review.

### Bài tập thực hành

1. Đổi `import static java.lang.Math.PI;` thành cách viết có tên kiểu `Math.PI`. Quan sát rằng kết quả tính diện tích không đổi.
2. Thay ba dòng import bằng `import static java.lang.Math.*;`; đọc lại code để xác định tên nào đến từ `Math`.
3. Thêm một biến cục bộ `double PI = 3.0;` trong `main` và so sánh `PI` với `Math.PI`. Giải thích vì sao chúng có thể khác nhau.
4. Thử import thêm `Long.MAX_VALUE` và `Integer.MAX_VALUE` rồi tham chiếu `MAX_VALUE`; tìm cách xử lý xung đột mà vẫn rõ tên nguồn.

## 9. Các hiểu lầm thường gặp

| Hiểu lầm | Giải thích đúng |
| --- | --- |
| “Static import tạo bản sao của hằng hoặc phương thức.” | Static import chỉ làm tên thành viên được phép dùng ngắn hơn tại vị trí viết mã. |
| “Import `Math` thông thường thì có thể gọi `max(1, 2)`.” | Import kiểu giúp dùng tên kiểu `Math`; muốn gọi `max` không kèm tên lớp thì cần static import thích hợp hoặc khai báo trong phạm vi hiện tại. |
| “`import static` yêu cầu trường phải `final`.” | Trường chỉ cần là `static` và có thể truy cập; `final` không phải điều kiện của cú pháp. |
| “Có thể static import phương thức instance.” | Chỉ thành viên `static` có thể được nhập theo cách này. |
| “Mỗi overload của `Math.max` cần một import riêng.” | Một single-static-import theo tên `max` cho phép truy cập các overload `static` cùng tên có thể truy cập. |
| “Dạng `*` làm JVM tải và gọi hết các phương thức.” | Dạng `*` phục vụ phân giải tên khi biên dịch, không thực thi các phương thức. |
| “Tên đã static import luôn thắng tên cục bộ.” | Quy tắc phân giải tên của Java vẫn áp dụng; tên cục bộ hoặc thành viên trong lớp có thể che tên nhập. |
| “Static import làm chương trình nhanh hơn.” | Cú pháp ngắn hơn không tạo lợi ích hiệu năng vốn có ở runtime. |

## 10. Nguyên tắc sử dụng trong dự án

- **Ưu tiên static import tường minh** khi chỉ dùng một vài hằng hoặc phương thức có tên rõ ràng như `PI`, `max`, `min`.
- **Giữ tên kiểu** khi thành viên khó nhận diện nguồn, khi có xung đột tên hoặc khi kiểu khai báo mang ý nghĩa quan trọng trong nghiệp vụ.
- **Không dùng static import để che phụ thuộc**: lớp và thành viên được nhập vẫn phải tồn tại trên classpath/module path thích hợp và phải có quyền truy cập hợp lệ.
- **Đọc toàn bộ ngữ cảnh** khi một tên không có prefix: có thể nó là biến cục bộ, trường trong lớp, phương thức trong lớp hoặc thành viên static-import.
- **Dùng khả năng của Java hiện đại với chủ đích**: static import vẫn được hỗ trợ rộng rãi, nhưng nên áp dụng khi thật sự giúp biểu thức ngắn và dễ hiểu.

## Tài liệu tham khảo

- [Java Language Specification, Java SE 25 — §7.5.3 Single-Static-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.3) — cú pháp và cách nhập một tên thành viên `static`.
- [Java Language Specification, Java SE 25 — §7.5.4 Static-Import-on-Demand Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.4) — cách nhập các thành viên `static` có thể truy cập theo yêu cầu.
- [Java Language Specification, Java SE 25 — §6.5 Determining the Meaning of a Name](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.5) — phân giải tên và lựa chọn thành viên được tham chiếu.
- [Java SE 25 API — `Math`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html) — ví dụ về trường `static`, phương thức `static` và các overload vẫn được dùng trong Java hiện đại.
