# Tham chiếu phương thức đã gắn đối tượng và chưa gắn đối tượng

Trong Java, **method reference** (tham chiếu phương thức) là một cách biểu diễn ngắn gọn một hành vi dưới dạng giá trị của **functional interface**. Hai biểu thức `customer::isActive` và `Customer::isActive` trông gần giống nhau nhưng có ngữ nghĩa khác nhau: biểu thức thứ nhất **gắn sẵn một đối tượng nhận lời gọi** (*bound receiver*), còn biểu thức thứ hai thường **chờ nhận đối tượng đó làm tham số đầu tiên** (*unbound receiver*) nếu `isActive` là phương thức thể hiện (*instance method*).

Bài học thuộc chương **Lambda trong Java** của module **`FUNCTIONAL_PROGRAMMING`**. Ta dùng tham chiếu phương thức để luyện cách suy luận về hàm như giá trị, hàm bậc cao và hợp thành các bước xử lý. Đồng thời, cần hiểu rằng cú pháp gọn không tự biến một phương thức có trạng thái hoặc I/O thành hàm thuần: dữ liệu bất biến, tham số tường minh và kiểm soát tác dụng phụ vẫn là quyết định thiết kế của lập trình viên.

Sau bài này, bạn có thể:

- Phân biệt `object::instanceMethod`, `Type::instanceMethod` và `Type::staticMethod` qua chữ ký của functional interface.
- Chuyển đổi qua lại giữa method reference và lambda tương đương mà không nhầm tham số receiver.
- Giải thích **đối tượng nào được gắn**, **được gắn vào lúc nào**, và vì sao thay đổi trạng thái đối tượng vẫn có thể ảnh hưởng đến kết quả.
- Sử dụng method reference hợp lý trong `Stream`, `Predicate`, `Function`, `Supplier` và `BiPredicate`.
- Nhận diện lỗi thường gặp về số tham số, `null`, overload, ngoại lệ kiểm tra và tác dụng phụ.

## 1. Bắt đầu từ một phương thức thể hiện

Giả sử lớp `String` có phương thức thể hiện:

```java
int length()
```

Phương thức này không nhận đối số tường minh, nhưng luôn chạy **trên một đối tượng `String`**. Với cách gọi thông thường, đối tượng xuất hiện bên trái dấu chấm:

```java
String text = "hello";
int count = text.length(); // 5
```

Khi dùng method reference, đối tượng nhận lời gọi (*receiver*) có thể được cung cấp theo hai cách:

| Cách viết | Receiver đến từ đâu? | Kiểu functional interface phù hợp |
| --- | --- | --- |
| `text::length` | Đã biết trước: chính đối tượng `text` | `Supplier<Integer>` |
| `String::length` | Chưa biết trước: là đối số đầu tiên khi gọi hàm | `Function<String, Integer>` |

Mã chạy độc lập:

```java
import java.util.function.Function;
import java.util.function.Supplier;

public class BoundAndUnboundLength {
    public static void main(String[] args) {
        String text = "hello";

        Supplier<Integer> bound = text::length;
        Function<String, Integer> unbound = String::length;

        System.out.println(bound.get());        // 5
        System.out.println(unbound.apply("Java")); // 4
        System.out.println(unbound.apply(text));   // 5
    }
}
```

Với `bound`, cách gọi `get()` không truyền chuỗi vì `text` đã được gắn. Với `unbound`, cách gọi `apply("Java")` cung cấp chuỗi nhận lời gọi ngay tại thời điểm áp dụng.

Có thể đọc hai trường hợp như sau:

```text
Đã gắn đối tượng:
    text::length            → () -> text.length()
    bound.get()             → text.length()

Chưa gắn đối tượng:
    String::length          → (s) -> s.length()
    unbound.apply("Java")   → "Java".length()
```

Đây là **mô hình ngữ nghĩa**, không phải khẳng định trình biên dịch nhất thiết tạo ra đúng các lớp lambda ở bên phải.

## 2. Functional interface quyết định hình dạng của lời gọi

Method reference không có một kiểu cố định để sử dụng độc lập trong mọi ngữ cảnh. Java dùng **target typing**: kiểu functional interface tại vị trí gán hoặc truyền đối số quyết định chữ ký cần thích ứng và phương thức nào được chọn.

Một functional interface có đúng **một phương thức trừu tượng chức năng** (*single abstract method*, SAM). Các giao diện thông dụng gồm:

| Giao diện | Phương thức SAM | Công dụng |
| --- | --- | --- |
| `Supplier<R>` | `R get()` | Không có đối số, tạo kết quả |
| `Function<T, R>` | `R apply(T value)` | Một đầu vào, một kết quả |
| `BiFunction<T, U, R>` | `R apply(T a, U b)` | Hai đầu vào, một kết quả |
| `Predicate<T>` | `boolean test(T value)` | Kiểm tra điều kiện |
| `BiPredicate<T, U>` | `boolean test(T a, U b)` | Kiểm tra điều kiện hai đối số |
| `Consumer<T>` | `void accept(T value)` | Nhận giá trị, không trả kết quả |
| `Runnable` | `void run()` | Không nhận đối số và không trả kết quả |

Ví dụ một phương thức không có tham số tường minh như `String.length()` có thể thích ứng:

- Với `Supplier<Integer>` nếu đối tượng chuỗi đã được gắn.
- Với `Function<String, Integer>` nếu đối tượng chuỗi sẽ được truyền vào khi gọi.

Không thể gán `String::length` cho `Supplier<Integer>` vì thiếu receiver; cũng không thể gán `text::length` cho `Function<String, Integer>` vì phương thức đã gắn đối tượng và không còn nhận tham số nào.

```java
String text = "hi";

Supplier<Integer> goodBound = text::length;
Function<String, Integer> goodUnbound = String::length;

// Không biên dịch: thiếu receiver:
// Supplier<Integer> wrong1 = String::length;

// Không biên dịch: phương thức đã gắn không nhận String:
// Function<String, Integer> wrong2 = text::length;
```

Lưu ý `Integer` thay cho `int` vì `Supplier` và `Function` là giao diện generic. Java có thể **boxing** từ `int` sang `Integer`; nếu cần tránh boxing trong đường xử lý rất nóng, có các giao diện chuyên biệt như `ToIntFunction<String>` và `IntSupplier`.

## 3. Đã gắn đối tượng: `expression::instanceMethod`

Cú pháp tổng quát là:

```text
receiverExpression::methodName
```

Trong đó `receiverExpression` cho ra một đối tượng có phương thức thể hiện tương ứng. Khi xây dựng method reference, Java **đánh giá biểu thức receiver** và gắn đối tượng nhận được với tham chiếu. Việc **thực thi thân phương thức** diễn ra sau, khi SAM được gọi.

Ví dụ với phương thức có một đối số:

```java
import java.util.function.Function;

public class BoundRepeat {
    public static void main(String[] args) {
        String syllable = "ha";

        Function<Integer, String> repeatHa = syllable::repeat;

        System.out.println(repeatHa.apply(3)); // "hahaha"
        System.out.println(repeatHa.apply(1)); // "ha"
    }
}
```

`String.repeat(int)` là phương thức thể hiện nhận một `int`. Vì receiver `syllable` đã được gắn, `Function<Integer, String>` chỉ cần cung cấp số lần lặp.

So sánh với lambda tương đương về ý nghĩa gọi phương thức:

```java
String syllable = "ha";

Function<Integer, String> withLambda =
        times -> syllable.repeat(times);

Function<Integer, String> withReference =
        syllable::repeat;
```

Đối với trường hợp đơn giản này, hai giá trị có cùng hành vi trên các đối số hợp lệ. Tuy vậy, **không được suy ra mọi biểu thức method reference và lambda viết na ná nhau đều tương đương**: khác biệt về thời điểm đánh giá receiver sẽ được giải thích ở mục 6.

### Một dạng bound quen thuộc: `System.out::println`

```java
import java.util.function.Consumer;

Consumer<String> printLine = System.out::println;
printLine.accept("Xin chào");
```

`printLine` là một `Consumer<String>`; nó gắn sẵn đối tượng `PrintStream` hiện tại từ `System.out`. Khi `accept` được gọi, nó gọi `println` trên receiver đã gắn với chuỗi được truyền vào.

Đây là một **tác dụng phụ I/O**, dù cú pháp là method reference. Việc gắn receiver không biến lời gọi thành thuần. Hơn nữa, nếu `System.out` được thay bằng một stream khác sau lúc tạo tham chiếu, tham chiếu cũ vẫn sử dụng receiver đã được gắn từ trước.

## 4. Chưa gắn đối tượng: `Type::instanceMethod`

Với tham chiếu phương thức thể hiện **chưa gắn receiver**, cú pháp thường là:

```text
TypeName::instanceMethod
```

Đối số **đầu tiên** của SAM đóng vai trò receiver; những đối số còn lại được truyền đến phương thức.

