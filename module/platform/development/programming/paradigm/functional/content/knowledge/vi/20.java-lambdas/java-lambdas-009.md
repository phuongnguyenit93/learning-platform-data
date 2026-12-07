# Phân giải nạp chồng, ép kiểu và trường hợp lambda gây mơ hồ

Trong Java, biểu thức lambda giúp truyền hành vi như một giá trị: bộ lọc cho `Stream`, bộ so sánh cho thao tác sắp xếp, callback xử lý sự kiện hoặc một phép tính được trì hoãn. Nhưng khác với một biểu thức có kiểu hiển nhiên như `42` hay `"hello"`, **một lambda trong Java thường cần ngữ cảnh để biết nó thuộc kiểu nào**. Khi một phương thức có nhiều phiên bản nạp chồng (*overload*) cùng nhận functional interface, trình biên dịch có thể không biết nên gán lambda cho phiên bản nào.

Ví dụ, hai functional interface đều mô tả một hàm không tham số trả `String`:

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class Example {
    static void choose(Supplier<String> supplier) {
        System.out.println("Supplier");
    }

    static void choose(Callable<String> callable) {
        System.out.println("Callable");
    }

    static void demo() {
        // KHÔNG BIÊN DỊCH: lambda phù hợp với cả hai overload.
        // choose(() -> "hello");

        // Có kiểu đích tường minh nên không còn mơ hồ.
        choose((Supplier<String>) () -> "hello");
    }
}
```

Bài thuộc chương **Lambda trong Java** của module **FUNCTIONAL_PROGRAMMING**. Nội dung đặt lambda trong tư duy lập trình hàm: hàm bậc cao, hợp thành, kiểu dữ liệu, tính thuần và tác dụng phụ. Trọng tâm học thuật là **cách Java chọn functional interface làm kiểu đích**, **các trường hợp overload trở nên mơ hồ**, **vai trò của cast** và **thiết kế API để tránh phụ thuộc vào các suy đoán khó đọc**.

**Phạm vi:** ví dụ sử dụng cú pháp lambda và functional interface có từ **Java 8** trừ khi ghi rõ phiên bản cao hơn. Để tập trung vào quy tắc, một số snippet là ví dụ độc lập; những lệnh **không biên dịch** luôn được chú thích hoặc đặt ở dạng comment. Đây là bài giảng về hành vi hệ kiểu và trình biên dịch, không phải lời khuyên dùng ép kiểu bừa bãi để mã vượt qua mọi lỗi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện functional interface và giải thích vì sao một lambda là biểu thức **phụ thuộc kiểu đích** (*target-typed expression*).
2. Nêu các bước khái quát trong phân giải nạp chồng: xác định ứng viên, xét khả năng áp dụng và chọn phương thức cụ thể nhất.
3. Phân biệt lambda **tương thích với `void`** và **tương thích với giá trị**; hiểu vì sao một method invocation expression có thể phù hợp với cả hai.
4. Phân tích sự mơ hồ giữa hai SAM cùng chữ ký, giữa `Consumer` và `Function`, cũng như trường hợp dùng method reference.
5. Giải quyết mơ hồ bằng biến có kiểu, cast đến functional interface, lambda dạng khối hoặc API tách tên.
6. Hiểu giới hạn của kiểu tham số viết tường minh, `var`, generic inference và type erasure khi thiết kế overload.
7. Đánh giá các rủi ro liên quan đến tính thuần, closure, checked exception và khả năng bảo trì API.

## 1. Functional interface là kiểu đích của lambda

Java không định nghĩa một “kiểu lambda chung” để mọi biểu thức lambda tự đứng độc lập. Lambda được diễn giải thành một **đối tượng có kiểu functional interface tương thích** theo ngữ cảnh.

Một *functional interface* có đúng **một phương thức trừu tượng chức năng** (*single abstract method*, SAM) sau khi áp dụng những quy tắc liên quan đến kế thừa và các phương thức từ `Object`. Nó có thể có thêm phương thức `default` hoặc `static`.

```java
@FunctionalInterface
interface Formatter {
    String format(int value);

    default String describe() {
        return "Chuyển số thành chuỗi";
    }

    static Formatter decimal() {
        return value -> Integer.toString(value);
    }
}
```

Lambda nhận kiểu `Formatter` khi có ngữ cảnh đích:

```java
Formatter formatter = value -> "ID-" + value;

System.out.println(formatter.format(7)); // "ID-7"
```

Thao tác này được gọi là **SAM conversion** theo cách nói thông dụng: nội dung lambda được biên dịch theo hợp đồng phương thức trừu tượng của functional interface.

Một số kiểu đích thông dụng:

| Functional interface | Phương thức chức năng | Hình dạng hàm |
| --- | --- | --- |
| `Runnable` | `void run()` | `() → void` |
| `Supplier<T>` | `T get()` | `() → T` |
| `Consumer<T>` | `void accept(T value)` | `T → void` |
| `Function<T,R>` | `R apply(T value)` | `T → R` |
| `Predicate<T>` | `boolean test(T value)` | `T → boolean` |
| `BiFunction<T,U,R>` | `R apply(T a, U b)` | `(T,U) → R` |
| `Callable<V>` | `V call() throws Exception` | `() → V`, có khai báo checked exception |
| `IntUnaryOperator` | `int applyAsInt(int value)` | `int → int`, kiểu nguyên thủy |

`@FunctionalInterface` không bắt buộc để một interface trở thành functional interface, nhưng annotation giúp trình biên dịch kiểm tra ý định thiết kế. Không phải mọi interface có nhiều phương thức đều không dùng được làm target: những phương thức `default`, `static` không được đếm như SAM trừu tượng bổ sung.

**Điểm mấu chốt:** để biết `x -> x + 1` có hợp lệ hay không, Java cần biết **`x` phải có kiểu nào** và phương thức SAM **phải trả kiểu gì**.

## 2. Lambda là biểu thức poly: kiểu đến từ ngữ cảnh

Một *poly expression* là biểu thức mà kiểu/ý nghĩa kiểu phụ thuộc vào ngữ cảnh sử dụng. Lambda Java là ví dụ trung tâm.

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

class TargetTyping {
    static void demo() {
        Function<Integer, Integer> boxed = x -> x + 1;
        IntUnaryOperator primitive = x -> x + 1;

        System.out.println(boxed.apply(4));       // 5
        System.out.println(primitive.applyAsInt(4)); // 5
    }
}
```

Cùng phần thân `x -> x + 1`, nhưng:

- Trong `Function<Integer,Integer>`, `x` là `Integer` và phép toán có thể liên quan đến *unboxing/boxing*.
- Trong `IntUnaryOperator`, `x` là `int`, nên kiểu hàm làm việc trực tiếp với giá trị nguyên thủy.

Chữ ký của functional interface quyết định **số tham số, kiểu tham số, kiểu trả về và các ràng buộc ngoại lệ** mà lambda phải đáp ứng.

