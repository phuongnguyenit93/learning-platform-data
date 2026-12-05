# Nhập static theo ký tự đại diện

## 1. Static import theo ký tự đại diện là gì?

Từ **Java 5**, Java hỗ trợ **static import** để sử dụng trực tiếp tên của thành viên `static` từ một kiểu khác, không phải viết lại tên kiểu trước mỗi lần tham chiếu. Một biến thể là **static-import-on-demand**: nhập các thành viên `static` có thể truy cập được của một kiểu thông qua ký tự đại diện `*`.

Cú pháp:

```java
import static ten.goi.day.du.TenKieu.*;
```

Ví dụ kinh điển với thư viện chuẩn:

```java
import static java.lang.Math.*;

public class CircleArea {
    public static void main(String[] args) {
        double radius = 3.0;
        double area = PI * pow(radius, 2);

        System.out.println(area);            // 28.274333882308138
        System.out.println(max(4, 9));       // 9
        System.out.println(sqrt(81));        // 9.0
    }
}
```

Trong mã trên, `PI`, `pow`, `max` và `sqrt` là các thành viên `static` của `java.lang.Math`. Thông thường ta viết `Math.PI`, `Math.pow(...)`, `Math.max(...)`, `Math.sqrt(...)`; với static import theo ký tự đại diện, có thể dùng tên ngắn khi Java phân giải được tham chiếu.

**Điểm quan trọng:** `*` có nghĩa là các thành viên `static` phù hợp **có thể được tham chiếu bằng tên ngắn khi cần**. Nó không sao chép mã nguồn, không thực thi toàn bộ phương thức, không tạo một đối tượng `Math` và không đưa mọi thứ từ gói `java.lang` vào chương trình.

Tính năng này vẫn được dùng trong Java hiện đại. Nó có ích khi một tệp sử dụng nhiều hằng hoặc phương thức `static` thuộc cùng một kiểu, nhưng cần cân nhắc mức độ rõ ràng khi đọc mã.

## 2. Cú pháp và vị trí khai báo

Một tệp Java có cấu trúc thông thường:

```java
package example;

import java.util.List;               // Import kiểu thông thường
import static java.lang.Math.*;       // Static import theo ký tự đại diện
import static java.util.Collections.emptyList; // Static import một thành viên

public class Sample {
    public static void main(String[] args) {
        double value = max(5, 8);
        List<String> names = emptyList();

        System.out.println(value);
        System.out.println(names);
    }
}
```

Khi lưu ví dụ thành `Sample.java`, đường dẫn gói tương ứng là `example/Sample.java`.

Các quy tắc cần nhớ:

1. `import static` được đặt ở **đầu compilation unit**, sau `package` (nếu có), trước các khai báo lớp, interface hoặc enum. Có thể xen kẽ với các `import` thông thường.
2. `java.lang.Math` trong ví dụ là **tên kiểu đầy đủ**, còn `*` nằm **sau dấu chấm cuối cùng** và biểu thị các thành viên `static` của kiểu đó.
3. Có thể sử dụng nhiều static import, nhưng chỉ những thành viên đáp ứng quy tắc phạm vi và quyền truy cập của Java mới được tham chiếu.
4. `import` tác động đến việc **tra cứu tên trong mã nguồn của tệp đang biên dịch**. Nó không tạo một tên ngắn dùng chung cho toàn bộ dự án.
5. Tên thành viên vẫn có thể được viết đầy đủ ngay cả khi đã import, ví dụ `Math.max(5, 8)`.

Không cần viết static import chỉ vì một kiểu có thành viên `static`. Ví dụ, `Math.max(5, 8)` là cách sử dụng bình thường, rõ nơi định nghĩa và không yêu cầu import thêm.

## 3. Ký tự `*` nhập được những gì?

Static import theo ký tự đại diện cho phép tham chiếu bằng tên ngắn đến các **thành viên `static` có thể truy cập được** của kiểu chỉ định. Về thực hành, ba nhóm thường gặp là:

| Nhóm | Ví dụ | Cách dùng sau khi import |
| --- | --- | --- |
| Trường `static`, bao gồm hằng | `Math.PI`, `Integer.MAX_VALUE` | `PI`, `MAX_VALUE` |
| Phương thức `static` | `Math.abs(...)`, `Math.min(...)` | `abs(...)`, `min(...)` |
| Kiểu thành viên `static` có thể truy cập | `Map.Entry` (kiểu thành viên của `Map`) | `Entry` |

