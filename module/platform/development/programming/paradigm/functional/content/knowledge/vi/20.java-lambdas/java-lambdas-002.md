# Target typing: kiểu đích quyết định ý nghĩa của một lambda

Trong Java, biểu thức `(x) -> x + 1` trông giống một hàm có thể được gán cho biến bất kỳ. Nhưng trình biên dịch chưa thể xác định `x` là kiểu gì, phép cộng có ý nghĩa nào, hay biểu thức này đang triển khai phương thức nào nếu chưa biết **kiểu đích** (*target type*).

Ví dụ, cùng một đoạn cú pháp `s -> s.trim()` có thể được dùng để tạo một phép biến đổi chuỗi **trả về giá trị**, hoặc một hành động **không trả về giá trị**. Sự khác nhau không đến từ tên biến `s` mà đến từ **functional interface** mà Java yêu cầu tại vị trí sử dụng lambda.

Bài thuộc chương **Lambda trong Java** của module **FUNCTIONAL_PROGRAMMING**. Nội dung giúp hiểu lambda ở mức mô hình ngôn ngữ, kết nối với hàm bậc cao, hợp thành, dữ liệu bất biến và cách suy luận về tác dụng phụ. Trọng tâm là: **lambda trong Java là biểu thức phụ thuộc ngữ cảnh kiểu, không phải một kiểu hàm độc lập**. Nắm nguyên tắc này giúp đọc lỗi biên dịch, thiết kế API và sử dụng Stream, Optional, CompletableFuture đúng cách.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích **target typing** và vì sao một lambda Java cần **functional interface** làm kiểu đích.
2. Nhận ra **SAM** (*single abstract method*) và xác định kiểu tham số, kiểu kết quả mà trình biên dịch dùng để kiểm tra lambda.
3. Phân tích lambda trong các ngữ cảnh: gán biến, truyền tham số phương thức, `return`, ép kiểu, biểu thức điều kiện và khởi tạo mảng.
4. Giải thích vì sao `var f = x -> x + 1` và `Object f = () -> 1` không biên dịch được.
5. Phân biệt lambda **trả giá trị** với lambda dùng ở vị trí **trả `void`**, đặc biệt khi thân là một *statement expression*.
6. Nhận diện lỗi **overload mơ hồ** và giải quyết bằng tên hàm rõ hơn, biến có kiểu hoặc ép kiểu tường minh.
7. Hiểu sự tương tác giữa kiểu đích, suy luận kiểu generic, method reference, checked exception và biến được capture.
8. Vận dụng kiến thức vào `Predicate`, `Function`, `Consumer`, `Supplier`, `Comparator` và các pipeline Java thực tế.

## 2. Lambda trong Java khác “hàm có kiểu riêng” ở điểm nào?

Xem ba phép gán:

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

class Example {
    static void demo() {
        IntUnaryOperator increment = x -> x + 1;
        Function<Integer, Integer> incrementBoxed = x -> x + 1;

        System.out.println(increment.applyAsInt(4)); // 5
        System.out.println(incrementBoxed.apply(4)); // 5
    }
}
```

Hai lambda có cú pháp giống nhau nhưng **kiểu đích khác nhau**:

- `IntUnaryOperator` có phương thức trừu tượng `int applyAsInt(int operand)`.
- `Function<Integer,Integer>` có phương thức trừu tượng `Integer apply(Integer value)`.

Với `IntUnaryOperator`, `x` được xem là `int` và kết quả là `int`. Với `Function<Integer,Integer>`, `x` được xem là `Integer`; phép `+` có thể unbox rồi kết quả được box trở lại `Integer`. Trong ví dụ nhỏ, kết quả số giống nhau nhưng kiểu ở mức API và đặc điểm boxing khác nhau.

Điều đó dẫn tới quy tắc:

> **Một lambda không tự mang kiểu `(A) -> B` độc lập như nhiều ngôn ngữ hàm khác.** Java kiểm tra lambda dựa trên một kiểu đích tương thích là functional interface.

### Lambda là *poly expression*

Theo mô hình ngôn ngữ Java, lambda là **poly expression**: biểu thức mà kiểu và khả năng hợp lệ được xác định thông qua **ngữ cảnh kiểu đích**, thay vì một kiểu độc lập cố định trước mọi ngữ cảnh.

```java
// Hợp lệ: có kiểu đích là Runnable.
Runnable job = () -> System.out.println("Chạy");

// Hợp lệ: có kiểu đích là Supplier<String>.
java.util.function.Supplier<String> name = () -> "Java";

// Không hợp lệ: thiếu functional-interface target.
// var missing = () -> "Java";

// Không hợp lệ: Object không phải functional interface.
// Object anything = () -> "Java";
```

`Object` có thể chứa **tham chiếu đến một đối tượng lambda đã được tạo**; nhưng nó không thể là kiểu đích trực tiếp của lambda:

```java
Runnable task = () -> System.out.println("OK");
Object object = task; // Hợp lệ: chuyển tham chiếu đã có.

// Hợp lệ: ép lambda sang một functional interface trước.
Object alsoObject = (Runnable) () -> System.out.println("OK");
```

Vì sao phân biệt này quan trọng? Java cần biết lambda phải triển khai **phương thức chức năng nào**, nhận những kiểu tham số nào và trả kiểu kết quả gì. Kiểu `Object` đơn thuần không cung cấp thông tin đó.

## 3. Functional interface và SAM: nơi lambda nhận hợp đồng

Một **functional interface** là interface có **một phương thức trừu tượng chức năng** (*single abstract method*, SAM), sau khi áp dụng các quy tắc của ngôn ngữ về phương thức tương đương, kế thừa và các phương thức của `Object`. Interface vẫn có thể chứa phương thức `default` hoặc `static`.

```java
@FunctionalInterface
interface TextTransformer {
    String transform(String text);

    default String transformTrimmed(String text) {
        return transform(text.trim());
    }

    static TextTransformer identity() {
        return text -> text;
    }
}
```

`TextTransformer` có đúng một **hợp đồng trừu tượng chức năng** là:

```java
String transform(String text);
```

Vì vậy, có thể tạo một giá trị của interface bằng lambda:

```java
TextTransformer emphasize = text -> text.toUpperCase();

