# UnaryOperator và BinaryOperator cho phép toán trên cùng kiểu

Trong Java, một hàm có thể được biểu diễn bằng **functional interface** để truyền làm đối số, trả về từ hàm khác hoặc dùng trong pipeline xử lý dữ liệu. Hai giao diện `UnaryOperator<T>` và `BinaryOperator<T>` đặc biệt hữu ích khi **các giá trị đầu vào và đầu ra cùng thuộc một kiểu `T`**: ví dụ chuẩn hóa một chuỗi thành chuỗi khác, cộng hai số tiền thành một số tiền, hoặc chọn một đối tượng phù hợp hơn trong hai đối tượng cùng loại.

Đây là nội dung thuộc chương **Giao diện hàm Java** của module **`FUNCTIONAL_PROGRAMMING`**. Chúng ta không chỉ học cú pháp lambda và method reference, mà còn xem cách các giao diện này hỗ trợ **hàm thuần**, **dữ liệu bất biến**, **hợp thành hàm** và những đánh đổi khi xử lý trạng thái, tác dụng phụ hoặc song song hóa.

Sau bài học, bạn có thể:

- Giải thích hợp đồng `T → T` của `UnaryOperator<T>` và `(T, T) → T` của `BinaryOperator<T>`.
- Phân biệt chúng với `Function<T, R>` và `BiFunction<T, U, R>`.
- Dùng lambda và method reference đúng kiểu để xây dựng các phép biến đổi và phép kết hợp.
- Hiểu vì sao `compose`, `andThen`, `reduce` và `minBy`/`maxBy` có những ràng buộc riêng.
- Nhận ra rằng “cùng kiểu” không đồng nghĩa với **thuần**, **kết hợp được**, **giao hoán** hoặc **an toàn khi chạy song song**.

## 1. Cùng kiểu nghĩa là gì?

Một phép toán **một ngôi** (*unary operation*) nhận một giá trị rồi tạo ra một giá trị. Ví dụ:

```text
chuẩn hóa chuỗi: String → String
tăng một số:     Integer → Integer
giảm giá:        Money → Money
```

Một phép toán **hai ngôi** (*binary operation*) nhận hai giá trị và tạo một kết quả:

```text
cộng hai số:      (Integer, Integer) → Integer
ghép hai chuỗi:   (String, String)   → String
chọn giá thấp hơn:(Money, Money)     → Money
```

Nếu kiểu đầu vào/đầu ra khác nhau, các giao diện tổng quát hơn sẽ phù hợp:

```text
độ dài chuỗi:     String → Integer
so sánh hai số:  (Integer, Integer) → Boolean
đổi kiểu tiền:   Money → String
```

Hai từ khóa cần phân biệt:

- **Cùng kiểu (`T`)**: ràng buộc kiểu ở thời điểm biên dịch, chẳng hạn đầu vào và đầu ra đều là `String`.
- **Cùng giá trị**: không được yêu cầu. `String::strip` trả một chuỗi đã bỏ khoảng trắng; `Integer::sum` trả tổng, thường khác từng đầu vào.

Cùng kiểu cũng **không bảo đảm cùng đối tượng tham chiếu**. Một `UnaryOperator<List<String>>` có thể trả danh sách mới hoặc sửa chính danh sách cũ. Đó là một quyết định về trạng thái và tính bất biến, không được loại generic ép buộc.

## 2. Vị trí của hai operator trong Java

`UnaryOperator` và `BinaryOperator` thuộc gói `java.util.function`, có sẵn từ Java 8. Về quan hệ kiểu:

```java
@FunctionalInterface
public interface UnaryOperator<T> extends Function<T, T> {
    // Không khai báo thêm phương thức trừu tượng.
}

@FunctionalInterface
public interface BinaryOperator<T> extends BiFunction<T, T, T> {
    // Có thêm các phương thức static minBy và maxBy.
}
```

Đây là biểu diễn rút gọn để giải thích quan hệ kế thừa, không phải mã nguồn đầy đủ của JDK.

| Giao diện | Chữ ký phương thức chức năng (*SAM*) | Ràng buộc |
| --- | --- | --- |
| `Function<T, R>` | `R apply(T value)` | Đầu vào `T`, đầu ra `R` |
| **`UnaryOperator<T>`** | **`T apply(T value)`** | **Đầu vào và đầu ra cùng `T`** |
| `BiFunction<T, U, R>` | `R apply(T first, U second)` | Hai đầu vào có thể khác kiểu, đầu ra độc lập |
| **`BinaryOperator<T>`** | **`T apply(T first, T second)`** | **Hai đầu vào và đầu ra cùng `T`** |

Vì kế thừa `Function` và `BiFunction`, hai operator dùng cùng tên phương thức `apply`:

```java
import java.util.function.BinaryOperator;
import java.util.function.UnaryOperator;

UnaryOperator<Integer> increment = value -> value + 1;
BinaryOperator<Integer> add = (left, right) -> left + right;

System.out.println(increment.apply(4));  // 5
System.out.println(add.apply(4, 7));     // 11
```

