# Cú pháp lambda và các dạng thân biểu thức hoặc khối lệnh

**Lambda expression** trong Java là cách viết ngắn gọn một hành vi có thể truyền cho hàm khác, lưu trong biến hoặc dùng để cấu hình xử lý dữ liệu. Thay vì luôn tạo một lớp ẩn danh chỉ để cài đặt một phương thức, ta có thể mô tả trực tiếp **tham số** và **phần thân tính toán** của hành vi ấy.

Trong **lập trình hàm (Functional Programming)**, lambda đặc biệt hữu ích khi làm việc với **hàm bậc cao**, `map`, `filter`, `reduce` và phép hợp thành. Tuy nhiên, **có cú pháp lambda không đồng nghĩa một hàm là thuần khiết**: mã bên trong vẫn có thể sửa đối tượng, ghi tệp, ném ngoại lệ hoặc gọi mạng. Muốn sử dụng an toàn cần nắm chính xác cú pháp, kiểu đích, kết quả trả về và quy tắc phạm vi biến.

Bài này tập trung vào **cú pháp lambda trong Java**, đặc biệt là hai dạng thân lambda: **thân biểu thức** (*expression body*) và **thân khối lệnh** (*block body*). Các ví dụ chủ yếu sử dụng khả năng có từ **Java 8**; những cú pháp mới hơn như `var` trong danh sách tham số lambda sẽ được ghi rõ phiên bản.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc và viết cú pháp lambda theo dạng `(parameters) -> body`.
2. Chọn cú pháp đúng cho lambda không tham số, một tham số hoặc nhiều tham số; hiểu khi nào có thể bỏ ngoặc và kiểu tham số.
3. Phân biệt cách trả kết quả của **thân biểu thức** và **thân khối lệnh**, đặc biệt với lambda có kết quả `void`.
4. Giải thích **functional interface**, **SAM** (*single abstract method*) và **target typing**.
5. Sử dụng lambda với `Predicate`, `Function`, `Consumer`, `Supplier`, `Comparator` và Stream API.
6. Tránh lỗi thường gặp về `return`, khai báo kiểu, bắt biến ngoài (*capture*), `this` và ngoại lệ được kiểm tra (*checked exception*).

## 1. Hình dạng tổng quát của lambda

Một biểu thức lambda Java thường có dạng:

```java
(thamSo1, thamSo2, ...) -> bieuThuc

(thamSo1, thamSo2, ...) -> {
    // Nhiều câu lệnh.
}
```

Trong đó:

- Phần **bên trái `->`** khai báo danh sách tham số.
- Ký hiệu **`->`** phân cách danh sách tham số và phần thân.
- Phần **bên phải `->`** là **một biểu thức** hoặc **một khối lệnh** nằm trong cặp ngoặc nhọn `{ }`.
- Kiểu kết quả của lambda được suy ra trong ngữ cảnh kiểu đích và cách viết thân lambda, **không** khai báo kiểu trả về ở trước `->` như phương thức thông thường.

Ví dụ:

```java
import java.util.function.IntUnaryOperator;

class Example {
    public static void main(String[] args) {
        IntUnaryOperator square = x -> x * x;
        System.out.println(square.applyAsInt(4)); // 16
    }
}
```

`x -> x * x` nói rằng “nhận `x` rồi tính `x * x`”. Kiểu `int` của `x` và kết quả được xác định từ `IntUnaryOperator`, một functional interface nhận và trả `int`.

### 1.1. Lambda là biểu thức, không phải một phương thức được khai báo

```java
import java.util.function.Function;

class Names {
    static String normalize(String value) {
        return value.trim().toLowerCase();
    }

    static void demo() {
        Function<String, String> f = text ->
                text.trim().toLowerCase();
    }
}
```

Trong ví dụ:

- `normalize` là một **phương thức** có tên.
- `text -> text.trim().toLowerCase()` là một **biểu thức lambda**.
- `f` là biến mang một đối tượng có thể gọi qua phương thức `apply` của `Function`.

Không nên hiểu lambda như “một phương thức tự do” đứng ngoài hệ thống kiểu Java. Lambda phải có **kiểu đích tương thích**, thường là một functional interface.

## 2. Cú pháp danh sách tham số

### 2.1. Lambda không có tham số

Với **0 tham số**, cặp ngoặc `()` là bắt buộc:

```java
import java.util.function.Supplier;

Supplier<String> greeting = () -> "Xin chào";

String text = greeting.get(); // "Xin chào"
```

Biểu thức `() -> "Xin chào"` phù hợp với `Supplier<String>` vì phương thức trừu tượng `get()` không nhận đối số và trả `String`.

```java
Runnable task = () -> System.out.println("Đang chạy");

task.run(); // In: Đang chạy
```

`Runnable.run()` không nhận đối số và trả `void`, nên phần thân có thể là một lời gọi phương thức thích hợp với kiểu `void`.

### 2.2. Lambda có đúng một tham số

Nếu tên tham số được **suy luận kiểu** và chỉ có **một tham số**, có thể bỏ ngoặc tròn:

```java
import java.util.function.Predicate;

Predicate<String> isBlank = s -> s.isBlank();
```

Có thể giữ ngoặc, kết quả không đổi:

```java
Predicate<String> isBlankAgain = (s) -> s.isBlank();
```

Khi **khai báo kiểu tường minh**, phải dùng ngoặc:

```java
Predicate<String> isEmpty = (String s) -> s.isEmpty();

// KHÔNG hợp lệ:
// Predicate<String> invalid = String s -> s.isEmpty();
```