System.out.println(emphasize.transform("java"));         // JAVA
System.out.println(emphasize.transformTrimmed(" java ")); // JAVA
```

### Vai trò của `@FunctionalInterface`

Annotation `@FunctionalInterface` yêu cầu trình biên dịch kiểm tra interface phù hợp với quy tắc functional interface. Nó **không bắt buộc** để interface dùng được với lambda, nhưng nên thêm khi interface được thiết kế để nhận lambda.

Ví dụ không hợp lệ:

```java
// @FunctionalInterface  // Nếu bật annotation này sẽ báo lỗi.
interface NotFunctional {
    String read();
    void write(String value);
}
```

Hai phương thức trừu tượng khác nhau khiến `NotFunctional` không có một SAM duy nhất. Lambda không thể tự quyết định nên triển khai phương thức nào.

### “Một phương thức trừu tượng” không có nghĩa chỉ một phương thức

Interface có thể có `default` và `static`; chúng không tạo thêm SAM. Các phương thức tương ứng với phương thức công khai của `Object` cũng có quy tắc đặc biệt khi xác định functional interface. Trong bài học, cách kiểm tra nhanh nhất với một interface thông thường là **xác định phương thức trừu tượng chức năng cuối cùng và chữ ký của nó**.

## 4. Kiểu đích cung cấp thông tin gì?

Giả sử có:

```java
@FunctionalInterface
interface ScoreRule {
    int compute(String text);
}
```

Khi gán:

```java
ScoreRule rule = text -> text.length() * 10;
```

Java xác định:

1. **Số tham số:** `ScoreRule.compute` có một tham số.
2. **Kiểu tham số:** `text` được suy ra là `String`.
3. **Kiểu kết quả yêu cầu:** thân lambda phải tạo kết quả tương thích với `int`.
4. **Ngoại lệ được phép:** checked exception từ thân lambda phải tương thích với khai báo `throws` của SAM.
5. **Kiểu đối tượng đích:** giá trị cuối cùng triển khai interface `ScoreRule`.

Nếu đổi kiểu đích:

```java
java.util.function.Function<String, Integer> f =
    text -> text.length() * 10;
```

thì ý tưởng nghiệp vụ tương tự, nhưng phương thức chức năng có kiểu tham số `String` và kiểu trả về `Integer`. Khác biệt boxing có thể xuất hiện.

### Điều gì xảy ra khi khai báo tham số tường minh?

```java
java.util.function.Function<String, Integer> length =
    (String text) -> text.length();
```

Khai báo `String` trong lambda giúp người đọc nhìn thấy kiểu tham số, nhưng Java vẫn cần **kiểu đích** để xác định phương thức chức năng và kiểm tra phần còn lại của hợp đồng.

Nếu khai báo kiểu không khớp:

```java
// Lỗi: kiểu tham số lambda không tương thích với Function<String, Integer>.
// java.util.function.Function<String, Integer> broken =
//     (Integer text) -> text + 1;
```

Kiểu tường minh không cho phép tùy ý thay đổi SAM. Nó chỉ làm phần khai báo tham số rõ hơn và phải tương thích với kiểu mà interface yêu cầu.

## 5. Những ngữ cảnh cung cấp kiểu đích

Không chỉ câu lệnh gán biến mới có target typing. Java có thể lấy kiểu đích từ nhiều vị trí trong cú pháp.

### 5.1. Gán cho biến hoặc trường

```java
import java.util.function.Predicate;
import java.util.function.Supplier;

class AssignmentExamples {
    private final Runnable refresh = () -> System.out.println("Refresh");

    void demo() {
        Predicate<String> nonEmpty = s -> !s.isEmpty();
        Supplier<Integer> answer = () -> 42;

        System.out.println(nonEmpty.test("hi")); // true
        System.out.println(answer.get());        // 42
    }
}
```

Kiểu bên trái lần lượt quyết định: không tham số/trả `void`, một `String`/trả `boolean`, và không tham số/trả `Integer`.

### 5.2. Truyền lambda vào tham số phương thức

```java
import java.util.function.Predicate;

class MethodArgumentExample {
    static boolean passes(String value, Predicate<String> condition) {
        return condition.test(value);
    }

    public static void main(String[] args) {
        boolean accepted = passes("Java", text -> text.length() >= 4);
        System.out.println(accepted); // true
    }
}
```

Vị trí tham số thứ hai của `passes` đòi hỏi `Predicate<String>`. Vì thế `text` trong lambda được suy ra là `String` và biểu thức phải trả kết quả Boolean tương thích với `Predicate.test`.

Đây là nền tảng của **hàm bậc cao** trong Java: phương thức nhận hành vi qua một functional interface.

### 5.3. Lambda trong `return`

```java
import java.util.function.IntUnaryOperator;

class ReturnExample {
    static IntUnaryOperator plus(int amount) {
        return value -> value + amount;
    }

    public static void main(String[] args) {
        IntUnaryOperator addFive = plus(5);
        System.out.println(addFive.applyAsInt(10)); // 15
    }
}
```

Chữ ký `plus` nói rằng giá trị trả về là `IntUnaryOperator`. Do đó lambda ở `return` có kiểu đích `IntUnaryOperator`, `value` là `int` và kết quả cần là `int`.

### 5.4. Ép kiểu (cast)

```java
Runnable task = (Runnable) () -> System.out.println("Chạy");
java.util.function.Supplier<String> text =
    (java.util.function.Supplier<String>) () -> "hello";
```

Phép ép kiểu tường minh cung cấp kiểu đích khi cần disambiguation. Tuy nhiên, không nên dùng cast khắp nơi chỉ để che thiết kế API khó hiểu.

### 5.5. Biểu thức điều kiện có kiểu đích

```java
boolean detailed = true;

Runnable printer = detailed
    ? () -> System.out.println("Bản đầy đủ")
    : () -> System.out.println("Bản ngắn");

printer.run(); // "Bản đầy đủ"
```

Ở đây `Runnable` là kiểu đích cho biểu thức điều kiện dạng reference được sử dụng trong phép gán; các nhánh lambda được kiểm tra theo ngữ cảnh đó.

### 5.6. Phần tử của mảng và ngữ cảnh lồng

```java
Runnable[] actions = {
    () -> System.out.println("Bước 1"),
    () -> System.out.println("Bước 2")
};

actions[0].run(); // "Bước 1"
```

Kiểu thành phần `Runnable` cho từng lambda kiểu đích tương ứng. Tương tự, lambda có thể nằm trong lambda khác:

```java
import java.util.function.Function;
import java.util.function.Supplier;