Cú pháp lambda biểu đạt **hình dạng hàm**; kiểu biến cung cấp **target type** để Java suy ra kiểu tham số. Ta không cần viết `(Integer value) -> ...` trong mọi trường hợp.

`UnaryOperator<T>` và `BinaryOperator<T>` là **giao diện chuyên biệt mang ý nghĩa rõ hơn** so với phiên bản tổng quát. Chúng không phải loại hàm hoàn toàn mới ở runtime: lời gọi vẫn theo SAM mà chúng kế thừa.

## 3. Khi nào chọn Function, khi nào chọn UnaryOperator?

Cả hai cách khai báo sau đều hợp lệ:

```java
import java.util.function.Function;
import java.util.function.UnaryOperator;

Function<String, String> normalizeGeneral =
        value -> value.strip().toLowerCase();

UnaryOperator<String> normalizeOperator =
        value -> value.strip().toLowerCase();

System.out.println(normalizeGeneral.apply("  FP  "));  // "fp"
System.out.println(normalizeOperator.apply("  FP  ")); // "fp"
```

Trong trường hợp này, `UnaryOperator<String>` nhấn mạnh **phép biến đổi giữ nguyên miền kiểu**. Nó hữu ích khi API của bạn chỉ chấp nhận biến đổi `String → String` hoặc `Money → Money`.

Nếu kết quả là kiểu khác, phải dùng `Function`:

```java
Function<String, Integer> length = String::length;

// Không hợp lệ vì kết quả Integer, đầu vào String:
// UnaryOperator<String> wrong = String::length;
```

Lựa chọn không chỉ để viết mã ngắn hơn:

- Dùng **`UnaryOperator<T>`** khi ý nghĩa của tham số là **biến đổi một giá trị thuộc `T` thành một giá trị `T` khác**.
- Dùng **`Function<T, R>`** khi phép biến đổi cho ra kiểu khác, hoặc API tổng quát có chủ đích cho phép kiểu đích thay đổi.
- Nếu đầu vào/đầu ra cùng kiểu chỉ là **trùng hợp** của một API chung, `Function<T, T>` vẫn hợp lệ. Việc chọn tên chuyên biệt nên giúp người đọc hiểu hợp đồng, không phải chỉ để rút ngắn khai báo generic.

### Method reference với UnaryOperator

Khi phương thức tương thích với `T → T`, có thể thay lambda bằng method reference:

```java
import java.util.function.UnaryOperator;

UnaryOperator<String> trim = String::trim;
UnaryOperator<String> strip = String::strip;

System.out.println(trim.apply("  Java  "));  // "Java"
System.out.println(strip.apply("  Java  ")); // "Java"
```

`String::strip` là **unbound instance method reference**: đối số `String` của `apply` đóng vai trò đối tượng nhận lời gọi `strip()`. `String::length` không phù hợp với `UnaryOperator<String>` vì `length()` trả `int`, được boxing thành `Integer` chứ không thành `String`.

`strip` có từ Java 11. Những ví dụ hoàn chỉnh trong bài dùng Java 17 trở lên để có thể sử dụng `record` và `List.of`.

## 4. Khi nào chọn BiFunction, khi nào chọn BinaryOperator?

`BinaryOperator<T>` biểu diễn phép kết hợp **hai giá trị cùng kiểu** thành **một giá trị cùng kiểu**.

```java
import java.util.function.BiFunction;
import java.util.function.BinaryOperator;

BiFunction<Integer, Integer, Integer> sumGeneral =
        (a, b) -> a + b;

BinaryOperator<Integer> sumOperator =
        (a, b) -> a + b;

System.out.println(sumGeneral.apply(2, 3));  // 5
System.out.println(sumOperator.apply(2, 3)); // 5
```

Trong Java, `BinaryOperator<Integer>` là lựa chọn diễn đạt rõ ý định hơn khi hai toán hạng và kết quả đều thuộc `Integer`.

Có thể sử dụng method reference:

```java
BinaryOperator<Integer> addIntegers = Integer::sum;
BinaryOperator<String> concatenate = String::concat;

System.out.println(addIntegers.apply(3, 4));             // 7
System.out.println(concatenate.apply("functional", "FP")); // "functionalFP"
```

Hai tham chiếu trên có bản chất khác nhau:

- `Integer::sum` tham chiếu **phương thức static** `sum(int, int)`: hai đối số của `apply` đi vào hai tham số; Java thực hiện unboxing/boxing cần thiết.
- `String::concat` tham chiếu **phương thức instance chưa gắn receiver**: đối số đầu của `apply` là receiver `String`, đối số thứ hai là chuỗi ghép.

Nếu cần kết quả có kiểu khác, sử dụng `BiFunction<T, U, R>`. Ví dụ:

```java
BiFunction<String, String, Boolean> sameText =
        String::equalsIgnoreCase;

// Hai String đi vào; kết quả Boolean.
// Không thể dùng BinaryOperator<String> cho kết quả Boolean.
System.out.println(sameText.apply("java", "JAVA")); // true
```

Cũng có thể chọn `BiPredicate<String, String>` nếu mục đích chính là một **điều kiện đúng/sai**. `BinaryOperator<String>` không phù hợp cho thao tác so sánh vì kiểu kết quả khác kiểu toán hạng.

## 5. Hợp thành UnaryOperator: thứ tự vẫn quan trọng

Vì `UnaryOperator<T>` kế thừa `Function<T, T>`, nó thừa hưởng hai phương thức mặc định:

- `andThen(after)`: chạy phép hiện tại trước, sau đó chạy `after`.
- `compose(before)`: chạy `before` trước, sau đó chạy phép hiện tại.

Ví dụ:

```java
import java.util.function.Function;
import java.util.function.UnaryOperator;

UnaryOperator<Integer> doubleValue = value -> value * 2;
UnaryOperator<Integer> addThree = value -> value + 3;

Function<Integer, Integer> doubleThenAdd =
        doubleValue.andThen(addThree);

Function<Integer, Integer> addThenDouble =
        doubleValue.compose(addThree);

System.out.println(doubleThenAdd.apply(4)); // (4 * 2) + 3 = 11
System.out.println(addThenDouble.apply(4)); // (4 + 3) * 2 = 14
```

Lưu ý quan trọng về **kiểu trả về của `andThen` và `compose`**: dù phép toán khởi đầu là `UnaryOperator<Integer>`, phương thức kế thừa trả một `Function<..., ...>`. Nó **không được khai báo trả về `UnaryOperator`**.

Vì vậy:

```java
UnaryOperator<String> trim = String::trim;
UnaryOperator<String> upper = String::toUpperCase;

Function<String, String> clean = trim.andThen(upper);

// Không biên dịch: andThen trả Function<String, String>,
// không bảo đảm là UnaryOperator<String> ở cấp kiểu.
// UnaryOperator<String> wrong = trim.andThen(upper);
```

Nếu API thực sự cần một `UnaryOperator<T>` sau khi hợp thành, có thể tạo một lambda mới:

```java
UnaryOperator<String> cleanOperator =
        value -> upper.apply(trim.apply(value));

System.out.println(cleanOperator.apply("  hello  ")); // "HELLO"
```

Không nên ép kiểu `(UnaryOperator<String>) trim.andThen(upper)`: kiểu trả về `Function` không bắt buộc triển khai `UnaryOperator`. Dùng lambda giúp thể hiện đúng hợp đồng.

### Hợp thành có giống phép cộng không?

Không nhất thiết. Với các phép biến đổi bất kỳ:

```text
andThen(f, g): x → g(f(x))
andThen(g, f): x → f(g(x))
```

Hai kết quả có thể khác nhau. Không thể tùy ý đảo `trim`, `replace`, `round`, `discount` hay các bước mang tác dụng phụ mà vẫn kỳ vọng hành vi như cũ. **Hợp thành** nghĩa là xây dựng một phép tính lớn hơn; nó không tự cho phép hoán đổi thứ tự.

Khi cả hai hàm thuần, ta có thể suy luận dựa trên giá trị trung gian. Nếu một hàm sửa trạng thái ngoài hoặc gọi I/O, thứ tự trở thành một phần của hành vi phải kiểm soát.

## 6. BinaryOperator trong Stream.reduce

`Stream.reduce` là nơi `BinaryOperator<T>` thường xuất hiện: ta muốn kết hợp nhiều giá trị `T` thành một kết quả `T`.

```java
import java.util.List;
import java.util.function.BinaryOperator;

List<Integer> values = List.of(2, 3, 4);

BinaryOperator<Integer> multiply = (a, b) -> a * b;
int product = values.stream().reduce(1, multiply);

System.out.println(product); // 24
```

Trong biểu thức `reduce(1, multiply)`:

- `1` là **phần tử đơn vị** của phép nhân: `1 × x = x × 1 = x`.
- `multiply` kết hợp hai giá trị thành một giá trị cùng kiểu.
- Phép nhân trên số nguyên ở miền được giả định không tràn số có tính **kết hợp**: nhóm `(a × b) × c` hay `a × (b × c)` cho cùng kết quả.

Java còn có overload `reduce(BinaryOperator<T>)` trả về `Optional<T>` khi không có identity:

```java
import java.util.Optional;

Optional<Integer> maximum =
        values.stream().reduce(Integer::max);

System.out.println(maximum.orElseThrow()); // 4
```

Việc trả `Optional` là cần thiết vì stream có thể rỗng, lúc đó không có phần tử để chọn nếu không cung cấp giá trị khởi đầu.

### Quy luật quan trọng khi dùng reduce