### 2.1. Lambda không thể đứng một mình như một kiểu tự suy ra hoàn toàn

```java
// KHÔNG BIÊN DỊCH: không có target type cho lambda.
// var addOne = x -> x + 1;
```

`var` chỉ suy luận kiểu của biến cục bộ từ **biểu thức khởi tạo có kiểu đủ rõ**. Nó không tự cung cấp một functional interface đích cho lambda.

Các cách hợp lệ:

```java
Function<Integer, Integer> addOne = x -> x + 1;
```

Hoặc, khi sử dụng suy luận biến cục bộ `var` của Java 10 trở lên:

```java
var addOne = (Function<Integer, Integer>) (x -> x + 1);
```

Trong cách thứ hai, **cast cung cấp kiểu đích** trước; `var` chỉ lấy kiểu đã có của biểu thức cast. Đây không phải cơ chế Java “tự đoán” functional interface cho lambda.

### 2.2. Những vị trí cung cấp target type

Target type có thể đến từ:

- Kiểu biến bên trái phép gán: `Function<String,Integer> f = s -> s.length();`.
- Kiểu tham số của phương thức nhận lambda: `list.forEach(x -> System.out.println(x));`.
- Kiểu trả về được khai báo của phương thức: `return () -> 42;` nếu phương thức trả `Supplier<Integer>`.
- Một phép ép kiểu tường minh: `(Runnable) () -> System.out.println("done")`.
- Một số biểu thức điều kiện có ngữ cảnh kiểu đích.

Ví dụ với return:

```java
import java.util.function.Supplier;

class Factory {
    static Supplier<Integer> create() {
        return () -> 42;
    }
}
```

Ngược lại:

```java
// KHÔNG BIÊN DỊCH: Object không phải functional interface.
// Object unknown = () -> 42;

Object known = (Supplier<Integer>) () -> 42;
```

Một lambda không tự có kiểu `Object`; sau khi được đưa về một functional interface qua cast, giá trị kết quả có thể được gán sang `Object` theo quan hệ kiểu Java.

## 3. Phân giải nạp chồng: Java quyết định lúc biên dịch

**Overloading** là việc có nhiều phương thức cùng tên nhưng khác danh sách tham số. Java lựa chọn overload **ở thời điểm biên dịch**, dựa trên kiểu tĩnh và quy tắc khả năng áp dụng, không dựa vào việc “thử chạy” từng lambda.

Khái quát:

1. **Tìm phương thức ứng viên** có tên/phạm vi truy cập phù hợp, xét hình dạng số đối số, kiểu có thể áp dụng và các thông tin liên quan.
2. **Xác định phương thức có thể áp dụng** (*applicable methods*). Với lambda, Java xét khả năng phù hợp **hình dạng lambda**, target type và các ràng buộc kiểu.
3. **Chọn phương thức cụ thể nhất** (*most specific*) trong các ứng viên có thể áp dụng theo các quy tắc của ngôn ngữ.
4. Nếu không có một cách chọn hợp lệ/duy nhất, lời gọi **không biên dịch**: có thể vì không phương thức nào phù hợp hoặc vì **ambiguous method call**.

Đây là mô tả sư phạm; quy tắc chính thức có nhiều chi tiết như giai đoạn nạp chồng cho lời gọi độ dài cố định/varargs, chuyển đổi kiểu, generic inference và các quy tắc chuyên biệt dành cho biểu thức hàm. Một lambda không phải lúc nào cũng được kiểm tra kiểu thân theo cùng cách như một đối số thông thường **trước khi biết ứng viên đích**.

### Ví dụ overload phân biệt bằng số tham số của SAM

```java
import java.util.function.Consumer;

class ArityDemo {
    static void route(Runnable callback) {
        System.out.println("Runnable");
    }

    static void route(Consumer<String> callback) {
        System.out.println("Consumer<String>");
    }

    static void demo() {
        route(() -> System.out.println("Chạy"));
        route(text -> System.out.println(text));
    }
}
```

Lambda `() -> ...` không nhận tham số nên phù hợp `Runnable.run()`, không phù hợp `Consumer.accept(String)`. Lambda `text -> ...` có một tham số nên tương thích hình dạng của `Consumer`, không phù hợp `Runnable`.

**Số tham số SAM** là một tín hiệu rõ ràng khi phân giải overload. Nhưng nếu hai overload đều nhận các SAM cùng số tham số và kiểu trả phù hợp, có thể xuất hiện mơ hồ.

## 4. Mơ hồ cơ bản: hai SAM có cùng chữ ký chức năng

Đây là ví dụ dễ nhận biết:

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class SameShape {
    static void select(Supplier<String> source) {
        System.out.println("Supplier");
    }

    static void select(Callable<String> source) {
        System.out.println("Callable");
    }

    static void demo() {
        // KHÔNG BIÊN DỊCH: cả hai SAM đều () -> String.
        // select(() -> "data");
    }
}
```

Hai đối số tiềm năng:

```text
Supplier<String>.get() : () → String
Callable<String>.call(): () → String
```

Lambda `() -> "data"` phù hợp với **cả hai** về số tham số và kết quả. Hai functional interface là những kiểu khác nhau không có quan hệ lớp con giúp chọn duy nhất. Vì vậy trình biên dịch không thể quyết định nên gọi `select(Supplier<String>)` hay `select(Callable<String>)`.

**Đừng trông chờ tên interface hoặc ý nghĩa nghiệp vụ để trình biên dịch tự đoán.** `Supplier` và `Callable` khác nhau về hợp đồng checked exception và mục đích thư viện, nhưng đoạn lambda trên không mang một dấu hiệu chọn duy nhất.

### Cách giải quyết 1: gán vào biến có kiểu

```java
Supplier<String> supplier = () -> "data";
select(supplier);
```

Ở đây đối số đã có kiểu tĩnh `Supplier<String>`, nên overload tương ứng được chọn.

### Cách giải quyết 2: cast ngay tại vị trí gọi

```java
select((Callable<String>) () -> "data");
```

Cast tạo **ngữ cảnh kiểu đích** cho lambda. Đây là cách sửa tối thiểu khi không thể thay API, nhưng không nên để các lời gọi phức tạp phải mang nhiều cast mới hiểu được ý định.

### Cách giải quyết 3: đặt tên API tách biệt

Thay vì nạp chồng:

```java
registerSupplier(() -> "data");
registerCallable(() -> "data");
```

Hai tên tường minh làm rõ hợp đồng và thường tốt hơn cho API công khai thường xuyên dùng lambda.

## 5. Một lambda có thể tương thích với `void` và với giá trị

Đây là nguồn mơ hồ khó nhận ra của Java. Xét hai overload:

```java
import java.util.function.Consumer;
import java.util.function.Function;

