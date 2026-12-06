# So sánh `==`, `equals()` và `identityHashCode()` ở góc nhìn runtime

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt phép so sánh giá trị của primitive với phép so sánh identity của reference bằng `==`.
- Giải thích `equals()` được dispatch như thế nào và vì sao ngữ nghĩa equality phụ thuộc implementation của class.
- Trình bày hợp đồng giữa `equals()` và `hashCode()` khi object được dùng trong `HashMap`, `HashSet` và các collection dựa trên hash.
- Giải thích `System.identityHashCode()` khác `hashCode()` như thế nào, kể cả khi class override `hashCode()`.
- Hiểu identity hash code không phải địa chỉ bộ nhớ và không bảo đảm duy nhất.
- Nhận diện ảnh hưởng của String interning, boxing, array, record và object mutable lên kết quả so sánh.
- Chọn đúng phép so sánh hoặc collection theo yêu cầu: so sánh identity hay so sánh nội dung/giá trị.

## 1. Một object có identity và có thể có equality

Trong JVM, mỗi object có một **identity**: nó là một thực thể cụ thể được tạo ra trong runtime. Hai reference có thể cùng trỏ đến một object, hoặc trỏ đến hai object khác nhau dù nội dung của chúng giống nhau.

Ngoài identity, class có thể định nghĩa một khái niệm **equality**: hai object được xem là tương đương theo dữ liệu hoặc quy tắc nghiệp vụ. Ví dụ, hai `String` có cùng dãy ký tự được xem là bằng nhau theo `String.equals()`, dù chúng có thể là hai object riêng biệt.

Ba công cụ có vai trò khác nhau:

- `==` với reference kiểm tra hai reference có trỏ đến cùng một object hay cả hai cùng là `null` hay không.
- `equals()` kiểm tra equality theo hợp đồng mà class định nghĩa. Implementation mặc định của `Object.equals()` dùng identity, nhưng nhiều class override để so sánh giá trị.
- `System.identityHashCode()` trả về identity-based hash code của object, bất kể class có override `hashCode()` hay không.

```mermaid
flowchart TD
    A[Hai reference a va b] --> B{Dung == ?}
    B -->|Cung object hoac cung null| C[Identity bang nhau]
    B -->|Khac object| D[Identity khac nhau]
    C --> E[equals co the true theo identity hoac contract]
    D --> F[equals van co the true neu class so sanh gia tri]
    A --> G[identityHashCode]
    G --> H[Hash dua tren identity, khong phai dia chi va khong duy nhat]
```

Không nên dùng identity hash code để thay cho `==`. Hash code có thể trùng giữa hai object khác nhau; phép kiểm tra identity chính xác là `==`.

## 2. `==`: giá trị primitive và identity của reference

### 2.1. Với primitive, `==` so sánh giá trị

Khi hai toán hạng là primitive, `==` so sánh giá trị sau các quy tắc chuyển kiểu số của Java:

```java
int left = 10;
int right = 10;

System.out.println(left == right); // true
```

Hai biến không phải object và không có identity object để so sánh. JVM thực hiện phép so sánh trên giá trị primitive.

Với các kiểu số khác nhau, Java có thể thực hiện binary numeric promotion trước khi so sánh:

```java
int count = 5;
long total = 5L;

System.out.println(count == total); // true
```

Với `boolean`, phép so sánh chỉ áp dụng giữa hai giá trị boolean. Với `char`, giá trị được xử lý như kiểu số nguyên không dấu 16-bit trong các phép toán phù hợp.

### 2.2. Với reference, `==` so sánh identity

Khi hai toán hạng là reference, `==` trả về `true` nếu cả hai cùng tham chiếu đến một object hoặc cả hai đều là `null`:

```java
String first = new String("JVM");
String second = new String("JVM");
String alias = first;

System.out.println(first == second); // false
System.out.println(first == alias);  // true
System.out.println(first == null);   // false
System.out.println(null == null);    // true
```

`first` và `second` có nội dung giống nhau nhưng là hai object riêng. `alias` chỉ là một reference khác cùng trỏ đến object mà `first` trỏ tới.

Điều này không phụ thuộc object có override `equals()` hoặc `hashCode()` hay không. `==` trên reference luôn kiểm tra identity.

### 2.3. `==` không gọi `equals()`