Để `reduce(identity, operator)` có hành vi đúng và đặc biệt phù hợp cho **parallel stream**, phép toán phải có tính **kết hợp** và `identity` phải là phần tử đơn vị phù hợp:

```text
op(op(a, b), c) = op(a, op(b, c))

op(identity, x) = x
op(x, identity) = x
```

Phép trừ không đáp ứng tính kết hợp:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Vì thế không nên dùng `(a, b) -> a - b` làm toán tử gộp kết quả cho một phép giảm song song và kỳ vọng mọi cách nhóm đều như nhau. `0` cũng không phải phần tử đơn vị hai phía cho phép trừ vì `0 - x` không bằng `x`.

**Tính kết hợp không đồng nghĩa giao hoán.** Nối chuỗi là phép kết hợp:

```text
("a" + "b") + "c" = "a" + ("b" + "c")
```

nhưng không giao hoán vì `"a" + "b"` khác `"b" + "a"`. Khi dùng stream song song, cần xét cả đặc tính thứ tự của nguồn, phép toán và hợp đồng terminal operation; không suy ra rằng “song song cho phép đảo thứ tự các giá trị”.

### Tác dụng phụ bên trong phép reduce gây rủi ro

```java
BinaryOperator<Integer> unsafe = (a, b) -> {
    System.out.println("Combine " + a + " and " + b);
    return a + b;
};
```

Đoạn này có thể vẫn tính ra tổng, nhưng các dòng log trở thành tác dụng phụ có thứ tự phụ thuộc cách stream thực thi. Trong parallel stream, các lần gộp có thể diễn ra trên nhiều luồng. Nếu phép gộp sửa một đối tượng được chia sẻ thì còn có nguy cơ race condition hoặc kết quả sai.

Trong phong cách lập trình hàm, phép giảm nên dùng **hàm thuần** và tạo kết quả mới hoặc kết hợp những đối tượng bất biến. Nếu cần ghi vết, hãy thiết kế một ranh giới quan sát riêng, không giả định thứ tự callback của reduce là cố định.

## 7. BinaryOperator.minBy và maxBy

`BinaryOperator` cung cấp hai phương thức **static** tiện ích:

```java
static <T> BinaryOperator<T> minBy(Comparator<? super T> comparator)
static <T> BinaryOperator<T> maxBy(Comparator<? super T> comparator)
```

Chúng tạo một phép toán chọn **một trong hai giá trị cùng kiểu** theo `Comparator`. Đây là ví dụ thú vị vì kết quả không phải tổng hoặc một đối tượng mới; kết quả có thể chính là một trong hai đối tượng đầu vào.

```java
import java.util.Comparator;
import java.util.function.BinaryOperator;

Comparator<String> byLength = Comparator.comparingInt(String::length);

BinaryOperator<String> shorter = BinaryOperator.minBy(byLength);
BinaryOperator<String> longer = BinaryOperator.maxBy(byLength);

System.out.println(shorter.apply("FP", "functional")); // "FP"
System.out.println(longer.apply("FP", "functional"));  // "functional"
```

Có thể kết hợp với `reduce` để tìm phần tử tốt nhất:

```java
import java.util.List;
import java.util.Optional;

List<String> labels = List.of("FP", "lambda", "functional");

Optional<String> longest =
        labels.stream().reduce(BinaryOperator.maxBy(byLength));

System.out.println(longest.orElse("none")); // "functional"
```

Giả định `Comparator` tạo ra quan hệ so sánh nhất quán trên các giá trị đầu vào. Nếu có hai phần tử bằng nhau theo comparator, cách chọn phần tử đại diện cũng cần được cân nhắc khi nghiệp vụ yêu cầu kết quả ổn định tuyệt đối; có thể thêm tiêu chí phụ để phá hòa:

```java
Comparator<String> byLengthThenAlphabetical =
        Comparator.comparingInt(String::length)
                  .thenComparing(Comparator.naturalOrder());
```

Lúc này `maxBy` ưu tiên chuỗi dài hơn; khi cùng độ dài, ưu tiên chuỗi lớn hơn theo thứ tự từ điển mà comparator đã định nghĩa.

Các phương thức `minBy`, `maxBy` **không phải** phương thức instance của `BinaryOperator` và không áp dụng phép số học. Chúng tạo một toán tử nhị phân dựa trên một phép so sánh được cung cấp.

## 8. Ví dụ hoàn chỉnh: thiết kế phép toán với kiểu tiền bất biến

Ta minh họa một luồng báo giá dùng `UnaryOperator` cho **chính sách biến đổi số tiền** và `BinaryOperator` cho **kết hợp các khoản tiền**.

Chính sách giả định của cửa hàng:

1. Tiền hàng bằng tổng giá các dòng trong giỏ.
2. Giảm giá `10%` trên tiền hàng, lấy phần nguyên theo đồng Việt Nam.
3. Nếu giá trị **sau giảm** dưới `300.000` đồng, cộng `30.000` đồng phí vận chuyển.
4. Các khoản đều là số nguyên không âm, không xử lý tiền tệ nhiều đơn vị trong ví dụ này.