Một số điều không được suy ra từ ký tự đại diện:

- **Không nhập thành viên instance**. Không thể gọi `String.length()` trên một đối tượng chỉ bằng static import vì `length()` là phương thức instance.
- **Không nhập thành viên không có quyền truy cập**, chẳng hạn trường `private static` của lớp khác.
- **Không nhập mọi kiểu trong cùng package**, và không tự động nhập các package con. `import static java.lang.Math.*;` không làm `Integer` hay `String` trở thành thành viên của `Math`.
- **Không làm mất các quy tắc overload**. Các lời gọi `max(3, 4)` và `max(3.5, 4.2)` vẫn được phân giải theo chữ ký phương thức phù hợp.

### 3.1. Nhập các trường và phương thức `static`

```java
import static java.lang.Math.*;

public class Distance {
    public static double length(double x, double y) {
        return sqrt(pow(x, 2) + pow(y, 2));
    }

    public static void main(String[] args) {
        System.out.println(length(3, 4));   // 5.0
        System.out.println(ceil(2.1));       // 3.0
        System.out.println(min(10, 6));      // 6
    }
}
```

Ở ví dụ này, nhóm thao tác toán học xuất hiện liên tục nên cú pháp ngắn có thể tăng khả năng đọc. Nếu chỉ gọi một phép toán, `Math.sqrt(...)` thường rõ ràng hơn.

### 3.2. Nhập các hằng enum

Mỗi hằng enum là một trường `public static final` của kiểu enum. Vì vậy, có thể static import các hằng bằng `*`.

```java
import static java.time.DayOfWeek.*;

import java.time.DayOfWeek;

public class Workday {
    public static boolean isWeekend(DayOfWeek day) {
        return day == SATURDAY || day == SUNDAY;
    }

    public static void main(String[] args) {
        System.out.println(isWeekend(MONDAY));   // false
        System.out.println(isWeekend(SATURDAY)); // true
    }
}
```

`DayOfWeek` thuộc API `java.time` (Java 8+), còn cú pháp static import xuất hiện từ Java 5. Đây là cách kết hợp một tính năng nền tảng với API vẫn được khuyến nghị trong ứng dụng Java hiện đại.

Lưu ý về khả năng đọc: nếu tệp dùng nhiều enum khác nhau đều có hằng mang tên như `ACTIVE` hoặc `UNKNOWN`, import đại diện cho nhiều enum có thể khiến tên mơ hồ. Khi đó dùng `State.ACTIVE` hoặc import từng hằng sẽ dễ hiểu hơn.

### 3.3. Nhập kiểu thành viên `static`

Một kiểu lồng nhau được khai báo là thành viên `static` và có thể truy cập cũng nằm trong phạm vi của static import. Ví dụ `Entry` là kiểu thành viên của `Map`.

```java
import static java.util.Map.*;

import java.util.HashMap;
import java.util.Map;

public class EntryDemo {
    public static void main(String[] args) {
        Map<String, Integer> scores = new HashMap<>();
        scores.put("An", 8);
        scores.put("Binh", 9);

        for (Entry<String, Integer> entry : scores.entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
    }
}
```

`Entry` trong ví dụ là `java.util.Map.Entry`. Với một kiểu lồng nhau, import trực tiếp `java.util.Map.Entry` bằng import thông thường cũng rất rõ ràng; không cần dùng wildcard nếu chỉ cần duy nhất kiểu này.

## 4. Khác nhau giữa import thông thường, static import tường minh và wildcard

Ba kiểu khai báo sau có mục đích riêng:

```java
import java.lang.Math;               // Import kiểu Math
import static java.lang.Math.PI;     // Import duy nhất trường PI
import static java.lang.Math.*;      // Import-on-demand các thành viên static phù hợp
```

`Math` thuộc `java.lang` nên tên kiểu thường đã khả dụng mà không cần import; dòng thứ nhất chủ yếu để minh họa sự khác biệt về cú pháp.