class DualCompatibility {
    static void process(Consumer<String> action) {
        System.out.println("Consumer");
    }

    static void process(Function<String, Integer> transform) {
        System.out.println("Function");
    }
}
```

Một người có thể nghĩ: “`Consumer` trả `void`, `Function` trả `Integer`; nhìn lambda trả giá trị là phân biệt được”. Nhưng **cú pháp phần thân** mới là chi tiết quyết định.

Trong Java, một biểu thức lambda dạng biểu thức có thể **void-compatible** nếu thân là *statement expression*; đồng thời nó có thể **value-compatible** nếu biểu thức đó có kiểu kết quả phù hợp.

Ví dụ:

```java
// Method invocation s.length() trả int và cũng là statement expression.
// KHÔNG BIÊN DỊCH trong ngữ cảnh hai overload ở trên:
// process(s -> s.length());
```

Lý do:

- `s.length()` là một **method invocation**, thuộc nhóm biểu thức được phép dùng như một câu lệnh riêng; kết quả có thể bị bỏ qua trong ngữ cảnh `void`.
- Nhưng `s.length()` cũng thực sự trả `int`, có thể boxing thành `Integer`, phù hợp với `Function<String,Integer>`.

Vì vậy lambda dạng ngắn `s -> s.length()` có thể phù hợp với **cả `Consumer<String>` và `Function<String,Integer>`**, dẫn đến lời gọi mơ hồ.

**Đây không phải vì Java chạy thử `length()` rồi mới chọn.** Việc phân giải dựa trên kiểu và hình dạng biểu thức tại thời điểm biên dịch.

## 6. Dùng lambda dạng khối để nói rõ ý định

Java phân biệt **lambda expression body** và **lambda block body**:

```java
s -> s.length()
```

so với:

```java
s -> { s.length(); }
```

hoặc:

```java
s -> { return s.length(); }
```

Ba cách viết gần nhau nhưng không có cùng tính tương thích `void`/giá trị.

### 6.1. Khối hoàn tất bình thường, không `return` giá trị: nhắm tới Consumer

```java
process(s -> {
    System.out.println(s);
});
```

Khối này tương thích với phương thức SAM trả `void`, nhưng **không tương thích với SAM phải trả `Integer`**.

Cũng có thể viết:

```java
process(s -> {
    s.length();
});
```

Hàm `length()` vẫn chạy và trả kết quả trong biểu thức con, nhưng cả khối **không trả giá trị**. Do đó overload `Consumer<String>` phù hợp, `Function<String,Integer>` không phù hợp.

### 6.2. Khối có `return` giá trị: nhắm tới Function

```java
process(s -> {
    return s.length();
});
```

Khối này phù hợp `Function<String,Integer>` và không tương thích `Consumer<String>` vì có câu lệnh `return` mang giá trị.

### 6.3. Tại sao không phải mọi khối đều phân biệt được?

Xét:

```java
// KHÔNG BIÊN DỊCH nếu cả hai overload vẫn cùng tồn tại:
// process(s -> {
//     throw new IllegalStateException("Không thể xử lý");
// });
```

Khối chỉ ném ngoại lệ **không thể hoàn tất bình thường** và không chứa câu lệnh `return` trái quy tắc. Nó có thể thỏa cả điều kiện dạng khối của SAM `void` và của SAM có kết quả, nên **không phải cách chắc chắn để phân biệt**.

Bảng quy tắc trực giác:

| Thân lambda | Tương thích `void` | Tương thích trả giá trị | Nhận xét |
| --- | --- | --- | --- |
| `x -> x + 1` | Không | Có | Phép cộng không phải statement expression |
| `s -> s.length()` | Có | Có | Method invocation trả giá trị |
| `s -> { s.length(); }` | Có | Không | Khối có thể hoàn tất bình thường, không trả kết quả |
| `s -> { return s.length(); }` | Không | Có | Khối trả kết quả |
| `s -> System.out.println(s)` | Có | Không | Lời gọi trả `void` |
| `s -> { throw new RuntimeException(); }` | Có | Có | Khối không thể hoàn tất bình thường |

**Chú ý:** các cột tương thích nói về **hình dạng `void`/giá trị**, chưa khẳng định lambda cũng thỏa **kiểu tham số, kiểu kết quả và checked exception** của mọi target type cụ thể.

## 7. Sửa mơ hồ bằng cast tới functional interface

Khi API không thể đổi, cast nói thẳng compiler muốn dùng SAM nào.

```java
import java.util.function.Consumer;
import java.util.function.Function;

class ResolveWithCast {
    static void process(Consumer<String> action) {
        action.accept("abc");
    }

    static void process(Function<String, Integer> mapper) {
        System.out.println(mapper.apply("abc"));
    }

    static void demo() {
        process((Consumer<String>) s -> s.length());
        process((Function<String, Integer>) s -> s.length());
    }
}
```

Trong lời gọi thứ nhất, `s.length()` được phép chạy và **bỏ kết quả**; trong lời gọi thứ hai, kết quả **được dùng** như `Integer`. Cast cũng giúp người đọc nhận ra khác biệt hành vi.

Một cách khác dễ đọc hơn với callback phức tạp:

```java
Consumer<String> action = s -> {
    System.out.println("Xử lý: " + s);
};

Function<String, Integer> mapper = String::length;

process(action);
process(mapper);
```

### Cast có phải đang “đổi” một đối tượng tùy ý thành interface không?

Với lambda, `(Function<String,Integer>) (s -> s.length())` cung cấp **target type trong lúc biên dịch lambda**. Nó **không tương đương** việc lấy một đối tượng `Runnable` tùy ý rồi ép runtime thành `Function`.

So sánh:

```java
Runnable task = () -> System.out.println("run");

// Một cast runtime sau đây không tạo ra phương thức apply(String):
// Function<String, Integer> f = (Function<String, Integer>) (Object) task;
```

Mã có thể vượt qua phần kiểm tra kiểu nếu cố ý đi qua `Object`, nhưng khi ép đối tượng thực tế không triển khai `Function`, kết quả là **`ClassCastException`** tại runtime. Mỗi lambda được target-type thành một functional interface cụ thể trong ngữ cảnh tạo nó; không nên coi các interface cùng dạng SAM là một loại đối tượng có thể ép tùy ý.

**Ưu tiên:** chọn kiểu ngay khi **khai báo lambda**, thay vì tạo sai kiểu rồi cố cast một đối tượng về kiểu khác.

## 8. Tham số lambda viết tường minh có giải quyết được không?

Java cho phép tham số lambda **được suy luận**:

```java
Function<String, Integer> length = s -> s.length();
```

hoặc **ghi kiểu tường minh**:

```java
Function<String, Integer> length2 =
    (String s) -> s.length();