Ví dụ:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

Function<String, Integer> length = String::length;
BiFunction<String, Integer, String> repeat = String::repeat;

System.out.println(length.apply("functional"));  // 10
System.out.println(repeat.apply("go", 3));         // "gogogo"
```

`String::repeat` ở đây mang ý nghĩa:

```java
BiFunction<String, Integer, String> repeatLambda =
        (receiver, times) -> receiver.repeat(times);
```

So sánh với dạng bound:

```java
String syllable = "go";

Function<Integer, String> bound = syllable::repeat;
BiFunction<String, Integer, String> unbound = String::repeat;

System.out.println(bound.apply(3));          // "gogogo"
System.out.println(unbound.apply("ha", 2));   // "haha"
```

Phần receiver nằm ở nơi tạo method reference trong trường hợp `bound`, còn trong trường hợp `unbound` nó nằm ở nơi gọi `apply`.

### Unbound có thể dùng cho phương thức có nhiều tham số

```java
import java.util.function.BiPredicate;

BiPredicate<String, String> beginsWith = String::startsWith;

System.out.println(beginsWith.test("functional", "fun")); // true
System.out.println(beginsWith.test("functional", "java")); // false
```

Ở đây `String.startsWith(String prefix)` nhận một đối số `prefix` tường minh, nên `BiPredicate<String, String>` nhận **hai** đối số: receiver và prefix.

Khi phương thức có nhiều tham số hơn, functional interface cũng phải có số đối số và kiểu thích hợp. Java không cung cấp sẵn `TriFunction` trong `java.util.function`; khi cần có thể định nghĩa một functional interface riêng.

## 5. Phân biệt tham chiếu instance và static trên tên lớp

Cú pháp `TypeName::methodName` **không tự động có nghĩa là unbound**. Nó còn có thể tham chiếu phương thức **static**, vốn không có receiver đối tượng.

```java
import java.util.function.Function;

Function<String, Integer> parseNumber = Integer::parseInt;
Function<String, Integer> textLength = String::length;

System.out.println(parseNumber.apply("42")); // 42
System.out.println(textLength.apply("42"));   // 2
```

So sánh:

| Biểu thức | Phương thức đích | Vai trò của đối số SAM |
| --- | --- | --- |
| `Integer::parseInt` | Static `Integer.parseInt(String)` | Chuỗi truyền trực tiếp cho phương thức static |
| `String::length` | Instance `String.length()` | Chuỗi là **receiver** |
| `String::repeat` | Instance `String.repeat(int)` | Đối số thứ nhất là receiver; đối số thứ hai là `times` |
| `System.out::println` | Instance `PrintStream.println(String)` | Receiver đã gắn; đối số là nội dung cần in |

Trình biên dịch chọn phương thức dựa trên **kiểu đích, danh sách tham số và quy tắc phân giải overload**. Với tên phương thức bị overload, đôi khi cần lambda viết rõ đối số hoặc functional interface cụ thể để tránh nhầm lẫn.

Ngoài hai dạng instance và static, Java còn có **constructor reference** như `ArrayList::new`. Đó là một dạng method reference khác, dùng để tạo đối tượng mới, không phải một trường hợp gắn/chưa gắn receiver thể hiện.

## 6. Thời điểm gắn receiver: khác biệt quan trọng với lambda

Một trong những chỗ dễ nhầm nhất là **thời điểm đánh giá biểu thức bên trái `::`**.

Giả sử một nhà cung cấp đối tượng có thể trả receiver khác nhau ở các lần gọi. Xem mã Java sau:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class CaptureTiming {
    static class Formatter {
        private final String prefix;

        Formatter(String prefix) {
            this.prefix = prefix;
        }

        String format() {
            return prefix + "-ok";
        }
    }

    static class Factory {
        private final AtomicInteger calls = new AtomicInteger();

        Formatter create() {
            int number = calls.incrementAndGet();
            return new Formatter("F" + number);
        }

        int callCount() {
            return calls.get();
        }
    }

    public static void main(String[] args) {
        Factory factory = new Factory();

        Supplier<String> bound = factory.create()::format;
        System.out.println(factory.callCount()); // 1

        Supplier<String> lambda = () -> factory.create().format();
        System.out.println(factory.callCount()); // vẫn 1

        System.out.println(bound.get());  // "F1-ok"
        System.out.println(bound.get());  // "F1-ok"
        System.out.println(lambda.get()); // "F2-ok"
        System.out.println(lambda.get()); // "F3-ok"
    }
}
```