| Cách viết | Tên có thể dùng | Khi phù hợp |
| --- | --- | --- |
| Không static import | `Math.PI`, `Math.sqrt(9)` | Phần lớn mã nghiệp vụ; nguồn gốc thành viên hiển thị rõ |
| `import static java.lang.Math.PI;` | `PI` | Cần một hằng cụ thể |
| `import static java.lang.Math.sqrt;` | `sqrt(9)` | Cần một tên phương thức cụ thể, bao gồm các overload có tên đó |
| `import static java.lang.Math.*;` | `PI`, `sqrt(9)`, `max(2,3)`, ... | Dùng nhiều thành viên của `Math` trong cùng tệp |

`import static java.lang.Math.sqrt;` nhập **tên phương thức**, nên Java vẫn xem xét các overload phù hợp của `sqrt` nếu có; wildcard không có nghĩa là bỏ qua cơ chế chọn overload hay thay đổi kiểu trả về.

Khi muốn nhập riêng vài tên, dùng nhiều dòng import tường minh:

```java
import static java.lang.Math.PI;
import static java.lang.Math.pow;
import static java.lang.Math.sqrt;
```

Đó là lựa chọn thường gặp ở mã cần người đọc nhận biết rõ các phụ thuộc. Wildcard hữu ích hơn khi danh sách tên dài và cùng thuộc một miền chức năng rất dễ nhận diện, như các phép toán của `Math`.

## 5. Java phân giải tên ngắn ra sao?

Static import không cho phép một tên có thể chỉ đến tùy ý nhiều thành viên khác nhau. Trình biên dịch vẫn áp dụng **quy tắc phạm vi, ẩn tên, tra cứu thành viên và overload**. Những tình huống sau đặc biệt quan trọng.

### 5.1. Thành viên hoặc biến gần nơi dùng có thể che tên đã import

```java
import static java.lang.Math.*;

public class ShadowingDemo {
    private static final double PI = 3.0;

    public static double roughArea(double radius) {
        return PI * radius * radius; // Dùng PI của ShadowingDemo
    }

    public static double accurateArea(double radius) {
        return Math.PI * radius * radius; // Chỉ rõ hằng của Math
    }

    public static void main(String[] args) {
        System.out.println(roughArea(2));    // 12.0
        System.out.println(accurateArea(2)); // Xấp xỉ 12.566370614...
    }
}
```

Dù có `import static java.lang.Math.*;`, hằng `PI` được khai báo trong chính lớp vẫn được dùng khi viết tên không đủ điều kiện `PI`. Nếu tên ngắn có thể làm người đọc hiểu nhầm, viết đầy đủ `Math.PI`.

Tương tự, một biến cục bộ có thể trùng tên với hằng được import. Vì vậy, static import không phải cách phù hợp để bảo đảm một tên luôn chỉ đến một thành viên cố định bất kể phạm vi mã gọi.

### 5.2. Hai wildcard import có thể gây nhập nhằng

```java
import static java.lang.Integer.*;
import static java.lang.Long.*;

public class AmbiguousConstants {
    public static void main(String[] args) {
        // long limit = MAX_VALUE; // Lỗi biên dịch: tên MAX_VALUE không rõ nguồn

        long integerLimit = Integer.MAX_VALUE;
        long longLimit = Long.MAX_VALUE;

        System.out.println(integerLimit);
        System.out.println(longLimit);
    }
}
```

Cả `Integer` và `Long` đều có hằng `MAX_VALUE`. Nếu chỉ viết `MAX_VALUE` trong trường hợp này, Java không thể chọn hằng đúng theo một nguồn duy nhất. Việc dùng `Integer.MAX_VALUE` và `Long.MAX_VALUE` giải quyết rõ ràng nguồn gốc cũng như kiểu dữ liệu.

**Không phải cứ có hai wildcard import là lỗi biên dịch.** Chỉ những tham chiếu cụ thể dẫn đến nhập nhằng mới cần được xử lý. Khi hai lớp cung cấp các overload hoặc các tên trùng, kết quả phân giải phụ thuộc cả chữ ký và quy tắc tra cứu; không nên đoán rằng thứ tự viết các dòng `import` sẽ quyết định phương thức nào được chọn.

### 5.3. `import static ...*` có thể cùng tồn tại với static import tường minh