```

Khi các overload có **kiểu tham số SAM khác nhau**, kiểu tham số tường minh có thể giúp phân biệt:

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

class ExplicitParameterTypes {
    static void choose(IntUnaryOperator op) {
        System.out.println("int");
    }

    static void choose(Function<String, Integer> fn) {
        System.out.println("String");
    }

    static void demo() {
        choose((int x) -> x + 1);
        choose((String x) -> x.length());
    }
}
```

Trong ví dụ, `(int x)` phù hợp `IntUnaryOperator` chứ không phù hợp `Function<String,Integer>` nhận `String`. Ngược lại `(String x)` nhắm đến target nhận `String`.

**Nhưng:** viết kiểu tham số **không bảo đảm giải được mọi ambiguity**. Nếu hai overload đều nhận một SAM có tham số `String` và biểu thức trả có thể tương thích cả `void`/giá trị, chỉ thêm `(String s)` có thể vẫn để cả hai overload phù hợp.

Ví dụ với `Consumer<String>` và `Function<String,Integer>` ở phần trước:

```java
// Không nên coi đây là cách sửa tổng quát:
// process((String s) -> s.length());
```

Giải pháp đáng tin cậy hơn là **đặt rõ target functional interface**, hoặc sửa **dạng khối** để thể hiện có trả kết quả hay không.

### Lambda parameters và `var`

Từ **Java 11**, có thể viết `var` trong danh sách tham số của lambda **khi target type đã có**:

```java
Function<String, Integer> length =
    (var s) -> s.length();
```

`var` ở đây không làm xuất hiện một kiểu lambda độc lập; nó nhận kiểu tham số từ `Function<String,Integer>`. Không được trộn tùy tiện `var` với dạng khai báo tham số khác trong cùng danh sách.

```java
// KHÔNG BIÊN DỊCH: không có target type.
// var f = (var x) -> x + 1;
```

**Kết luận phần này:** kiểu tham số tường minh có ích khi các target khác nhau về **kiểu đầu vào**, còn cast/biến trung gian hoặc thiết kế lại overload cần thiết khi khác biệt nằm ở **bản thân functional interface**.

## 9. Các overload khác nhau về số đối số, không chỉ kiểu callback

Lambda có thể được dùng trong lời gọi phương thức vừa có nhiều **đối số của lời gọi**, vừa có nhiều **tham số của SAM**. Hai cấp này cần phân biệt.

```java
import java.util.function.Function;

class CallingShapes {
    static void convert(Function<String, Integer> f) {
        System.out.println("default");
    }

    static void convert(String label, Function<String, Integer> f) {
        System.out.println(label);
    }

    static void demo() {
        convert(s -> s.length());
        convert("length", s -> s.length());
    }
}
```

Lời gọi đầu có một đối số (lambda), lời gọi sau có hai đối số (`String`, lambda). Compiler dùng danh sách **đối số phương thức** để sàng lọc overload, rồi kiểm tra hình dạng/kiểu SAM của lambda.

Với một functional interface `BiFunction<A,B,R>`, lambda `((a,b) -> ...)` có **hai tham số của lambda**, nhưng vẫn là **một đối số** khi truyền vào phương thức nhận `BiFunction`.

```java
import java.util.function.BiFunction;

class TwoInputs {
    static void register(BiFunction<Integer, Integer, Integer> operation) {
        System.out.println(operation.apply(2, 3));
    }

    static void demo() {
        register((a, b) -> a + b); // Một đối số phương thức.
    }
}
```

Hiểu rõ hai cấp arity giúp phân tích đúng thông báo “no suitable method found” hoặc “ambiguous method call”.

## 10. Method reference cũng phụ thuộc target type

**Method reference** là cách viết ngắn cho nhiều callback đã có sẵn dưới dạng phương thức:

```java
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Supplier;

class References {
    static void demo() {
        Function<String, Integer> size = String::length;
        Consumer<String> printer = System.out::println;
        Supplier<String> greeting = () -> "Xin chào";

        System.out.println(size.apply("Java")); // 4
        printer.accept(greeting.get());
    }
}
```

`String::length` không tự có một kiểu `Function<String,Integer>` cố định trong mọi vị trí. Kiểu đích quyết định **cách tham số SAM được ghép vào receiver và tham số phương thức**.

Ví dụ `String.valueOf` có nhiều overload:

```java
Function<Integer, String> formatInt = String::valueOf;
Function<Boolean, String> formatBool = String::valueOf;

formatInt.apply(12);    // "12"
formatBool.apply(true); // "true"
```

Ngữ cảnh kiểu đích giúp compiler chọn chữ ký `valueOf` tương ứng. Trong overload phức tạp, method reference có thể là **exact** hoặc **inexact** theo quy tắc ngôn ngữ, ảnh hưởng đến việc thông tin từ biểu thức có đủ để xác định ứng viên ở giai đoạn nhất định hay không.

### Xử lý mơ hồ của method reference

Với hai overload nhận hai functional interface khác nhau, hãy chọn target rõ ràng:

```java
import java.util.function.Consumer;
import java.util.function.Function;

class ReferenceTarget {
    static void register(Consumer<String> action) {}
    static void register(Function<String, Integer> mapper) {}

    static void demo() {
        register((Consumer<String>) System.out::println);
        register((Function<String, Integer>) String::length);
    }
}
```

Với method reference được nạp chồng hoặc có tương tác phức tạp với generic, giải pháp thường hiệu quả là **gán trước vào biến có kiểu SAM**, hoặc dùng một lambda đầy đủ để trình bày tham số/return rõ.

**Không nên thay một lambda mơ hồ bằng method reference chỉ vì cú pháp ngắn hơn.** Hai biểu thức đều có thể cần target type; method reference còn có các quy tắc chọn phương thức mục tiêu riêng.

## 11. Khi kết quả trả về giúp chọn overload — và khi không

Một lambda với phần thân **chỉ có thể trả giá trị** sẽ không phù hợp SAM trả `void`, và ngược lại với lambda chỉ có phần thân `void`.

```java
import java.util.concurrent.Callable;

class ReturnCompatibility {
    static void execute(Runnable action) {
        System.out.println("Runnable");
    }

    static void execute(Callable<Integer> action) {
        System.out.println("Callable<Integer>");
    }

    static void demo() {
        execute(() -> {
            System.out.println("Chỉ thực hiện hiệu ứng");
        });

        execute(() -> {
            return 42;
        });
    }
}
```

Đoạn thứ nhất là một **khối void-compatible**, nên chọn `Runnable`. Đoạn thứ hai là **khối value-compatible**, nên chọn `Callable<Integer>`.

Có thể viết:

```java
execute(() -> 42);
```

Biểu thức literal `42` là một giá trị nhưng **không phải statement expression** thích hợp cho lambda trả `void`, nên trường hợp này cũng hướng về `Callable<Integer>`.

Ngược lại, nếu phần thân là một **method invocation trả kết quả**, lambda có thể tương thích cả `void` và giá trị:

```java
static int compute() {
    return 42;
}

// Trong class có cả execute(Runnable) và execute(Callable<Integer>):
// KHÔNG BIÊN DỊCH vì có thể bỏ kết quả hoặc dùng kết quả:
// execute(() -> compute());
```

Để giải thích ý định:

```java
execute(() -> {
    compute(); // Chỉ chạy, bỏ giá trị; Runnable.
});

execute(() -> {
    return compute(); // Lấy kết quả; Callable<Integer>.
});
```

**Đừng chỉ hỏi “lambda có trả giá trị không?”.** Hãy hỏi cả **dạng biểu thức** có được Java cho phép sử dụng như statement expression khi target là `void` hay không.

## 12. `Object` không phải cách “cứu” một lambda thiếu target type

Một nhầm lẫn thường gặp là dùng kiểu rất rộng:

```java
Object value = () -> 42; // KHÔNG BIÊN DỊCH.
```

Dù mọi đối tượng Java đều có thể được tham chiếu bằng `Object`, một lambda **cần target type là functional interface phù hợp ngay tại lúc tạo**.

Cách đúng:

```java
import java.util.function.Supplier;

class ObjectAndLambda {
    static void accept(Object value) {
        System.out.println("Object");
    }

    static void accept(Runnable task) {
        System.out.println("Runnable");
    }

    static void demo() {
        // Chọn Runnable vì lambda không thể trực tiếp target Object.
        accept(() -> System.out.println("run"));

        Object object = (Supplier<Integer>) () -> 42;
        System.out.println(object instanceof Supplier); // true
    }
}
```

Trong lời gọi `accept(() -> ...)`, overload `Object` **không tạo target type hợp lệ cho lambda**, còn overload `Runnable` thì có. Đây là một ví dụ khác với hai functional interface cạnh tranh trực tiếp.

### Intersection cast

Đôi khi có thể cần lambda vừa tuân SAM vừa mang một marker interface. Java hỗ trợ intersection target type trong những giới hạn thích hợp:

```java
Runnable task =
    (Runnable & java.io.Serializable) () -> System.out.println("done");
```

Ở đây intersection type vẫn có một hợp đồng chức năng phù hợp. Nhưng **đánh dấu `Serializable` không phải lời hứa có thể serialize mọi trạng thái được capture một cách an toàn hoặc ổn định lâu dài**. Không nên dùng intersection cast để né một API khó thiết kế nếu không có yêu cầu cụ thể.

## 13. Type erasure: có những overload Java không cho khai báo

Trong Java, hai overload không được phân biệt chỉ bằng **tham số kiểu generic** sau khi xóa kiểu (*type erasure*). Ví dụ:

```java
import java.util.function.Function;

class IllegalOverloads {
    // KHÔNG BIÊN DỊCH nếu khai báo cả hai phương thức:
    // static void handle(Function<String, Integer> f) {}
    // static void handle(Function<Integer, String> f) {}
}
```

Cả hai có cùng *erasure* tham số là `Function`, nên gây **name clash** khi khai báo. Không thể “chữa” bằng cách thêm cast ở nơi gọi: API đó **không hợp lệ từ lúc biên dịch khai báo**.

Tương tự, không thể nạp chồng hai phương thức chỉ khác **kiểu trả về**:

```java
// KHÔNG HỢP LỆ:
// int answer(String key) { return 1; }
// String answer(String key) { return "one"; }
```

Hàm nhận callback kiểu `Function<A,B>` với các tham số generic khác nhau thường nên:

- Dùng tên khác nhau theo **ý định nghiệp vụ**.
- Dùng một API generic hợp nhất nếu thật sự cùng một thao tác.
- Dùng các functional interface **khác erasure** khi có lý do chính đáng, nhưng vẫn phải cân nhắc mơ hồ giữa các lambda.

**Đừng cố tạo nhiều overload chỉ vì muốn suy luận kiểu đẹp hơn ở một lời gọi.** Giới hạn của erasure và quy tắc target typing có thể làm API khó dùng hơn.

## 14. Overload với generic: không dựa vào “Java chắc sẽ suy ra”

Generic method và lambda thường tương tác qua **ràng buộc kiểu**. Ví dụ một API hàm bậc cao đơn giản:

```java
import java.util.function.Function;

class ApplyGeneric {
    static <A, B> B apply(A value, Function<A, B> mapper) {
        return mapper.apply(value);
    }

    static void demo() {
        Integer length = apply("Java", text -> text.length());
        String label = apply(7, number -> "N-" + number);
    }
}
```

Ở đây:

- Đối số `"Java"` cung cấp thông tin cho kiểu `A`.
- Kiểu `Function<A,B>` cung cấp target type cho lambda.
- Kết quả và ngữ cảnh gán góp phần vào quá trình suy luận `B`.

Khi có **nhiều overload generic**, các ràng buộc có thể chồng chéo. Không nên suy rằng Java sẽ dùng **mọi thông tin ngữ nghĩa trong thân lambda** để tự chọn đúng API nghiệp vụ, cũng không nên dựa vào những trường hợp trình biên dịch có vẻ “đoán đúng” nhưng khó giải thích.

Một cách làm vững hơn là đặt **tên khác nhau**, giới hạn overload có hình dạng SAM giống nhau và đưa target type tới sát nơi khai báo lambda.

### Kiểu kết quả biểu thức và generic

```java
import java.util.function.Function;

class GenericReturn {
    static void demo() {
        Function<String, Integer> length = s -> s.length();
        Function<String, String> trim = s -> s.trim();
    }
}
```

Bản thân hai lambda có thể trông rất giống nhau về cú pháp, nhưng target type cho biết **kiểu kết quả** cần thỏa. Nếu ép kiểu sai:

```java
// KHÔNG BIÊN DỊCH: s.length() cho int, không phù hợp String.
// Function<String, String> wrong = s -> s.length();
```

Bộ kiểm tra kiểu không bỏ qua bất tương thích chỉ vì lập trình viên đã viết một functional interface làm target.

## 15. Checked exceptions không phải mẹo chọn overload an toàn

`Callable<V>` có phương thức chức năng `call() throws Exception`. `Supplier<T>` có phương thức `get()` **không khai báo checked exception**. Đây là khác biệt quan trọng về **hợp đồng xử lý lỗi**:

```java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class ExceptionContract {
    static Callable<String> allowed = () -> {
        throw new IOException("I/O failed");
    };

    // KHÔNG BIÊN DỊCH: Supplier.get() không cho phép
    // unchecked declaration của IOException kiểu checked.
    // static Supplier<String> invalid = () -> {
    //     throw new IOException("I/O failed");
    // };
}
```

Tuy nhiên, không nên thiết kế hai overload cùng chữ ký SAM chỉ trông chờ vào `throws` để trình biên dịch **phân biệt hoàn toàn từ thân lambda**. Quy tắc kiểm tra ngoại lệ và quy tắc chọn overload không phải một cơ chế “thử exception rồi chọn API có throws rộng hơn” đơn giản.