`String.isBlank()` có từ **Java 11**. Nếu nhắm Java 8, có thể dùng điều kiện khác, chẳng hạn `s.trim().isEmpty()`, với lưu ý hai cách không hoàn toàn đồng nghĩa cho mọi ký tự Unicode.

### 2.3. Lambda có từ hai tham số

Nếu có nhiều tham số, **bắt buộc** dùng ngoặc tròn:

```java
import java.util.function.BinaryOperator;
import java.util.function.BiPredicate;

BinaryOperator<Integer> add = (a, b) -> a + b;
BiPredicate<String, String> same =
        (left, right) -> left.equals(right);

int total = add.apply(2, 3);     // 5
boolean equal = same.test("a", "a"); // true
```

Viết kiểu rõ ràng cũng hợp lệ:

```java
BinaryOperator<Integer> addExplicit =
        (Integer a, Integer b) -> a + b;
```

Tuy nhiên, **không trộn tham số khai báo kiểu tường minh và tham số suy luận kiểu** trong cùng danh sách:

```java
// KHÔNG hợp lệ:
// BinaryOperator<Integer> bad =
//         (Integer a, b) -> a + b;
```

Chọn **tất cả suy luận kiểu** hoặc **tất cả khai báo kiểu**. Sự nhất quán này giúp bộ biên dịch phân tích danh sách tham số một cách xác định.

### 2.4. Dùng `var` trong tham số lambda (Java 11 trở lên)

Từ Java 11, có thể sử dụng `var` cho các tham số lambda:

```java
BinaryOperator<Integer> addWithVar =
        (var left, var right) -> left + right;
```

Đây vẫn là **suy luận kiểu từ kiểu đích**, không phải kiểu động. Cần dùng `var` **cho tất cả tham số trong cùng danh sách** nếu đã chọn dạng này:

```java
// KHÔNG hợp lệ:
// BinaryOperator<Integer> bad =
//         (var left, right) -> left + right;

// KHÔNG hợp lệ:
// BinaryOperator<Integer> bad2 =
//         (var left, Integer right) -> left + right;
```

`var` thường hữu ích khi cần gắn annotation lên tham số có kiểu suy luận. Nó không phải yêu cầu bắt buộc; trong nhiều đoạn lambda ngắn, `(a, b) -> ...` dễ đọc hơn.

### 2.5. Bảng ghi nhớ

| Số tham số | Cú pháp hợp lệ | Ghi chú |
|---|---|---|
| 0 | `() -> 42` | Ngoặc tròn bắt buộc |
| 1, suy luận kiểu | `x -> x + 1` | Có thể bỏ ngoặc |
| 1, suy luận kiểu | `(x) -> x + 1` | Có thể giữ ngoặc |
| 1, tường minh | `(int x) -> x + 1` | Phải dùng ngoặc |
| 2, suy luận kiểu | `(a, b) -> a + b` | Phải dùng ngoặc |
| 2, tường minh | `(int a, int b) -> a + b` | Tất cả tham số có kiểu |
| 2, `var` | `(var a, var b) -> a + b` | Java 11 trở lên |

## 3. Thân biểu thức (*expression body*)

**Thân biểu thức** viết trực tiếp một biểu thức phía sau `->`, không bọc trong `{ }`:

```java
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.IntUnaryOperator;

IntUnaryOperator doubleIt = n -> n * 2;
Function<String, Integer> length = s -> s.length();
Predicate<Integer> positive = n -> n > 0;
```

Với kiểu đích có phương thức trừu tượng trả giá trị, **giá trị của biểu thức trở thành kết quả** của lambda. Không viết `return` ở dạng này:

```java
IntUnaryOperator valid = n -> n + 1;

// KHÔNG hợp lệ: return là câu lệnh, không phải biểu thức.
// IntUnaryOperator invalid = n -> return n + 1;
```

Trong thân biểu thức cũng **không thêm dấu chấm phẩy** để kết thúc một câu lệnh bên trong thân. Dấu `;` ở cuối thường dùng để **kết thúc toàn bộ khai báo biến/lời gọi**:

```java
IntUnaryOperator increment = n -> n + 1;
//                                   ^^^^^ biểu thức
//                                         ^ dấu ; kết thúc khai báo
```

### 3.1. Biểu thức trả giá trị khác với câu lệnh có tác dụng phụ

Java có một nhóm biểu thức được phép dùng như **câu lệnh biểu thức** (*statement expressions*), chẳng hạn:

- Lời gọi phương thức: `System.out.println("Hi")`, `list.add("x")`.
- Phép gán: `counter = 3`.
- Tăng/giảm một đơn vị: `i++`, `--i`.
- Tạo đối tượng bằng `new`.

Một lambda **trả `void`** có thể dùng thân biểu thức là *statement expression* phù hợp:

```java
import java.util.function.Consumer;

Consumer<String> printer = text -> System.out.println(text);
printer.accept("Hello"); // In: Hello
```

Nhưng không phải biểu thức nào cũng hợp lệ cho một functional interface trả `void`:

```java
Consumer<Integer> printDouble = n ->
        System.out.println(n * 2); // Hợp lệ.

// KHÔNG hợp lệ: n + 1 không phải statement expression.
// Consumer<Integer> invalid = n -> n + 1;
```

Với `Function<Integer,Integer>` hoặc `IntUnaryOperator`, biểu thức `n + 1` lại hợp lệ vì functional interface đó **cần trả giá trị**.

### 3.2. Một lời gọi phương thức có kết quả vẫn có thể dùng cho `void`

Đây là điểm dễ nhầm trong Java: lời gọi phương thức là *statement expression*, nên có thể **bỏ qua giá trị trả về** khi kiểu đích cần `void`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.Function;

