# Quy tắc truy cập và phân giải tên

## 1. Static import giải quyết điều gì?

Trong Java, thành viên `static` thuộc về kiểu khai báo, nên thường được truy cập qua tên kiểu: `Math.max(4, 7)`, `Math.PI` hoặc `Objects.requireNonNull(value)`. Từ Java 5, **static import** cho phép sử dụng tên đơn giản `max(4, 7)`, `PI`, `requireNonNull(value)` sau khi khai báo import thích hợp ở đầu file.

Ví dụ, hai cách viết sau cùng gọi phương thức `Math.max`:

~~~java
int greater = Math.max(4, 7); // Dùng tên kiểu
~~~

~~~java
import static java.lang.Math.max;

public final class GreaterExample {
    public static void main(String[] args) {
        int greater = max(4, 7); // Dùng tên đơn giản nhờ static import
        System.out.println(greater); // 7
    }
}
~~~

Static import là **cơ chế tra cứu tên tại thời điểm biên dịch**: nó không sao chép phương thức, không tạo đối tượng và không khiến thành viên `static` chạy khi câu lệnh import được đọc. Hai lời gọi trên có cùng ý nghĩa gọi phương thức đích khi được phân giải như nhau.

Trong module `JAVA_VERSION_JAVA5`, static import là một tính năng Java 5 vẫn có ích trong Java hiện đại, nhất là khi tên hằng/phương thức được dùng lặp lại nhiều lần. Nhưng bỏ tên kiểu cũng bỏ bớt ngữ cảnh đọc mã; vì vậy cần nắm rõ **quyền truy cập, phạm vi import, các quy tắc tên bị che khuất và cách xử lý tên trùng**.

**Mục tiêu bài học:**

- Phân biệt `import` thông thường và `import static`; nắm hai dạng import một tên và import theo nhu cầu (`*`).
- Xác định thành viên nào được phép static import và những giới hạn truy cập được giữ nguyên.
- Phân giải tên đơn giản khi có biến cục bộ, tham số, trường và thành viên được import cùng tên.
- Giải thích hành vi với các phương thức `static` được nạp qua import, kể cả overload và tình huống nhập nhằng.
- Chọn khi nào static import làm mã dễ đọc và khi nào nên dùng tên kiểu tường minh.

## 2. Cú pháp và phạm vi tác dụng

Static import được viết ở **cấp compilation unit** (file nguồn Java), sau khai báo `package` nếu có và trước các khai báo kiểu. Hai dạng thường gặp:

~~~java
import static java.lang.Math.PI;  // Single-static-import
import static java.lang.Math.max; // Single-static-import
~~~

~~~java
import static java.lang.Math.*;   // Static-import-on-demand
~~~

| Dạng | Ý nghĩa | Ví dụ sau import |
| --- | --- | --- |
| `import static TenKieu.tenThanhVien;` | Cho phép tra cứu thành viên `static` truy cập được mang tên đó | `max(2, 5)`, `PI` |
| `import static TenKieu.*;` | Cho phép tra cứu các thành viên `static` truy cập được của kiểu khi cần | `sin(x)`, `cos(x)`, `PI` |
| `import TenKieu;` | Import **tên kiểu**, để tham chiếu kiểu với tên đơn giản | `List<String>` thay vì `java.util.List<String>` |

Dấu `*` trong static import **không** mang nghĩa sẽ sao chép hay thực thi tất cả thành viên, và cũng không lấy các kiểu con trong package. Nó chỉ ảnh hưởng đến việc tra cứu tên khi biên dịch. Chẳng hạn `import static java.lang.Math.*;` không tương đương với `import java.lang.*;`.

Một số quy tắc giới hạn:

1. Kiểu nằm trước tên thành viên phải là một **kiểu có thể truy cập** bằng tên được viết trong import; không viết static import chỉ tới package.
2. Tên được import phải tương ứng với một **thành viên static truy cập được**, gồm phương thức, trường, hằng enum hoặc member type static phù hợp. Không nhập thành viên instance theo cách này.
3. Import áp dụng cho **file nguồn hiện tại**; nó không tự lan sang các file khác trong cùng package.
4. Có thể khai báo nhiều static import trong cùng file, nhưng mỗi tên xuất hiện tại vị trí sử dụng vẫn phải được compiler phân giải không nhập nhằng.
5. Một khai báo single-static-import cho một tên phương thức có thể cung cấp **nhiều overload** có cùng tên, miễn chúng là các thành viên truy cập được.