```java
import static java.lang.Integer.MAX_VALUE;
import static java.lang.Long.*;

public class SpecificImportDemo {
    public static void main(String[] args) {
        int maximum = MAX_VALUE; // Integer.MAX_VALUE từ import tường minh
        System.out.println(maximum);
    }
}
```

Trong trường hợp tên trường trùng nhau, **single-static-import** (nhập đích danh một thành viên) được ưu tiên hơn việc tìm trường từ các static-import-on-demand khi cần giải quyết tên này.

Dù hợp lệ, cách phối hợp hai nguồn có tên giống nhau như trên khiến mã khó đọc. Với những tên phổ biến `MAX_VALUE`, `MIN_VALUE`, `EMPTY`, `DEFAULT`, nên cân nhắc viết đủ tên kiểu.

## 6. Ký tự đại diện không làm chương trình nặng lên vì “nhập tất cả”

Cú pháp import được Java sử dụng trong quá trình **biên dịch** để xác định tên. Nó không mang nghĩa:

- Sao chép mọi trường hoặc phương thức `static` vào lớp đang viết.
- Gọi tất cả các phương thức `static` của kiểu được import.
- Tạo thêm một đối tượng chỉ vì khai báo `import`.
- Tự động tải toàn bộ những lớp khác trong cùng package.

Một đoạn mã dùng `sqrt(81)` sau `import static java.lang.Math.*;` vẫn thực chất gọi phương thức của `Math`, tương ứng với cách viết `Math.sqrt(81)`. Bản thân lựa chọn wildcard hay import tường minh không phải là một chiến lược tăng hiệu năng.

Tuy nhiên, wildcard có **tác động lên tính dễ đọc và khả năng bảo trì**. Khi thư viện hoặc kiểu được import bổ sung những tên `static` mới, một tệp dùng nhiều import-on-demand đôi khi có thể gặp xung đột tên khi biên dịch lại. Vì vậy, nhóm phát triển nên có quy ước nhất quán thay vì dựa vào sở thích cá nhân từng tệp.

## 7. Ví dụ tự định nghĩa lớp chứa các thành viên static

Static import không chỉ dành cho thư viện chuẩn. Ví dụ một lớp định nghĩa các giá trị và thao tác phục vụ xử lý trang dữ liệu:

```java
// File: src/demo/PageRules.java
package demo;

public final class PageRules {
    public static final int DEFAULT_PAGE_SIZE = 25;
    public static final int MAX_PAGE_SIZE = 100;

    private PageRules() {
        // Không cần tạo instance.
    }

    public static int normalizePageSize(int requested) {
        if (requested <= 0) {
            return DEFAULT_PAGE_SIZE;
        }
        return Math.min(requested, MAX_PAGE_SIZE);
    }
}
```

Tệp sử dụng:

```java
// File: src/demo/PageService.java
package demo;

import static demo.PageRules.*;

public class PageService {
    public static void main(String[] args) {
        int firstPageSize = normalizePageSize(0);
        int largePageSize = normalizePageSize(500);

        System.out.println(firstPageSize);           // 25
        System.out.println(largePageSize);           // 100
        System.out.println(DEFAULT_PAGE_SIZE);       // 25
    }
}
```

Điểm cần quan sát:

1. `PageRules` có các trường và phương thức `public static`, vì vậy có thể được import ở tệp khác.
2. `private PageRules()` nhằm thể hiện đây là lớp tiện ích không cần khởi tạo.
3. `PageService` dùng `DEFAULT_PAGE_SIZE` và `normalizePageSize` mà không phải lặp `PageRules.`.
4. Nếu `PageRules` có trường `private static`, static import ở lớp khác không làm trường đó trở nên truy cập được.
5. Nếu tệp khác cần dùng những giá trị này, nó phải tự viết import phù hợp hoặc dùng tên đầy đủ; import trong `PageService.java` không lan sang tệp khác.

Khi lớp tiện ích chứa nhiều khái niệm khác nhau hoặc nhiều phương thức có tên phổ biến, cách viết `PageRules.normalizePageSize(...)` có thể rõ nghĩa hơn. Static import giúp ngắn mã ở nơi dùng; nó không thay thế việc thiết kế API có tên tốt.