Consumer<List<String>> addOnly = list -> list.add("new");
Function<List<String>, Boolean> reportChange =
        list -> list.add("new");

List<String> items = new ArrayList<>();
addOnly.accept(items);                    // Không sử dụng boolean.
boolean changed = reportChange.apply(items); // Lấy boolean.
```

`List.add` trả `boolean`, nhưng trong `Consumer` kết quả đó được bỏ qua. **Kiểu đích** quyết định lambda được dùng với hợp đồng trả giá trị hay `void`; nó không chỉ phụ thuộc kiểu của biểu thức con.

Điểm cần chú ý về lập trình hàm: `list.add` **sửa mảng/danh sách đang có**, nên dù nó được viết bằng lambda, đây **không phải một phép biến đổi thuần khiết**.

## 4. Thân khối lệnh (*block body*)

Nếu cần nhiều câu lệnh, khai báo biến cục bộ, rẽ nhánh hoặc xử lý ngoại lệ, dùng cặp ngoặc nhọn:

```java
import java.util.function.Function;

Function<String, String> normalize = text -> {
    String trimmed = text.trim();
    String lower = trimmed.toLowerCase();
    return lower;
};
```

Thân khối lệnh là một **khối Java**. Khi kiểu đích yêu cầu một giá trị, ta cần **`return` tường minh** trên mọi đường đi hoàn thành bình thường theo yêu cầu của trình biên dịch:

```java
Function<Integer, String> classify = value -> {
    if (value > 0) {
        return "positive";
    }
    if (value < 0) {
        return "negative";
    }
    return "zero";
};
```

Ngược lại, một lambda có kết quả `void` **không được trả một giá trị**:

```java
Consumer<String> logger = message -> {
    if (message.isEmpty()) {
        return; // Được: dừng lambda trả void.
    }
    System.out.println(message);
};

// KHÔNG hợp lệ với Consumer<String>:
// Consumer<String> bad = s -> { return s.length(); };
```

### 4.1. Thân khối phải `return` đúng loại

Đối chiếu các dạng:

| Kiểu đích | Thân biểu thức | Thân khối |
|---|---|---|
| `Supplier<Integer>` | `() -> 42` | `() -> { return 42; }` |
| `IntUnaryOperator` | `n -> n + 1` | `n -> { return n + 1; }` |
| `Runnable` | `() -> System.out.println("Hi")` | `() -> { System.out.println("Hi"); }` |
| `Consumer<String>` | `s -> System.out.println(s)` | `s -> { System.out.println(s); }` |

Một số cách viết **không hợp lệ**:

```java
import java.util.function.Supplier;

// Không trả giá trị khi kiểu đích cần Integer:
// Supplier<Integer> noReturn = () -> {
//     int x = 4;
// };

// "return;" không trả Integer:
// Supplier<Integer> emptyReturn = () -> { return; };

// Trả giá trị không phù hợp với Runnable.run() trả void:
// Runnable wrongValue = () -> { return 5; };
```

**Quy tắc thực hành:** khi đổi `x -> expression` sang `x -> { ... }` cho một hàm **có kết quả**, hãy nhớ thêm `return expression;`, trừ những tình huống khối kết thúc đột ngột như luôn ném ngoại lệ.

### 4.2. Dấu `;` trong thân khối

Đoạn sau có **hai vai trò** của dấu chấm phẩy:

```java
Function<Integer, Integer> plusOne = n -> {
    int result = n + 1;   // Kết thúc câu lệnh khai báo cục bộ.
    return result;        // Kết thúc câu lệnh return.
};                        // Kết thúc khai báo biến plusOne.
```

Đừng quên dấu `;` sau `}` khi toàn bộ lambda là **biểu thức khởi tạo biến**. Nếu lambda nằm trong một lời gọi phương thức thì cú pháp kết thúc sẽ phụ thuộc lời gọi đó:

```java
List<String> names = new java.util.ArrayList<>();
names.forEach(name -> {
    System.out.println(name);
});
```

### 4.3. Dùng thân khối khi nào?

Thân biểu thức thường phù hợp nếu phép biến đổi **ngắn và rõ ràng**:

```java
Function<String, Integer> length = text -> text.length();
```

Thân khối phù hợp khi phải **đặt tên cho kết quả trung gian**, rẽ nhánh hoặc đưa nhiều thao tác ra để đọc được:

```java
Function<String, Integer> parseNonNegative = text -> {
    int parsed = Integer.parseInt(text.trim());
    if (parsed < 0) {
        throw new IllegalArgumentException("Giá trị phải >= 0");
    }
    return parsed;
};
```

Đoạn trên có thể ném `NumberFormatException` hoặc `IllegalArgumentException`. **Việc dùng block không tự chuyển ngoại lệ thành giá trị `Result`**, cũng không biến nó thành pure function nếu nó thao tác với trạng thái ngoài.

## 5. Dạng khối tương thích `void` và dạng khối tương thích giá trị

Java có quy tắc hình thức để kiểm tra một thân khối lambda có tương thích với kiểu trả về của functional interface hay không:

- **Void-compatible block**: mọi câu lệnh `return` trong khối, nếu có, đều ở dạng `return;` không mang giá trị.
- **Value-compatible block**: khối không thể hoàn thành bình thường và mọi câu lệnh `return` đều trả một **biểu thức**.

Ví dụ:

```java
Runnable r = () -> {
    System.out.println("Done");
};