Mã Java 17+ dưới đây có thể lưu thành một lớp `PricingOperators` độc lập:

```java
import java.util.List;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.function.UnaryOperator;

public class PricingOperators {

    // record cho một giá trị tiền, không có setter.
    record MoneyVnd(long amount) {
        MoneyVnd {
            if (amount < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
        }
    }

    // Hai giá trị MoneyVnd thành một MoneyVnd.
    static final BinaryOperator<MoneyVnd> ADD =
            (left, right) -> new MoneyVnd(
                    Math.addExact(left.amount(), right.amount())
            );

    // Một MoneyVnd đầu vào, một MoneyVnd sau giảm giá.
    static final UnaryOperator<MoneyVnd> DISCOUNT_10_PERCENT =
            original -> new MoneyVnd(
                    Math.subtractExact(
                            original.amount(),
                            original.amount() / 10
                    )
            );

    // Phí vận chuyển phụ thuộc giá sau giảm.
    static final UnaryOperator<MoneyVnd> ADD_SHIPPING =
            discounted -> {
                long fee = discounted.amount() >= 300_000
                        ? 0
                        : 30_000;

                return new MoneyVnd(
                        Math.addExact(discounted.amount(), fee)
                );
            };

    public static void main(String[] args) {
        List<MoneyVnd> items = List.of(
                new MoneyVnd(120_000),
                new MoneyVnd(80_000),
                new MoneyVnd(50_000)
        );

        MoneyVnd subtotal = items.stream()
                .reduce(new MoneyVnd(0), ADD);

        // andThen trả Function<MoneyVnd, MoneyVnd>.
        Function<MoneyVnd, MoneyVnd> calculateFinal =
                DISCOUNT_10_PERCENT.andThen(ADD_SHIPPING);

        MoneyVnd finalAmount = calculateFinal.apply(subtotal);

        System.out.println("Subtotal: " + subtotal.amount());
        System.out.println("Total: " + finalAmount.amount());
    }
}
```

Kết quả:

```text
Subtotal: 250000
Total: 255000
```

Giải thích từng bước:

| Bước | Phép toán | Giá trị (VND) |
| --- | --- | ---: |
| Tổng tiền các dòng | `BinaryOperator<MoneyVnd> ADD` | 250.000 |
| Giảm `10%` | `UnaryOperator<MoneyVnd> DISCOUNT_10_PERCENT` | 225.000 |
| Cộng phí vận chuyển | `UnaryOperator<MoneyVnd> ADD_SHIPPING` | 255.000 |

**Vì sao phân chia như vậy?**

- `MoneyVnd` là một kiểu dữ liệu thể hiện **đơn vị và bất biến**: số tiền trong ví dụ không âm.
- `ADD` nhận hai giá trị tiền và trả một giá trị tiền mới; nó phù hợp với `reduce` nhờ phép cộng kết hợp và `MoneyVnd(0)` làm đơn vị, trong miền không tràn số.
- `DISCOUNT_10_PERCENT` và `ADD_SHIPPING` là hai **quy tắc biến đổi một giá trị tiền thành giá trị tiền khác**, nên dùng `UnaryOperator<MoneyVnd>`.
- `andThen` cho thấy rõ **thứ tự chính sách**. Nếu đổi thứ tự để cộng phí trước khi giảm giá, kết quả nghiệp vụ có thể khác; không được tự ý hoán đổi.
- Các phép biến đổi không thay đổi `MoneyVnd` đầu vào. Giá trị mới được tạo ở mỗi bước, nên dễ suy luận và kiểm thử.

`Math.addExact` và `Math.subtractExact` ném `ArithmeticException` khi xảy ra tràn số. Ở đây ta **không** tự động chuyển ngoại lệ thành số tiền sai; hệ thống thật nên có chính sách kiểm tra giới hạn, xử lý lỗi hoặc dùng loại số tiền phù hợp. `record` giúp biểu đạt dữ liệu nông bất biến; với kiểu có trường chứa đối tượng mutable, vẫn phải xét bất biến sâu.

## 9. Viết lại ví dụ với Function hoặc BiFunction có sai không?

Không. Một giao diện chuyên biệt không tạo khả năng tính toán mà giao diện cha không thể biểu diễn:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

Function<MoneyVnd, MoneyVnd> discount = DISCOUNT_10_PERCENT;
BiFunction<MoneyVnd, MoneyVnd, MoneyVnd> sum = ADD;
```

Hai phép gán trên hợp lệ vì `UnaryOperator<MoneyVnd>` là một `Function<MoneyVnd, MoneyVnd>`, còn `BinaryOperator<MoneyVnd>` là một `BiFunction<MoneyVnd, MoneyVnd, MoneyVnd>`.

Nhưng không phải phép gán nào cũng diễn ra theo chiều ngược:

```java
Function<MoneyVnd, MoneyVnd> plain =
        value -> value;