Phép `==` là toán tử ngôn ngữ Java, không phải lời gọi method. JVM có instruction so sánh reference như `if_acmpeq` và `if_acmpne` trong bytecode; compiler có thể dùng các instruction tương ứng để điều khiển nhánh.

`equals()` là lời gọi method thông thường. Khi thực hiện `a.equals(b)`, JVM dispatch method theo kiểu runtime của receiver, trừ khi method được gọi có quy tắc đặc biệt như static/final/private. Vì vậy, hai phép so sánh có thể cho kết quả khác nhau.

## 3. `equals()`: equality do class định nghĩa

### 3.1. Implementation mặc định của `Object.equals()`

Nếu class không override `equals()`, nó kế thừa implementation từ `java.lang.Object`. Implementation mặc định chỉ trả về `true` khi `this` và đối số là cùng object, tương đương identity comparison.

```java
class Ticket {
    final String code;

    Ticket(String code) {
        this.code = code;
    }
}

Ticket one = new Ticket("T-100");
Ticket two = new Ticket("T-100");

System.out.println(one == two);      // false
System.out.println(one.equals(two)); // false: chua override equals
```

Hai ticket có cùng `code` nhưng vẫn không bằng nhau theo implementation hiện tại, vì class chưa định nghĩa equality theo `code`.

### 3.2. Override `equals()` để so sánh giá trị

Nếu hai ticket có cùng mã được xem là cùng giá trị nghiệp vụ, class có thể override `equals()`:

```java
import java.util.Objects;

final class Ticket {
    private final String code;

    Ticket(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Ticket ticket)) {
            return false;
        }
        return Objects.equals(code, ticket.code);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}
```

Giờ đây:

```java
Ticket one = new Ticket("T-100");
Ticket two = new Ticket("T-100");

System.out.println(one == two);      // false
System.out.println(one.equals(two)); // true
```

`==` vẫn cho biết hai object khác nhau. `equals()` cho biết chúng tương đương theo quy tắc của `Ticket`.

### 3.3. `equals()` là dynamic dispatch

Khi gọi `left.equals(right)`, method được chọn dựa trên class thực tế của `left`, không phải class thực tế của `right`. Điều này có ý nghĩa khi class tham gia kế thừa.

Một implementation equality không đối xứng có thể vi phạm hợp đồng:

```java
class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof Point p)) return false;
        return x == p.x && y == p.y;
    }
}

class ColoredPoint extends Point {
    final String color;

    ColoredPoint(int x, int y, String color) {
        super(x, y);
        this.color = color;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof ColoredPoint p)) return false;
        return super.equals(p) && color.equals(p.color);
    }
}
```

Với một `Point(1, 2)` và `ColoredPoint(1, 2, "red")`, có thể xảy ra `point.equals(coloredPoint) == true` nhưng `coloredPoint.equals(point) == false`. Đây là vi phạm symmetry. Nó có thể làm collection dựa trên equality hoạt động khó dự đoán.

Khi thiết kế equality trong hierarchy, hãy chọn semantics rõ ràng: dùng class final/value type để equality đóng, dùng `getClass()` nếu hai object phải cùng class cụ thể, hoặc thiết kế hierarchy equality theo một hợp đồng nhất quán. Không nên dùng `instanceof` một cách máy móc nếu subclass bổ sung trạng thái ảnh hưởng đến equality.

## 4. Hợp đồng của `equals()`

Một implementation `equals()` hợp lệ cần thỏa các tính chất:

1. **Phản xạ (reflexive):** `x.equals(x)` phải là `true` với `x` khác null.
2. **Đối xứng (symmetric):** nếu `x.equals(y)` là `true` thì `y.equals(x)` cũng phải `true`.
3. **Bắc cầu (transitive):** nếu `x.equals(y)` và `y.equals(z)` là `true`, thì `x.equals(z)` cũng phải `true`.
4. **Nhất quán (consistent):** gọi nhiều lần phải cho cùng kết quả nếu thông tin dùng trong equality không thay đổi.
5. **So sánh với null:** `x.equals(null)` phải trả về `false`.

Ví dụ implementation cơ bản theo value object:

```java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (other == null || getClass() != other.getClass()) return false;

    CustomerId that = (CustomerId) other;
    return value.equals(that.value);
}
```

Kiểm tra `this == other` là một fast path và bảo đảm trường hợp cùng identity trả về true. Kiểm tra null và kiểu trước khi cast giúp implementation an toàn.