java.util.function.Supplier<Integer> s = () -> {
    return 42;
};
```

Một khối `void` có thể không có lệnh `return`. Một khối trả giá trị thường có ít nhất một lệnh `return expression;` và các đường đi phù hợp đều phải cho ra giá trị, ngoại trừ những đường đi ném ngoại lệ.

Không được **trộn** hai kiểu `return` trong cùng một thân khối:

```java
// KHÔNG hợp lệ:
// java.util.function.Function<Integer, Integer> invalid = n -> {
//     if (n < 0) return;
//     return n + 1;
// };
```

### 5.1. Đừng nhầm lambda thân biểu thức với khối chỉ có một câu lệnh

Hai cách sau biểu diễn phép tính tương đương trong trường hợp hàm thuần khiết:

```java
IntUnaryOperator a = x -> x + 1;
IntUnaryOperator b = x -> { return x + 1; };
```

Nhưng cách sau **không phải cách viết tương đương** với thân biểu thức:

```java
// KHÔNG hợp lệ vì x + 1 không phải một câu lệnh Java độc lập:
// IntUnaryOperator c = x -> { x + 1; };
```

Trong khối lệnh, một phép toán số học đứng riêng như `x + 1;` không được Java chấp nhận như một câu lệnh biểu thức. Nếu cần kết quả, dùng `return x + 1;`.

### 5.2. Trường hợp đặc biệt: biểu thức có thể phù hợp cả hai kiểu

Một **method invocation** có giá trị trả về có thể phù hợp cả kiểu `void` lẫn kiểu có giá trị, tùy functional interface:

```java
import java.util.function.Function;
import java.util.function.Consumer;

Function<String, String> asValue = s -> s.trim();
Consumer<String> ignoreValue = s -> s.trim();
```

Trong `asValue`, `String.trim()` cung cấp giá trị `String`. Trong `ignoreValue`, kết quả bị bỏ qua. Lambda thứ hai thường không hữu ích vì `trim()` không sửa chuỗi ban đầu. Đây là ví dụ cho thấy **cú pháp hợp lệ chưa chắc thiết kế có ý nghĩa**.

## 6. Functional interface là kiểu đích của lambda

Một **functional interface** là interface có **đúng một phương thức trừu tượng cần cài đặt** (*single abstract method*, SAM) theo các quy tắc Java. Các phương thức `default` và `static` không làm mất tính chất đó; các phương thức có chữ ký tương ứng phương thức public của `Object` không được tính như một phương thức trừu tượng độc lập làm tăng số lượng.

Ví dụ:

```java
@FunctionalInterface
interface Rule {
    boolean test(int value);

    default String label() {
        return "rule";
    }

    static Rule greaterThan(int threshold) {
        return value -> value > threshold;
    }
}

class RuleDemo {
    static void run() {
        Rule positive = value -> value > 0;
        Rule aboveTen = Rule.greaterThan(10);

        System.out.println(positive.test(3)); // true
        System.out.println(aboveTen.test(9)); // false
    }
}
```

Annotation `@FunctionalInterface` giúp trình biên dịch phát hiện việc vô tình phá hợp đồng bằng cách thêm một phương thức trừu tượng không tương thích. Nó **không bắt buộc** để interface đủ điều kiện là functional interface.

### 6.1. Một số functional interface thường dùng

| Interface | Phương thức SAM | Ý nghĩa | Ví dụ lambda |
|---|---|---|---|
| `Predicate<T>` | `boolean test(T t)` | Kiểm tra điều kiện | `n -> n > 0` |
| `Function<T,R>` | `R apply(T t)` | Biến đổi giá trị | `s -> s.length()` |
| `Consumer<T>` | `void accept(T t)` | Tiêu thụ giá trị | `s -> System.out.println(s)` |
| `Supplier<T>` | `T get()` | Cung cấp giá trị | `() -> "ok"` |
| `BiFunction<T,U,R>` | `R apply(T t,U u)` | Biến đổi hai đối số | `(a,b) -> a+b` |
| `UnaryOperator<T>` | `T apply(T t)` | Biến đổi giữ kiểu | `s -> s.trim()` |
| `BinaryOperator<T>` | `T apply(T a,T b)` | Kết hợp hai giá trị cùng kiểu | `(a,b) -> a+b` |
| `Comparator<T>` | `int compare(T a,T b)` | So sánh thứ tự | `(a,b) -> a.length()-b.length()` |
| `Runnable` | `void run()` | Thực hiện hành động | `() -> work()` |

Lưu ý: các ví dụ về `Comparator` phải bảo đảm **hợp đồng so sánh**. Với độ dài chuỗi, nên dùng `Integer.compare(a.length(), b.length())` thay vì trừ trực tiếp để tránh lỗi tràn trong những miền `int` tổng quát.

### 6.2. Khi nào lambda không dùng được?

Interface có nhiều phương thức trừu tượng độc lập không phải SAM:

```java
interface PairOperations {
    int add(int a, int b);
    int multiply(int a, int b);
}

// KHÔNG hợp lệ: PairOperations không phải functional interface.
// PairOperations p = (a, b) -> a + b;
```

Một lambda không thể tự quyết định nó đang cài đặt phương thức nào trong hai phương thức ấy.

## 7. Target typing và suy luận kiểu trong Java

Trong Java, lambda là **biểu thức phụ thuộc ngữ cảnh kiểu** (*poly expression*). Trình biên dịch cần biết **target type** để xác định kiểu của các tham số, kiểu kết quả mong đợi và functional interface phù hợp.

```java
import java.util.function.Predicate;
import java.util.function.Function;