Function<String, Supplier<Integer>> countLater =
    text -> () -> text.length();

Supplier<Integer> counting = countLater.apply("lambda");
System.out.println(counting.get()); // 6
```

Lambda ngoài được kiểm tra theo `Function<String, Supplier<Integer>>`, còn lambda trong theo `Supplier<Integer>` là kiểu kết quả mà thân lambda ngoài phải tạo.

**Quy tắc suy luận:** Mỗi khi thấy lambda, hãy hỏi: “**Kiểu đích đến từ cấu trúc bao quanh nào?**”, không chỉ nhìn phần thân `->`.

## 6. Cùng cú pháp, ý nghĩa khác: `Function` và `Consumer`

Xét hai dòng:

```java
import java.util.function.Consumer;
import java.util.function.Function;

class SameSyntaxExample {
    static void demo() {
        Function<String, String> transform = s -> s.trim();
        Consumer<String> action = s -> s.trim();

        System.out.println(transform.apply("  hi  ")); // "hi"
        action.accept("  hi  "); // Không trả kết quả.
    }
}
```

Vì sao **cùng `s -> s.trim()`** dùng được cho cả hai?

- `Function<String,String>` có SAM `String apply(String s)`. Giá trị trả về của `s.trim()` trở thành kết quả của `apply`.
- `Consumer<String>` có SAM `void accept(String s)`. Phần `s.trim()` là một **lời gọi phương thức**, loại biểu thức được phép dùng như câu lệnh; giá trị nó trả về bị bỏ qua.

Điều này rất dễ bị hiểu nhầm: `String.trim()` trả một `String`; gọi nó mà **bỏ kết quả** không thay đổi chuỗi đầu vào, vì `String` bất biến. Do đó `action.accept` trong ví dụ không mang lại một kết quả nghiệp vụ hữu ích.

### Một ví dụ có tác dụng phụ để thấy rõ `Consumer`

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> log = new ArrayList<>();
Consumer<String> record = item -> log.add(item);

record.accept("alpha");
System.out.println(log); // [alpha]
```

Lời gọi `log.add(item)` trả `boolean` nhưng cũng là *method invocation* nên có thể dùng trong lambda trả `void`. Đây là ví dụ **có tác dụng phụ** qua danh sách mutable, chỉ để giải thích target typing. Trong phần mềm theo phong cách hàm, nên cân nhắc gom tác dụng phụ tại ranh giới và dùng `Function` cho phép biến đổi thuần.

### Không phải mọi biểu thức trả giá trị đều dùng được ở vị trí `void`

```java
import java.util.function.Supplier;

// Hợp lệ: biểu thức số có giá trị 3.
Supplier<Integer> three = () -> 1 + 2;

// Không hợp lệ: "1 + 2" không phải statement expression.
// Runnable notRunnable = () -> 1 + 2;
```

Đối với lambda có **thân là biểu thức**, Java phân biệt tính tương thích với kết quả `void` và kết quả có giá trị:

- Nếu SAM trả giá trị, biểu thức phải tương thích với kiểu kết quả.
- Nếu SAM trả `void`, thân biểu thức cần thuộc loại **statement expression** hợp lệ theo Java, chẳng hạn lời gọi phương thức hoặc phép gán; không phải mọi phép toán đều hợp lệ.

Vì thế target typing quyết định không chỉ kiểu biến mà còn cả **việc có được bỏ qua giá trị trả về hay không**.

## 7. Lambda dạng expression và dạng block

Lambda có hai cách viết thân phổ biến:

```java
import java.util.function.Function;
import java.util.function.Supplier;

Function<String, Integer> lengthA = s -> s.length();

Function<String, Integer> lengthB = s -> {
    return s.length();
};

Supplier<String> hello = () -> {
    String result = "Xin chào";
    return result;
};
```

**Expression body** như `s -> s.length()` thường ngắn gọn; **block body** cần `return` khi SAM đòi trả giá trị và đường thực thi phải cho kết quả.

### Lỗi: bỏ `return` trong lambda cần giá trị

```java
// Không hợp lệ: Supplier<Integer>.get() cần kết quả Integer.
// Supplier<Integer> bad = () -> {
//     System.out.println("Tính");
// };

// Hợp lệ:
java.util.function.Supplier<Integer> good = () -> {
    System.out.println("Tính");
    return 42;
};
```

### Lỗi: trả giá trị trong lambda phải trả `void`

```java
// Không hợp lệ: Runnable.run() trả void.
// Runnable bad = () -> {
//     return 42;
// };

// Hợp lệ:
Runnable good = () -> {
    System.out.println("Đã chạy");
    return;
};
```

### Thân block có thể phù hợp cả dạng trả `void` và dạng có giá trị

Một block không hoàn thành bình thường, chẳng hạn chỉ chứa `throw`, có thể phù hợp với cả những SAM trả `void` và những SAM trả giá trị theo quy tắc tương thích của lambda:

```java
import java.util.concurrent.Callable;

Runnable failAsAction = () -> {
    throw new IllegalStateException("Không thể chạy");
};

Callable<Integer> failAsComputation = () -> {
    throw new IllegalStateException("Không có kết quả");
};
```

Cả hai lambda đều hợp lệ vì các block trên không có đường thực thi hoàn thành bình thường mà thiếu giá trị bắt buộc. Tuy nhiên, **ngoại lệ checked** và kiểu `throws` của SAM vẫn cần được kiểm tra riêng.

## 8. `var` không cấp được kiểu đích cho lambda độc lập

Java 10 giới thiệu suy luận kiểu cho **biến cục bộ** bằng `var`. Nhưng `var` không tự tạo functional interface cho một lambda:

```java
// Lỗi: lambda cần target type, var không cung cấp.
// var add = (x, y) -> x + y;
```

Viết đúng:

```java
import java.util.function.IntBinaryOperator;

IntBinaryOperator add = (x, y) -> x + y;
System.out.println(add.applyAsInt(3, 4)); // 7
```

Hoặc cung cấp kiểu bằng cast:

```java
import java.util.function.IntBinaryOperator;

var add = (IntBinaryOperator) (x, y) -> x + y;
System.out.println(add.applyAsInt(3, 4)); // 7
```

Trong dòng thứ hai, **cast** cung cấp functional-interface target; `var` chỉ suy luận kiểu cục bộ từ biểu thức đã có kiểu.

### Hai loại `var` trong lambda không giống nhau