Diễn giải:

- `factory.create()::format` gọi **`factory.create()` một lần ngay khi tạo tham chiếu**, rồi gắn receiver tạo được. Các lần `bound.get()` gọi `format()` trên cùng receiver.
- `() -> factory.create().format()` tạo một lambda, nhưng `factory.create()` nằm **trong thân lambda**, nên mỗi lần `get()` mới thực thi nó.
- Trong cả hai trường hợp, **`format()` không chạy khi tạo hàm**. Khác biệt nằm ở biểu thức tạo receiver.

Vì vậy, chỉ có thể xem `expression::method` như `() -> expression.method()` khi đã tính đến **tác dụng phụ, kết quả và thời điểm đánh giá của `expression`**.

Trong tư duy lập trình hàm, nên ưu tiên receiver rõ ràng, ổn định hoặc được truyền tường minh khi cần suy luận về tính thuần. Nếu biểu thức lấy receiver có I/O hoặc trạng thái thay đổi, method reference có thể làm việc quan sát khó hơn nếu người đọc tưởng toàn bộ việc thực thi đều được trì hoãn.

## 7. Gắn receiver không đồng nghĩa với đóng băng trạng thái

Method reference đã gắn giữ **đối tượng nhận lời gọi**, không sao chép hoặc đóng băng toàn bộ dữ liệu bên trong đối tượng ấy.

```java
import java.util.function.Supplier;

StringBuilder builder = new StringBuilder("A");
Supplier<String> currentText = builder::toString;

System.out.println(currentText.get()); // "A"

builder.append("B");
System.out.println(currentText.get()); // "AB"
```

`currentText` vẫn gắn với **cùng đối tượng `StringBuilder`**, nhưng trạng thái đối tượng đã bị thay đổi. Vì thế kết quả thay đổi dù `Supplier.get()` không có tham số.

Đặt cạnh một phép xử lý dữ liệu bất biến:

```java
String text = "A";
Supplier<String> fixedText = text::toString;

String another = text + "B"; // tạo chuỗi mới
System.out.println(fixedText.get()); // "A"
System.out.println(another);         // "AB"
```

Ở ví dụ thứ hai, receiver `String` bất biến nên không có sự thay đổi trạng thái bên trong. Cả hai trường hợp đều “đã gắn receiver”, nhưng chỉ trường hợp thứ hai dễ suy luận hơn theo phong cách hàm thuần.

**Cũng không nên nhầm gắn receiver với cache kết quả.** Mỗi lần gọi SAM vẫn thực thi thân phương thức; nếu phương thức đọc đồng hồ, tăng bộ đếm, ghi tệp hoặc truy vấn dịch vụ, các tác dụng phụ đó vẫn có thể xảy ra mỗi lần.

## 8. Khác biệt khi receiver là `null`

Với tham chiếu **đã gắn**, biểu thức receiver phải cho ra một đối tượng không `null` khi method reference được tạo. Nếu `null`, Java ném `NullPointerException` **ngay lúc tạo tham chiếu**, trước khi gọi SAM.

```java
import java.util.function.Function;
import java.util.function.Supplier;

String missing = null;

// Ném NullPointerException ngay tại dòng tạo reference:
// Supplier<Integer> bound = missing::length;

Function<String, Integer> unbound = String::length;

// Tạo reference thành công, nhưng gọi với null sẽ ném:
// int count = unbound.apply(null);
```

Đây là khác biệt quan sát được:

| Trường hợp | Thời điểm phát sinh `NullPointerException` |
| --- | --- |
| `missing::length` | Khi **tạo** bound reference vì receiver `null` |
| `String::length` rồi `apply(null)` | Khi **gọi** unbound reference với receiver `null` |

Không nên dùng method reference để thay thế bước xác thực đầu vào `null`. Trong luồng dữ liệu, hãy dùng bước xử lý rõ ràng, chẳng hạn:

```java
import java.util.Objects;

List<String> nonNullNames = names.stream()
        .filter(Objects::nonNull)
        .toList();
```

Ví dụ này giả định `names` là danh sách chuỗi. `Objects::nonNull` là **tham chiếu phương thức static**; nó nhận chuỗi trực tiếp để kiểm tra, không phải unbound instance method.

## 9. Ví dụ nghiệp vụ đầy đủ: chính sách chọn đơn hàng