Predicate<String> nonEmpty = s -> !s.isEmpty();
Function<String, Integer> size = s -> s.length();
```

Cùng chữ `s`, nhưng trình biên dịch hiểu kiểu `String` thông qua `Predicate<String>` hoặc `Function<String,Integer>`.

### 7.1. Lambda không tự có kiểu độc lập để gán cho `var`

```java
// KHÔNG hợp lệ: thiếu target type cho lambda.
// var f = x -> x + 1;

java.util.function.IntUnaryOperator f = x -> x + 1;

// Hợp lệ: ép kiểu cung cấp target type cho biểu thức lambda.
var g = (java.util.function.IntUnaryOperator)
        (x -> x + 1);
```

Không được suy luận “lambda giống hàm JavaScript, cứ gán cho `var` là đủ”. Trong Java, phải có functional interface tương thích xuất hiện ở nơi cần thiết.

### 7.2. Kiểu đích có thể đến từ tham số phương thức

```java
import java.util.List;
import java.util.function.Predicate;

class Selection {
    static <T> long countMatching(
            List<T> items,
            Predicate<? super T> predicate
    ) {
        return items.stream().filter(predicate).count();
    }

    static void demo() {
        long count = countMatching(
                List.of("A", "", "B"),
                text -> !text.isEmpty()
        ); // 2
    }
}
```

Trong lời gọi `countMatching`, chữ ký phương thức cho biết đối số thứ hai phải tương thích với `Predicate<? super T>`. Nhờ đó, trình biên dịch suy luận tham số lambda và kiểm tra phần thân.

### 7.3. Overload có thể gây nhập nhằng

Nếu hai overload nhận hai functional interface có cùng hình dạng tham số và kết quả, cùng một lambda có thể phù hợp với cả hai:

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class OverloadExample {
    static void use(Callable<String> action) {}
    static void use(Supplier<String> action) {}

    static void demo() {
        // Có thể nhập nhằng vì hai overload đều phù hợp:
        // use(() -> "ready");

        // Cung cấp target type rõ ràng:
        use((Supplier<String>) () -> "ready");
    }
}
```

Đừng giải quyết nhập nhằng bằng cách thêm `var` vào tham số lambda. Cần làm rõ functional interface đích, chẳng hạn khai báo biến có kiểu, ép kiểu phù hợp hoặc thiết kế tên phương thức bớt gây hiểu nhầm.

## 8. Thực hành với Stream API

Stream API cho thấy lambda được dùng để **truyền hành vi** vào các thao tác bậc cao. Ta chia trách nhiệm:

- `filter` nhận `Predicate<T>` để chọn phần tử.
- `map` nhận `Function<T,R>` để biến đổi phần tử.
- `forEach` nhận `Consumer<T>` để thực hiện hành động với phần tử.
- `reduce` nhận phép gộp phù hợp để tổng hợp giá trị.

Ví dụ:

```java
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

class StreamExample {
    static List<String> normalizedNames(List<String> names) {
        return names.stream()
                .map(name -> name.trim())
                .filter(name -> !name.isEmpty())
                .map(name -> name.toLowerCase(Locale.ROOT))
                .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<String> result = normalizedNames(
                List.of("  Lan  ", " ", "AN ")
        );
        System.out.println(result); // [lan, an]
    }
}
```

Trong trường hợp này:

- `name -> name.trim()` là lambda **thân biểu thức** có giá trị `String`.
- `name -> !name.isEmpty()` là lambda **thân biểu thức** có giá trị `boolean`.
- `name -> name.toLowerCase(Locale.ROOT)` là phép biến đổi chuỗi sang chuỗi.

Các bước `map` và `filter` **không sửa các đối tượng `String` đầu vào** vì `String` là kiểu bất biến. Hàm trả về một danh sách kết quả mới được tạo bởi `collect`. Tuy nhiên, danh sách mới không mặc nhiên bất biến; nếu cần bảo đảm không thay đổi được thì phải chọn kiểu/bộ gom phù hợp.

### 8.1. Lambda thân khối trong `map`

Nếu logic có điều kiện:

```java
List<String> labels = List.of(2, -1, 0).stream()
        .map(n -> {
            if (n > 0) {
                return "positive";
            }
            if (n < 0) {
                return "negative";
            }
            return "zero";
        })
        .collect(Collectors.toList());

// [positive, negative, zero]
```

Đọc kiểu của lời gọi `map`: đây là một hàm **`Integer -> String`** nên thân khối phải trả một `String` trên những đường đi phù hợp.

### 8.2. Đừng đặt tác dụng phụ tùy tiện trong `map`

```java
// Không nên làm khi chỉ muốn biến đổi dữ liệu:
List<String> result = names.stream()
        .map(name -> {
            System.out.println("Đang xử lý: " + name);
            return name.trim();
        })
        .collect(Collectors.toList());
```

Về cú pháp, đoạn mã hợp lệ. Nhưng nó **gắn ghi log vào phép biến đổi dữ liệu**. Một số hậu quả:

- Việc thêm/bỏ bước trong pipeline có thể thay đổi số lần log được gọi.
- Với stream song song, thứ tự và luồng thực thi tác dụng phụ có thể khác mong đợi.
- Các thao tác trung gian của Stream là **lazy**: lambda chưa nhất thiết được gọi khi chỉ tạo pipeline; nó được thực thi khi có thao tác kết thúc thích hợp, và tối ưu hóa có thể ảnh hưởng số lần gọi.

**Cú pháp lambda là công cụ, tính thuần khiết là kỷ luật thiết kế.** Khi mục đích là biến đổi giá trị, nên dùng phép biến đổi không ghi trạng thái ngoài; đưa I/O và logging vào ranh giới được quản lý rõ ràng.

## 9. Phạm vi biến và “effectively final”