Không có yêu cầu `equals()` phải so sánh mọi field. Nó phải so sánh đúng những thuộc tính định nghĩa equality của class. Ví dụ, hai `Money` có cùng số tiền nhưng khác currency thường không nên bằng nhau; hai entity có thể được xem là bằng nhau theo identifier thay vì toàn bộ trạng thái.

## 5. `hashCode()` và hợp đồng với `equals()`

### 5.1. Quy tắc bắt buộc

Nếu hai object bằng nhau theo `equals()`, chúng phải có cùng `hashCode()`:

```text
x.equals(y) == true  =>  x.hashCode() == y.hashCode()
```

Chiều ngược lại không bắt buộc. Hai object không bằng nhau vẫn có thể có cùng hash code. Đây gọi là hash collision.

Một hash code cần nhất quán trong cùng một lần thực thi nếu thông tin dùng trong `equals()` không thay đổi. Giá trị hash code không được bảo đảm giống nhau giữa các lần chạy JVM khác nhau.

### 5.2. Vì sao collection cần cả hash và equality?

`HashMap` và `HashSet` dùng hash code để chọn bucket hoặc vùng tìm kiếm trước, sau đó dùng equality để phân biệt key/element trong vùng đó. Hash code giúp thu hẹp tìm kiếm; nó không thay thế phép so sánh bằng.

Luồng khái niệm khi tra cứu key:

1. Tính hash từ `key.hashCode()`.
2. Chọn bucket dựa trên hash.
3. So sánh hash của các entry trong bucket.
4. Nếu hash phù hợp, dùng identity hoặc `equals()` theo logic collection để xác định key có trùng không.

Vì thế, nếu override `equals()` mà không override `hashCode()`, hai object bằng nhau có thể rơi vào bucket khác nhau và `HashMap` không tìm thấy key như mong đợi.

### 5.3. Ví dụ lỗi khi quên override `hashCode()`

```java
import java.util.HashMap;
import java.util.Map;

final class UserKey {
    final String email;

    UserKey(String email) {
        this.email = email;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof UserKey key)) return false;
        return email.equals(key.email);
    }
}

Map<UserKey, String> users = new HashMap<>();
users.put(new UserKey("a@example.com"), "Alice");

System.out.println(users.get(new UserKey("a@example.com"))); // co the null
```

`UserKey` override equality theo email nhưng vẫn kế thừa `Object.hashCode()`, vốn không biết quy tắc email này. Hai object bằng nhau có thể có hash khác nhau. Sửa bằng cách override `hashCode()` dựa trên cùng thông tin được dùng trong `equals()`.

## 6. `System.identityHashCode()` là gì?

### 6.1. Không gọi `hashCode()` đã override

`System.identityHashCode(object)` trả về hash code của object như thể implementation `Object.hashCode()` đang được dùng, kể cả khi class override `hashCode()`.

```java
final class Account {
    final String id;

    Account(String id) {
        this.id = id;
    }

    @Override
    public int hashCode() {
        return 7;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Account account && id.equals(account.id);
    }
}

Account account = new Account("A-1");

System.out.println(account.hashCode());
System.out.println(System.identityHashCode(account));
```

Dòng đầu gọi method `Account.hashCode()` và trả về `7`. Dòng sau yêu cầu identity hash code do JVM cung cấp, không gọi implementation override của `Account`.

Nếu đối số là `null`, `System.identityHashCode(null)` trả về `0`.

### 6.2. Identity hash code không phải địa chỉ object

Không được diễn giải `identityHashCode` như địa chỉ bộ nhớ của object. Garbage collector có thể di chuyển object trong heap; địa chỉ có thể thay đổi trong khi identity của object vẫn giữ nguyên. JVM không cam kết identity hash code mã hóa địa chỉ, offset heap hoặc pointer.

Trong HotSpot, identity hash có thể được tạo khi cần và lưu hoặc quản lý thông qua cấu trúc runtime liên quan đến object header/monitor tùy phiên bản, GC và cấu hình. Chi tiết lưu trữ là implementation detail; Java API chỉ cam kết hành vi hash code, không công bố cách mã hóa nội bộ.

Việc yêu cầu identity hash code có thể làm JVM phải thiết lập trạng thái hash cho object. Điều đó có thể tương tác với cách runtime quản lý object header và locking. Đây là một lý do không nên gọi `identityHashCode()` hàng loạt như một cách vô hại để định danh mọi object khi không có nhu cầu thực tế.