Cách rõ ràng:

```java
Callable<String> checked = () -> {
    throw new IOException("I/O failed");
};
```

Nếu cần dùng `Supplier`, caller phải chọn **cách xử lý IOException** phù hợp, ví dụ chuyển thành một kết quả lỗi có kiểu, hoặc bọc thành ngoại lệ không kiểm tra có chủ đích tại ranh giới. Không nên dùng cast để “làm cho ngoại lệ checked biến mất”.

### Gắn với FP: lỗi như giá trị

Một functional interface có thể trả kiểu `Result<T,E>` hoặc một kiểu tương tự để biểu diễn **thất bại dự kiến**, thay vì buộc tất cả callback ném exception. Tuy nhiên Java không có `Result` chuẩn tương đương mọi hệ sinh thái FP; API tự định nghĩa cần giải thích quy ước kiểu và cách xử lý cả lỗi dự kiến lẫn lỗi lập trình.

## 16. Bản đồ chẩn đoán thông báo lỗi biên dịch

Cùng một dòng lambda, nguyên nhân có thể nằm ở **thiếu target**, **hình dạng SAM không phù hợp**, **không tương thích kiểu trả**, hoặc **nhiều ứng viên đều phù hợp**.

| Biểu hiện | Nguyên nhân thường gặp | Hướng giải quyết |
| --- | --- | --- |
| `lambda expression needs an explicit target-type` hoặc tương tự | Lambda đứng nơi không có target functional interface | Khai báo biến kiểu SAM, cast hoặc đưa vào tham số có kiểu rõ |
| `reference to ... is ambiguous` | Nhiều overload cùng áp dụng, không có cách chọn duy nhất | Tạo biến có kiểu, cast đúng SAM hoặc tách tên |
| `bad return type in lambda expression` | Thân lambda trả kiểu không phù hợp SAM | Sửa giá trị trả về hoặc target type |
| `incompatible parameter types in lambda expression` | Kiểu tham số ghi rõ không khớp SAM | Dùng kiểu đúng; xem overload được nhắm tới |
| `missing return value` / khối không value-compatible | SAM cần kết quả nhưng mọi đường đi không trả đúng | `return` giá trị hoặc dùng target `void` nếu đó là ý định |
| `unreported exception` | Lambda ném checked exception mà SAM không khai báo | Bắt/chuyển lỗi, hoặc dùng functional interface cho phép ngoại lệ |
| `name clash` | Các overload sau type erasure có cùng chữ ký | Đổi thiết kế phương thức, không chỉ sửa call site |

Thông báo cụ thể có thể khác giữa `javac`, IDE và phiên bản JDK. **Đọc phần nêu các candidate overload** thường hữu ích hơn việc nhìn riêng dòng bị gạch đỏ.

Quy trình chẩn đoán ngắn:

1. Liệt kê **tất cả overload cùng tên** và số đối số phương thức.
2. Với mỗi đối số lambda, ghi **arity của SAM**, kiểu tham số và kiểu trả về.
3. Xem thân lambda **void-compatible**, **value-compatible** hay cả hai.
4. Kiểm tra xem hai interface có quan hệ subtype/most-specific rõ ràng không.
5. Xác định kiểu đích mong muốn theo **hợp đồng nghiệp vụ**, rồi khai báo tường minh.
6. Nếu phải cast ở quá nhiều call site, xem lại thiết kế overload.

## 17. Một ca thực tế: callback xử lý và callback biến đổi dữ liệu

Giả sử một thư viện muốn cho người dùng đăng ký hai loại hành vi với chuỗi:

- Hành động `Consumer<String>` chỉ **quan sát/xử lý** đầu vào, bỏ giá trị trả về.
- Bộ biến đổi `Function<String,String>` nhận đầu vào rồi **trả chuỗi mới**.

Thiết kế dễ gây mơ hồ:

```java
import java.util.function.Consumer;
import java.util.function.Function;

class TextPipeline {
    static void configure(Consumer<String> action) {
        action.accept("  Java  ");
    }

    static void configure(Function<String, String> mapper) {
        System.out.println(mapper.apply("  Java  "));
    }

    static void demo() {
        // KHÔNG BIÊN DỊCH: String.trim() trả giá trị
        // và lời gọi phương thức cũng là statement expression.
        // configure(s -> s.trim());

        configure((Consumer<String>) s -> s.trim());
        configure((Function<String, String>) s -> s.trim());
    }
}
```

Hai lời gọi sau **khác ý nghĩa**:

- Cast sang `Consumer`: chạy `trim()` nhưng **bỏ** chuỗi kết quả; nếu tác vụ thực sự chỉ là `trim`, đây có thể là hành vi vô ích.
- Cast sang `Function`: dùng kết quả `trim()` như chuỗi đầu ra.

Nếu người dùng không nhận ra cast làm thay đổi cách dùng kết quả, API rất dễ dẫn tới lỗi nghiệp vụ.

### Thiết kế lại với tên mô tả ý định

```java
import java.util.function.Consumer;
import java.util.function.Function;

class BetterTextPipeline {
    static void onText(Consumer<String> action) {
        action.accept("  Java  ");
    }

    static void mapText(Function<String, String> mapper) {
        System.out.println(mapper.apply("  Java  "));
    }

    static void demo() {
        onText(System.out::println);
        mapText(String::trim);
    }
}
```

Tên phương thức làm **kiểu hành vi mong muốn** trở nên hiển nhiên:

- `onText` phù hợp cho side effect như log hoặc cập nhật UI.
- `mapText` phù hợp cho **phép biến đổi giá trị** thuần như `String::trim`.

Không phải cấm mọi overload của functional interface, mà là tránh một lời gọi đồng dạng có thể có **hai cách hiểu nghiệp vụ khác nhau**.

## 18. Lambda không đồng nghĩa hàm thuần, và overload không quyết định hiệu ứng

Lambda là cú pháp để triển khai functional interface; nó **không tự biến callback thành pure function**.

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

class Effects {
    static void demo() {
        AtomicInteger counter = new AtomicInteger();

        Supplier<Integer> next = counter::incrementAndGet;

        System.out.println(next.get()); // 1
        System.out.println(next.get()); // 2
    }
}
```

Đây là `Supplier<Integer>`, nhưng kết quả phụ thuộc trạng thái mutable. Cùng kiểu SAM `() → Integer` có thể đại diện cho hàm trả hằng số, đọc thời gian, cập nhật trạng thái hoặc gọi dịch vụ ngoài.

### Capture biến và effectively final

Lambda Java có thể truy cập biến cục bộ từ phạm vi ngoài khi biến đó là **final hoặc effectively final**:

```java
import java.util.function.Function;