Một file Java có thể chứa import thông thường và static import. Chỉ dẫn nhóm static import riêng là quy ước định dạng giúp đọc mã; Java không yêu cầu một thứ tự nhóm cụ thể giữa các loại import.

## 3. Những loại thành viên được phép truy cập

### 3.1. Trường `static` và hằng

~~~java
import static java.lang.Math.PI;

public final class CircleArea {
    public static double area(double radius) {
        if (radius < 0) {
            throw new IllegalArgumentException("radius must be non-negative");
        }
        return PI * radius * radius;
    }
}
~~~

`PI` trong `area` được phân giải thành `java.lang.Math.PI`. Static import có thể dùng với trường `static` nói chung, không chỉ trường `static final`; tuy nhiên **import một trường có thể thay đổi không làm nó trở thành bất biến**. Trong mã cần bảo vệ trạng thái chia sẻ, khả năng ghi và vấn đề đồng thời vẫn phải được kiểm soát như khi dùng tên kiểu đầy đủ.

### 3.2. Phương thức `static`

~~~java
import static java.lang.Math.max;
import static java.util.Objects.requireNonNull;

public final class Inventory {
    public static int normalize(int requested, int minimum) {
        return max(requested, minimum);
    }

    public static String requireSku(String sku) {
        return requireNonNull(sku, "sku is required");
    }
}
~~~

Cả `max` và `requireNonNull` vẫn là phương thức `static` của các lớp gốc. Dùng tên đơn giản không biến chúng thành phương thức instance, cũng không thay đổi nghĩa của tham số.

### 3.3. Hằng enum và member type static

Các hằng enum là thành viên `static`, nên cũng có thể static import:

~~~java
import static java.time.DayOfWeek.MONDAY;

import java.time.DayOfWeek;

public final class WeekStart {
    public static DayOfWeek firstDay() {
        return MONDAY;
    }
}
~~~

Static import còn có thể truy cập **kiểu thành viên static** (ví dụ kiểu lồng nhau phù hợp). Trong Java, kiểu thành viên `Map.Entry` của interface `Map` có tính static, nên khai báo sau hợp lệ:

~~~java
import static java.util.Map.Entry;

import java.util.Map;

public final class EntryExample {
    public static Entry<String, Integer> sample() {
        return Map.entry("count", 3);
    }
}
~~~

Trong ứng dụng, `import java.util.Map.Entry;` hoặc `Map.Entry` thường rõ nghĩa hơn đối với kiểu lồng nhau. Ví dụ trên chủ yếu để hiểu phạm vi mà static import hỗ trợ. `Map.entry(...)` được bổ sung sau Java 5 và vẫn là API được sử dụng trong Java hiện đại.

### 3.4. Thành viên **không** được import theo kiểu static

~~~java
// Sai: length() là phương thức instance của String.
// import static java.lang.String.length;

// Sai: Math là một kiểu, không phải thành viên static đang được nêu tên.
// import static java.lang.Math;
~~~

Dùng phương thức instance vẫn cần đối tượng nhận:

~~~java
String text = "java";
int size = text.length(); // 4
~~~

Để static import một thành viên, compiler phải thấy thành viên đó tồn tại với dạng static và **truy cập được** theo các quy tắc ngôn ngữ.

## 4. Quyền truy cập: import không vượt qua `public`, `protected` hay `private`

Static import không mở thêm quyền nhìn thấy thành viên. Quy tắc truy cập Java áp dụng như khi dùng tên kiểu và thành viên tường minh:

| Thành viên | Có thể static import từ vị trí sử dụng? |
| --- | --- |
| `public static` trong kiểu truy cập được | Có, nếu không bị giới hạn bởi các quy định khác về khả năng truy cập kiểu/module |
| `private static` | Chỉ nơi được phép truy cập thành viên private theo quy tắc Java |
| `protected static` | Phải thỏa điều kiện cùng package hoặc truy cập hợp lệ từ subclass |
| Thành viên `static` không có modifier truy cập | Chỉ trong phạm vi được phép của package |
| Thành viên instance | Không; cần truy cập qua đối tượng hoặc cách gọi instance hợp lệ |