Ta viết một ví dụ Java 17+ có thể chạy độc lập. Chính sách minh họa: đơn hàng được xét xử lý ưu tiên nếu số tiền từ **500.000 đồng** trở lên. Mỗi `Order` là một `record` mang dữ liệu bất biến ở mức các trường; `OrderPolicy` giữ ngưỡng dưới dạng trường `final`.

```java
import java.util.List;
import java.util.function.BiPredicate;
import java.util.function.Function;
import java.util.function.Predicate;

public class OrderMethodReferences {

    record Order(String id, long amountVnd) {}

    static final class OrderPolicy {
        private final long minimumVnd;

        OrderPolicy(long minimumVnd) {
            this.minimumVnd = minimumVnd;
        }

        boolean isPriority(Order order) {
            return order.amountVnd() >= minimumVnd;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("A", 600_000),
                new Order("B", 150_000),
                new Order("C", 900_000)
        );

        OrderPolicy standardPolicy = new OrderPolicy(500_000);
        OrderPolicy strictPolicy = new OrderPolicy(800_000);

        // Bound: đã chọn policy ngay tại nơi tạo.
        Predicate<Order> priorityForStandard =
                standardPolicy::isPriority;

        // Unbound: chính policy được truyền làm đối số đầu tiên.
        BiPredicate<OrderPolicy, Order> priorityForAnyPolicy =
                OrderPolicy::isPriority;

        // Unbound accessor: nhận Order rồi đọc amountVnd.
        Function<Order, Long> getAmount = Order::amountVnd;

        List<Long> priorityAmounts = orders.stream()
                .filter(priorityForStandard)
                .map(getAmount)
                .toList();

        System.out.println(priorityAmounts);
        // [600000, 900000]

        System.out.println(
                priorityForAnyPolicy.test(
                        strictPolicy,
                        orders.get(0)
                )
        );
        // false: 600000 < 800000

        System.out.println(
                priorityForAnyPolicy.test(
                        strictPolicy,
                        orders.get(2)
                )
        );
        // true: 900000 >= 800000
    }
}
```

**Vì sao có hai cách viết?**

- `standardPolicy::isPriority` hợp với `Predicate<Order>`: đã chốt một chính sách cụ thể, còn đơn hàng được đưa vào khi gọi `test(order)`.
- `OrderPolicy::isPriority` hợp với `BiPredicate<OrderPolicy, Order>`: bên gọi quyết định **policy nào** sẽ dùng trong từng lần kiểm tra.
- `Order::amountVnd` hợp với `Function<Order, Long>`: receiver là một `Order` được truyền vào; phương thức `amountVnd()` không nhận tham số tường minh.
- `Order` là `record`, nên các accessor do Java tạo có dạng phương thức thể hiện; chúng dùng được trong method reference như các instance method khác.

Đây là một ví dụ nơi method reference giúp biểu thị **dữ liệu nào đã được cố định** ở ranh giới xử lý, và dữ liệu nào vẫn do người gọi cung cấp.

**Lưu ý về tính thuần:** `OrderPolicy.isPriority` đọc trường `final` của policy và trường của `Order`; với các đối tượng như trong ví dụ, kết quả ổn định theo đầu vào. Tuy nhiên, `policy::method` trong một thiết kế khác có thể đọc trạng thái mutable hoặc gửi I/O. Kiểu `Predicate` không tự áp đặt ràng buộc pure function.

## 10. Pipeline `Stream` kết hợp ba dạng method reference

