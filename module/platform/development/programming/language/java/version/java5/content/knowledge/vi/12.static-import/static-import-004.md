# Phân biệt static import với import kiểu trong Java

## 1. Đặt vấn đề: import kiểu và import thành viên là hai việc khác nhau

Trong Java, một kiểu như `java.util.List` và một thành viên static như phương thức `java.util.List.of(...)` có quan hệ với nhau nhưng **không phải cùng loại tên**. Nếu phải viết tên đầy đủ ở mọi nơi, chương trình dễ dài dòng:

```java
public final class ImportExample {
    public static void main(String[] args) {
        java.util.List<String> names =
                java.util.List.of("An", "Binh", "Chi");

        double area = java.lang.Math.PI * 2 * 2;
        System.out.println(names);
        System.out.println(area);
    }
}
```

Java cung cấp hai nhóm khai báo để dùng **tên ngắn** trong một tệp nguồn:

- **Import kiểu (type import):** đưa tên của một kiểu vào phạm vi tra cứu theo tên ngắn, ví dụ `import java.util.List;` để viết `List`.
- **Static import:** cho phép tham chiếu trực tiếp đến những **thành viên static có thể truy cập** của một kiểu, ví dụ `import static java.lang.Math.PI;` để viết `PI`.

Cả hai đều là cơ chế của **mã nguồn tại thời điểm biên dịch**. Chúng không tạo đối tượng, không gọi phương thức, không thay đổi thành viên `static` thành thành viên instance và không tự cấp thêm quyền truy cập.

Static import ra đời từ Java 5. Bài học này tập trung vào cơ chế vẫn có giá trị trong Java hiện đại, sử dụng ví dụ với Java SE và phân biệt rõ khi ví dụ dùng thêm API xuất hiện sau Java 5.

## 2. Cú pháp: nhìn vị trí của từ khóa static

Có bốn hình thức import thông dụng:

```java
// 1. Import một kiểu
import java.util.List;

// 2. Import các kiểu trong một package
import java.util.*;

// 3. Import thành viên static theo tên
import static java.lang.Math.PI;

// 4. Import các thành viên static từ một kiểu
import static java.lang.Math.*;
```

Sự khác biệt nằm ở **đối tượng được tra cứu**:

| Hình thức | Cú pháp | Tên nào được dùng ngắn? | Ví dụ sử dụng |
|---|---|---|---|
| Import kiểu tường minh | `import java.util.List;` | `List` | `List<String> names;` |
| Import kiểu theo yêu cầu | `import java.util.*;` | Các kiểu truy cập được trong `java.util` khi cần | `List<String> names;` |
| Static import tường minh | `import static java.lang.Math.PI;` | `PI` | `double r = PI * 2;` |
| Static import theo yêu cầu | `import static java.lang.Math.*;` | Các thành viên static truy cập được của `Math` khi cần | `max(1, 2)`, `PI` |

Dấu `*` trong hai hình thức cuối **không có nghĩa giống nhau**:

- `import java.util.*;` lấy các **tên kiểu** từ package `java.util`.
- `import static java.lang.Math.*;` lấy các **tên thành viên static** từ kiểu `Math`.

Dấu `*` không tự động nhập các package con, không nhập mọi class trên classpath và không buộc chương trình sử dụng mọi tên được liệt kê theo cách đọc thông thường.

Vị trí khai báo import trong một compilation unit:

```java
package example;

// Các import nằm ở đây, sau package và trước khai báo kiểu.
import java.util.List;
import static java.lang.Math.max;

public class Example {
    List<Integer> values = List.of(max(2, 5), 7);
}
```

Mỗi tệp nguồn sử dụng các import của chính nó; import ở tệp A không tự áp dụng cho tệp B, dù hai tệp ở cùng package.

## 3. Import kiểu: rút ngắn tên class, interface và các kiểu khác