Ví dụ, giả sử một thư viện khai báo:

~~~java
package example.library;

public final class Limits {
    public static final int PUBLIC_LIMIT = 100;
    private static final int INTERNAL_LIMIT = 200;

    private Limits() {}
}
~~~

Ở một file nguồn thuộc package khác:

~~~java
package example.client;

import static example.library.Limits.PUBLIC_LIMIT;
// import static example.library.Limits.INTERNAL_LIMIT; // Không truy cập được

public final class LimitClient {
    public int publicLimit() {
        return PUBLIC_LIMIT;
    }
}
~~~

`INTERNAL_LIMIT` vẫn là `private`. Import không cho phép mã ở ngoài phạm vi quyền hạn sử dụng nó.

Với các dự án dùng Java Platform Module System, khả năng truy cập còn phụ thuộc package có được module nguồn `exports` tới module đang sử dụng hay không. Import cũng không thể đi vòng qua các quy tắc đóng gói module. Điều này quan trọng khi xử lý thư viện hoặc module Java hiện đại.

## 5. Phân giải tên đơn giản: compiler tìm gì?

Khi gặp `PI`, `max(...)` hoặc `MONDAY`, compiler không gắn máy móc mọi tên với một static import đã khai báo. Java phân biệt các **loại tên và ngữ cảnh sử dụng** như tên biến, tên kiểu và tên phương thức; sau đó xét các khai báo đang trong phạm vi, khả năng truy cập và quy tắc che khuất tên (*shadowing/hiding*).

Một sơ đồ tư duy phù hợp khi đọc mã:

~~~text
Tên xuất hiện: PI hoặc max(...)
          |
          v
Có khai báo hợp lệ trong phạm vi hiện tại?
  - biến cục bộ / tham số / thành viên của kiểu
  - tên được kế thừa (khi thích hợp)
          |
          v
Các import áp dụng được?
  - import trực tiếp một tên
  - import theo nhu cầu (*)
          |
          v
Tên có duy nhất và truy cập được không?
  - field/type: kiểm tra khai báo và phạm vi tên
  - method: kiểm tra các overload, kiểu đối số
          |
          +--> Có: gắn tới thành viên được chọn
          |
          +--> Không: lỗi biên dịch hoặc yêu cầu ghi rõ tên kiểu
~~~

Đây là **mô hình học tập**, không phải bản chép toàn bộ các bước trong Java Language Specification. Các quy tắc chính xác có khác biệt giữa biến, kiểu và phương thức; không thể dùng một thứ tự ưu tiên duy nhất cho mọi trường hợp. Dưới đây là những tình huống đáng nhớ nhất.

### 5.1. Biến cục bộ và tham số có thể che tên trường được import

~~~java
import static java.lang.Math.PI;

public final class ShadowingExample {
    static double printSelection(double PI) {
        System.out.println(PI);      // Tham số PI
        System.out.println(Math.PI); // Hằng Math.PI
        return PI;
    }

    static void localVariableExample() {
        double PI = 3.0;
        System.out.println(PI);      // Biến cục bộ 3.0
        System.out.println(Math.PI); // Hằng chuẩn của Math
    }
}
~~~

Mặc dù `PI` đã được static import, tham số hoặc biến cục bộ cùng tên có phạm vi gần hơn khiến tên `PI` ở đây gắn với biến đó. Viết `Math.PI` giúp lấy đúng hằng của `Math` trong mọi trường hợp.

Quy tắc này không chỉ áp dụng với static import. Nó là một phần của cách Java xử lý phạm vi và shadowing nói chung. Trong code review, hai biến có cùng tên thường là tín hiệu nên đổi tên hoặc thêm tên kiểu để người đọc không phải suy luận.

### 5.2. Trường của lớp hiện tại có thể che trường import

~~~java
import static java.lang.Math.PI;

public final class LocalFieldExample {
    private static final double PI = 3.0; // Giá trị cố tình khác Math.PI

    public static double localConstant() {
        return PI;       // LocalFieldExample.PI
    }