Giả sử cần lấy các mã quyền đã được chuẩn hóa và thuộc nhóm `admin`, bất kể chữ hoa/chữ thường. Danh sách đầu vào có thể chứa giá trị `null`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class RoleFiltering {
    public static void main(String[] args) {
        List<String> rawRoles = Arrays.asList(
                "  admin  ",
                null,
                "USER",
                "ADMIN",
                " guest "
        );

        List<String> admins = rawRoles.stream()
                .filter(Objects::nonNull)
                .map(String::strip)
                .filter("admin"::equalsIgnoreCase)
                .toList();

        System.out.println(admins); // [admin, ADMIN]
    }
}
```

Pipeline có ba dạng:

1. `Objects::nonNull` — **static method reference**: kiểm tra giá trị truyền vào, không có receiver thể hiện.
2. `String::strip` — **unbound instance method reference**: mỗi phần tử `String` của stream trở thành receiver.
3. `"admin"::equalsIgnoreCase` — **bound instance method reference**: chuỗi `"admin"` được gắn trước, còn phần tử stream được truyền thành đối số để so sánh.

Thứ tự các bước rất quan trọng. Nếu `map(String::strip)` chạy trước khi lọc `null`, phương thức `strip()` sẽ được gọi trên `null` và ném lỗi. Method reference không thay thế việc sắp xếp đúng thứ tự xử lý.

Với các thao tác trung gian như `filter` hoặc `map`, stream thường **trì hoãn thực thi** cho đến khi gặp terminal operation, ở đây là `toList()`. Việc tạo method reference đã gắn vẫn tuân theo quy tắc đánh giá receiver; còn lời gọi phương thức trong pipeline xảy ra khi stream được tiêu thụ.

## 11. Khi nào nên giữ lambda viết tường minh?

Hai cách sau có thể tương đương trong một trường hợp đơn giản:

```java
Function<String, Integer> viaReference = String::length;
Function<String, Integer> viaLambda = value -> value.length();
```

Nhưng method reference **không mặc nhiên dễ đọc hơn**. Một lambda rõ ràng hơn khi cần:

- **Biến đổi đối số:** `s -> s.strip().toLowerCase(Locale.ROOT)` không chỉ gọi một phương thức.
- **Thêm điều kiện hoặc phối hợp nhiều phép tính:** `order -> order.isPaid() && order.amountVnd() > 0`.
- **Giải thích receiver ngầm:** nếu `Type::method` khiến người đọc khó hiểu vì sao tham số đầu là receiver, lambda `(policy, order) -> policy.isPriority(order)` có thể trực quan hơn.
- **Xử lý ngoại lệ có chủ đích:** `path -> { try { ... } catch (...) { ... } }` khi hợp đồng yêu cầu.
- **Đặt tên dữ liệu tại nơi dùng:** một biểu thức dùng nhiều tham số cùng kiểu có thể cần lambda để tránh nhầm thứ tự.

Ví dụ trong ngữ cảnh nghiệp vụ:

```java
import java.util.function.BiPredicate;

BiPredicate<OrderPolicy, Order> reference =
        OrderPolicy::isPriority;

BiPredicate<OrderPolicy, Order> explicit =
        (policy, order) -> policy.isPriority(order);
```

Hai biểu thức trên có cùng ý định, nhưng lambda trình bày rõ vị trí từng tham số. Khi đọc API có nhiều kiểu generic, tên `policy` và `order` có thể giảm tải nhận thức hơn việc tiết kiệm một vài ký tự.

Ngược lại, `orders.stream().map(Order::amountVnd)` thường rõ và gọn khi ý nghĩa đã hiển nhiên.

## 12. Overload, generic và ngoại lệ kiểm tra

### 12.1. Phương thức overload được chọn theo kiểu đích

`System.out.println` có nhiều overload. Câu lệnh:

```java
import java.util.function.Consumer;

Consumer<String> printString = System.out::println;
Consumer<Integer> printInteger = System.out::println;
```

được phân giải theo `Consumer<String>` hoặc `Consumer<Integer>` tại vị trí gán. Khi có nhiều overload có thể áp dụng và không có overload tốt nhất, trình biên dịch có thể báo **ambiguous method reference**. Khi đó, hãy cung cấp kiểu đích rõ hơn, ép kiểu có căn cứ hoặc dùng lambda nêu tham số tường minh.

Không nên xem method reference là tra cứu tên phương thức một cách động như reflection. Java kiểm tra khả năng tương thích với SAM **khi biên dịch**.

### 12.2. Generic không làm mất quy tắc receiver

Ví dụ:

```java
import java.util.function.Function;
import java.util.function.Supplier;

String text = " FP ";

Function<String, String> unboundTrim = String::trim;
Supplier<String> boundTrim = text::trim;
```

Các đối số generic trong `Function<String, String>` mô tả đầu vào và đầu ra của SAM. Kiểu `Supplier<String>` chỉ có đầu ra vì receiver đã được gắn. Generic không thay đổi thời điểm đánh giá receiver.

### 12.3. Checked exceptions phải phù hợp với SAM

Method reference không tự nuốt ngoại lệ. Nếu phương thức đích khai báo checked exception, SAM phải cho phép ngoại lệ đó, hoặc cần một adapter xử lý/chuyển đổi lỗi.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

@FunctionalInterface
interface FileReader {
    String read(Path path) throws IOException;
}

// Hợp lệ vì FileReader.read cho phép IOException.
FileReader readText = Files::readString;

// Không hợp lệ: Function.apply không khai báo IOException.
// Function<Path, String> wrong = Files::readString;
```