class Capture {
    static void demo() {
        String prefix = "ID-";
        Function<Integer, String> label =
            number -> prefix + number;

        System.out.println(label.apply(5)); // "ID-5"

        // KHÔNG BIÊN DỊCH nếu bỏ comment:
        // prefix = "USER-";
    }
}
```

Quy tắc capture này **không** biến toàn bộ chương trình thành bất biến. Lambda vẫn có thể truy cập field, gọi phương thức có tác dụng phụ hoặc sửa trạng thái của đối tượng được capture.

**Liên hệ với overload:** target type quyết định **hợp đồng gọi** lambda (`Supplier`, `Consumer`, `Function`, v.v.), còn **tính thuần** và **tác dụng phụ** phải xem từ thân hàm và các phụ thuộc của nó. Hai callback có cùng kiểu chức năng không nhất thiết có cùng ngữ nghĩa hiệu ứng.

## 19. Currying, function composition và ranh giới target typing

Trong FP, ta thường biến đổi hàm rồi hợp thành:

```java
import java.util.function.Function;

class Composition {
    static void demo() {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;

        Function<String, Integer> trimmedLength =
            trim.andThen(length);

        System.out.println(trimmedLength.apply("  Java  ")); // 4
    }
}
```

Cách viết này có **các giá trị hàm đã được gán target type rõ ràng**, nên tránh một lớp mơ hồ vốn xuất hiện khi truyền lambda ẩn danh trực tiếp vào overload.

Một hàm trả về hàm (curry) cũng cần target type của từng lớp:

```java
import java.util.function.Function;

class Curried {
    static void demo() {
        Function<Integer, Function<Integer, Integer>> add =
            a -> b -> a + b;

        Function<Integer, Integer> addFive = add.apply(5);

        System.out.println(addFive.apply(7)); // 12
    }
}
```

Đọc từ ngoài vào trong:

```text
add : Integer → (Integer → Integer)
```

`a` và `b` được suy luận từ target type `Function<Integer, Function<Integer,Integer>>`. Đây là ví dụ cho thấy **target typing không phải khó khăn thuần túy**: nó còn giúp Java diễn đạt hàm bậc cao mà không cần ghi kiểu ở từng tham số lambda.

**Giới hạn:** kiểu `Function` không chứng minh callback thuần, tổng quát hay luôn kết thúc. Java có thể ném ngoại lệ, thay đổi dữ liệu mutable và thực hiện I/O. Những luật hợp thành thuần cần được dùng với giả định ngữ nghĩa thích hợp.

## 20. Đánh đổi thiết kế: overload tiện lợi hay API rõ ràng?

Overload là một công cụ có ích khi các phiên bản có ý nghĩa gần nhau và **kiểu tham số phân biệt rõ ràng**. Nhưng khi overload nhận nhiều functional interface có SAM tương tự nhau, câu lệnh ngắn có thể gây chi phí hiểu và bảo trì lớn.

| Lựa chọn | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Overload khác arity SAM | Thường dễ chọn theo số tham số lambda | Cần hiểu cả arity của lời gọi phương thức và lambda |
| Overload `Supplier`/`Callable` | Dùng chung tên theo hành vi trả giá trị | Lambda không tham số trả cùng kiểu thường mơ hồ |
| Overload `Consumer`/`Function` | Cùng tên cho xử lý và biến đổi | Method invocation có thể void- và value-compatible |
| Ép kiểu SAM tại call site | Sửa nhanh, target tường minh | Nhiều cast gây nhiễu, có thể che ý nghĩa bỏ kết quả |
| Biến trung gian kiểu rõ | Dễ đọc, dễ test callback | Thêm dòng khai báo |
| Đổi tên API (`onX`, `mapX`) | Rõ hành vi, thân thiện với lambda/method reference | Nhiều tên phương thức |
| Một API generic thống nhất | Giảm overload, có thể tái sử dụng | Cần thiết kế ràng buộc kiểu dễ hiểu |

**Quy tắc thực hành:**

- Ưu tiên **tên thể hiện ý định** khi các overload dẫn tới hành vi khác nhau như tiêu thụ (`Consumer`) và biến đổi (`Function`).
- Khi dùng lambda phức tạp nhiều lần, **khai báo một biến có kiểu** trước rồi truyền vào API.
- Dùng **lambda dạng khối** để làm rõ `return`/`void`, nhưng đừng nhầm điều đó với sửa mọi ambiguity.
- Chỉ cast vào functional interface khi đã chọn đúng hợp đồng, không dùng cast để bỏ qua lỗi kiểu thật.
- Cân nhắc tương thích API khi bổ sung overload mới: một lời gọi lambda **trước đây hợp lệ** có thể trở thành **ambiguous** sau khi thêm một phiên bản nạp chồng.

### Cảnh báo về việc thêm overload mới

Giả sử phiên bản đầu của thư viện có:

```java
static void submit(Supplier<String> source) { ... }
```

Client gọi:

```java
submit(() -> "text");
```

Nếu phiên bản sau thư viện thêm:

```java
static void submit(Callable<String> source) { ... }
```

thì mã client trước đây **có thể không còn biên dịch** khi biên dịch lại, do hai target type cùng phù hợp và không có cách chọn duy nhất. Đây là ví dụ về **tương thích mã nguồn** (*source compatibility*) quan trọng khi bảo trì thư viện Java. Bản nhị phân đã biên dịch trước có cơ chế liên kết khác với câu hỏi liệu nguồn có biên dịch lại được hay không.

## 21. Bài tập tự kiểm tra và lời giải

### Bài 1 — Có target type hay chưa?

Cho:

```java
// A
Function<Integer, Integer> inc = x -> x + 1;

// B
var inc2 = x -> x + 1;
```

**Hỏi:** Dòng nào hợp lệ trong Java có hỗ trợ `var`?

**Đáp án:** A hợp lệ vì `Function<Integer,Integer>` cung cấp target type. B không biên dịch vì `var` không tự tạo một functional interface đích cho lambda.

### Bài 2 — Phân biệt `Runnable` và `Consumer`

```java
static void register(Runnable task) {}
static void register(Consumer<String> action) {}

register(() -> System.out.println("start"));
register(text -> System.out.println(text));
```

**Đáp án:** Lời gọi đầu chọn `Runnable` vì lambda không tham số. Lời gọi sau chọn `Consumer<String>` vì lambda có một tham số; số lượng tham số SAM phân biệt được.

### Bài 3 — Supplier hay Callable?

```java
static void select(Supplier<String> supplier) {}
static void select(Callable<String> callable) {}

// select(() -> "abc");
```

**Đáp án:** Lời gọi đang comment bị mơ hồ: cả hai SAM là hàm không tham số trả `String`. Sửa bằng cách khai báo `Supplier<String> supplier = () -> "abc"; select(supplier);` hoặc cast rõ `(Callable<String>) () -> "abc"` tùy hợp đồng muốn sử dụng.

### Bài 4 — Lambda expression body gây mơ hồ vì sao?

```java
static void process(Consumer<String> action) {}
static void process(Function<String, Integer> mapper) {}