    public static double standardConstant() {
        return Math.PI;  // java.lang.Math.PI
    }
}
~~~

Tên trường thành viên của lớp hiện tại được ưu tiên trong ngữ cảnh này. Không có lý do để phụ thuộc vào import khi một tên đang dễ nhầm: dùng `Math.PI` hoặc đổi tên hằng nội bộ.

### 5.3. Tên kiểu cũng có khả năng xung đột

Static import có thể đưa vào phạm vi một member type static. Nếu ở cùng compilation unit có khai báo kiểu, khai báo import kiểu khác hoặc tên lồng nhau trùng, tên đơn giản có thể bị che hoặc trở nên không hợp lệ tùy trường hợp. Đừng cố khắc phục bằng cách thêm nhiều import; tên đủ điều kiện như `Map.Entry` biểu đạt rõ nơi xuất phát của kiểu.

## 6. Hai static import trùng tên: khi nào có lỗi?

Giả sử cùng lúc import theo nhu cầu từ hai lớp có hằng `PI`:

~~~java
import static java.lang.Math.*;
import static java.lang.StrictMath.*;

public final class ConflictingImports {
    public static double circumference(double radius) {
        // return 2 * PI * radius; // Lỗi: PI không xác định duy nhất
        return 2 * Math.PI * radius; // Rõ ràng
    }
}
~~~

Hai khai báo `import static ...*` đều có thể hợp lệ; **việc dùng tên `PI` không đủ điều kiện** mới dẫn đến nhập nhằng do hai trường cùng tên. Compiler không chọn ngẫu nhiên một trường theo thứ tự import. Đối với trường hợp này, dùng `Math.PI` hoặc chỉ import chính xác thành viên cần thiết.

Với phương thức, xung đột cũng có thể xuất hiện nếu nhiều phương thức cùng tên từ các static import cùng là ứng viên phù hợp và Java không chọn được một phương thức duy nhất. Chẳng hạn, nếu `helpers.A` và `helpers.B` đều cung cấp `public static String format(String)` rồi cùng được import, `format("x")` có thể không xác định được đích gọi. Cách sửa ổn định là viết `A.format("x")` hoặc `B.format("x")`.

**Điểm cần phân biệt:**

- Hai import không nhất thiết gây lỗi ngay khi khai báo; loại tên được import và cách dùng quyết định việc trùng tên là hợp lệ, bị che khuất hay nhập nhằng.
- Với tên trường như `PI`, **single-static-import** có thể che thành viên cùng tên đến từ **static-import-on-demand**. Ví dụ, `import static java.lang.Math.PI;` kết hợp với `import static java.lang.StrictMath.*;` vẫn cho phép `PI` được phân giải từ `Math`. Quy tắc này khác với trường hợp có hai import `*` cùng cung cấp `PI`. Đừng áp dụng máy móc “ai đứng trước thì thắng”.
- Khi compiler báo *ambiguous reference*, việc đặt tên kiểu ở vị trí sử dụng thường dễ duy trì hơn dựa vào những quy tắc che khuất phức tạp.

## 7. Phương thức overload và static import

Một lớp có thể khai báo nhiều phương thức `static` cùng tên nhưng nhận các kiểu tham số khác nhau. Khai báo:

~~~java
import static java.lang.Math.max;
~~~

có thể làm cho các overload `Math.max` truy cập được sử dụng bằng tên đơn giản. Compiler vẫn thực hiện các quy tắc **method invocation/overload resolution** thông thường để chọn overload từ các đối số truyền vào.

~~~java
import static java.lang.Math.max;

public final class MaxExamples {
    public static void main(String[] args) {
        int small = max(10, 20);       // max(int, int)
        long large = max(10L, 20L);    // max(long, long)
        double real = max(2.5, 3.5);   // max(double, double)

        System.out.println(small); // 20
        System.out.println(large); // 20
        System.out.println(real);  // 3.5
    }
}
~~~

Static import không tạo một phương thức mới tên `max` và không thay đổi kiểu tham số mà `Math.max` chấp nhận. Nếu kiểu đối số không khớp hoặc có nhiều ứng viên ngang mức, compiler vẫn có thể báo lỗi.

### Trường hợp lớp hiện tại cũng khai báo phương thức cùng tên

~~~java
import static java.lang.Math.max;