Từ **Java 11**, Java cho phép `var` trong **danh sách tham số lambda**:

```java
import java.util.function.BiFunction;

BiFunction<String, String, String> join =
    (var left, var right) -> left + right;

System.out.println(join.apply("Java", " FP")); // "Java FP"
```

Ở đây, `var` trong `(var left, var right)` **không làm mất nhu cầu có kiểu đích**. Kiểu tham số vẫn được suy ra từ `BiFunction<String,String,String>`.

Không được trộn tùy ý các kiểu khai báo tham số trong cùng danh sách:

```java
// Sai (Java 11+): không trộn var với tham số suy luận không ghi kiểu.
// BiFunction<String, String, String> broken =
//     (var left, right) -> left + right;

// Sai: không trộn var với kiểu khai báo tường minh.
// BiFunction<String, String, String> alsoBroken =
//     (var left, String right) -> left + right;
```

**Phân biệt phiên bản:** Lambda được giới thiệu từ **Java 8**; `var` cho biến cục bộ có từ **Java 10**; `var` trong tham số lambda có từ **Java 11**. Khi làm việc với dự án dùng Java 8, không dùng cú pháp `(var x) -> ...`.

## 9. Kiểu đích và suy luận kiểu generic

Trong API tổng quát, kiểu đích có thể phụ thuộc vào **suy luận tham số kiểu** của phương thức gọi.

```java
import java.util.function.Function;

class GenericExample {
    static <T, R> R transform(
        T value,
        Function<? super T, ? extends R> mapper
    ) {
        return mapper.apply(value);
    }

    public static void main(String[] args) {
        Integer length = transform("lambda", text -> text.length());
        System.out.println(length); // 6
    }
}
```

Trình biên dịch phân tích toàn bộ lời gọi:

- Đối số `"lambda"` đóng góp ràng buộc rằng `T` có thể là `String`.
- Kiểu mong đợi bên trái `Integer` và phần thân lambda đóng góp ràng buộc về `R`.
- Lambda `text -> text.length()` được kiểm tra trong ngữ cảnh tham số hàm tương thích với `Function<? super T, ? extends R>`.

Không nên hình dung quá trình suy luận luôn diễn ra tuần tự “xác định xong mọi generic rồi mới nhìn lambda”. Trong Java, **suy luận generic và target typing có thể cung cấp ràng buộc qua lại**.

### Với Stream, kiểu phần tử tạo ngữ cảnh

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class StreamExample {
    static void demo() {
        List<String> words = Arrays.asList("a", "java", "functional");

        List<Integer> lengths = words.stream()
            .map(word -> word.length())
            .collect(Collectors.toList());

        System.out.println(lengths); // [1, 4, 10]
    }
}
```

`words.stream()` có kiểu `Stream<String>`; chữ ký `Stream.map` nhận `Function<? super T, ? extends R>`. Từ đó `word` được suy ra là `String` và kết quả `length()` là `int`, phù hợp để tạo `Integer` trong Stream kết quả.

Vì vậy, lỗi ở một lambda nằm sâu trong pipeline đôi khi bắt nguồn từ **kiểu đầu ra của bước phía trước**, không phải từ cú pháp lambda.

### Tránh phá suy luận bằng kiểu quá tổng quát

```java
// Kiểu đầu vào bị làm mất thông tin:
java.util.List<Object> values = java.util.Arrays.<Object>asList(
    "java", "lambda"
);

// Lỗi: Object không có phương thức length().
// values.stream().map(x -> x.length());
```

Nếu phần tử là `Object`, target type của tham số lambda cũng dựa trên `Object`. Trình biên dịch không thể tự giả định mọi phần tử `Object` trong danh sách đều là `String`. Nên giữ kiểu dữ liệu chính xác từ đầu hoặc thực hiện bước kiểm tra/chuyển kiểu có chủ ý.

## 10. Overload: khi có nhiều kiểu đích khả dĩ

Overload làm cho target typing trở nên thú vị: cùng một vị trí gọi có thể có **nhiều phương thức ứng viên**, mỗi phương thức đưa ra một kiểu đích khác nhau cho lambda.

Xét hai functional interface không có quan hệ kế thừa, cùng một kiểu phương thức chức năng:

```java
@FunctionalInterface
interface TextCheck {
    boolean test(String text);
}

@FunctionalInterface
interface NameCheck {
    boolean matches(String text);
}

class OverloadExample {
    static void evaluate(TextCheck rule) {
        System.out.println("TextCheck");
    }

    static void evaluate(NameCheck rule) {
        System.out.println("NameCheck");
    }

    static void demo() {
        // Không hợp lệ: cả hai overload cùng phù hợp.
        // evaluate(text -> text.isEmpty());
    }
}
```

Lambda `text -> text.isEmpty()` không tự có kiểu `TextCheck` hay `NameCheck`. Cả hai đều phù hợp về số tham số, kiểu `String` và kết quả `boolean`. Không có ứng viên rõ ràng cụ thể hơn; lời gọi **mơ hồ**.

### Cách 1: khai báo biến trung gian có kiểu

```java
TextCheck emptyText = text -> text.isEmpty();
evaluate(emptyText); // Chọn evaluate(TextCheck).
```

Khai báo biến khiến kiểu đích được xác định trước lời gọi overload.

### Cách 2: ép kiểu lambda

```java
evaluate((NameCheck) text -> text.isEmpty());
// Chọn evaluate(NameCheck).
```

Cast phù hợp để giải quyết một vị trí đơn lẻ, nhưng nếu xuất hiện dày đặc có thể báo hiệu API khó dùng.

### Cách 3: đặt tên phương thức theo ý nghĩa

Thay vì hai overload không phân biệt qua tên, API có thể dùng:

```java
static void evaluateText(TextCheck rule) {
    // ...
}