`import java.util.List;` giúp compiler nhận diện tên kiểu `List` khi gặp nó ở vị trí phù hợp:

```java
import java.util.List;

public class TypeImportDemo {
    public static void main(String[] args) {
        List<String> languages = List.of("Java", "Kotlin");
        System.out.println(languages.size());
    }
}
```

Trong ví dụ, hai vị trí có ý nghĩa khác nhau:

- `List<String>` là tên kiểu, được viết ngắn nhờ **type import**.
- `List.of(...)` là một lời gọi phương thức static **qua tên kiểu**; type import **không đưa riêng tên `of`** vào phạm vi.

Nếu chưa khai báo static import, lời gọi sau không tự động có nghĩa chỉ vì đã import `List`:

```java
import java.util.List;

public class IncorrectCall {
    public static void main(String[] args) {
        // KHÔNG BIÊN DỊCH chỉ nhờ import List:
        // List<String> names = of("Java", "Kotlin");

        List<String> names = List.of("Java", "Kotlin");
        System.out.println(names);
    }
}
```

Kiểu có thể được nhập bằng type import là class, interface, enum, annotation type, hoặc kiểu thành viên lồng nhau đáp ứng điều kiện truy cập. Import kiểu không giới hạn ở class cụ thể.

Ví dụ với kiểu lồng nhau `Map.Entry`:

```java
import java.util.Map;
import java.util.Map.Entry;

public class EntryTypeDemo {
    public static void main(String[] args) {
        Entry<String, Integer> item = Map.entry("items", 3);
        System.out.println(item.getKey());
    }
}
```

`Entry` là một **kiểu thành viên** bên trong `Map`. `import java.util.Map.Entry;` rút ngắn tên kiểu `Entry`; điều đó khác với việc static import phương thức `Map.entry` (chữ thường) bên dưới.

> **Lưu ý về phiên bản:** `List.of(...)` và `Map.entry(...)` được thêm từ Java 9. Chúng được dùng vì phổ biến trong Java hiện đại. Cơ chế type import và static import đã có từ Java 5 và vẫn tuân theo cùng nguyên lý.

## 4. Static import: rút ngắn tên thành viên static

Khai báo `import static java.lang.Math.PI;` cho phép sử dụng tên hằng số `PI` mà không phải đặt `Math.` phía trước:

```java
import static java.lang.Math.PI;
import static java.lang.Math.sqrt;

public class Geometry {
    public static double circleArea(double radius) {
        return PI * radius * radius;
    }

    public static double distance(double x, double y) {
        return sqrt(x * x + y * y);
    }
}
```

Cũng có thể import một nhóm **phương thức static cùng tên**. Ví dụ `Math.max` có các overload nhận `int`, `long`, `float` và `double`:

```java
import static java.lang.Math.max;

public class MaxExample {
    public static void main(String[] args) {
        int highestId = max(12, 18);
        double highestRate = max(0.25, 0.75);

        System.out.println(highestId);   // 18
        System.out.println(highestRate); // 0.75
    }
}
```

Compiler vẫn chọn overload theo kiểu đối số như khi gọi `Math.max(...)`. Static import **không đổi cách gọi hay thuật toán của phương thức**; nó chỉ tạo thêm cách dùng tên ngắn.

Một ví dụ thiết thực khác là `Objects.requireNonNull`:

```java
import static java.util.Objects.requireNonNull;

public final class UserId {
    private final String value;

    public UserId(String value) {
        this.value = requireNonNull(value, "value");
    }

    public String value() {
        return value;
    }
}
```

Ở đây `requireNonNull(...)` vẫn là lời gọi phương thức static của `java.util.Objects`, dù không thấy `Objects.` trong thân constructor.

### 4.1. Static import dùng được với những gì?

Phạm vi static import không chỉ có phương thức:

| Thành viên của một kiểu | Static import được không? | Ví dụ |
|---|---|---|
| Trường `static` có thể truy cập | Có | `Math.PI`, `Integer.MAX_VALUE` |
| Phương thức `static` có thể truy cập | Có | `Math.max(...)`, `Objects.requireNonNull(...)` |
| Hằng số của enum | Có | `DayOfWeek.MONDAY` |
| Kiểu thành viên `static` có thể truy cập | Có | `Map.Entry` |
| Phương thức instance | Không | `String.substring(...)` |
| Trường instance | Không | Trường riêng của từng đối tượng |
| Thành viên `private` của một kiểu không được phép truy cập | Không | Static import không thay đổi quyền truy cập |

Một ví dụ với hằng số enum:

```java
import java.time.DayOfWeek;
import static java.time.DayOfWeek.MONDAY;
import static java.time.DayOfWeek.FRIDAY;

public final class WorkingDay {
    static boolean isBoundaryDay(DayOfWeek day) {
        return day == MONDAY || day == FRIDAY;
    }
}
```

`DayOfWeek` được type import để viết tên kiểu; `MONDAY` và `FRIDAY` được static import để viết tên các **giá trị**. Cả hai loại import có thể xuất hiện trong cùng tệp.

**Điểm dễ bỏ sót:** kiểu thành viên static cũng là một static member theo ngữ nghĩa của Java. Chẳng hạn `Map.Entry` là một interface lồng nhau, ngầm định static. Về ngôn ngữ, có thể import kiểu thành viên như `import java.util.Map.Entry;` và cũng có hình thức `import static java.util.Map.Entry;`. Trong code thông thường, **type import thường dễ hiểu hơn nếu mục tiêu chỉ là dùng tên kiểu**.

## 5. Đặt hai kiểu import cạnh nhau trong một ví dụ hoàn chỉnh

Hãy so sánh hai cách viết cùng một chương trình.

**Cách A: Giữ tên lớp trước thành viên static**

```java
import java.util.List;

public class ExplicitNames {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        int maximum = Math.max(names.size(), 5);

        System.out.println(maximum); // 5
    }
}
```

`List` là kiểu được import. `List.of` và `Math.max` giữ rõ lớp chứa phương thức; `Math` thuộc `java.lang` nên có thể dùng tên ngắn mà không cần import kiểu tường minh.

**Cách B: Dùng thêm static import**

```java
import java.util.List;
import static java.lang.Math.max;
import static java.util.List.of;

public class ShortNames {
    public static void main(String[] args) {
        List<String> names = of("Lan", "Minh");
        int maximum = max(names.size(), 5);

        System.out.println(maximum); // 5
    }
}
```

Hai cách có cùng hành vi:

| Biểu thức | Import hỗ trợ | Ý nghĩa |
|---|---|---|
| `List<String>` | `import java.util.List;` | Tham chiếu đến kiểu `List` |
| `List.of(...)` | Type import của `List`, hoặc tên đầy đủ | Gọi thành viên static qua tên lớp |
| `of(...)` | `import static java.util.List.of;` | Gọi trực tiếp tên phương thức static |
| `Math.max(...)` | Tên `Math` khả dụng từ `java.lang` | Gọi static method có tên lớp |
| `max(...)` | `import static java.lang.Math.max;` | Gọi trực tiếp tên static method |

Không có “kiểu mới” và “phương thức mới” được tạo ra khi thêm static import. Compiler vẫn xác định đúng thành viên được khai báo trong lớp hoặc interface gốc.

Với `List.of`, cách viết `List.of(...)` thường có lợi cho khả năng đọc mã, nhất là khi dự án còn dùng `Set.of(...)` và `Map.of(...)`. Việc có thể static import **không có nghĩa lúc nào cũng nên làm vậy**.

## 6. Phân biệt bốn câu viết gần giống nhau

Xét các dòng sau:

```java
import java.lang.Math;
import static java.lang.Math.PI;
import static java.lang.Math.max;
import static java.lang.Math.*;
```