public final class LocalMethodExample {
    private static int max(int a, int b) {
        return a - b; // Cố tình khác nghĩa Math.max để minh họa
    }

    public static int calculate() {
        return max(9, 4);      // Phương thức của LocalMethodExample: 5
    }

    public static int calculateWithMath() {
        return Math.max(9, 4); // Phương thức của Math: 9
    }
}
~~~

Ví dụ này chỉ ra tại sao một tên phương thức không đủ nói lên đối tượng sở hữu khi đọc code. Các khai báo cùng tên ở lớp hiện tại có thể chi phối cách phân giải, trong khi overload/import phải tuân theo quy tắc của Java. Đối với API quan trọng hoặc mã có nhiều overload, dùng `Math.max` trực tiếp thường rõ ràng hơn.

### Phương thức instance không trở thành static

Static import chỉ tác động tới tên `static`. Nó không giúp bạn gọi một phương thức instance thiếu đối tượng nhận:

~~~java
String text = "java";
int count = text.length(); // length() cần String cụ thể
~~~

Không thể viết `import static java.lang.String.length;` để biến `length()` thành phương thức gọi độc lập.

## 8. Độ ưu tiên giữa tên biến, tên kiểu và tên phương thức

Cùng một cách viết có thể có các ý nghĩa khác nhau tùy ngữ cảnh:

| Cú pháp sau import | Compiler cần tìm | Lưu ý |
| --- | --- | --- |
| `PI` trong biểu thức `PI * r * r` | Giá trị trường/biến | Biến cục bộ hoặc trường của lớp có thể che tên import |
| `max(3, 8)` | Phương thức có tên `max` và overload áp dụng được | Xét kiểu đối số; xung đột có thể gây lỗi |
| `MONDAY` trong `return MONDAY;` | Hằng enum được static import | Tên hằng có thể trùng tên khác trong phạm vi |
| `Entry<String, Integer>` | Tên kiểu | Member type có thể import, nhưng `Map.Entry` thường dễ đọc hơn |
| `Math.max(3, 8)` | Thành viên `max` của `Math` | Không cần static import và giảm nhập nhằng |

Một khác biệt hữu ích: tên trường trong biểu thức là một **giá trị**, còn tên phương thức theo sau bởi `(...)` là một **lời gọi**; Java không coi một trường có cùng tên như một overload phương thức. Tuy nhiên tên cùng chữ vẫn có thể làm người đọc khó nhận ra nguồn gốc của giá trị hay hành vi.

Nếu thấy một tham chiếu khó xác định, thứ tự kiểm tra thực tế là: tìm khai báo cục bộ và thành viên lớp, xem khai báo import, xác định kiểu/giá trị của từng tên, rồi đọc thông báo compiler. Nếu còn nghi ngờ, ghi đủ `TenKieu.tenThanhVien` ở vị trí sử dụng.

## 9. Import rõ tên hay import bằng dấu `*`?

Một số mã có nhiều công thức toán học hợp lý khi import một nhóm phương thức:

~~~java
import static java.lang.Math.cos;
import static java.lang.Math.sin;

public final class Vector2D {
    public static double x(double magnitude, double angle) {
        return magnitude * cos(angle);
    }

    public static double y(double magnitude, double angle) {
        return magnitude * sin(angle);
    }
}
~~~

Tên `cos` và `sin` có ngữ cảnh rõ trong lớp chuyên xử lý công thức toán học. Nhưng một lớp xử lý nghiệp vụ như `OrderService` dùng `max` đúng một lần thường dễ hiểu hơn với `Math.max(...)`.

| Lựa chọn | Khi phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Không static import, dùng `Math.max` | Ít lần gọi, nhiều tiện ích có tên tương tự, cần nhấn mạnh nguồn gốc | Nhiều tên kiểu có thể làm biểu thức dài |
| `import static java.lang.Math.max;` | Gọi lặp lại một thành viên rõ nghĩa | Dễ mất ngữ cảnh nếu tên phổ biến như `of`, `get`, `valueOf` |
| `import static java.lang.Math.*;` | File có nhiều toán tử/hằng toán học và quy ước nhất quán | Tập tên lớn, dễ bị nhập nhằng khi code tiến hóa |