static void evaluateName(NameCheck rule) {
    // ...
}
```

Tên rõ ý nghĩa giúp người gọi không phải biết quy tắc overload phức tạp hoặc sử dụng cast không cần thiết.

### Hai interface phổ biến cũng có thể gây mơ hồ

```java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class AnotherOverload {
    static void execute(Callable<Integer> action) {
        // ...
    }

    static void execute(Supplier<Integer> action) {
        // ...
    }

    static void demo() {
        // Mơ hồ: cả Callable<Integer> và Supplier<Integer>
        // đều nhận 0 tham số và trả Integer.
        // execute(() -> 42);

        execute((Supplier<Integer>) () -> 42); // Rõ đích.
    }
}
```

Ngoài khác biệt về phương thức được gọi (`call` so với `get`) và quy tắc checked exception, hai interface này đều là đích hợp lệ cho `() -> 42`. Khác biệt `throws` của chúng không tự chọn ra overload duy nhất.

**Mẹo thiết kế API:** Tránh overload bằng các functional interface không có quan hệ ưu tiên rõ ràng nhưng cùng hình dạng SAM, đặc biệt với kiểu trả về tương tự. Lỗi `reference to ... is ambiguous` có thể là vấn đề thiết kế overload, không phải lambda viết sai.

## 11. Kiểu tường minh trong lambda có giúp hết mơ hồ không?

Có nhưng **không phải lúc nào cũng vậy**. Nếu hai ứng viên có **kiểu tham số SAM khác nhau**, kiểu tường minh có thể loại ứng viên không tương thích:

```java
import java.util.function.IntPredicate;
import java.util.function.Predicate;

class ExplicitParameterExample {
    static void check(IntPredicate predicate) {
        System.out.println("Số nguyên");
    }

    static void check(Predicate<String> predicate) {
        System.out.println("Chuỗi");
    }

    static void demo() {
        check((int n) -> n > 0);
        check((String s) -> !s.isEmpty());
    }
}
```

Hai kiểu khai báo tường minh làm rõ kiểu tham số mà lambda có thể nhận. Tuy nhiên, với ví dụ `TextCheck` và `NameCheck` ở phần trước, cả hai đều đòi `String -> boolean`. Viết:

```java
// Vẫn mơ hồ khi hai interface đều có SAM (String) -> boolean.
// evaluate((String text) -> text.isEmpty());
```

không tạo ra quan hệ ưu tiên giữa hai overload. Khi đó vẫn cần **cast sang interface**, biến trung gian có kiểu hoặc API có tên khác.

### Không overload chỉ theo kiểu generic bị xóa

Ví dụ sau cũng không hợp lệ, nhưng vì một lý do khác:

```java
import java.util.function.Function;

class ErasureExample {
    // Hai chữ ký sau gây name clash do type erasure:
    // static void use(Function<String, String> f) {}
    // static void use(Function<Integer, Integer> f) {}
}
```

Khi xóa tham số generic, cả hai có cùng chữ ký `use(Function)`. Java không cho overload hai phương thức chỉ khác đối số generic đã bị type erasure xóa.

Đừng nhầm **name clash do erasure** với **overload mơ hồ khi gọi lambda**: chúng là hai loại lỗi biên dịch khác nhau.

## 12. Method reference cũng phụ thuộc kiểu đích

Method reference dùng cú pháp `::`:

```java
import java.util.function.Function;
import java.util.function.ToIntFunction;

class MethodReferenceExample {
    static void demo() {
        ToIntFunction<String> lengthPrimitive = String::length;
        Function<String, Integer> lengthBoxed = String::length;

        System.out.println(lengthPrimitive.applyAsInt("Java")); // 4
        System.out.println(lengthBoxed.apply("Java"));          // 4
    }
}
```

`String::length` không tự quyết định phải triển khai `ToIntFunction<String>` hay `Function<String,Integer>`. Kiểu đích xác định cách lời gọi phương thức được **thích ứng** theo chữ ký SAM, gồm kiểu tham số và boxing khi cần.

### Method reference không phải một API mới

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> words = Arrays.asList("java", "lambda");

List<Integer> lengthsA = words.stream()
    .map(word -> word.length())
    .collect(Collectors.toList());

List<Integer> lengthsB = words.stream()
    .map(String::length)
    .collect(Collectors.toList());
```

Hai pipeline đều tạo `[4, 6]`. Method reference thường gọn khi lambda **chỉ chuyển tham số vào một phương thức sẵn có**.

Nhưng method reference có thể gây khó hiểu khi:

- Phương thức được tham chiếu **overload**.
- Có khác biệt giữa phương thức instance ràng buộc receiver và không ràng buộc receiver.
- Kiểu generic ở vị trí gọi không đủ rõ.
- Một method reference trở nên mơ hồ trước nhiều overload của phương thức nhận callback.

Khi vậy, viết lambda tường minh với biến và kiểu rõ ràng thường dễ hiểu hơn.

## 13. Checked exception cũng được kiểm tra theo kiểu đích

Java có hệ thống **checked exception**. Cùng một thân lambda có thể hợp lệ với SAM cho phép ném ngoại lệ, nhưng không hợp lệ với SAM không khai báo ngoại lệ đó.

```java
import java.io.IOException;
import java.util.concurrent.Callable;

class ExceptionExample {
    static void demo() {
        Callable<String> task = () -> {
            throw new IOException("Không đọc được dữ liệu");
        };

        // Không hợp lệ: Runnable.run() không khai báo IOException.
        // Runnable invalid = () -> {
        //     throw new IOException("Không đọc được dữ liệu");
        // };
    }
}
```

Vì `Callable.call()` khai báo `throws Exception`, thân lambda được phép ném `IOException`. Nhưng `Runnable.run()` không khai báo checked exception nào nên lambda không thể để `IOException` thoát ra trực tiếp theo kiểu đó.

### Thiết kế API không nên giấu checked exception bằng cast tùy tiện

Nếu callback đọc file, gọi mạng hoặc có thể thất bại, phải chọn hợp đồng rõ:

- Bắt và chuyển lỗi ở ranh giới phù hợp.
- Dùng một functional interface có `throws` tương thích.
- Trả về một kiểu kết quả như `Result<T,E>` nếu muốn mô hình hóa lỗi như dữ liệu.
- Dùng một API thư viện đã định nghĩa chiến lược xử lý lỗi và checked exception.

Việc ép lambda sang `Runnable` hoặc `Supplier` không thể hợp pháp hóa một checked exception mà SAM không cho phép. Cũng không nên bọc tất cả thành `RuntimeException` mà không có chính sách hợp lý, vì có thể mất thông tin lỗi và làm đường thất bại khó dự đoán.

## 14. Capture biến: target typing không làm lambda thành hàm thuần

Một lambda có thể đọc biến cục bộ bên ngoài phạm vi tham số của nó, gọi là **capture**:

```java
import java.util.function.IntUnaryOperator;

class CaptureExample {
    static IntUnaryOperator addOffset(int offset) {
        return number -> number + offset;
    }

    static void demo() {
        IntUnaryOperator plusTen = addOffset(10);
        System.out.println(plusTen.applyAsInt(5)); // 15
    }
}
```