Từng dòng có ý nghĩa:

1. `import java.lang.Math;` là **import kiểu**. Nó cho phép dùng tên `Math`; thực tế thường thừa vì `java.lang` đã được tự động cung cấp cho việc tra cứu tên kiểu.
2. `import static java.lang.Math.PI;` là **static import một trường**.
3. `import static java.lang.Math.max;` là **static import các phương thức static tên `max`**.
4. `import static java.lang.Math.*;` là **static import theo yêu cầu**, bao phủ các tên thành viên static có thể truy cập của `Math`.

Các cú pháp sau **không đúng** cho ý định tương ứng:

```java
// KHÔNG BIÊN DỊCH: max là phương thức, không phải kiểu.
// import java.lang.Math.max;

// KHÔNG BIÊN DỊCH: PI là trường, không phải kiểu.
// import java.lang.Math.PI;

// KHÔNG BIÊN DỊCH: substring là phương thức instance.
// import static java.lang.String.substring;

// KHÔNG BIÊN DỊCH: cú pháp static import này không chỉ một kiểu chứa thành viên.
// import static java.util.*;

// Không có cú pháp alias import của Java theo dạng này:
// import java.util.List as MyList;
```

Đừng nhầm `import java.util.*;` với `import static java.util.*;`. Cái thứ nhất hợp lệ, vì dấu `*` gắn với tên package. Cái thứ hai không hợp lệ, vì static import cần chỉ ra **một kiểu chứa thành viên**, thay vì package.

## 7. Dấu sao không có nghĩa “nhập mọi thứ”

Hai import wildcard thường bị hiểu quá rộng:

```java
import java.util.*;
import static java.lang.Math.*;
```

Với dòng đầu:

- Có thể dùng tên kiểu `List`, `Map`, `Set` trong package `java.util` nếu không bị xung đột.
- **Không** tự đưa `Map.entry` hoặc `Collections.emptyList` thành tên phương thức trực tiếp `entry(...)`, `emptyList()`.
- **Không** tự import các kiểu trong package con, chẳng hạn `java.util.concurrent`.

Với dòng sau:

- Có thể dùng `PI`, `sqrt(...)`, `max(...)` là các thành viên static phù hợp của `Math`.
- **Không** đưa các phương thức instance của lớp khác vào phạm vi.
- **Không** có nghĩa mọi giá trị trong `java.lang` đều được import.

Để thấy sự khác nhau:

```java
import java.util.*; // Type import theo yêu cầu

public class WildcardExample {
    public static void main(String[] args) {
        List<String> names = Collections.emptyList();

        // KHÔNG hợp lệ nếu không có static import thích hợp:
        // List<String> missing = emptyList();
    }
}
```

Cách viết nhiều import tường minh thường giúp người đọc nhận diện nguồn gốc tên và giảm nguy cơ trùng tên. Đối với các hằng số hoặc phương thức sử dụng dày đặc trong một miền toán học, static import theo yêu cầu vẫn có thể hữu ích nếu tập tên rõ ràng.

## 8. Khi nhiều tên trùng nhau: quy tắc phân giải và tính dễ đọc

Import làm giảm ký tự cần gõ, nhưng **tên ngắn có thể đụng nhau**. Ví dụ:

```java
import static java.lang.Math.*;
import static java.lang.StrictMath.*;

public class AmbiguousMath {
    public static void main(String[] args) {
        // KHÔNG BIÊN DỊCH: max(int, int) có từ hai nguồn static import.
        // System.out.println(max(2, 4));

        System.out.println(Math.max(2, 4)); // Rõ ràng: 4
    }
}
```

Nếu hai tên được đưa vào cùng phạm vi và compiler không thể chọn một khai báo áp dụng duy nhất, chương trình sẽ phát sinh lỗi mơ hồ. Việc dùng **tên lớp kèm thành viên** như `Math.max` giải quyết ngay sự mơ hồ đó.