Nếu hệ thống dùng `Result`/`Either` để biểu diễn lỗi dự kiến, hãy đặt chuyển đổi ngoại lệ ở **ranh giới I/O**, không che giấu lỗi bằng cách bắt mọi ngoại lệ rồi trả một giá trị mặc định. Method reference là cú pháp kết nối lời gọi với functional interface; nó không thay thế thiết kế xử lý lỗi.

## 13. Tác dụng phụ, thứ tự và tính song song

Trong Java, method reference vẫn gọi **phương thức gốc** với toàn bộ hành vi của nó. Ví dụ:

```java
import java.util.List;

List<String> names = List.of("Lan", "Minh", "An");
names.forEach(System.out::println);
```

`System.out::println` là bound reference mang tác dụng phụ. Trong stream chạy tuần tự thông thường, người đọc có thể quan sát các lời in theo thứ tự duyệt. Nhưng việc sửa thành `parallelStream().forEach(System.out::println)` có thể làm **thứ tự in khác nhau**; `forEach` không cam kết bảo toàn encounter order ở pipeline song song.

Nếu thật sự cần thực hiện side effect theo encounter order của stream có thứ tự, có `forEachOrdered`; tuy nhiên nó vẫn là I/O và có chi phí phối hợp. Trong thiết kế chức năng, thường nên **biến đổi dữ liệu thuần trước**, rồi thực thi việc ghi, gửi hoặc lưu trữ ở ranh giới rõ ràng.

Một vài ví dụ cần xem xét:

| Tham chiếu | Hành vi | Ghi chú |
| --- | --- | --- |
| `String::length` | Đọc độ dài `String` | Dễ suy luận do `String` bất biến |
| `Order::amountVnd` | Đọc dữ liệu của `record` | Phù hợp cho `map` |
| `StringBuilder::append` | Thay đổi receiver | Không phải hàm thuần dù là unbound reference |
| `System.out::println` | I/O | Không nên dùng như một phép biến đổi dữ liệu thuần |
| `AtomicInteger::incrementAndGet` | Thay đổi bộ đếm | Kết quả phụ thuộc trạng thái qua từng lần gọi |

**Bound hay unbound không quyết định sự thuần khiết.** Điều quyết định là phương thức được gọi có phụ thuộc trạng thái thay đổi, có gây hiệu ứng, hoặc có dựa vào dữ liệu biến thiên bên ngoài hay không.

## 14. Những lỗi hiểu sai thường gặp

**“Có tên lớp trước `::` thì luôn là static.”** Không đúng. `String::length` là unbound instance reference, còn `Integer::parseInt` là static reference. Phải xét chữ ký phương thức và functional interface đích.

**“Method reference đã gắn luôn được tính sẵn kết quả.”** Không đúng. Nó chỉ cố định receiver; thân phương thức vẫn chạy ở mỗi lần gọi SAM, và có thể tạo kết quả khác nếu receiver có trạng thái mutable.

**“`object::method` và `() -> object.method()` luôn giống nhau.”** Không đúng nếu `object` là biểu thức có tác dụng phụ, trả object khác nhau hoặc có thể là `null`. Bound reference đánh giá receiver khi tạo tham chiếu; thân lambda đánh giá biểu thức receiver khi lambda được gọi.

**“`Type::method` tự bổ sung receiver cho mọi loại phương thức.”** Chỉ phương thức thể hiện dạng unbound mới dùng đối số đầu tiên làm receiver. Phương thức static không cần receiver.

**“Bound reference không nhận đối số.”** Không đúng. Nếu phương thức gốc còn tham số sau khi receiver được gắn, functional interface phải cung cấp các tham số ấy; ví dụ `"ha"::repeat` nhận số lần lặp.

**“Phương thức nhận giá trị `null` an toàn hơn khi dùng `::`.”** Không đúng. Bound reference với receiver `null` ném `NullPointerException` khi tạo; unbound reference có thể ném khi áp dụng với receiver `null`.

**“Tham chiếu phương thức là hàm thuần.”** Không đúng. `System.out::println` và `AtomicInteger::incrementAndGet` vẫn có tác dụng phụ; chỉ khác cú pháp biểu diễn.

**“Dùng method reference luôn tốt hơn lambda.”** Không đúng. Nếu lambda làm rõ tên biến, thứ tự đối số, xử lý lỗi hay một chuỗi biến đổi, nó có thể dễ đọc hơn và ít gây nhầm lẫn hơn.

## 15. Bài tập vận dụng