Trong Java, biến cục bộ được lambda capture phải là **final hoặc effectively final**. `offset` không bị gán lại nên hợp lệ. Trình biên dịch từ chối trường hợp biến cục bộ được gán lại rồi capture:

```java
// Không hợp lệ:
int shift = 10;
shift = 20;
// IntUnaryOperator f = x -> x + shift;
```

Trái lại, một lambda vẫn có thể **đọc hoặc thay đổi trạng thái của đối tượng mutable** mà nó tham chiếu:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> messages = new ArrayList<>();
Consumer<String> append = message -> messages.add(message);

append.accept("A");
append.accept("B");

System.out.println(messages); // [A, B]
```

Tham chiếu `messages` không bị gán lại nên capture hợp lệ, nhưng **nội dung danh sách bị thay đổi**. Vì vậy:

- **Target typing** quyết định hợp đồng SAM.
- **Effectively final** hạn chế việc gán lại biến cục bộ được capture.
- **Hàm thuần** là yêu cầu mạnh hơn: không có tác dụng phụ quan sát được, cùng đầu vào và các phụ thuộc bất biến cho cùng kết quả.

Ba khái niệm liên quan nhưng **không đồng nghĩa**.

### Phạm vi của `this` trong lambda

Trong lambda Java, `this` có nghĩa tương ứng với **đối tượng bao ngoài** theo phạm vi từ vựng; lambda không tạo một `this` riêng như anonymous inner class. Điều này khác với lớp vô danh:

```java
class ScopeExample {
    private final String label = "outer";

    Runnable lambda() {
        return () -> System.out.println(this.label);
    }
}
```

Điểm này có thể ảnh hưởng khi chuyển mã từ anonymous class sang lambda. Hãy xét cả phạm vi biến, `this` và tác dụng phụ, không chỉ đổi cú pháp từ `new Interface() { ... }` sang `() -> ...`.

## 15. Lambda và anonymous class: cùng hợp đồng, khác cơ chế ngôn ngữ

Trước Java 8, callback thường được truyền bằng anonymous class:

```java
import java.util.Comparator;

Comparator<String> oldStyle = new Comparator<String>() {
    @Override
    public int compare(String left, String right) {
        return Integer.compare(left.length(), right.length());
    }
};
```

Với lambda:

```java
Comparator<String> shorterFirst =
    (left, right) -> Integer.compare(left.length(), right.length());
```

Cả hai thực hiện `Comparator<String>.compare(String,String)`; nhưng lambda:

- Không cần viết lại tên phương thức `compare`.
- Suy luận kiểu `left` và `right` từ `Comparator<String>`.
- Nhấn mạnh **hành vi so sánh**, thay vì cú pháp tạo lớp.
- Có ngữ nghĩa phạm vi khác với anonymous class, ví dụ cách xử lý `this`.

### Không coi đối tượng lambda là cấu trúc có danh tính ổn định

Ở runtime, lambda được triển khai thành một đối tượng tương thích functional interface. Nhưng Java **không bảo đảm một kiểu lớp triển khai cụ thể, số lần cấp phát hoặc danh tính tham chiếu ổn định** giữa các lần đánh giá lambda. Tránh thiết kế dựa trên tên lớp runtime của lambda, `==` giữa các lambda khác lần tạo, hoặc giả định mỗi lambda luôn sinh một instance mới.

Target typing là một vấn đề **biên dịch**; hành vi tạo/cấp phát đối tượng thực tế là chi tiết triển khai và tối ưu runtime. Không nên suy luận về hiệu năng chỉ từ hình thức viết lambda.

## 16. Target typing trong API Stream, Optional và CompletableFuture

Các API hàm của Java trở nên dễ hiểu hơn nếu ta đọc **chữ ký phương thức nhận lambda**.

### 16.1. Stream: `map` và `filter` yêu cầu hai kiểu callback khác nhau

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> words = Arrays.asList("a", "java", "fp", "lambda");

List<Integer> lengths = words.stream()
    .filter(s -> s.length() >= 3)
    .map(s -> s.length())
    .collect(Collectors.toList());

System.out.println(lengths); // [4, 6]
```

- `filter` mong `Predicate<? super String>`: lambda phải trả `boolean`, không đổi kiểu phần tử.
- `map` mong `Function<? super String, ? extends R>`: lambda đổi `String` thành kiểu `R`, trong ví dụ là `Integer`.

Bỏ `filter`, dòng `map` vẫn là phép chuyển kiểu. Bỏ `map`, dòng `filter` vẫn chỉ chọn phần tử. **Kiểu đích phản ánh ý định của API**, không chỉ cú pháp `->`.

### 16.2. Optional: map theo ngữ cảnh có thể vắng mặt

```java
import java.util.Optional;

Optional<String> nickname = Optional.of("  Hà  ");

Optional<Integer> length = nickname
    .map(String::trim)
    .map(String::length);

System.out.println(length); // Optional[2]
```

`Optional.map` mong `Function<? super T, ? extends U>`. Lambda/method reference được kiểm tra theo kiểu `T` của `Optional` hiện tại; sau mỗi `map`, kiểu `T` có thể đổi.

Nếu callback đã trả về `Optional<U>` và cần tránh lồng các lớp Optional, dùng `flatMap` phù hợp. Không phải vì mọi lambda là Monad, mà vì **kiểu đầu ra của callback** khác nhau:

- `T -> U`: dùng `map`.
- `T -> Optional<U>`: thường dùng `flatMap`.

### 16.3. CompletableFuture: biến đổi giá trị bất đồng bộ

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> future =
    CompletableFuture.completedFuture("lambda");

CompletableFuture<Integer> size =
    future.thenApply(text -> text.length());

System.out.println(size.join()); // 6
```

`thenApply` mong `Function<? super T, ? extends U>`, nên lambda `text` nhận `String` và tạo `Integer`. Nếu callback trả về **một CompletionStage khác**, `thenCompose` thường diễn đạt ý định hợp thành bất đồng bộ tốt hơn.

**Lưu ý về tác dụng phụ và thời điểm chạy:** `CompletableFuture` có thể đã hoàn tất hoặc công việc đã khởi động trước khi gọi `thenApply`. Lambda được target typed khi biên dịch, còn lịch chạy callback phụ thuộc cơ chế hoàn thành future và các phương thức `Async`/executor được sử dụng.

### 16.4. Comparator: số tham số quyết định ngay từ SAM

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<String> names = Arrays.asList("Bình", "An", "Hòa");

Comparator<String> byLength =
    (left, right) -> Integer.compare(left.length(), right.length());

names.sort(byLength);
System.out.println(names); // [An, Hòa, Bình]
```