Cũng cần phân biệt trùng tên với **che khuất tên**. Ví dụ biến cục bộ có cùng tên một trường static được import:

```java
import static java.lang.Math.PI;

public class ShadowingExample {
    public static void main(String[] args) {
        double PI = 3.0; // Biến cục bộ che khuất tên PI được import.

        System.out.println(PI);      // 3.0
        System.out.println(Math.PI); // Giá trị hằng số toán học.
    }
}
```

Static import không “khóa” tên đó cho nguồn import. Khai báo trong lớp, phương thức hoặc phạm vi gần hơn có thể ảnh hưởng tới cách compiler phân giải tên.

Trong một dự án lớn, nếu gặp tên ngắn như `of`, `create`, `get`, `from` mà không biết nó thuộc lớp nào, thường **không nên static import phương thức**. Việc giữ tên lớp giúp người đọc hiểu ý nghĩa API mà không phải tra cứu phần import.

### 8.1. Với type import cũng có thể trùng tên

Giả sử hai API chuẩn có kiểu cùng tên `Provider`:

```java
// Hai kiểu khác nhau:
// java.security.Provider
// java.util.ServiceLoader.Provider
```

Java không hỗ trợ đặt bí danh bằng `as` trong import. Có thể import một kiểu và dùng tên đầy đủ cho kiểu còn lại:

```java
import java.security.Provider;

public class ProviderTypes {
    Provider securityProvider;
    java.util.ServiceLoader.Provider<?> serviceProvider;
}
```

Hai kiểu `Provider` này phục vụ những mục đích khác nhau: nhà cung cấp bảo mật và nhà cung cấp dịch vụ của `ServiceLoader`. Khi chỉ import một kiểu, ta vẫn có thể viết tên đầy đủ của kiểu còn lại. `ServiceLoader.Provider` là API có từ Java 9, còn quy tắc phân giải tên kiểu áp dụng từ trước và vẫn giữ nguyên.

## 9. Import kiểu cũng không cho phép gọi phương thức instance tùy ý

Cả type import lẫn static import đều không làm biến mất yêu cầu **có đối tượng** khi gọi phương thức instance:

```java
import java.util.ArrayList;

public class InstanceDemo {
    public static void main(String[] args) {
        ArrayList<String> items = new ArrayList<>();
        items.add("Java");               // add(...) là phương thức instance.
        System.out.println(items.size());
    }
}
```

Đoạn trên hoạt động vì `items` là đối tượng, không phải vì `import java.util.ArrayList;` đã import `add`.

Ví dụ cố ý sai:

```java
// KHÔNG BIÊN DỊCH:
// import static java.util.ArrayList.add;
```

`add` của `ArrayList` không phải phương thức static có thể import theo cách đó. Phải gọi nó qua một đối tượng `items` hoặc giá trị trả về của một biểu thức tạo đối tượng phù hợp.

**Quy tắc ghi nhớ:** import kiểu giải quyết cách **viết tên kiểu**; static import giải quyết cách **viết tên thành viên static**; phương thức instance luôn gắn với một đối tượng nhận lời gọi.

## 10. Static import không thay đổi khả năng truy cập

Chỉ các thành viên đáp ứng điều kiện truy cập từ nơi viết import mới có thể được sử dụng. Static import không làm một trường `private` thành `public`.

```java
package api;

public final class FeatureFlags {
    private static final boolean INTERNAL_ONLY = true;
    public static final boolean READ_ONLY = false;

    private FeatureFlags() {
    }
}
```

Trong một tệp nguồn khác, nếu có quyền truy cập kiểu `FeatureFlags`:

```java
import static api.FeatureFlags.READ_ONLY; // Hợp lệ.

// KHÔNG BIÊN DỊCH: thành viên private không thể import từ bên ngoài.
// import static api.FeatureFlags.INTERNAL_ONLY;
```