Lambda có thể **bắt (capture)** biến cục bộ từ phạm vi bao quanh, nhưng các biến cục bộ được dùng theo cách này phải là **`final` hoặc effectively final**: sau khi được gán giá trị, biến không bị gán lại.

```java
import java.util.function.IntUnaryOperator;

int factor = 3;
IntUnaryOperator multiply = value -> value * factor;

System.out.println(multiply.applyAsInt(4)); // 12
```

Biến `factor` không khai báo `final` nhưng không bị gán lại, nên được xem là *effectively final*.

```java
int factor = 3;
IntUnaryOperator multiply = value -> value * factor;

// KHÔNG hợp lệ nếu bỏ comment:
// factor = 4;
```

Nếu có gán lại `factor`, trình biên dịch không cho lambda capture biến đó.

### 9.1. Effectively final không làm đối tượng trở thành bất biến

Hạn chế này áp dụng cho **biến cục bộ được capture**, không phải lúc nào cũng bảo vệ trạng thái bên trong đối tượng mà biến tham chiếu đến:

```java
import java.util.ArrayList;
import java.util.List;

List<String> messages = new ArrayList<>();
Runnable addMessage = () -> messages.add("done");

addMessage.run();
System.out.println(messages); // [done]
```

Biến `messages` không bị **gán lại tham chiếu**, nhưng đối tượng `ArrayList` được tham chiếu vẫn có thể bị sửa. Do đó lambda trên có tác dụng phụ.

Trong phong cách hàm, nếu có thể hãy **trả ra dữ liệu mới** thay vì sửa cấu trúc đã tồn tại:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.UnaryOperator;

UnaryOperator<List<String>> appendDone = existing -> {
    List<String> copy = new ArrayList<>(existing);
    copy.add("done");
    return copy;
};

List<String> previous = List.of("start");
List<String> next = appendDone.apply(previous);

// previous: [start]
// next: [start, done]
```

Hàm trên tạo bản sao trước khi thêm phần tử. Trả về danh sách mới không tự bảo đảm **bất biến sâu** nếu phần tử là đối tượng có thể thay đổi, nhưng với ví dụ chứa `String` thì việc tái sử dụng các giá trị chuỗi là an toàn về nội dung.

### 9.2. `this` trong lambda khác lớp ẩn danh

Trong lambda, `this` (nếu được dùng trong ngữ cảnh instance) tham chiếu **đối tượng bao quanh**, không phải một “đối tượng lambda” có `this` riêng:

```java
class Greeter {
    private final String prefix;

    Greeter(String prefix) {
        this.prefix = prefix;
    }

    Runnable task() {
        return () -> System.out.println(this.prefix + " Hello");
    }
}
```

Với một **anonymous class**, `this` bên trong phương thức được cài đặt tham chiếu **đối tượng của lớp ẩn danh**. Vì vậy khi chuyển từ lớp ẩn danh sang lambda, cần kiểm tra những đoạn mã phụ thuộc vào `this`, `super` hoặc việc che khuất tên biến.

## 10. Lambda không tự xử lý checked exception

Java có **checked exceptions**: ngoại lệ được khai báo trong `throws` thường phải được bắt hoặc được phép khai báo tiếp. Nhiều functional interface trong `java.util.function` **không khai báo ngoại lệ được kiểm tra**, nên lambda dùng với chúng không thể tự do ném `IOException` ra ngoài.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

// KHÔNG hợp lệ nếu đọc tệp ném IOException
// mà không bắt hoặc thích ứng:
// Function<Path, String> reader =
//         path -> Files.readString(path);
```

Ở đây `Function.apply` không khai báo `throws IOException`. Có vài lựa chọn thiết kế:

### 10.1. Bắt lỗi tại ranh giới và trả kết quả có kiểu

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

record ReadResult(String content, IOException error) {
    boolean isSuccess() {
        return error == null;
    }
}

Function<Path, ReadResult> safeRead = path -> {
    try {
        return new ReadResult(Files.readString(path), null);
    } catch (IOException ex) {
        return new ReadResult(null, ex);
    }
};
```

`record` có từ **Java 16** ở dạng chính thức. Ví dụ dùng kiểu kết quả tối giản để minh họa; trong thư viện ứng dụng nên chọn kiểu hợp `Result` rõ ràng hơn nhằm tránh trạng thái không hợp lệ như cả `content` và `error` đều `null`.

### 10.2. Dùng functional interface có `throws`

```java
import java.io.IOException;

@FunctionalInterface
interface CheckedReader<T, R> {
    R read(T input) throws IOException;
}

CheckedReader<java.nio.file.Path, String> readFile =
        path -> java.nio.file.Files.readString(path);
```

Đây là một lựa chọn hợp lệ khi API gọi cần **truyền checked exception** qua hợp đồng. Tuy nhiên, `CheckedReader` không thay thế trực tiếp cho `Function<T,R>` trong mọi lời gọi Stream API; hai functional interface có phương thức trừu tượng với khai báo ngoại lệ khác nhau.

**Điểm chung:** lambda không thay đổi quy tắc checked exception của Java. Cách xử lý lỗi phải được chọn rõ ở ranh giới API.

## 11. Lambda và method reference

Khi lambda chỉ chuyển tiếp lời gọi cho một phương thức đã có, Java thường hỗ trợ cú pháp **method reference**:

```java
import java.util.function.Function;
import java.util.function.Consumer;

Function<String, Integer> length1 = s -> s.length();
Function<String, Integer> length2 = String::length;