`Comparator.compare` đòi **hai** tham số `String` và trả `int`. Lambda có một tham số hoặc trả Boolean không phù hợp. Thường có thể dùng `Comparator.comparingInt(String::length)` để biểu đạt cùng ý tưởng ngắn hơn; callback nhận `ToIntFunction<? super String>`.

## 17. Thiết kế API nhận lambda để ít gây hiểu nhầm

Khi xây dựng một API Java có callback, hãy chọn functional interface phản ánh đúng **vai trò** của callback.

| Vai trò | Functional interface thường gặp | SAM tiêu biểu |
| --- | --- | --- |
| Kiểm tra điều kiện | `Predicate<T>` | `boolean test(T value)` |
| Biến đổi giá trị | `Function<T,R>` | `R apply(T value)` |
| Thao tác nhận một giá trị, không trả kết quả | `Consumer<T>` | `void accept(T value)` |
| Cung cấp một giá trị | `Supplier<T>` | `T get()` |
| Chạy hành động không có đối số/giá trị trả về | `Runnable` | `void run()` |
| So sánh hai giá trị | `Comparator<T>` | `int compare(T a, T b)` |
| Tính trên số nguyên nguyên thủy | `IntUnaryOperator` | `int applyAsInt(int x)` |
| Tính có checked exception được khai báo | `Callable<V>` | `V call() throws Exception` |

### Ví dụ API có ý nghĩa rõ

```java
import java.util.function.Function;
import java.util.function.Predicate;

class TextPipeline {
    static String process(
        String input,
        Predicate<String> accepted,
        Function<String, String> transform
    ) {
        if (!accepted.test(input)) {
            throw new IllegalArgumentException("Không đạt điều kiện");
        }

        return transform.apply(input);
    }

    public static void main(String[] args) {
        String result = process(
            "  java  ",
            text -> !text.trim().isEmpty(),
            text -> text.trim().toUpperCase()
        );

        System.out.println(result); // JAVA
    }
}
```

Người gọi nhìn chữ ký có thể biết callback thứ nhất là **điều kiện Boolean**, callback thứ hai là **phép biến đổi**. Không cần một custom interface cho từng hàm nhỏ nếu các functional interface chuẩn đã diễn đạt đúng mục đích.

### Khi nào tạo functional interface riêng?

Nên tạo interface có tên nghiệp vụ khi:

- Hợp đồng có ý nghĩa riêng ngoài kiểu `Function<T,R>` thông thường.
- Cần khai báo checked exception đặc thù.
- Cần phương thức `default` hữu ích hoặc đặt tên SAM phản ánh ngôn ngữ miền.
- Muốn tránh trộn những callback **cùng hình dạng nhưng khác vai trò nghiệp vụ**.

Đổi lại, mỗi interface riêng tăng số kiểu cần học và có thể làm overload mơ hồ nếu nhiều interface có chữ ký giống nhau. Chỉ tạo abstraction khi nó tăng tính rõ ràng và giá trị bảo trì.

## 18. Những lỗi thường gặp và cách đọc thông báo biên dịch

| Hiện tượng | Nguyên nhân gốc | Cách xử lý |
| --- | --- | --- |
| `var f = x -> x + 1` không biên dịch | Không có functional-interface target | Khai báo `IntUnaryOperator` hoặc `Function<Integer,Integer>` |
| `Object x = () -> 1` không biên dịch | `Object` không phải functional interface | Chọn interface phù hợp rồi gán tham chiếu sang `Object` nếu cần |
| `incompatible parameter types in lambda expression` | Kiểu tham số viết tường minh không khớp SAM | Kiểm tra SAM và kiểu generic |
| `bad return type in lambda expression` | Thân không tạo kiểu kết quả SAM mong đợi | Sửa phép biến đổi hoặc chọn interface đúng |
| `missing return value` với block body | SAM cần trả giá trị nhưng có đường không trả | Bổ sung `return`/xử lý đủ nhánh |
| `reference to ... is ambiguous` | Nhiều overload đều có thể nhận lambda | Biến có kiểu, cast hoặc sửa tên overload |
| `unreported exception ...` | Checked exception không nằm trong `throws` của SAM | Chọn interface hợp đồng phù hợp hoặc xử lý lỗi |
| `local variables ... must be final or effectively final` | Capture biến cục bộ được gán lại | Giữ biến effectively final hoặc thiết kế lại dữ liệu |
| `cannot find symbol: method ...` trong lambda | Kiểu tham số suy ra từ nguồn/target không có phương thức | Kiểm tra generic và kiểu phần tử phía trước |
| `name clash ... same erasure` | Overload chỉ khác tham số generic bị xóa kiểu | Đổi tên hoặc thay thiết kế chữ ký |

### Quy trình đọc một lỗi lambda

1. **Tìm vị trí lambda:** nằm trong phép gán, lời gọi hàm, `return`, cast hay pipeline?
2. **Xác định functional interface đích:** nếu overload, liệt kê các ứng viên có thể dùng.
3. **Tìm SAM:** số tham số, kiểu tham số, kết quả, `throws`.
4. **Đối chiếu thân lambda:** expression/block, đường trả về, kiểu biểu thức, checked exception.
5. **Xem nguồn ràng buộc generic:** kiểu đầu vào từ `Stream<T>`, `Optional<T>` hay lời gọi generic.
6. **Xem capture và phạm vi:** biến cục bộ có effectively final không?
7. **Chỉ sau đó mới thêm cast hoặc annotation:** tránh ép kiểu vô căn cứ để chỉ “qua compiler”.

Đọc target type trước giúp giải quyết **nguyên nhân** thay vì sửa cú pháp ngẫu nhiên.

## 19. Bài tập và đáp án

### Bài tập 1 — Dự đoán kiểu tham số

Cho:

```java
java.util.function.Predicate<String> p = s -> s.length() > 3;
java.util.function.IntPredicate q = n -> n > 3;
```

Hỏi `s` và `n` có kiểu gì, hai lambda trả kiểu gì?