## 8. Sử dụng static import wildcard với API hiện đại

Một trường hợp thực tế khác là dùng nhiều hàm `static` từ một nhóm tiện ích có chức năng rõ ràng. Ví dụ với `java.util.Comparator`, nếu dùng nhiều factory method trong cùng tệp, wildcard có thể giảm độ dài biểu thức.

```java
import static java.util.Comparator.*;

import java.util.Arrays;
import java.util.List;

public class SortUsers {
    static final class User {
        private final String name;
        private final int age;

        User(String name, int age) {
            this.name = name;
            this.age = age;
        }

        String getName() {
            return name;
        }

        int getAge() {
            return age;
        }

        @Override
        public String toString() {
            return name + " (" + age + ")";
        }
    }

    public static void main(String[] args) {
        List<User> users = Arrays.asList(
                new User("An", 22),
                new User("Binh", 20),
                new User("Chi", 22)
        );

        users.sort(
                comparingInt(User::getAge).thenComparing(User::getName)
        );

        System.out.println(users);
        // [Binh (20), An (22), Chi (22)]
    }
}
```

`Comparator.comparingInt` xuất hiện trong Java 8, còn cú pháp `import static ...*;` đã có từ Java 5. Ví dụ này cho thấy static import vẫn hữu dụng cùng lambda, method reference và các API Java hiện đại.

Nếu chỉ gọi `comparingInt` một lần, `Comparator.comparingInt(...)` cũng dễ hiểu và tránh tạo một import rộng hơn nhu cầu. Tính phù hợp phụ thuộc bối cảnh của tệp.

## 9. Cách lựa chọn kiểu import trong dự án

Có thể dùng bảng sau khi review code:

| Tình huống | Cách nên cân nhắc | Lý do |
| --- | --- | --- |
| Chỉ dùng `Math.max` một vài lần | `Math.max(...)` | Nguồn gốc rõ ngay tại vị trí gọi |
| Chỉ cần `PI` và `sqrt` | `import static java.lang.Math.PI;` và `import static java.lang.Math.sqrt;` | Chỉ mang vào phạm vi các tên cần thiết |
| Dùng nhiều phép toán `Math` trong một thuật toán | `import static java.lang.Math.*;` | Giảm lặp tên kiểu trong biểu thức toán |
| Viết xử lý `DayOfWeek` cần nhiều hằng | `import static java.time.DayOfWeek.*;` | Biểu thức về các ngày gọn và rõ nếu bối cảnh đã xác định enum |
| Có nhiều lớp chứa hằng `MAX_VALUE` | Dùng `Integer.MAX_VALUE`, `Long.MAX_VALUE` | Tránh nhập nhằng |
| Đọc code không thể đoán được `normalize`, `of`, `create` đến từ đâu | Ưu tiên tên kiểu hoặc import tường minh | Giúp truy vết API và giảm xung đột |
| Dự án có quy ước không dùng wildcard import | Tuân theo quy ước | Giữ mã nhất quán và dễ review |

Một quy tắc dễ áp dụng: **chỉ dùng wildcard khi các tên ngắn thuộc cùng một miền ý nghĩa rõ ràng**. Nếu phải liên tục nhảy lên đầu tệp để tìm nguồn gốc của `of`, `empty`, `parse`, `get`, cú pháp ngắn đã trở thành chi phí đọc hiểu.

IDE có thể tự tổ chức import hoặc chuyển giữa dạng tường minh và wildcard theo cấu hình. Dù IDE quản lý được cú pháp, quyết định cuối vẫn là khả năng hiểu mã của người bảo trì.

## 10. Những lỗi thường gặp