// Không biên dịch chỉ vì cùng chữ ký generic:
// UnaryOperator<MoneyVnd> operator = plain;

// Muốn UnaryOperator, tạo lambda thích ứng rõ ràng:
UnaryOperator<MoneyVnd> adapted = plain::apply;
```

Đây là điểm cần nhớ về **quan hệ kiểu giao diện**: `UnaryOperator` là **kiểu con** của `Function`; một đối tượng chỉ được khai báo là `Function` không tự nhiên trở thành đối tượng triển khai kiểu con.

Tương tự với `BiFunction<T, T, T>` và `BinaryOperator<T>`. Nếu một API cần toán tử nhị phân, có thể viết:

```java
BiFunction<MoneyVnd, MoneyVnd, MoneyVnd> generic =
        (a, b) -> new MoneyVnd(Math.addExact(a.amount(), b.amount()));

BinaryOperator<MoneyVnd> adaptedBinary =
        (a, b) -> generic.apply(a, b);
```

Adapter là cần thiết ở cấp kiểu, nhưng bản thân hàm `generic` vẫn chỉ là hợp đồng tổng quát. Trong thực hành, nên khai báo kiểu `BinaryOperator` ngay từ đầu nếu đó là ý nghĩa thật của phép toán.

## 10. Dữ liệu mutable và tác dụng phụ: kiểu operator không bảo đảm tính thuần

Cùng đầu vào/đầu ra `List<String>` vẫn có hai cách hiện thực rất khác.

**Cách sửa tại chỗ**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.UnaryOperator;

UnaryOperator<List<String>> addItemInPlace = values -> {
    values.add("new");
    return values;
};

List<String> original = new ArrayList<>(List.of("old"));
List<String> result = addItemInPlace.apply(original);

System.out.println(original); // [old, new]
System.out.println(result == original); // true
```

Hàm có tác dụng phụ vì thay đổi danh sách đầu vào. Kết quả những lần gọi tiếp theo có thể phụ thuộc trạng thái đã bị sửa.

**Cách trả bản sao mới**:

```java
UnaryOperator<List<String>> appendImmutable = values -> {
    List<String> copy = new ArrayList<>(values);
    copy.add("new");
    return List.copyOf(copy);
};

List<String> original = new ArrayList<>(List.of("old"));
List<String> result = appendImmutable.apply(original);

System.out.println(original); // [old]
System.out.println(result);   // [old, new]
System.out.println(result == original); // false
```

Hàm thứ hai không sửa danh sách truyền vào. `List.copyOf` trả danh sách không hỗ trợ sửa cấu trúc; nó không tự làm các phần tử bên trong thành bất biến sâu nếu phần tử là đối tượng mutable.

**Hai ví dụ đều có kiểu `UnaryOperator<List<String>>`.** Bởi vậy tính thuần không thể suy ra chỉ từ generic. Để dùng hợp thành và xử lý song song an toàn hơn, nên ưu tiên dữ liệu bất biến và tránh chia sẻ đối tượng mutable giữa các callback.

Cũng có thể viết `BinaryOperator<List<String>>` nối hai danh sách; phép nối trả bản sao mới phù hợp hơn một phép gộp có thể sửa một trong các đầu vào, nhất là khi dùng làm `reduce`. Tuy vậy, việc sao chép nhiều lần có thể tốn bộ nhớ và thời gian. Với dữ liệu lớn, cân nhắc `collect` với collector thích hợp hoặc cấu trúc dữ liệu bất biến hiệu quả hơn.

## 11. Phiên bản cho kiểu nguyên thủy

`UnaryOperator<Integer>` và `BinaryOperator<Integer>` hoạt động với `Integer` nên có thể phải boxing/unboxing. Java cung cấp các biến thể chuyên biệt cho những kiểu nguyên thủy:

| Giao diện | SAM | Cùng kiểu nguyên thủy |
| --- | --- | --- |
| `IntUnaryOperator` | `int applyAsInt(int operand)` | `int → int` |
| `IntBinaryOperator` | `int applyAsInt(int left, int right)` | `(int, int) → int` |
| `LongUnaryOperator` | `long applyAsLong(long operand)` | `long → long` |
| `LongBinaryOperator` | `long applyAsLong(long left, long right)` | `(long, long) → long` |
| `DoubleUnaryOperator` | `double applyAsDouble(double operand)` | `double → double` |
| `DoubleBinaryOperator` | `double applyAsDouble(double left, double right)` | `(double, double) → double` |

Ví dụ:

```java
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;

IntUnaryOperator square = number -> number * number;
IntBinaryOperator addExact = Math::addExact;

System.out.println(square.applyAsInt(6));       // 36
System.out.println(addExact.applyAsInt(3, 4));  // 7
```

`IntUnaryOperator` và `IntBinaryOperator` giúp giảm các chuyển đổi đối tượng trong những đường xử lý số nguyên chuyên biệt. Tuy nhiên, loại primitive vẫn có giới hạn tràn số; `square` ở trên có thể cho kết quả sai nếu `number * number` vượt phạm vi `int`.