Tương tự, type import một kiểu cũng không phá các quy tắc `public`, truy cập theo package, module hoặc khả năng nhìn thấy kiểu. Khi một kiểu hoặc thành viên không được phép truy cập, việc thêm `import` không giải quyết lỗi thiết kế quyền truy cập đó.

Trong các dự án dùng Java Platform Module System, khả năng nhìn thấy package được xuất ra (exports) và yêu cầu module cũng là điều kiện độc lập với cú pháp import. Module system có từ Java 9; không cần dùng nó để hiểu nguyên tắc static import.

## 11. Static import trong code hiện đại: chọn có chủ đích

### 11.1. Hợp lý khi tên ngắn rất rõ nguồn gốc

Với mã toán học hoặc các phép kiểm tra được dùng liên tục, static import có thể giúp biểu thức gọn hơn:

```java
import static java.lang.Math.cos;
import static java.lang.Math.sin;

public final class PolarCoordinates {
    static double x(double radius, double angleRadians) {
        return radius * cos(angleRadians);
    }

    static double y(double radius, double angleRadians) {
        return radius * sin(angleRadians);
    }
}
```

Các tên `sin` và `cos` có ý nghĩa toán học quen thuộc, nên người đọc dễ nhận ra.

### 11.2. Cẩn thận với factory method tên chung

Java hiện đại có nhiều phương thức static tên `of`:

```java
import java.util.List;
import java.util.Set;
import java.util.Map;

public class FactoryMethods {
    public static void main(String[] args) {
        List<String> names = List.of("java", "kotlin");
        Set<String> tags = Set.of("stable", "fast");
        Map<String, Integer> weights = Map.of("high", 10);

        System.out.println(names);
        System.out.println(tags);
        System.out.println(weights);
    }
}
```

Đây là tình huống **giữ rõ `List.of`, `Set.of` và `Map.of` thường dễ hiểu hơn** so với static import nhiều phương thức cùng tên `of`, vốn dễ gây mơ hồ và khó nhận biết kiểu collection được tạo.

### 11.3. Khi muốn tạo nhiều entry của map

Một trường hợp có thể cân nhắc static import là `Map.entry(...)`, vì tên `entry` thường vẫn đủ ý nghĩa khi nằm trong ngữ cảnh tạo map:

```java
import java.util.Map;
import static java.util.Map.entry;

public class Configuration {
    static final Map<String, String> VALUES = Map.ofEntries(
            entry("mode", "safe"),
            entry("region", "apac")
    );
}
```

`Map.entry` và `Map.ofEntries` xuất hiện từ Java 9. Ví dụ minh họa lựa chọn cú pháp hiện đại; cơ chế static import vẫn là tính năng được giới thiệu từ Java 5.

## 12. Khi cần biết nguồn gốc của tên: đọc import theo từng bước

Khi đọc một file Java có tên ngắn `requireNonNull`, `MAX_VALUE` hoặc `Entry`, hãy phân tích theo thứ tự:

1. **Nhìn vị trí sử dụng tên:** nếu đang khai báo biến, generic hoặc cast, đó thường là tên kiểu; nếu có dấu ngoặc gọi `(...)`, đó thường là phương thức; nếu là biểu thức giá trị, có thể là trường hoặc hằng số.
2. **Kiểm tra khai báo trong phạm vi gần:** phương thức, biến cục bộ, field, kiểu lồng nhau hoặc thành viên kế thừa có thể cung cấp tên mà không cần import.
3. **Kiểm tra type import:** dạng `import package.Type;` hoặc `import package.*;`.
4. **Kiểm tra static import:** dạng `import static Type.member;` hoặc `import static Type.*;`.
5. **Nếu còn mơ hồ:** dùng tên đầy đủ hoặc thêm phần xác định như `Math.max` và giảm import gây xung đột.

Ví dụ:

```java
import java.util.Map.Entry;
import static java.lang.Integer.MAX_VALUE;

public class NameLookup {
    Entry<String, Integer> first;
    int maximumAllowed = MAX_VALUE;
}
```

`Entry` được nhận diện từ **type import**; `MAX_VALUE` từ **static import**. Chúng đều được viết ngắn, nhưng compiler xử lý trong những ngữ cảnh tên khác nhau.

## 13. Bài tập thực hành

**Tình huống:** Bạn đang viết một thành phần tính toán điểm cho hệ thống học tập Java. Thành phần dùng kiểu `List<Integer>`, các phép toán của `Math` và kiểm tra đối số bằng `Objects.requireNonNull`.

1. Viết phương thức `int highest(List<Integer> values)`. Import kiểu `List` bằng `import java.util.List;` và static import `requireNonNull`. Xác định chính sách khi danh sách rỗng hoặc có phần tử null.
2. Viết hai phiên bản phương thức tính khoảng cách: một phiên bản dùng `Math.sqrt` và phiên bản khác dùng `sqrt` với `import static java.lang.Math.sqrt;`. So sánh kết quả và độ dễ đọc.
3. Tạo ví dụ dùng `import java.util.Map.Entry;` để khai báo `Entry<String, Integer>`. Giải thích vì sao đây là type import, dù `Entry` là một kiểu thành viên static.
4. Dùng static import hai hằng số enum `MONDAY` và `FRIDAY` của `DayOfWeek`. Viết phương thức kiểm tra một ngày có nằm ở đầu hoặc cuối tuần làm việc hay không.
5. Tạm viết hai static import theo yêu cầu từ `Math` và `StrictMath`, rồi gọi `max(1, 2)`. Quan sát và giải thích sự mơ hồ; sửa bằng `Math.max(1, 2)`.
6. Nêu lý do `import java.util.List;` không tự cho phép gọi `of("A", "B")`; sửa bằng cách giữ `List.of(...)` hoặc thêm static import tường minh.

**Tự kiểm tra kết quả:**

- Bạn phân biệt được **tên kiểu** (`List`, `Entry`) với **tên thành viên static** (`PI`, `max`, `requireNonNull`).
- Bạn chỉ ra được dạng cú pháp có và không có từ khóa `static`.
- Bạn biết dấu `*` trong type import và static import hướng đến **hai loại nguồn tên khác nhau**.
- Bạn không kỳ vọng import làm thay đổi access modifier hoặc biến phương thức instance thành static.
- Bạn giải quyết được trùng tên bằng cách dùng tên lớp rõ ràng và lựa chọn import ít gây nhầm lẫn.

## 14. Tóm lược

`import package.Type;` hoặc `import package.*;` dùng để tham chiếu **kiểu** bằng tên ngắn; `import static Type.member;` hoặc `import static Type.*;` dùng để tham chiếu **thành viên static** bằng tên ngắn. Static import còn có thể nhập tên kiểu thành viên static, nhưng trong thực tế nên ưu tiên type import cho mục đích khai báo kiểu và static import cho những hằng số hoặc hàm tiện ích có tên đủ rõ.

Cả hai cơ chế đều được compiler giải quyết tại thời điểm biên dịch. Chúng không thêm khả năng runtime và không vượt qua kiểm tra quyền truy cập. Khi import khiến nguồn gốc một tên trở nên khó hiểu, hãy giữ tên lớp như `List.of`, `Math.max` hoặc `Objects.requireNonNull`.

### Tài liệu chuẩn

- [Java Language Specification, mục 7.5 — Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5)
- [Java Language Specification, mục 7.5.1 — Single-Type-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.1)
- [Java Language Specification, mục 7.5.2 — Type-Import-on-Demand Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.2)
- [Java Language Specification, mục 7.5.3 — Single-Static-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.3)
- [Java Language Specification, mục 7.5.4 — Static-Import-on-Demand Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.4)