| Sai lầm | Vì sao có vấn đề? | Cách sửa |
| --- | --- | --- |
| Viết `import java.lang.Math.*;` với mục đích gọi `sqrt` trực tiếp | Thiếu `static`; đó không phải dạng nhập các phương thức `static` | Viết `import static java.lang.Math.*;` |
| Nghĩ wildcard mang cả thành viên instance vào phạm vi | Static import chỉ áp dụng cho thành viên `static` phù hợp | Sử dụng đối tượng cho phương thức instance |
| Nghĩ wildcard tự động import toàn bộ package | `*` áp dụng cho thành viên của **một kiểu đã chỉ định** | Import kiểu/package cần dùng theo cú pháp tương ứng |
| Dùng `MAX_VALUE` sau khi nhập từ `Integer` và `Long` bằng wildcard | Tên không xác định duy nhất | Viết đủ `Integer.MAX_VALUE` hoặc `Long.MAX_VALUE` |
| Dùng `PI` mà không để ý lớp hiện tại cũng có trường `PI` | Tên gần hơn có thể che tên đã nhập | Đổi tên hoặc gọi rõ `Math.PI` |
| Tưởng wildcard tự cải thiện tốc độ | Import là cơ chế phân giải tên khi biên dịch | Đo hiệu năng thuật toán thực tế thay vì thay đổi import |
| Đưa static import vào giữa thân lớp | Sai vị trí khai báo | Đặt import sau package, trước khai báo kiểu |
| Lạm dụng static import nhiều lớp chứa tên chung | Giảm khả năng đọc, tăng nguy cơ tên mơ hồ | Chỉ import các thành viên cần dùng hoặc viết tên đủ điều kiện |

## 11. Bài tập thực hành

### Bài 1 — Thử hai kiểu import

Viết một lớp tính diện tích hình tròn bằng `Math.PI` và `Math.pow`. Sau đó sửa sang dạng:

```java
import static java.lang.Math.*;

double area = PI * pow(radius, 2);
```

So sánh kết quả của hai cách viết. Có thay đổi nào trong ý nghĩa phép tính hoặc kết quả chạy không?

### Bài 2 — Nhận diện thành viên được import

Giả sử có:

```java
import static java.lang.Math.*;
```

Cho biết biểu thức nào sử dụng trực tiếp tên đã được import và biểu thức nào vẫn cần một đối tượng:

- `sqrt(49)`
- `PI`
- `max(8, 3)`
- `"Java".length()`

Giải thích vì sao `length()` của `String` không thuộc nhóm thành viên `static` của `Math`.

### Bài 3 — Phát hiện xung đột

Xét:

```java
import static java.lang.Integer.*;
import static java.lang.Long.*;
```

Vì sao `MAX_VALUE` khó phân giải? Hãy viết lại hai biểu thức in ra giá trị lớn nhất của `int` và `long`, đồng thời bảo đảm không nhập nhằng.

### Bài 4 — Enum và các hằng

Dùng `import static java.time.Month.*;` để viết một phương thức nhận `Month` và trả về `true` nếu tháng là `DECEMBER`, `JANUARY` hoặc `FEBRUARY`. Viết lại phương thức bằng `Month.DECEMBER`, `Month.JANUARY`, `Month.FEBRUARY`; so sánh mức độ rõ ràng.

### Bài 5 — Quyết định khi review mã

Một tệp chỉ dùng `requireNonNull` từ `java.util.Objects` nhưng lại viết `import static java.util.Objects.*;`. Hãy đề xuất một cách viết dễ bảo trì hơn và nêu vì sao. Gợi ý: dùng `Objects.requireNonNull(...)` hoặc `import static java.util.Objects.requireNonNull;`.

## 12. Ghi nhớ

- **`import static package.TypeName.*;`** cho phép dùng tên ngắn của các thành viên `static` có thể truy cập được thuộc kiểu chỉ định, khi không xảy ra xung đột phân giải tên.
- Ký tự `*` không nhập các thành viên instance, không mở toàn bộ package và không tạo chi phí chạy chỉ vì xuất hiện trong khai báo import.
- Các hằng enum và những kiểu thành viên `static` phù hợp cũng có thể được nhập theo cách này.
- Dạng wildcard thuận tiện khi dùng nhiều thành viên của cùng một kiểu; **static import tường minh** hoặc **viết đủ tên kiểu** thường tốt hơn nếu chỉ dùng một vài thành viên.
- Khi tên trùng, hãy xem phạm vi hiện tại, static import tường minh và các static-import-on-demand khác; viết `TypeName.member` là cách rõ ràng để loại bỏ nhập nhằng.
- Quy tắc static import từ Java 5 vẫn hoạt động với các API hiện đại như `java.time` và `Comparator`; chọn cú pháp dựa trên khả năng đọc và quy ước của dự án.