Một số giao diện nguyên thủy có phép hợp thành riêng và trả về lại giao diện nguyên thủy, ví dụ `IntUnaryOperator.andThen` trả `IntUnaryOperator`. Đó là khác biệt với `UnaryOperator<T>` vốn thừa hưởng `Function.andThen` trả `Function`.

## 12. Những nhầm lẫn thường gặp

**“UnaryOperator chỉ là phép cộng một.”** Không đúng. “Unary” nghĩa là **một toán hạng**, có thể chuẩn hóa, đổi chữ hoa, áp dụng giảm giá, làm tròn hoặc tạo bản sao của cùng một kiểu.

**“BinaryOperator chỉ dùng cho toán học.”** Không đúng. Nó còn có thể ghép chuỗi, kết hợp tập hợp, chọn phần tử theo comparator hoặc gộp hai đối tượng nghiệp vụ.

**“Đầu ra cùng kiểu nên không thể thay đổi giá trị.”** Không đúng. `String → String` có thể làm sạch chuỗi; `Money → Money` có thể thay đổi số tiền. Generic chỉ nói về kiểu, không nói về bằng nhau.

**“Một BinaryOperator luôn phù hợp cho reduce song song.”** Không đúng. Phải xét tính kết hợp, phần tử đơn vị và tác dụng phụ. Phép trừ là phản ví dụ kinh điển.

**“`UnaryOperator` và `Function<T, T>` là cùng một kiểu.”** Không đúng ở cấp hệ thống kiểu Java. `UnaryOperator` là một kiểu con; `Function` tổng quát không thể gán ngược mà không thích ứng.

**“`andThen` của UnaryOperator trả lại UnaryOperator.”** Không đúng với giao diện generic này: phương thức kế thừa từ `Function` trả `Function`. Muốn một `UnaryOperator`, có thể viết lambda mới với chữ ký phù hợp.

**“Operator là hàm thuần mặc định.”** Không đúng. Một lambda có thể ghi log, thay đổi biến ngoài, sửa danh sách hoặc truy cập mạng. Functional interface không áp đặt pure function.

**“`minBy` chỉ dùng cho số.”** Không đúng. Nó làm việc với bất kỳ `T` có `Comparator<? super T>` tương ứng.

**“`reduce` luôn có kết quả khi danh sách rỗng.”** Chỉ overload có identity trả `T` với giá trị đơn vị ban đầu. `reduce(BinaryOperator<T>)` trả `Optional<T>` vì có thể không tồn tại giá trị để gộp.

**“Method reference tự động sửa lỗi null.”** Không đúng. `String::trim` vẫn có thể ném `NullPointerException` khi nhận receiver null. Nếu null là trạng thái được phép, phải xử lý theo hợp đồng dữ liệu.

## 13. Bài tập vận dụng

### Bài 1 — Chọn đúng giao diện

Hãy chọn `UnaryOperator`, `BinaryOperator`, `Function` hoặc `BiFunction` cho từng chức năng:

1. Chuẩn hóa một `String` rồi trả một `String`.
2. Lấy độ dài của một `String` dưới dạng `Integer`.
3. Ghép hai `String` thành một `String`.
4. So sánh hai `Integer` và trả một `Boolean`.
5. Nhận một `MoneyVnd` và trả `MoneyVnd` sau khuyến mãi.

**Gợi ý đáp án:** (1) `UnaryOperator<String>`; (2) `Function<String, Integer>`; (3) `BinaryOperator<String>`; (4) `BiFunction<Integer, Integer, Boolean>` hoặc `BiPredicate<Integer, Integer>` nếu mục đích là điều kiện; (5) `UnaryOperator<MoneyVnd>`.

### Bài 2 — Dự đoán thứ tự hợp thành

Cho:

```java
UnaryOperator<Integer> minusTwo = value -> value - 2;
UnaryOperator<Integer> triple = value -> value * 3;

Function<Integer, Integer> a = minusTwo.andThen(triple);
Function<Integer, Integer> b = minusTwo.compose(triple);

System.out.println(a.apply(5));
System.out.println(b.apply(5));
```

Hãy tính kết quả trước khi chạy. **Đáp án:** `a.apply(5) = (5 - 2) * 3 = 9`, còn `b.apply(5) = (5 * 3) - 2 = 13`. Thứ tự các bước không thể tự ý đảo.

### Bài 3 — Nhận diện phép reduce không hợp lệ

Giả sử có:

```java
BinaryOperator<Integer> subtract = (left, right) -> left - right;
int value = List.of(10, 3, 2).stream().reduce(0, subtract);
```

Vì sao không nên đổi thành `parallelStream()` rồi kỳ vọng cùng kết quả? Hãy chỉ ra tính chất đại số bị vi phạm và đề xuất một phép gộp có đơn vị và tính kết hợp, chẳng hạn phép cộng `Integer::sum` với identity `0`.