### 6.3. Identity hash code không duy nhất

Identity hash code là một số nguyên 32-bit. Không gian giá trị hữu hạn nên hai object khác nhau có thể nhận cùng identity hash code.

```java
Object first = new Object();
Object second = new Object();

int firstId = System.identityHashCode(first);
int secondId = System.identityHashCode(second);

// firstId == secondId khong chung minh first == second.
```

Nếu hai identity hash code bằng nhau, điều đó chỉ cho biết có collision. Muốn xác định hai reference có cùng object hay không, phải dùng `==`.

Identity hash code hữu ích để ghi log hoặc chẩn đoán khi cần một giá trị hash không bị ảnh hưởng bởi override `hashCode()`. Nó không phải ID duy nhất để lưu trong database, truyền qua mạng hoặc dùng làm khóa nghiệp vụ.

## 7. Phân biệt ba cách nhìn qua ví dụ

```java
String a = new String("runtime");
String b = new String("runtime");
String c = a;

System.out.println(a == b); // false
System.out.println(a.equals(b)); // true

System.out.println(a == c); // true
System.out.println(a.equals(c)); // true

System.out.println(System.identityHashCode(a));
System.out.println(System.identityHashCode(b));
System.out.println(System.identityHashCode(c));
```

`a` và `b` là hai object String có cùng nội dung. `c` là alias của `a`. Do đó:

| Cặp | `==` | `equals()` | Ý nghĩa |
|---|---:|---:|---|
| `a`, `b` | false | true | Hai object khác nhau nhưng bằng nhau theo nội dung |
| `a`, `c` | true | true | Hai reference cùng trỏ đến một object |
| `b`, `c` | false | true | Hai object khác nhau nhưng bằng nhau theo nội dung |

Identity hash code của `a` và `c` phải phản ánh cùng object nên có cùng identity hash code. `b` thường có giá trị khác, nhưng không có bảo đảm không collision.

## 8. String interning và so sánh String

String literal được intern theo quy tắc của Java. Các literal có cùng nội dung có thể cùng tham chiếu đến một String canonical trong string pool:

```java
String first = "JVM";
String second = "JVM";

System.out.println(first == second); // true trong truong hop literal nay
System.out.println(first.equals(second)); // true
```

Nhưng tạo String mới bằng constructor tạo object riêng:

```java
String third = new String("JVM");

System.out.println(first == third); // false
System.out.println(first.equals(third)); // true
```

`intern()` trả về tham chiếu canonical tương ứng trong string pool:

```java
String canonical = third.intern();
System.out.println(first == canonical); // true
```

Không nên dựa vào `==` để so sánh nội dung String. Việc hai biến hiện đang trỏ cùng literal có thể khiến `==` cho true, nhưng dữ liệu String đến từ input, file, network hoặc `new String()` không nhất thiết dùng chung object.

Interning cũng không có nghĩa mọi String trong ứng dụng tự động được gộp thành một object. Chỉ những String được intern hoặc được tạo theo các quy tắc liên quan mới dùng chung canonical reference.

## 9. Boxing, unboxing và bẫy `==`

### 9.1. Wrapper object là reference

`Integer`, `Long`, `Boolean` và các wrapper khác là object. Khi so sánh hai wrapper bằng `==`, Java so sánh identity, không phải giá trị số:

```java
Integer a = new Integer(1000); // constructor nay da deprecated
Integer b = new Integer(1000);

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
```

Trong code mới, không nên dùng constructor wrapper đã deprecated; ví dụ chỉ nhằm thể hiện hai object độc lập. Dùng `Integer.valueOf()` hoặc autoboxing cho code thực tế.

### 9.2. Wrapper cache làm kết quả `==` có vẻ bất ngờ

Một số wrapper factory/autoboxing dùng cache cho một phạm vi giá trị. Với `Integer`, Java bảo đảm identity cache cho một phạm vi giá trị nhỏ theo JLS; implementation có thể cache thêm giá trị khác.

```java
Integer smallA = 100;
Integer smallB = 100;

Integer largeA = 1000;
Integer largeB = 1000;

System.out.println(smallA == smallB); // true theo cache bat buoc
System.out.println(largeA == largeB); // khong nen dua vao identity
```