Consumer<String> print1 = s -> System.out.println(s);
Consumer<String> print2 = System.out::println;
```

Hai cách mỗi cặp tương đương về việc áp dụng phương thức tới giá trị phù hợp. Method reference có thể ngắn và dễ hiểu khi tên phương thức đã mô tả tốt hành vi.

Những dạng method reference phổ biến:

| Cú pháp | Ý nghĩa | Ví dụ |
|---|---|---|
| `ClassName::staticMethod` | Chuyển tiếp phương thức static | `Integer::parseInt` |
| `object::instanceMethod` | Gọi trên đối tượng đã biết | `System.out::println` |
| `ClassName::instanceMethod` | Gọi trên đối tượng do tham số cung cấp | `String::trim` |
| `ClassName::new` | Gọi constructor | `ArrayList::new` |

Không nên ép mọi lambda thành method reference. Lambda có **thân khối**, điều kiện hoặc phép kết hợp nhiều bước thường dễ đọc hơn khi viết tường minh.

## 12. Những lỗi cú pháp phổ biến và cách sửa

| Lỗi | Ví dụ không hợp lệ hoặc gây hiểu nhầm | Cách sửa |
|---|---|---|
| Bỏ ngoặc khi không có tham số | `-> "ok"` | `() -> "ok"` |
| Bỏ ngoặc khi có nhiều tham số | `a, b -> a+b` | `(a,b) -> a+b` |
| Viết kiểu không có ngoặc | `int n -> n+1` | `(int n) -> n+1` |
| Trộn suy luận và kiểu tường minh | `(int a,b) -> a+b` | `(int a,int b) -> a+b` hoặc `(a,b) -> a+b` |
| Dùng `return` trực tiếp trong thân biểu thức | `n -> return n+1` | `n -> n+1` hoặc `n -> { return n+1; }` |
| Không trả giá trị trong block cần kết quả | `n -> { n+1; }` | `n -> { return n+1; }` |
| Trả giá trị trong block `void` | `() -> { return 1; }` cho `Runnable` | `() -> { return; }` hoặc `() -> { }` |
| Lambda không có target type | `var f = n -> n+1` | `IntUnaryOperator f = n -> n+1` |
| Gán lại biến cục bộ đã capture | `factor = 4` sau khi capture `factor` | Không gán lại; truyền cấu hình rõ ràng |
| Dùng callback ném checked exception trong `Function` | `p -> Files.readString(p)` | Bắt lỗi hoặc dùng interface khai báo `throws` |

### 12.1. Kiểm tra theo ba câu hỏi

Khi trình biên dịch báo lỗi gần `->`, hãy lần lượt kiểm tra:

1. **Có target type hợp lệ không?** Kiểu đích có đúng một phương thức trừu tượng tương thích?
2. **Danh sách tham số có hợp lệ không?** Ngoặc tròn, số tham số, kiểu tường minh/suy luận, quy tắc `var` đã đúng?
3. **Thân có hợp đồng trả kết quả phù hợp không?** Lambda trả `void` hay cần giá trị; thân expression hay block; mọi nhánh `return` hợp lệ?

Nếu cả ba đều đúng, tiếp tục kiểm tra phạm vi biến, generic inference, checked exceptions và khả năng overload nhập nhằng.

## 13. Thiết kế lambda dễ đọc và dễ kiểm thử

Cú pháp ngắn không phải tiêu chí duy nhất. Khi viết code, có thể chọn dựa trên vai trò của phép tính:

**Ưu tiên thân biểu thức cho phép biến đổi ngắn, thuần khiết:**

```java
Function<String, String> normalized = s -> s.trim();
Predicate<String> hasText = s -> !s.isBlank();
```

**Ưu tiên method riêng khi phép biến đổi có nhiều bước và một tên nghiệp vụ rõ:**

```java
static String normalizeSku(String sku) {
    String trimmed = sku.trim();
    return trimmed.toUpperCase(java.util.Locale.ROOT);
}

Function<String, String> normalizer = sku -> normalizeSku(sku);
// Có thể viết ngắn hơn: Function<String, String> normalizer = ClassName::normalizeSku;
```

**Ưu tiên block khi phải rẽ nhánh hoặc xử lý lỗi**, không phải chỉ vì thích đặt thêm ngoặc:

```java
Function<Integer, String> display = n -> {
    if (n == 0) {
        return "Không";
    }
    return n > 0 ? "Dương" : "Âm";
};
```

**Tách tác dụng phụ ở ranh giới:** thay vì nhét ghi log, cập nhật cơ sở dữ liệu hoặc gửi email vào `stream.map`, hãy tách phần biến đổi dữ liệu khỏi phần điều phối I/O. Các lambda vẫn có thể gọi I/O khi đó là mục tiêu rõ ràng, ví dụ `Consumer` trong một thao tác gửi thông báo.

### 13.1. Lambda không bảo đảm tính bất biến hoặc an toàn song song

```java
List<Integer> results = new java.util.ArrayList<>();

// KHÔNG NÊN: cập nhật ArrayList dùng chung từ parallelStream.
// numbers.parallelStream().forEach(n -> results.add(n * 2));
```

`ArrayList` không được đồng bộ để cập nhật đồng thời theo cách trên. Với một pipeline biến đổi, cách phù hợp hơn là dùng `map` rồi một phép gom dữ liệu thích hợp:

```java
List<Integer> doubled = java.util.List.of(1, 2, 3)
        .parallelStream()
        .map(n -> n * 2)
        .collect(java.util.stream.Collectors.toList());