### Bài 4 — Dùng minBy cho đối tượng nghiệp vụ

Giả sử:

```java
record Product(String sku, long priceVnd) {}
```

Hãy tạo `Comparator<Product>` theo `priceVnd` rồi dùng `BinaryOperator.minBy` để chọn sản phẩm có giá thấp hơn trong hai sản phẩm. Sau đó dùng `Stream.reduce` với toán tử ấy để tìm sản phẩm rẻ nhất trong danh sách có thể rỗng. Bạn sẽ trả về kiểu gì nếu không dùng identity?

**Gợi ý đáp án:**

```java
Comparator<Product> byPrice =
        Comparator.comparingLong(Product::priceVnd);

BinaryOperator<Product> cheaper =
        BinaryOperator.minBy(byPrice);

Optional<Product> cheapest = products.stream().reduce(cheaper);
```

Đây là `Optional<Product>` vì `products` có thể rỗng. Nếu hai giá bằng nhau, cần chính sách phá hòa nếu ứng dụng yêu cầu kết quả ổn định, ví dụ bổ sung so sánh theo `sku`.

### Bài 5 — Tìm tác dụng phụ

Hai phép biến đổi sau có cùng kiểu `UnaryOperator<List<Integer>>`. Hãy chỉ ra phép nào sửa danh sách đầu vào và vì sao nó gây rủi ro khi dùng trong pipeline nhiều bước:

```java
UnaryOperator<List<Integer>> mutate = values -> {
    values.add(1);
    return values;
};

UnaryOperator<List<Integer>> copyAndAppend = values -> {
    List<Integer> copy = new ArrayList<>(values);
    copy.add(1);
    return List.copyOf(copy);
};
```

**Đáp án:** `mutate` thay đổi trực tiếp `values`; `copyAndAppend` tạo danh sách mới, tránh làm thay đổi danh sách bên ngoài. Cả hai vẫn có cùng chữ ký kiểu; chính thân hàm quyết định có tác dụng phụ hay không.

### Bài 6 — Mở rộng chính sách báo giá

Ở ví dụ `PricingOperators`, hãy thêm `UnaryOperator<MoneyVnd> CAP_AT_500K`: nếu giá vượt `500.000` đồng thì đưa về `500.000`, ngược lại giữ nguyên. Hợp thành bước này **sau** phí vận chuyển bằng `andThen` và dự đoán kết quả với giỏ có tổng ban đầu `700.000` đồng. Sau đó cân nhắc: việc giới hạn tổng tiền sau phí vận chuyển có hợp lý về nghiệp vụ hay không? Một phép toán đúng kiểu vẫn có thể là **chính sách sai** nếu đặt ở bước không phù hợp.

### Câu hỏi tự kiểm tra

Một phép toán `(T, T) → T` có bảo đảm an toàn cho `parallelStream().reduce` không? **Không.** Nó chỉ bảo đảm hình dạng kiểu. Phải xét tính kết hợp, identity phù hợp khi có, tính thuần, trạng thái được chia sẻ và đặc điểm thứ tự của thao tác.

## 14. Tổng kết và nguyên tắc áp dụng

`UnaryOperator<T>` và `BinaryOperator<T>` giúp mô hình Java phát biểu rõ rằng một thao tác **giữ nguyên kiểu dữ liệu** qua một hoặc hai toán hạng. Chúng hữu ích khi biến đổi chuỗi, số tiền, đối tượng nghiệp vụ và khi gộp dữ liệu trong stream.

Khi thiết kế bằng phong cách hàm, hãy kiểm tra lần lượt:

1. Phép toán là **một ngôi** hay **hai ngôi**? Các kiểu đầu vào và đầu ra có thật sự giống nhau không?
2. Dùng giao diện chuyên biệt có giúp người đọc hiểu **hợp đồng nghiệp vụ** hay không?
3. Phép toán có thuần, không sửa dữ liệu đầu vào và không phụ thuộc trạng thái ẩn không?
4. Nếu hợp thành nhiều `UnaryOperator`, **thứ tự** nào mới đúng nghiệp vụ?
5. Nếu dùng `BinaryOperator` trong `reduce`, phép toán có **tính kết hợp**, phần tử đơn vị hợp lệ và có phù hợp khi xử lý song song không?
6. Nếu làm việc với số tiền, kiểu primitive hoặc đối tượng mutable, đã cân nhắc **tràn số, làm tròn, bất biến và hiệu năng** chưa?

Chọn đúng operator giúp khai báo kiểu diễn đạt gần với ý nghĩa của phép tính. Nhưng giá trị lớn hơn của lập trình hàm nằm ở những quyết định đi kèm: tạo hàm thuần dễ suy luận, giữ dữ liệu bất biến khi phù hợp, hợp thành có chủ đích và kiểm soát tác dụng phụ tại ranh giới rõ ràng.