// process(s -> s.length());
```

**Đáp án:** `s.length()` là method invocation trả `int` và cũng là statement expression. Nó có thể được dùng trong `Consumer` (bỏ kết quả) hoặc `Function` (trả `Integer` nhờ boxing).

### Bài 5 — Sửa bằng block body

Viết một lambda cho overload `Consumer<String>` và một cho `Function<String,Integer>` mà không cần cast, từ nội dung gọi `length()`.

**Đáp án:**

```java
process(s -> { s.length(); });       // Consumer.
process(s -> { return s.length(); }); // Function.
```

Dòng thứ nhất bỏ kết quả và hoàn tất bình thường; dòng thứ hai trả giá trị.

### Bài 6 — `return` có luôn giúp không?

```java
// process(s -> {
//     throw new IllegalStateException("bad");
// });
```

**Đáp án:** Không. Một khối chỉ `throw` không thể hoàn tất bình thường và có thể tương thích cả SAM `void` lẫn SAM trả giá trị. Nên chọn target type rõ ràng bằng cast hoặc biến trung gian.

### Bài 7 — Chọn kiểu đầu vào tường minh

```java
static void choose(IntUnaryOperator op) {}
static void choose(Function<String, Integer> fn) {}
```

**Hỏi:** Hai lambda nào thể hiện rõ ý định dùng overload thứ nhất và thứ hai?

**Đáp án:**

```java
choose((int x) -> x + 1);
choose((String s) -> s.length());
```

Kiểu tham số viết tường minh cung cấp thông tin phân biệt hai SAM có kiểu đầu vào khác nhau.

### Bài 8 — Vì sao cast đến `Object` không đủ?

```java
Object value = () -> 1;
```

**Đáp án:** Không biên dịch vì `Object` không phải functional interface đích. Phải target lambda đến một SAM, ví dụ `Object value = (Supplier<Integer>) () -> 1;`.

### Bài 9 — Phân biệt source và binary compatibility

Một thư viện ban đầu có `register(Supplier<String>)`, sau đó thêm overload `register(Callable<String>)`. Điều gì có thể xảy ra với nguồn cũ `register(() -> "hello")`?

**Đáp án:** Khi biên dịch lại, lời gọi có thể trở nên mơ hồ. Điều đó là rủi ro **tương thích nguồn** của overload mới, dù bản nhị phân cũ đã liên kết với chữ ký ban đầu có thể tiếp tục gọi đúng chữ ký ấy nếu các điều kiện liên kết khác được giữ.

### Bài 10 — Kiểu SAM có bảo đảm hàm thuần không?

```java
AtomicInteger counter = new AtomicInteger();
Supplier<Integer> value = counter::incrementAndGet;
```

**Đáp án:** Không. `Supplier<Integer>` chỉ diễn đạt cách gọi `() → Integer`. Mỗi lần gọi thay đổi `counter`, nên kết quả phụ thuộc trạng thái ngoài, không phải hàm thuần.

### Bài 11 — Vì sao erasure không cho phép hai overload?

```java
static void use(Function<String, Integer> f) {}
static void use(Function<Integer, String> f) {}
```

**Đáp án:** Hai chữ ký đều bị xóa về tham số `Function`, gây name clash. Vấn đề nằm ở **khai báo phương thức** nên không thể chữa chỉ bằng cast lambda tại call site.

### Bài 12 — Sửa API ở mức thiết kế

Một API có `configure(Consumer<String>)` và `configure(Function<String,String>)` thường cần cast khi truyền `String::trim`. Hãy đề xuất thiết kế giảm mơ hồ.

**Đáp án gợi ý:** Dùng hai tên như `onText(Consumer<String>)` và `mapText(Function<String,String>)`. Tên API phân biệt xử lý có hiệu ứng với biến đổi giá trị. Có thể giữ overload cũ để tương thích trong thời gian chuyển đổi nhưng khuyến nghị API mới cho code viết mới.

## 22. Checklist khi gặp overload và lambda trong Java

Trước khi thêm overload hoặc sửa lỗi biên dịch, hãy tự hỏi:

1. **Lambda đã có target type chưa?** Nó đang nằm ở biến, tham số phương thức, `return` hay cast nào?
2. **Có những overload nào?** Liệt kê toàn bộ ứng viên có tên và số đối số phù hợp.
3. **Mỗi SAM có arity gì?** Lambda không tham số, một tham số hay nhiều tham số?
4. **Kiểu tham số của SAM là gì?** Có khác nhau đủ rõ để thêm tham số lambda tường minh không?
5. **Thân lambda void-compatible hay value-compatible?** Nó có là statement expression trả giá trị không?
6. **Khối lambda hoàn tất bình thường hay `return` giá trị?** Có trường hợp chỉ `throw` khiến cả hai hình dạng cùng hợp lệ không?
7. **Kiểu kết quả và ngoại lệ phù hợp không?** Có boxing/unboxing, generic inference hoặc checked exception cần xét?
8. **Method reference có nhiều phương thức đích không?** Gán vào biến kiểu SAM có làm rõ hơn không?
9. **Các overload có hợp lệ sau type erasure không?** Có phải chỉ khác generic type arguments hoặc kiểu trả không?
10. **Cast dùng đúng mục đích không?** Nó cung cấp kiểu đích cho lambda hay đang ép một đối tượng sai interface ở runtime?
11. **Tính thuần và side effect nằm ở đâu?** SAM chỉ nói kiểu gọi; không chứng minh callback không ghi log, đọc trạng thái hay ném lỗi.
12. **API có bền vững không?** Thêm một overload mới có khiến call site lambda cũ ambiguous khi biên dịch lại không?
13. **Tên phương thức có thể rõ hơn cast không?** Với `Consumer` và `Function` khác ý nghĩa, tách `onX`/`mapX` thường đáng cân nhắc.

**Điều cần nhớ:** lambda trong Java là **biểu thức phụ thuộc kiểu đích**, không phải một đối tượng “hàm chung” có kiểu tự suy ra ở mọi ngữ cảnh. Phân giải nạp chồng dựa trên **khả năng áp dụng và tính cụ thể của phương thức tại thời điểm biên dịch**; những SAM giống nhau về hình dạng hoặc một lambda vừa tương thích `void` vừa tương thích giá trị có thể khiến lời gọi **mơ hồ**. Gán lambda vào biến có kiểu rõ, dùng cast thích hợp, làm rõ `return` bằng dạng khối và thiết kế API có tên phản ánh mục đích là những cách xử lý đáng tin cậy. Khi học theo tư duy FP, hãy đồng thời nhớ rằng **chọn đúng functional interface không đồng nghĩa chứng minh hàm thuần hay không có tác dụng phụ**.