```

Ở đây phép biến đổi `n -> n * 2` không sửa trạng thái ngoài. Mã dễ suy luận hơn, nhưng **song song không mặc nhiên nhanh hơn**: tập dữ liệu nhỏ, chi phí điều phối và tính chất phép toán vẫn ảnh hưởng hiệu năng.

### 13.2. Làm rõ phiên bản Java khi dạy hoặc phát hành API

| Tính năng | Mốc phiên bản cần lưu ý |
|---|---|
| Lambda expression, functional interfaces, Stream API | Java 8 |
| `List.of(...)` | Java 9 |
| `String.isBlank()`, `var` trong tham số lambda | Java 11 |
| `record` dạng chính thức | Java 16 |

Khi làm việc trên codebase cũ, không nên lấy một ví dụ Java 17 rồi mặc định mọi cú pháp đều chạy trên Java 8. Bài học phân biệt những ví dụ chỉ dùng Java 8 và những ví dụ cần Java mới hơn.

## 14. Bài tập tự kiểm tra

**Câu 1.** Viết một lambda không tham số trả chuỗi `"ready"` bằng kiểu `Supplier<String>`. Cú pháp `-> "ready"` có hợp lệ không?

**Câu 2.** Viết hai cách tương đương cho hàm tăng một: một **thân biểu thức**, một **thân khối**. Cả hai có kiểu `IntUnaryOperator`.

**Câu 3.** Vì sao `Consumer<Integer> c = n -> n + 1;` không hợp lệ, còn `Consumer<Integer> c = n -> System.out.println(n + 1);` lại hợp lệ?

**Câu 4.** Chỉnh sửa lambda sai: `(String a, b) -> a + b` để có thể gán vào `BinaryOperator<String>`.

**Câu 5.** Viết lambda `Predicate<String>` kiểm tra chuỗi không rỗng sau khi `trim`, sử dụng Java 8. Lambda này có cần block không?

**Câu 6.** Một `Function<Integer,String>` dùng block để trả `"even"` nếu số chẵn và `"odd"` nếu số lẻ. Viết thân đúng với `return` trên các nhánh.

**Câu 7.** Vì sao `var f = x -> x * 2;` không hợp lệ? Hãy cung cấp một khai báo có kiểu đích rõ ràng.

**Câu 8.** Biến `factor` được lambda capture, rồi gán lại `factor = 10` ở dòng dưới. Vì sao bị lỗi biên dịch? Nếu `factor` là tham chiếu tới một `ArrayList` và ta sửa nội dung danh sách thì có còn bị compiler ngăn theo cùng quy tắc không?

**Câu 9.** Chuyển `s -> s.trim()` thành method reference tương ứng và cho biết kiểu đích phù hợp.

**Câu 10.** Tại sao không nên sử dụng `parallelStream().forEach(x -> sharedList.add(x))` với `ArrayList` dùng chung? Viết hướng làm phù hợp hơn cho trường hợp chỉ muốn tạo một danh sách mới.

**Câu 11.** Vì sao lambda `path -> Files.readString(path)` thường không thể gán trực tiếp cho `Function<Path,String>`? Nêu hai hướng xử lý.

<details>
<summary>Đáp án gợi ý</summary>

1. `Supplier<String> s = () -> "ready";`. Không; 0 tham số phải có `()`.
2. `IntUnaryOperator a = n -> n + 1;` và `IntUnaryOperator b = n -> { return n + 1; };`.
3. `n + 1` không phải statement expression nên không phù hợp với lambda trả `void`; `System.out.println(...)` là lời gọi phương thức, có thể dùng làm statement expression.
4. `(String a, String b) -> a + b` hoặc `(a, b) -> a + b` với kiểu đích `BinaryOperator<String>`.
5. `Predicate<String> p = s -> !s.trim().isEmpty();`. Không cần block.
6. `n -> { if (n % 2 == 0) return "even"; return "odd"; }`.
7. Lambda cần functional interface đích. Ví dụ `IntUnaryOperator f = x -> x * 2;`.
8. Biến cục bộ được capture phải final/effectively final. Nếu tham chiếu tới `ArrayList` không bị gán lại, vẫn có thể sửa nội dung danh sách; đó là tác dụng phụ và không được quy tắc effectively final ngăn lại.
9. `String::trim`; chẳng hạn `Function<String,String> trim = String::trim;`.
10. `ArrayList` dùng chung không được bảo vệ trước các cập nhật đồng thời. Có thể dùng `numbers.parallelStream().map(x -> x * 2).collect(Collectors.toList())`.
11. `Files.readString` có thể ném checked `IOException`, trong khi `Function.apply` không khai báo lỗi ấy. Có thể bắt và chuyển thành giá trị lỗi có kiểu, hoặc định nghĩa functional interface phù hợp có `throws IOException`.

</details>

## Ghi nhớ

- Lambda Java có dạng **`(parameters) -> expression`** hoặc **`(parameters) -> { statements }`**.
- **Thân biểu thức** dùng giá trị biểu thức làm kết quả nếu kiểu đích cần giá trị; **không dùng `return`** trực tiếp bên phải `->`.
- **Thân khối** cần `return value;` trên các đường đi tương ứng khi kiểu đích cần kết quả; với `void` có thể dùng `return;` hoặc không có `return`.
- **Không tham số** phải dùng `()`; **một tham số suy luận kiểu** có thể bỏ ngoặc; **nhiều tham số** phải có ngoặc; không trộn kiểu tường minh và suy luận trong cùng danh sách.
- Lambda cần **functional interface (SAM)** làm **target type**, và có thể capture biến cục bộ chỉ khi chúng `final` hoặc *effectively final*.
- Lambda giúp diễn đạt hàm bậc cao và pipeline, nhưng **cú pháp lambda không tự bảo đảm pure function, dữ liệu bất biến, an toàn song song hay xử lý ngoại lệ**.