Nên tránh static import `*` tràn lan trong ứng dụng lớn. Nhưng đây là **quy ước về khả năng đọc và bảo trì**, không phải cấm đoán của ngôn ngữ. Static import tường minh cũng không loại bỏ hoàn toàn xung đột khi có khai báo mới cùng tên.

## 10. Tình huống Java hiện đại: kiểm thử và kiểm tra đầu vào

### 10.1. Kiểm tra đối số bằng `Objects.requireNonNull`

~~~java
import static java.util.Objects.requireNonNull;

public final class AccountId {
    private final String value;

    public AccountId(String value) {
        this.value = requireNonNull(value, "value must not be null");
    }

    public String value() {
        return value;
    }
}
~~~

Trong class nhỏ chỉ sử dụng một phép kiểm tra, cả `Objects.requireNonNull(...)` và `requireNonNull(...)` đều hợp lệ. Khi import không làm tối nghĩa chủ sở hữu, nó có thể giúp điều kiện kiểm tra nổi bật hơn.

### 10.2. Assertion trong unit test

Các thư viện kiểm thử Java hiện đại thường cung cấp phương thức `static` để viết kiểm tra, ví dụ `assertEquals`, `assertTrue`. Với **JUnit Jupiter** (thư viện bên ngoài JDK), có thể sử dụng static import:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        int result = 2 + 3;
        assertEquals(5, result);
        assertTrue(result > 0);
    }
}
~~~

Đây là ví dụ điển hình khi các tên đơn giản biểu đạt đúng một thao tác phổ biến trong file test. Nếu tự định nghĩa phương thức `assertEquals` khác nghĩa trong cùng file hoặc đưa thêm thư viện cùng tên, hãy xác minh lại việc phân giải tên.

### 10.3. Hằng từ enum trong bộ quy tắc

~~~java
import static java.time.DayOfWeek.SATURDAY;
import static java.time.DayOfWeek.SUNDAY;

import java.time.DayOfWeek;

public final class CalendarRules {
    public static boolean isWeekend(DayOfWeek day) {
        return day == SATURDAY || day == SUNDAY;
    }
}
~~~

Cách này diễn đạt ngắn gọn khi chỉ hai hằng enum được sử dụng nhiều lần. Nếu file làm việc với nhiều enum có các hằng trùng tên như `OPEN`, `CLOSED`, dùng `Status.OPEN` hoặc tên kiểu đầy đủ sẽ dễ nhận diện hơn.

## 11. Những lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| `cannot find symbol` khi gọi `max(...)` | Thiếu import, import nhầm lớp hoặc phương thức không trong phạm vi | Thêm đúng `import static java.lang.Math.max;` hoặc dùng `Math.max(...)` |
| `non-static ... cannot be referenced from a static context` hoặc import không hợp lệ | Đang cố truy cập thành viên instance như thành viên static | Dùng đối tượng thật hoặc đổi thiết kế API |
| `... has private access` | Thành viên không được phép truy cập từ vị trí hiện tại | Dùng API public đã công bố hoặc điều chỉnh thiết kế quyền truy cập trong module sở hữu |
| `reference ... is ambiguous` | Nhiều thành viên có cùng tên và đều phù hợp | Ghi tên kiểu rõ ràng; thu hẹp import và tránh dùng `*` quá rộng |
| Kết quả khác mong đợi dù code biên dịch | Biến cục bộ, trường hoặc phương thức trong lớp che tên đã import | Kiểm tra shadowing; gọi `Math.PI`, `Math.max` hoặc đổi tên |
| Dùng `import static TenKieu;` | Sai cú pháp: không chỉ ra thành viên hay `*` | `import static TenKieu.tenThanhVien;` hoặc `import static TenKieu.*;` |
| Mã khó đọc vì `of(...)`, `get(...)`, `MAX` xuất hiện khắp nơi | Tên đơn giản quá phổ biến, nguồn gốc khó đoán | Giữ tên kiểu tại chỗ sử dụng |

Cần phân biệt **lỗi biên dịch** với **lỗi thiết kế**: một static import có thể hoàn toàn hợp lệ nhưng khiến mã nghiệp vụ khó kiểm tra, đặc biệt khi người đọc phải mở danh sách import để biết `of(...)` gọi lớp nào.