Kết quả với giá trị ngoài phạm vi cache không nên được dựa vào để so sánh giá trị. Dùng `equals()` hoặc unbox thành primitive khi muốn so sánh số.

### 9.3. Unboxing có thể làm `==` chuyển sang so sánh primitive

Nếu một toán hạng là primitive và toán hạng kia là wrapper, Java có thể unbox wrapper rồi so sánh giá trị:

```java
Integer wrapped = 1000;
int primitive = 1000;

System.out.println(wrapped == primitive); // true: unbox va so sanh int
```

Điều này khác với `wrapped == Integer.valueOf(1000)`, nơi cả hai toán hạng đều là reference và phép so sánh là identity.

Nếu wrapper là `null`, unboxing gây `NullPointerException`:

```java
Integer missing = null;
int value = 0;

// missing == value se nem NullPointerException do unboxing.
```

## 10. Các trường hợp equality đặc biệt

### 10.1. Array không override `equals()` theo nội dung

Array trong Java là object, nhưng array không cung cấp value-based `equals()` như `String`. Hai array có cùng phần tử vẫn không bằng nhau theo `equals()` mặc định:

```java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // false
System.out.println(java.util.Arrays.equals(first, second)); // true
```

Với array nhiều chiều hoặc array lồng nhau, dùng `Arrays.deepEquals()` nếu cần so sánh nội dung đệ quy. `Arrays.equals()` với array object so sánh phần tử bằng equality của từng phần tử.

### 10.2. `BigDecimal.equals()` và `compareTo()`

`BigDecimal` là ví dụ cho thấy equality là semantics do class định nghĩa:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));       // false
System.out.println(a.compareTo(b));   // 0
```

`equals()` xem cả giá trị và scale. `compareTo()` xem hai giá trị số có cùng độ lớn hay không. Nếu nghiệp vụ coi `2.0` và `2.00` là cùng một giá trị, hãy chọn cách chuẩn hóa hoặc dùng `compareTo() == 0` trong đúng ngữ cảnh; đừng giả định `equals()` luôn đồng nghĩa với “cùng giá trị số”.

### 10.3. Floating-point và các giá trị đặc biệt

Primitive floating-point có quy tắc so sánh riêng:

```java
double nan = Double.NaN;
System.out.println(nan == nan); // false

double positiveZero = 0.0;
double negativeZero = -0.0;
System.out.println(positiveZero == negativeZero); // true
```

`Double.equals()` có semantics khác toán tử primitive `==`: các giá trị NaN được xem là bằng nhau theo wrapper equality, trong khi `+0.0` và `-0.0` được phân biệt. Hãy chọn API phù hợp với yêu cầu số học hoặc collection.

### 10.4. Record và value-based class

Record tự sinh `equals()` và `hashCode()` dựa trên các component:

```java
record Coordinate(int x, int y) {}

Coordinate p1 = new Coordinate(3, 4);
Coordinate p2 = new Coordinate(3, 4);

System.out.println(p1 == p2);      // false: hai instance rieng
System.out.println(p1.equals(p2)); // true: component bang nhau
```

Record phù hợp với dữ liệu có equality theo component. Tuy nhiên, nếu component là array, equality của array vẫn theo semantics của array; record không tự động biến array thành deep value equality.

Một số class trong Java API được mô tả là value-based class. Với những class này, API khuyến cáo không dựa vào identity, không dùng làm monitor và không kỳ vọng `==` có ý nghĩa ổn định. Hãy đọc contract của class cụ thể; equality theo giá trị thường là cách dùng đúng.

## 11. Identity-based collection: `IdentityHashMap`

`HashMap` dùng `equals()` và `hashCode()` theo hợp đồng của key. Khi bài toán cần phân biệt từng object cụ thể, dù các object có cùng giá trị, dùng `IdentityHashMap`:

```java
import java.util.Map;

Map<Object, String> labels = new java.util.IdentityHashMap<>();

String first = new String("node");
String second = new String("node");

labels.put(first, "first object");
labels.put(second, "second object");