**Bài 1 — Dự đoán chữ ký.** Với `String.substring(int)`, hãy viết một bound reference cho một chuỗi `"functional"` và một unbound reference nhận receiver khi gọi. Chọn đúng functional interface từ `Function<Integer, String>` và `BiFunction<String, Integer, String>`. Thử kết quả với chỉ số `4`.

Gợi ý:

```java
String text = "functional";
// Bound: nhận index
// Unbound: nhận String và index
```

Kết quả mong đợi cho cả hai cách gọi với receiver `"functional"` và index `4` là `"tional"`.

**Bài 2 — Đọc kiểu đích.** Xác định method reference nào là bound, unbound hoặc static và giải thích từng đối số:

```java
Function<String, Integer> a = String::length;
Supplier<Integer> b = "hello"::length;
Function<String, Integer> c = Integer::parseInt;
BiPredicate<String, String> d = String::startsWith;
Consumer<String> e = System.out::println;
```

Đáp án: `a` unbound (String là receiver), `b` bound (receiver đã là `"hello"`), `c` static (String là đối số của `parseInt`), `d` unbound (String thứ nhất là receiver, thứ hai là prefix), `e` bound (receiver là `System.out`).

**Bài 3 — Thời điểm đánh giá.** Một hàm `nextService()` tăng biến đếm và trả về một đối tượng có method `execute()`. So sánh `nextService()::execute` và `() -> nextService().execute()` về số lần gọi `nextService` trước và sau ba lần chạy SAM. Xác định điểm nào có thể có tác dụng phụ ngay lúc tạo reference.

**Bài 4 — Receiver mutable.** Dùng `StringBuilder builder = new StringBuilder("a")` và `Supplier<String> snapshot = builder::toString`. Sau `builder.append("b")`, `snapshot.get()` sẽ trả gì? Giải thích vì sao tên `snapshot` dễ gây hiểu nhầm, rồi đổi tên để bộc lộ rằng nó đọc **trạng thái hiện tại**.

**Bài 5 — Nâng chất lượng pipeline.** Với danh sách chuỗi có thể `null`, khoảng trắng và chữ hoa/chữ thường, viết pipeline dùng `Objects::nonNull`, `String::strip` và một bound reference như `"active"::equalsIgnoreCase` để lấy các phần tử hợp lệ. Dự đoán điều gì xảy ra nếu đưa `map(String::strip)` lên trước `filter(Objects::nonNull)`.

**Bài 6 — Thiết kế theo nghiệp vụ.** Từ ví dụ `OrderPolicy`, so sánh hai API:

```java
Predicate<Order> boundToStandard = standardPolicy::isPriority;
BiPredicate<OrderPolicy, Order> parameterized = OrderPolicy::isPriority;
```

Khi nào nên cố định `standardPolicy`, khi nào nên truyền `OrderPolicy` vào mỗi lần kiểm tra? Xem xét tính dễ đọc, khả năng thay đổi chính sách và tính thuần của đối tượng chính sách.

**Câu hỏi tự kiểm tra:** Vì sao `String::length` thường dùng với `Function<String, Integer>`, còn `"abc"::length` dùng với `Supplier<Integer>`? **Đáp án:** ở dạng unbound, chuỗi phải được truyền làm receiver của `length()`; ở dạng bound, chuỗi `"abc"` đã được gắn sẵn nên SAM không còn cần đối số.

## 16. Ghi nhớ khi thiết kế

Khi đọc một method reference, hãy tự hỏi theo đúng thứ tự:

1. **Đích là phương thức static hay instance?**
2. **Nếu là instance, receiver đã có ở bên trái `::` hay phải được truyền khi gọi SAM?**
3. **Những đối số nào vẫn cần truyền cho phương thức sau receiver?**
4. **Biểu thức receiver được đánh giá khi tạo reference hay khi áp dụng lambda thay thế?**
5. **Phương thức có tác dụng phụ, trạng thái mutable, khả năng ném lỗi hoặc yêu cầu thứ tự thực thi không?**

Trả lời được năm câu hỏi ấy sẽ giúp bạn chọn đúng `Supplier`, `Function`, `BiFunction` hoặc giao diện khác, đồng thời không vô tình đổi ngữ nghĩa khi refactor lambda thành method reference. Trong phong cách lập trình hàm, method reference phát huy tác dụng nhất khi nó làm **luồng biến đổi dữ liệu và ý định nghiệp vụ dễ đọc hơn**, còn mọi phụ thuộc trạng thái và I/O vẫn được xem xét rõ ràng.