## 12. Bài tập suy luận phân giải tên

Xét file Java sau. Những dòng có chú thích hỏi đáp được đặt trong một chương trình có thể biên dịch:

~~~java
import static java.lang.Math.PI;
import static java.lang.Math.max;

public final class NameResolutionPractice {
    private static final int DEFAULT = 10;

    public static void main(String[] args) {
        double PI = 3.0;
        int max = 100;

        System.out.println(PI);            // (A)
        System.out.println(Math.PI);       // (B)
        System.out.println(max);           // (C)
        System.out.println(max(4, 9));     // (D)
        System.out.println(DEFAULT);       // (E)
    }
}
~~~

**Câu hỏi:**

1. `(A)` và `(B)` in cùng giá trị không? Giải thích cơ chế shadowing.
2. Ở `(C)` và `(D)`, tại sao dùng cùng chữ `max` nhưng không nhất thiết gây xung đột?
3. `DEFAULT` được giải quyết từ đâu?
4. Nếu thêm `import static java.lang.StrictMath.*;` rồi gọi `PI` ở một phương thức **không có biến `PI` cục bộ**, điều gì có thể xảy ra với việc phân giải tên? Nếu muốn đọc chính xác `Math.PI`, nên sửa ra sao?
5. Nếu thêm một phương thức `max(int, int)` ở lớp `NameResolutionPractice`, lời gọi `max(4, 9)` đang dùng của lớp nào? Làm sao chỉ định đúng `Math.max`?

### Đáp án và giải thích

1. `(A)` in `3.0` vì `PI` là biến cục bộ; `(B)` in giá trị `Math.PI` có độ chính xác cao hơn. Static import không thay đổi phạm vi biến cục bộ.
2. `(C)` in `100` vì `max` ở đây là tên biến trong biểu thức; `(D)` in `9` vì `max(...)` là cú pháp gọi phương thức. Compiler phân biệt tên biến và tên phương thức theo ngữ cảnh.
3. `(E)` in `10`, là trường `static final DEFAULT` của chính lớp.
4. Trong file này đã có single-static-import `Math.PI`, nên khi thêm `import static java.lang.StrictMath.*;`, tên `PI` không bị chuyển sang `StrictMath` chỉ vì thứ tự import. Single-static-import của trường `Math.PI` che import theo nhu cầu cùng tên. Nếu chỉ có hai import theo nhu cầu và không có tên gần hơn, `PI` trở nên nhập nhằng. Viết `Math.PI` luôn minh bạch.
5. Nếu khai báo phương thức `max(int, int)` trong cùng lớp, lời gọi không đủ điều kiện sẽ gắn với phương thức của lớp theo cơ chế phân giải tên; để chỉ định thư viện, viết `Math.max(4, 9)`.

## 13. Checklist khi review static import

Trước khi giữ một static import trong source Java:

1. **Nguồn gốc rõ ràng:** Người đọc có đoán được tên sở hữu của `max`, `requireNonNull` hay `assertEquals` hay không?
2. **Quyền truy cập hợp lệ:** Thành viên thật sự `static` và được phép truy cập theo package/module hay không?
3. **Không che tên quan trọng:** Có biến cục bộ, tham số, trường, phương thức hoặc kiểu khác mang cùng tên không?
4. **Không tạo xung đột:** Có nhiều static import hoặc wildcard import làm một tên nhập nhằng không?
5. **Dễ bảo trì:** Nếu sau này thêm overload hoặc thư viện mới cùng tên, việc dùng tên đơn giản có còn dễ hiểu không?
6. **Đáng sử dụng:** Lợi ích giảm lặp tên kiểu có lớn hơn việc mất ngữ cảnh không?

Static import là tính năng **rút gọn tên ở mức mã nguồn**, không ảnh hưởng đến bản chất `static` hay quyền truy cập. Đặt tên đơn giản đúng chỗ sẽ khiến công thức, các phép kiểm tra và mã kiểm thử dễ đọc hơn. Khi phạm vi có khả năng xung đột hoặc ý nghĩa phương thức không hiển nhiên, giữ `TenKieu.tenThanhVien` là lựa chọn rõ ràng và ổn định đối với Java hiện đại.