System.out.println(labels.size()); // 2
System.out.println(labels.get(first));
System.out.println(labels.get(second));
```

`IdentityHashMap` so sánh key bằng `==` và sử dụng identity hash code thay vì gọi `equals()`/`hashCode()` override của key. Nó vẫn xử lý collision; hai object có cùng identity hash code không bị coi là cùng key nếu reference khác nhau.

Các trường hợp sử dụng phù hợp:

- Theo dõi object graph khi cần phân biệt node theo identity.
- Lưu metadata bên ngoài object mà không phụ thuộc equality của object.
- Phát hiện chu trình khi duyệt cấu trúc object.
- Dùng trong một số framework nội bộ cần semantics identity.

Không nên thay mọi `HashMap` bằng `IdentityHashMap`. Nếu domain key được định nghĩa theo giá trị, identity collection sẽ tạo kết quả khác với mong muốn nghiệp vụ.

## 12. `identityHashCode()` và object header ở góc nhìn HotSpot

### 12.1. Object header là chi tiết runtime

Object trong HotSpot thường có header chứa thông tin runtime như trạng thái locking, identity hash code hoặc thông tin liên quan đến class/GC tùy cấu hình và phiên bản. Cách bố trí chính xác thay đổi theo kiến trúc, compressed class pointers, compact object headers, collector và các tùy chọn JVM.

Khi gọi `System.identityHashCode(obj)`, HotSpot có thể phải tạo identity hash code nếu object chưa có. Giá trị có thể được lưu trong header hoặc được quản lý qua cấu trúc runtime liên quan nếu header đang được dùng cho trạng thái khác. Đây là mô tả khái niệm; không nên viết code dựa trên bit layout hoặc giả định hash nằm cố định ở một offset.

### 12.2. Identity hash và locking

Object header cũng tham gia quản lý locking trong HotSpot. Việc tạo identity hash code có thể tương tác với các tối ưu hóa locking hoặc quá trình chuyển trạng thái monitor. Chi tiết này phụ thuộc phiên bản HotSpot và cơ chế locking đang bật.

Điều quan trọng với ứng dụng:

- Không dùng identity hash code làm khóa đồng bộ.
- Không giả định object header có một layout ổn định qua các phiên bản JDK.
- Không suy ra địa chỉ object từ hash code.
- Không dựa vào việc gọi `identityHashCode()` để ép GC giữ object ở một vị trí.

Đồng bộ hóa cần dùng monitor hoặc concurrency primitive có contract rõ ràng, chẳng hạn `synchronized`, `Lock`, semaphore hoặc atomic variable.

## 13. Chọn phép so sánh theo ý nghĩa chương trình

| Nhu cầu | Cách làm phù hợp | Lý do |
|---|---|---|
| So sánh hai số primitive | `==` | So sánh giá trị primitive |
| Kiểm tra hai reference cùng object | `a == b` | So sánh identity chính xác |
| So sánh nội dung String | `a.equals(b)` hoặc `Objects.equals(a, b)` | String định nghĩa equality theo nội dung |
| So sánh value object | Override `equals()` và `hashCode()` hoặc dùng record | Equality dựa trên thuộc tính giá trị |
| So sánh array theo nội dung | `Arrays.equals()`/`Arrays.deepEquals()` | Array không có content-based equals mặc định |
| Key collection theo giá trị | `HashMap`/`HashSet` với equals/hashCode đúng | Collection dùng equality semantics |
| Key collection theo identity | `IdentityHashMap` | Key được phân biệt bằng `==` |
| Ghi hash identity để chẩn đoán | `System.identityHashCode(obj)` | Không bị ảnh hưởng bởi override `hashCode()` |
| Cần ID duy nhất bền vững | UUID hoặc ID nghiệp vụ được quản lý riêng | Identity hash code không duy nhất và không bền qua lần chạy |

## 14. Quy trình chẩn đoán khi equality gây lỗi

Khi collection không tìm thấy key, hai object tưởng như bằng nhau nhưng `==` khác nhau, hoặc log identity gây nhầm lẫn, hãy kiểm tra theo thứ tự:

1. **Xác định mục tiêu so sánh:** cần cùng object hay cùng giá trị nghiệp vụ?
2. **Xem kiểu runtime:** in `getClass()` và kiểm tra subclass/proxy có tham gia không.
3. **Kiểm tra `==` và `equals()` riêng:** ghi kết quả từng phép so sánh; không suy luận một phép từ phép còn lại.
4. **Kiểm tra `hashCode()`:** nếu dùng hash collection, xác nhận hai object bằng nhau có cùng hash code.
5. **Kiểm tra dữ liệu mutable:** key có bị thay đổi field dùng trong equals/hashCode sau khi đưa vào map/set không?
6. **Kiểm tra null và boxing:** xem có unboxing null hoặc so sánh wrapper bằng identity ngoài ý muốn không.
7. **Kiểm tra array/record/BigDecimal:** xác định semantics equality của từng kiểu thành phần.
8. **Dùng `identityHashCode` chỉ như thông tin phụ:** không kết luận hai object cùng identity chỉ vì hash code giống nhau.
9. **Viết test hợp đồng:** kiểm tra reflexivity, symmetry, transitivity, consistency và quan hệ hashCode.

Ví dụ log có thể ghi cả ba thông tin:

```java
static void describe(String label, Object value) {
    System.out.printf(
        "%s: class=%s, identityHash=%d, hashCode=%d%n",
        label,
        value == null ? "null" : value.getClass().getName(),
        System.identityHashCode(value),
        value == null ? 0 : value.hashCode()
    );
}
```

`identityHashCode` và `hashCode` được ghi riêng để nhận biết class có override hash code hay không. Dòng log này chỉ phục vụ chẩn đoán; hai hash trùng nhau không chứng minh object trùng nhau.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `==` luôn so sánh giá trị | Với primitive là giá trị; với reference là identity |
| `equals()` luôn so sánh nội dung | `Object.equals()` mặc định so sánh identity; subclass quyết định semantics |
| `a.equals(b)` và `b.equals(a)` luôn giống nhau | Chỉ đúng nếu implementation tuân thủ symmetry |
| Nếu `equals()` true thì identity phải giống nhau | Hai object khác nhau vẫn có thể bằng nhau theo giá trị |
| Nếu hash code bằng nhau thì object bằng nhau | Hash collision là hợp lệ; cần equals hoặc `==` tùy semantics |
| `System.identityHashCode()` gọi `hashCode()` override | Nó bỏ qua override và trả identity-based hash code |
| Identity hash code là địa chỉ object | Java API không cam kết điều đó; GC có thể di chuyển object |
| Identity hash code là duy nhất | Collision có thể xảy ra; không dùng làm unique ID |
| Array.equals so sánh phần tử | Array dùng equality theo identity; dùng `Arrays.equals()` cho nội dung |
| Wrapper `==` luôn so sánh số | Hai wrapper là reference; unboxing chỉ xảy ra theo ngữ cảnh kiểu phù hợp |
| `IdentityHashMap` giống `HashMap` | Nó dùng `==` và identity hash semantics cho key |

## 16. Tự kiểm tra sau bài học

1. Hai biến reference `a` và `b` trỏ đến hai String có cùng nội dung. Kết quả của `a == b` và `a.equals(b)` khác nhau thế nào?
2. Vì sao implementation mặc định của `Object.equals()` tương đương so sánh identity?
3. Nêu năm tính chất trong hợp đồng `equals()`.
4. Vì sao override `equals()` mà không override `hashCode()` có thể làm `HashMap.get()` không tìm thấy key?
5. `System.identityHashCode(obj)` khác `obj.hashCode()` trong trường hợp class override hash code ra sao?
6. Vì sao hai object khác nhau có thể có cùng identity hash code?
7. Vì sao không được dùng identity hash code như địa chỉ object hoặc ID duy nhất?
8. Vì sao so sánh hai `Integer` bằng `==` có thể cho kết quả khác khi giá trị nằm trong cache và ngoài cache?
9. Vì sao `Arrays.equals()` cần thiết khi so sánh array theo nội dung?
10. Khi nào `IdentityHashMap` phù hợp hơn `HashMap`?

## Ghi nhớ

`==` trên primitive so sánh giá trị, còn `==` trên reference so sánh identity. `equals()` là method có thể được override để định nghĩa equality theo giá trị; implementation phải tuân thủ hợp đồng phản xạ, đối xứng, bắc cầu, nhất quán và so sánh với null. `hashCode()` phải nhất quán với `equals()` để hash collection hoạt động đúng. `System.identityHashCode()` bỏ qua `hashCode()` override và trả identity-based hash, nhưng giá trị này không phải địa chỉ object, không duy nhất và không thay thế `==`. Hãy chọn `HashMap` khi key có equality theo giá trị, `IdentityHashMap` khi key cần phân biệt theo object cụ thể, và luôn kiểm tra semantics của kiểu dữ liệu thay vì dựa vào kết quả tình cờ của interning hoặc boxing cache.