**Đáp án:** `s` là `String`, `n` là `int`. Cả hai SAM đều trả `boolean`, nhưng thuộc hai functional interface khác nhau.

### Bài tập 2 — Vì sao `Object` và `var` không đủ?

Hãy giải thích vì sao hai dòng sau không biên dịch:

```java
// Object x = () -> 10;
// var y = () -> 10;
```

**Đáp án:** Lambda không có kiểu độc lập trước ngữ cảnh đích. `Object` không có SAM; `var` không cung cấp functional interface để suy luận tham số/kết quả. Có thể viết `Supplier<Integer> y = () -> 10;` hoặc cast sang `Supplier<Integer>` trước khi dùng `var`.

### Bài tập 3 — Cùng lambda, hai hợp đồng

Với:

```java
java.util.function.Function<String, String> f = s -> s.trim();
java.util.function.Consumer<String> c = s -> s.trim();
```

Hai dòng có hợp lệ không? Ý nghĩa khác nhau như thế nào?

**Đáp án:** Cả hai hợp lệ. `f.apply` trả kết quả `trim`, còn `c.accept` bỏ kết quả vì SAM trả `void` và thân là method invocation. Do `String` bất biến, bỏ kết quả `trim` thường không tạo hiệu quả hữu ích.

### Bài tập 4 — Sửa overload mơ hồ

Cho:

```java
interface CheckA { boolean test(String text); }
interface CheckB { boolean test(String text); }

static void check(CheckA a) {}
static void check(CheckB b) {}

// check(text -> text.isEmpty());
```

Lời gọi bị lỗi gì và sửa thế nào?

**Đáp án:** Hai overload có SAM cùng hình dạng, nên lời gọi lambda mơ hồ. Dùng `CheckA a = text -> text.isEmpty(); check(a);` hoặc `check((CheckA) text -> text.isEmpty());`. Tốt hơn nữa, nếu hai hành vi khác nhau về nghiệp vụ, cân nhắc đặt tên phương thức khác nhau.

### Bài tập 5 — Checked exception

Vì sao lambda ném `IOException` trực tiếp hợp lệ với `Callable<String>` nhưng không hợp lệ với `Runnable`?

**Đáp án:** `Callable.call` khai báo `throws Exception`, bao phủ `IOException`; `Runnable.run` không khai báo checked exception. Target type định nghĩa hợp đồng checked exception của thân lambda.

### Bài tập 6 — Kiểu đầu ra của Stream

Với `Stream<String>` và:

```java
stream.map(s -> s.length())
```

Kiểu phần tử của Stream kết quả thường là gì? Còn `stream.filter(s -> s.length() > 3)` thì sao?

**Đáp án:** `map` tạo `Stream<Integer>` theo suy luận từ `int` và boxing; `filter` giữ `Stream<String>` vì chỉ chọn phần tử theo Boolean. Cả hai lambda nhận `String`.

### Bài tập 7 — Có thể dùng `var` ở đâu?

Đoạn nào hợp lệ với Java 11 trở lên?

```java
// A. var f = x -> x + 1;

// B.
java.util.function.IntUnaryOperator a = (var x) -> x + 1;

// C.
java.util.function.IntBinaryOperator b =
    (var x, int y) -> x + y;
```

**Đáp án:** Chỉ B hợp lệ. A không có target type; C trộn `var` với kiểu tham số tường minh trong cùng danh sách. Dùng `(var x, var y)` hoặc `(int x, int y)` cho C.

### Bài tập 8 — Capture có làm lambda thuần?

```java
java.util.List<String> log = new java.util.ArrayList<>();
java.util.function.Consumer<String> c = s -> log.add(s);
```

`log` không bị gán lại nhưng nội dung thay đổi khi gọi `c`. Lambda có thuần không?

**Đáp án:** Không. Quy tắc effectively final chỉ kiểm soát việc gán lại biến cục bộ được capture; `log.add` vẫn sửa trạng thái mutable, tạo tác dụng phụ.

### Bài tập 9 — Chọn interface đúng vai trò

Chọn functional interface phù hợp cho từng yêu cầu: (a) kiểm tra email hợp lệ, (b) định dạng một số tiền, (c) cung cấp thời gian hiện tại, (d) thực hiện ghi log không trả giá trị, (e) so sánh hai sản phẩm.

**Gợi ý đáp án:** (a) `Predicate<String>`, (b) `Function<Amount,String>` hoặc interface riêng nếu cần ngữ nghĩa miền, (c) `Supplier<Instant>`, (d) `Consumer<String>`, (e) `Comparator<Product>`. Các interface chỉ xác định hợp đồng callback; việc đọc đồng hồ hoặc ghi log vẫn là tác dụng phụ cần quản lý.

### Bài tập 10 — Thiết kế tránh nhập nhằng

Một API có hai overload `execute(Supplier<Integer>)` và `execute(Callable<Integer>)`. Hãy đề xuất cách để người gọi không phải cast ở nhiều nơi.

**Gợi ý đáp án:** Đặt tên tách biệt, ví dụ `executeValueSupplier` và `executeCallable`, hoặc giữ một API duy nhất với hợp đồng lỗi rõ ràng. Nếu cần cả hai, có thể cung cấp phương thức chuyển đổi explicit, nhưng tránh overload có SAM tương tự khiến `() -> 42` bị mơ hồ.

## 20. Ghi nhớ

**Target typing là cơ chế để Java xác định ý nghĩa kiểu của một lambda dựa trên functional interface mà ngữ cảnh yêu cầu.** Java dùng SAM để kiểm tra **số và kiểu tham số, kiểu kết quả, tính tương thích của thân lambda và checked exception**. Lambda không có kiểu hàm độc lập có thể suy ra trực tiếp cho `Object` hoặc `var` chưa có ngữ cảnh; phương thức overload có nhiều SAM tương thích có thể gây mơ hồ.

Khi viết Java theo phong cách hàm, hãy thiết kế API callback bằng những interface nói rõ vai trò: `Predicate` để kiểm tra, `Function` để biến đổi, `Consumer` để thực hiện thao tác, `Supplier` để cung cấp giá trị, và những interface nguyên thủy khi cần tránh boxing. Đọc kiểu đích và SAM trước khi xem thân lambda, giữ hàm biến đổi thuần khi có thể và kiểm soát trạng thái được capture. Tư duy này giúp **hợp thành hàm rõ ràng hơn, tránh lỗi biên dịch khó hiểu và thiết kế những pipeline dễ bảo trì**.
