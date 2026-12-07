# Suy luận kiểu tham số, kiểu trả về và dùng var trong lambda

Trong Java, biểu thức **lambda** cho phép mô tả một hành vi ngắn gọn để truyền vào hàm bậc cao, chẳng hạn **map**, **filter**, **sort** hoặc API nhận callback. Tuy nhiên, cách viết ngắn không có nghĩa lambda không có kiểu. **Java sử dụng kiểu đích (*target type*)** để suy luận kiểu tham số và kiểm tra kiểu kết quả của lambda. Kể từ **Java 11**, có thể dùng **var** khi khai báo tham số lambda mà vẫn giữ cơ chế suy luận kiểu tĩnh.

Bài thuộc chương **Lambda trong Java** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là hiểu mô hình kiểu của lambda, không chỉ học thuộc cú pháp. Khả năng suy luận kiểu giúp ta xây dựng các pipeline hàm bậc cao, biến đổi dữ liệu bất biến, phân biệt hàm thuần túy với tác dụng phụ và hiểu những đánh đổi khi đưa phong cách hàm vào Java.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **target typing** và mối quan hệ giữa lambda với phương thức trừu tượng duy nhất của **functional interface**.
2. Viết lambda theo ba dạng tham số: **suy luận ngầm**, **kiểu tường minh** và **var**.
3. Xác định kiểu trả về kỳ vọng theo phương thức SAM, phân biệt lambda **trả giá trị** và **void**.
4. Hiểu vì sao không thể khai báo **var f = x -> ...** mà không cung cấp target type.
5. Biết điểm khác nhau giữa Java 8, Java 10 và Java 11+ và quy tắc **không trộn var với các kiểu khai báo tham số khác**.
6. Nhận diện các trường hợp suy luận khó: overload, generic, boxing/unboxing, method reference và checked exception.
7. Sử dụng lambda trong Stream/Optional mà không nhầm nó với tính lười hoặc tính thuần túy.

## 1. Kiểu đích và functional interface

Một lambda Java có dạng cơ bản:

~~~java
(thamSo) -> bieuThuc

(thamSo) -> {
    // Các câu lệnh
    return giaTri;
}
~~~

Ví dụ:

~~~java
import java.util.function.Function;

Function<String, Integer> length = text -> text.length();

System.out.println(length.apply("Java")); // 4
~~~

Trong lambda, ta không ghi tên kiểu của **text**, nhưng Java biết nó là **String**. Điều đó đến từ phương thức trừu tượng của kiểu đích **Function<String, Integer>**:

~~~text
Function<String, Integer>
          |       |
          |       +---- Kiểu kết quả: Integer
          +------------ Kiểu tham số: String

Phương thức SAM: Integer apply(String input)

Lambda: text -> text.length()
        ^                ^
        String           int, được boxing thành Integer
~~~

Java **không** đơn giản nhìn vào phần thân **text.length()** rồi đoán tên kiểu bất kỳ có phương thức length. Kiểu đích cho biết chữ ký mà lambda phải đáp ứng; phần thân tiếp tục được kiểm tra theo chữ ký ấy.

### 1.1. Functional interface là gì?

Một **functional interface** có một phương thức trừu tượng cần triển khai (*single abstract method*, SAM) theo quy tắc ngôn ngữ; các phương thức tương ứng với public method của Object không được tính như phương thức trừu tượng chức năng. Interface vẫn có thể có **default method** và **static method**.

~~~java
@FunctionalInterface
interface Formatter {
    String format(int number);

    default String description() {
        return "Định dạng số nguyên";
    }
}

Formatter formatter = number -> number + " sản phẩm";
System.out.println(formatter.format(3)); // "3 sản phẩm"
~~~

Annotation **@FunctionalInterface** yêu cầu trình biên dịch kiểm tra hợp đồng này; một giao diện đáp ứng SAM có thể dùng cho lambda dù không gắn annotation. Ngược lại, một class bình thường hoặc interface có nhiều phương thức trừu tượng không tương đương sẽ không tự trở thành đích lambda.

Các kiểu chức năng quen thuộc:

| Interface | Phương thức SAM | Ý nghĩa |
| --- | --- | --- |
| **Function<T,R>** | R apply(T value) | Biến T thành R |
| **Predicate<T>** | boolean test(T value) | Kiểm tra điều kiện |
| **Consumer<T>** | void accept(T value) | Tiếp nhận T, không trả giá trị |
| **Supplier<T>** | T get() | Cung cấp T, không có tham số |
| **UnaryOperator<T>** | T apply(T value) | Biến T thành T |
| **BiFunction<T,U,R>** | R apply(T t, U u) | Biến hai giá trị thành R |
| **Comparator<T>** | int compare(T a, T b) | So sánh hai giá trị |
| **Runnable** | void run() | Không tham số và không trả giá trị |

### 1.2. Một lambda có thể phù hợp nhiều kiểu đích

~~~java
import java.util.function.Function;
import java.util.function.ToIntFunction;

Function<String, Integer> boxedLength =
    s -> s.length();

ToIntFunction<String> primitiveLength =
    s -> s.length();

System.out.println(boxedLength.apply("FP"));          // 2
System.out.println(primitiveLength.applyAsInt("FP"));  // 2
~~~

Với **Function<String,Integer>**, giá trị int từ length() được **boxing** thành Integer. Với **ToIntFunction<String>**, kết quả của SAM là int. Cùng thân lambda nhưng target type quyết định chữ ký và các chuyển đổi kiểu cần thiết.

## 2. Lambda nhận target type từ đâu?

Java có thể cung cấp target type từ **phép gán**, **đối số phương thức**, **giá trị return**, **ép kiểu** hoặc ngữ cảnh tương thích khác.

### 2.1. Từ phép gán

~~~java
import java.util.function.Predicate;

Predicate<String> nonEmpty = value -> !value.isEmpty();
// value có kiểu String.
~~~

### 2.2. Từ đối số của phương thức

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Predicate;

class FilterExample {
    static long countMatching(
            List<String> data,
            Predicate<String> condition) {
        return data.stream().filter(condition).count();
    }

    public static void main(String[] args) {
        long count = countMatching(
            Arrays.asList("A", "", "BC"),
            text -> !text.isEmpty()
        );

        System.out.println(count); // 2
    }
}
~~~

Ở lời gọi countMatching, kiểu tham số thứ hai là **Predicate<String>**, vì thế **text** là String. Không cần tạo biến Predicate trung gian chỉ để có kiểu đích.

### 2.3. Từ kiểu trả về của phương thức bao quanh

~~~java
import java.util.function.Function;

class FunctionFactory {
    static Function<String, Integer> createLength() {
        return text -> text.length();
    }
}
~~~

Khai báo kiểu trả về **Function<String,Integer>** của createLength xác định target type cho biểu thức lambda phía sau return.

### 2.4. Từ phép ép kiểu

~~~java
import java.util.function.IntUnaryOperator;

class CastExample {
    public static void main(String[] args) {
        IntUnaryOperator plusOne =
            (IntUnaryOperator) (n -> n + 1);

        System.out.println(plusOne.applyAsInt(4)); // 5
    }
}
~~~

Phép cast cung cấp target functional interface. Trong trường hợp không có overload mơ hồ, thường chỉ cần khai báo kiểu biến rõ ràng thay vì thêm cast.

### 2.5. Vì sao khai báo var cho chính biến lambda lại thất bại?

~~~java
// KHÔNG BIÊN DỊCH:
// var addOne = x -> x + 1;
~~~

Biến cục bộ khai báo **var** (Java 10+) cần suy ra kiểu từ biểu thức khởi tạo. Nhưng biểu thức lambda **cần một target type trước**; nó không tự quyết định mình nên là Function<Integer,Integer>, IntUnaryOperator hay một interface khác.

Sửa bằng cách ghi target type:

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator addOne = x -> x + 1;
~~~

Hoặc cung cấp target type bằng cast:

~~~java
var addTwo = (IntUnaryOperator) (x -> x + 2);
System.out.println(addTwo.applyAsInt(3)); // 5
~~~

**Phân biệt:** var ở **khai báo biến cục bộ** và var trong **danh sách tham số lambda** là hai vị trí cú pháp khác nhau. Không trường hợp nào làm lambda hết cần target functional interface.

## 3. Ba cách khai báo kiểu tham số lambda

Từ **Java 11**, với một lambda có hai tham số, ba kiểu viết sau đều hợp lệ:

~~~java
import java.util.function.BiFunction;

// 1. Suy luận ngầm từ SAM.
BiFunction<Integer, Integer, Integer> sum1 =
    (a, b) -> a + b;

// 2. Ghi kiểu tham số tường minh.
BiFunction<Integer, Integer, Integer> sum2 =
    (Integer a, Integer b) -> a + b;

// 3. Dùng var trên từng tham số (Java 11+).
BiFunction<Integer, Integer, Integer> sum3 =
    (var a, var b) -> a + b;

System.out.println(sum1.apply(2, 3)); // 5
System.out.println(sum2.apply(2, 3)); // 5
System.out.println(sum3.apply(2, 3)); // 5
~~~

Ba lambda có **cùng kiểu đích**. Chữ var **không** tạo kiểu động và không có nghĩa tham số sẽ là Object: các tham số vẫn là Integer theo chữ ký BiFunction<Integer,Integer,Integer>.

### 3.1. Lambda một tham số

~~~java
import java.util.function.Function;

Function<String, Integer> a = s -> s.length();
Function<String, Integer> b = (s) -> s.length();
Function<String, Integer> c = (String s) -> s.length();
Function<String, Integer> d = (var s) -> s.length(); // Java 11+
~~~

Chỉ có **tham số suy luận ngầm duy nhất** mới có thể bỏ ngoặc. Khi ghi kiểu tường minh hoặc var, phải có ngoặc đơn.

~~~java
// KHÔNG BIÊN DỊCH:
// Function<String, Integer> bad1 = var s -> s.length();
// Function<String, Integer> bad2 = String s -> s.length();
~~~

### 3.2. Lambda không tham số

~~~java
import java.util.function.Supplier;

Supplier<String> name = () -> "Java";
System.out.println(name.get()); // Java
~~~

Cặp ngoặc rỗng **()** bắt buộc khi lambda không nhận tham số; không có biến nào để khai báo kiểu hoặc dùng var.

### 3.3. Không được trộn phong cách khai báo

~~~java
import java.util.function.BiFunction;

// Hợp lệ: cả hai suy luận ngầm.
BiFunction<String, String, String> a =
    (left, right) -> left + right;

// Hợp lệ: cả hai ghi String.
BiFunction<String, String, String> b =
    (String left, String right) -> left + right;

// Hợp lệ: cả hai dùng var.
BiFunction<String, String, String> c =
    (var left, var right) -> left + right;

// KHÔNG BIÊN DỊCH:
// BiFunction<String, String, String> d =
//     (var left, right) -> left + right;

// KHÔNG BIÊN DỊCH:
// BiFunction<String, String, String> e =
//     (String left, var right) -> left + right;

// KHÔNG BIÊN DỊCH:
// BiFunction<String, String, String> f =
//     (String left, right) -> left + right;
~~~

Trong cùng danh sách tham số lambda, chọn **tất cả suy luận ngầm**, hoặc **tất cả khai báo kiểu**, hoặc **tất cả dùng var**. Không được trộn các dạng này.

| Số tham số | Suy luận ngầm | Kiểu tường minh | var (Java 11+) |
| --- | --- | --- | --- |
| 0 | () -> 1 | Không có tham số để ghi | Không áp dụng |
| 1 | x -> x hoặc (x) -> x | (String x) -> x | (var x) -> x |
| 2 | (x, y) -> x + y | (int x, int y) -> x + y | (var x, var y) -> x + y |

Các biểu thức trong bảng chỉ minh họa **cú pháp**; khi dùng thực tế chúng vẫn phải được đặt vào target functional interface tương thích.

## 4. Suy luận tham số từ SAM, không từ tên biến

~~~java
import java.util.Comparator;

Comparator<String> byLength =
    (first, second) ->
        Integer.compare(first.length(), second.length());
~~~

Với Comparator<String>, SAM là **int compare(String first, String second)**. Vì vậy, first và second có kiểu String, và kết quả lambda phải tương thích int. Đổi tên biến thành x/y không ảnh hưởng kiểu.

### 4.1. Kiểu tường minh phải khớp với target

~~~java
Comparator<String> explicit =
    (String first, String second) ->
        Integer.compare(first.length(), second.length());

// KHÔNG BIÊN DỊCH:
// Comparator<String> invalid =
//     (Integer a, Integer b) -> a.compareTo(b);
~~~

Khai báo (Integer,Integer) không đáp ứng chữ ký Comparator<String>. Dù thân lambda có hợp lệ riêng lẻ, target type vẫn bắt buộc.

### 4.2. Boxing và interface chuyên biệt cho số nguyên thủy

~~~java
import java.util.function.IntPredicate;
import java.util.function.Predicate;

IntPredicate positiveInt = n -> n > 0;
Predicate<Integer> positiveBoxed = n -> n > 0;

System.out.println(positiveInt.test(3));     // true
System.out.println(positiveBoxed.test(3));  // true
~~~

Trong IntPredicate, n là **int**. Trong Predicate<Integer>, n là **Integer**, có thể unbox trong biểu thức so sánh. Các interface chuyên biệt như IntPredicate, IntUnaryOperator hay ToIntFunction<T> có thể tránh một phần boxing/unboxing, nhưng ảnh hưởng hiệu năng cần đo trong bối cảnh thực tế.

### 4.3. Generic method góp phần xác định kiểu

~~~java
import java.util.List;
import java.util.function.Predicate;

class GenericExample {
    static <T> long countIf(
            List<T> data,
            Predicate<? super T> test) {
        return data.stream().filter(test).count();
    }

    public static void main(String[] args) {
        long result = countIf(
            List.of("FP", "", "Java"),
            s -> !s.isEmpty()
        );
        System.out.println(result); // 2
    }
}
~~~

Đối số List<String> cung cấp thông tin suy luận T là String, từ đó callback của Predicate phù hợp với phần tử chuỗi. Khi generic phức tạp, lỗi có thể xuất phát từ **nhiều ràng buộc kiểu cùng lúc**, không chỉ từ cú pháp lambda.

## 5. Kiểu trả về của lambda

Lambda Java **không có một vị trí riêng để khai báo kiểu trả về** giống phương thức thường. Kiểu trả về mong đợi được xác định từ **SAM của target functional interface**. Thân lambda phải tương thích kiểu ấy.

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

Function<Integer, String> label =
    n -> "Số " + n;

Supplier<Integer> answer =
    () -> 42;
~~~

Lambda đầu trả String. Lambda sau có biểu thức 42 kiểu int và được boxing thành Integer theo đích.

### 5.1. Thân biểu thức trả giá trị

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<Integer, Integer> square = n -> n * n;
Predicate<String> longText = s -> s.length() > 4;
~~~

Biểu thức thân được kiểm tra trong ngữ cảnh return type của SAM. Không phải mọi biểu thức có giá trị đều dùng được ở vị trí target void; phải xét **void compatibility**.

### 5.2. Thân khối và các nhánh return

~~~java
Function<Integer, String> signLabel = n -> {
    if (n > 0) {
        return "Dương";
    }
    if (n < 0) {
        return "Âm";
    }
    return "Không";
};
~~~

Với target yêu cầu kết quả String, các đường đi có thể hoàn tất bình thường phải trả về kiểu tương thích hoặc kết thúc bất thường (như ném ngoại lệ). Nếu thiếu return ở một đường đi, trình biên dịch báo lỗi.

~~~java
// KHÔNG BIÊN DỊCH: thiếu return khi n <= 0.
// Function<Integer, String> bad = n -> {
//     if (n > 0) return "Dương";
// };

// KHÔNG BIÊN DỊCH: trả int cho target String.
// Function<Integer, String> bad2 = n -> {
//     if (n > 0) return "OK";
//     return 1;
// };
~~~

### 5.3. Lambda void và statement expression

~~~java
import java.util.function.Consumer;

Consumer<String> printer =
    message -> System.out.println(message);

printer.accept("Xin chào");
~~~

Consumer.accept trả void. Lời gọi System.out.println là một **statement expression** phù hợp body dạng biểu thức của lambda void.

~~~java
Runnable printHello = () -> {
    System.out.println("Hello");
    return; // Hợp lệ: return không kèm giá trị.
};

// KHÔNG BIÊN DỊCH:
// Runnable broken = () -> { return 42; };
~~~

Biểu thức so sánh logic không phải statement expression:

~~~java
// KHÔNG BIÊN DỊCH:
// Consumer<String> invalid = s -> s.length() > 0;

// Hợp lệ với SAM yêu cầu boolean:
Predicate<String> hasText = s -> s.length() > 0;
~~~

Trong Java, một lời gọi phương thức trả giá trị vẫn có thể là **statement expression** phù hợp với lambda void-compatible nếu giá trị bị bỏ qua. Nhưng biểu thức số học/logic thuần như n + 1 hoặc s.length() > 0 không trở thành statement expression chỉ vì ta không dùng kết quả.

### 5.4. Phân biệt void với Void

~~~java
import java.util.function.Function;

Function<String, Void> trace = text -> {
    System.out.println(text);
    return null;
};
~~~

Void là một **kiểu tham chiếu**, còn void nghĩa là **không có giá trị trả về**. Nếu chỉ cần thao tác, Consumer hoặc Runnable thường diễn đạt mục đích rõ hơn Function<T,Void>.

## 6. Dùng var trong tham số lambda: Java 11+

**Java 8** đưa lambda vào ngôn ngữ. **Java 10** bổ sung var cho khai báo biến cục bộ. **Java 11** mở rộng cú pháp var sang **tham số lambda được suy luận kiểu**.

~~~java
import java.util.function.BinaryOperator;

BinaryOperator<String> join =
    (var left, var right) -> left + right;
~~~

Cả hai tham số vẫn có kiểu String vì SAM của BinaryOperator<String> là String apply(String,String). Var không đổi target type, không làm kiểu động và không liên quan trực tiếp đến việc thực thi bất đồng bộ.

### 6.1. Lý do quan trọng: thêm annotation mà giữ kiểu suy luận

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.function.BinaryOperator;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.SOURCE)
@interface ReviewedParameter {}

class AnnotationExample {
    static BinaryOperator<String> combine =
        (@ReviewedParameter var left,
         @ReviewedParameter var right) -> left + right;
}
~~~

Var cho phép thêm annotation lên tham số mà không cần viết lại tên kiểu tường minh. Annotation trong ví dụ **không tự thực hiện kiểm tra null hoặc bất kỳ hành vi runtime nào**; hiệu lực tùy cách định nghĩa và công cụ xử lý.

### 6.2. Mọi tham số cùng chọn var

~~~java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> sum =
    (var x, var y) -> x + y;

// KHÔNG BIÊN DỊCH: trộn var với khai báo ngầm.
// BiFunction<Integer, Integer, Integer> wrong =
//     (var x, y) -> x + y;

// KHÔNG BIÊN DỊCH: trộn var với kiểu tường minh.
// BiFunction<Integer, Integer, Integer> wrong2 =
//     (var x, Integer y) -> x + y;
~~~

Ngay cả khi chỉ cần annotation trên một tham số, tham số còn lại vẫn phải dùng var nếu bạn chọn dạng suy luận có var:

~~~java
// Giả sử annotation ReviewedParameter đã được định nghĩa.
BinaryOperator<String> merge =
    (@ReviewedParameter var first, var second) -> first + second;
~~~

### 6.3. Không thể dùng var để thay kiểu đích

~~~java
import java.util.function.Function;

Function<String, Integer> length =
    (var text) -> text.length(); // text là String.

// KHÔNG BIÊN DỊCH:
// var broken = (var text) -> text.length();
~~~

Ở dòng sai, cả khai báo biến lẫn tham số lambda đều yêu cầu suy luận mà chưa có functional interface đích. Dùng var nhiều hơn **không bổ sung thông tin target type**.

### 6.4. Bảng phiên bản và cấu hình biên dịch

| Cú pháp | Phiên bản hỗ trợ | Vai trò |
| --- | --- | --- |
| s -> s.length() trong SAM phù hợp | Java 8 | Lambda suy luận kiểu tham số ngầm |
| (String s) -> s.length() | Java 8 | Lambda khai báo kiểu tường minh |
| var number = 3; | Java 10 | Suy luận kiểu biến cục bộ |
| (var s) -> s.length() trong SAM phù hợp | Java 11 | Suy luận tham số lambda theo cú pháp var |

Nếu dự án đặt **source level thấp hơn Java 11**, cú pháp var trong lambda không dùng được dù máy có JDK phiên bản cao hơn. Hãy xét cấu hình biên dịch thực tế, đặc biệt các tùy chọn như **--release** hoặc thiết lập tương ứng trong hệ thống build.

## 7. Overload và generic: khi bộ suy luận cần thêm ngữ cảnh

### 7.1. Overload có chữ ký SAM tương tự nhau

~~~java
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class OverloadExample {
    static void execute(Supplier<String> supplier) {
        System.out.println(supplier.get());
    }

    static void execute(Callable<String> callable) {
        try {
            System.out.println(callable.call());
        } catch (Exception ex) {
            throw new RuntimeException(ex);
        }
    }

    public static void main(String[] args) {
        // KHÔNG BIÊN DỊCH: overload mơ hồ.
        // execute(() -> "hello");

        // Sử dụng cast để chọn đích.
        execute((Supplier<String>) () -> "hello");

        // Hoặc khai báo biến có kiểu rõ ràng.
        Callable<String> job = () -> "world";
        execute(job);
    }
}
~~~

**Supplier<String>** và **Callable<String>** đều mô tả SAM không tham số, trả String. Lambda **() -> "hello"** tự nó không đủ để phân biệt overload nào được chọn. Cast hoặc biến trung gian làm target type rõ ràng.

Lưu ý: đây không phải lý do để chọn cast một cách ngẫu nhiên. Supplier không khai báo checked exception, trong khi Callable.call() khai báo có thể ném Exception. Hãy chọn loại interface **đúng hợp đồng**.

### 7.2. Generic method ràng buộc cả kiểu đầu vào lẫn đầu ra

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

class GenericMapExample {
    static <A, B> List<B> transform(
            List<A> items,
            Function<? super A, ? extends B> convert) {
        List<B> result = new ArrayList<>();
        for (A item : items) {
            result.add(convert.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> lengths = transform(
            List.of("Java", "FP", "Lambda"),
            value -> value.length()
        );

        System.out.println(lengths); // [4, 2, 6]
    }
}
~~~

Kiểu của danh sách vào cung cấp thông tin A là String. Kiểu kết quả kỳ vọng List<Integer> và biểu thức value.length() góp phần ràng buộc B. Việc suy luận trong phương thức generic là **quá trình tìm lời giải nhất quán cho các ràng buộc kiểu**, không đơn thuần suy luận từ tên biến lambda.

Nếu suy luận thất bại trong API phức tạp, có thể giúp trình biên dịch bằng cách:

- Đặt **biến trung gian có kiểu** như Function<String,Integer> trước khi gọi.
- Ghi rõ kiểu tham số lambda nếu thực sự làm rõ nghĩa.
- Cung cấp type arguments của phương thức generic trong trường hợp cần thiết.
- Tránh raw types làm mất thông tin kiểu.

Không nên vội thêm cast không an toàn để né thông báo lỗi. Trước hết kiểm tra chữ ký generic của API và kiểu dữ liệu nguồn.

### 7.3. Thân lambda không được tự quyết định kiểu trả về bất chấp target

~~~java
import java.util.function.Function;

Function<Integer, Number> half =
    n -> n / 2.0;

Number result = half.apply(3); // Double có giá trị 1.5
~~~

Biểu thức n / 2.0 có kiểu double, có thể được boxing thành Double rồi dùng như Number theo target. Nhưng điều này không có nghĩa lambda tự “định nghĩa” kiểu trả về là Double trong mọi ngữ cảnh; interface đích đã yêu cầu Number.

~~~java
// KHÔNG BIÊN DỊCH: số không tự biến thành String.
// Function<Integer, String> wrong = n -> n + 1;

// Hợp lệ khi chủ động chuyển đổi.
Function<Integer, String> correct =
    n -> Integer.toString(n + 1);
~~~

### 7.4. Kiểm tra kiểu của các nhánh điều kiện

~~~java
import java.util.function.Function;

Function<Integer, String> category =
    n -> n > 0 ? "Dương" : "Không dương";
~~~

Hai nhánh đều cho String, phù hợp target. Nếu các nhánh trả kiểu khác nhau, Java áp dụng quy tắc biểu thức điều kiện và target typing tương ứng; không nên giả định luôn hợp lệ chỉ vì mọi giá trị đều có thể đổi thành Object. Hãy định nghĩa kết quả nghiệp vụ có **kiểu nhất quán**.

## 8. Method reference cũng cần target type

Khi lambda chỉ gọi phương thức hiện có, **method reference** thường ngắn và rõ:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, Integer> lengthLambda =
    s -> s.length();
Function<String, Integer> lengthReference =
    String::length;

Predicate<String> emptyLambda =
    s -> s.isEmpty();
Predicate<String> emptyReference =
    String::isEmpty;
~~~

Trong các ví dụ này, hai cách viết có hành vi tương đương khi áp dụng cho các giá trị đầu vào phù hợp. **Method reference cũng là biểu thức cần target type**.

~~~java
// KHÔNG BIÊN DỊCH: thiếu target type.
// var length = String::length;

Function<String, Integer> length = String::length;
~~~

Không nhất thiết dùng method reference thay mọi lambda. Nếu cần điều kiện, hai bước biến đổi, kiểm tra giá trị hoặc một nhánh nghiệp vụ, biểu thức lambda có thể dễ đọc hơn:

~~~java
import java.util.function.Function;

Function<String, String> normalized =
    s -> s.trim().toUpperCase();
~~~

Chọn cách diễn đạt làm rõ **ý định**, không chỉ giảm số ký tự.

## 9. Suy luận kiểu trong Stream và Optional

### 9.1. Kiểu qua từng bước Stream

~~~java
import java.util.List;
import java.util.stream.Collectors;

class PipelineExample {
    public static void main(String[] args) {
        List<String> normalized = List.of("  Java ", "", " FP ")
            .stream()
            .map(text -> text.trim())
            .filter(text -> !text.isEmpty())
            .map(text -> text.toUpperCase())
            .collect(Collectors.toList());

        System.out.println(normalized); // [JAVA, FP]
    }
}
~~~

Phân tích:

1. **stream()** tạo Stream<String>.
2. **map** nhận Function<? super String,? extends R>; text là String và kết quả của trim là String.
3. **filter** yêu cầu Predicate<? super String>; lambda trả boolean.
4. **map** thứ hai tiếp tục chuyển String thành String.
5. **collect** lấy kết quả thành List<String>.

Các thao tác trung gian của Java Stream thường **lazy**; callback được gọi khi thực hiện thao tác kết thúc (*terminal operation*) như collect hoặc count, tùy pipeline. Điều này **không** có nghĩa bản thân lambda là lazy. Lambda chỉ mô tả hành vi; Stream quyết định khi nào gọi nó.

### 9.2. Map có thể làm đổi kiểu phần tử

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> lengths = List.of("A", "Java", "Functional")
    .stream()
    .map(s -> s.length())
    .collect(Collectors.toList());

System.out.println(lengths); // [1, 4, 10]
~~~

Stream<String> chuyển thành Stream<Integer>. Hàm String.length trả int, rồi kết quả được boxing thành Integer phù hợp với generic Stream<Integer>. Không cần ghi kiểu Integer trên tham số lambda.

### 9.3. Optional.map và ngoại lệ

~~~java
import java.util.Optional;

Optional<String> raw = Optional.of("42");
Optional<Integer> parsed = raw.map(Integer::parseInt);

System.out.println(parsed); // Optional[42]
~~~

Nếu đầu vào là chuỗi không hợp lệ, Integer.parseInt ném NumberFormatException. **Optional.map không tự bắt lỗi** rồi chuyển thành Optional.empty(). Kiểu kết quả Optional<Integer> diễn đạt có/không có kết quả theo quy tắc Optional, không bảo đảm mọi phép parse an toàn.

### 9.4. Map khác flatMap ngay cả khi lambda được suy luận đúng kiểu

~~~java
import java.util.Optional;

Optional<String> maybeCode = Optional.of("12");

Optional<Optional<Integer>> nested =
    maybeCode.map(code -> Optional.of(Integer.parseInt(code)));

Optional<Integer> flat =
    maybeCode.flatMap(code -> Optional.of(Integer.parseInt(code)));
~~~

Map giữ lại lớp Optional do callback trả về, còn flatMap hợp nhất một tầng Optional. **Việc biết kiểu tham số lambda không tự giải quyết chuyện callback trả kiểu có ngữ cảnh**; cần chọn đúng phép toán theo ý nghĩa tính toán.

## 10. Biến capture: effectively final không phải bất biến đối tượng

### 10.1. Local variable được capture phải final hoặc effectively final

~~~java
import java.util.function.IntUnaryOperator;

int increment = 3;
IntUnaryOperator addIncrement = n -> n + increment;

System.out.println(addIncrement.applyAsInt(4)); // 7
~~~

Ở đây increment là *effectively final*: không được gán lại sau khi đã khởi tạo. Nếu thêm **increment++** trong cùng phạm vi, trình biên dịch báo lỗi vì biến cục bộ được lambda capture không còn effectively final.

~~~java
// KHÔNG BIÊN DỊCH nếu biến increment được capture:
// increment++;
~~~

Quy tắc áp dụng cho **biến cục bộ**, không tự đóng băng mọi đối tượng mà biến tham chiếu tới.

### 10.2. Capture tham chiếu tới đối tượng mutable vẫn có tác dụng phụ

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> messages = new ArrayList<>();
Consumer<String> remember = text -> messages.add(text);

remember.accept("A");
remember.accept("B");
System.out.println(messages); // [A, B]
~~~

Biến messages không gán lại, nhưng danh sách **bị sửa** bằng add. Do đó, lambda có tác dụng phụ. Việc dùng cú pháp hàm hoặc thỏa quy tắc effectively final **không đủ** để bảo đảm một phép biến đổi là pure.

### 10.3. Dùng biến đổi không sửa nguồn khi có thể

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of("a", "b");
List<String> upper = source.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());

System.out.println(source); // [a, b]
System.out.println(upper);  // [A, B]
~~~

Với dữ liệu không đổi và callback thuần túy, pipeline dễ kiểm thử và suy luận hơn. Tuy nhiên, **dùng Stream không tự buộc callback phải thuần túy**; cần đọc hành vi callback thật.

### 10.4. Không tham số cũng có thể phụ thuộc ngoại cảnh

~~~java
import java.util.function.Supplier;

Supplier<Long> now = () -> System.currentTimeMillis();
~~~

Lambda này vẫn đọc đồng hồ. Hai lần gọi Supplier.get() có thể trả số khác nhau. Lambda **không đồng nghĩa** với pure function, bất đồng bộ hay lazy evaluation: các tính chất đó phải được xem qua nội dung hàm và API sử dụng nó.

## 11. Checked exception chịu ràng buộc từ SAM

Java kiểm tra các **checked exception** được ném ra từ callback dựa trên chữ ký SAM.

~~~java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.function.Supplier;

Callable<String> mayFail = () -> {
    throw new IOException("Không đọc được dữ liệu");
};

// KHÔNG BIÊN DỊCH nếu không xử lý IOException:
// Supplier<String> invalid = () -> {
//     throw new IOException("Không đọc được dữ liệu");
// };
~~~

**Callable.call()** được khai báo có thể ném Exception, còn **Supplier.get()** không khai báo checked exception. Vì thế, hai SAM có cùng số tham số và kiểu kết quả không nhất thiết có hợp đồng lỗi giống nhau.

Nếu một API trả dữ liệu bằng hàm có thể ném IOException, callback của Supplier phải chủ động xử lý:

~~~java
// Giả sử loadText() được định nghĩa với throws IOException.
Supplier<String> withFallback = () -> {
    try {
        return loadText();
    } catch (IOException ex) {
        return "fallback";
    }
};
~~~

Đây chỉ là ví dụ về **chuyển đổi chính sách lỗi**. Không phải ứng dụng nào cũng nên trả fallback: có trường hợp phải giữ thông tin lỗi trong kiểu kết quả, log có kiểm soát hoặc trả lỗi ra một API cấp cao phù hợp.

Ngoại lệ unchecked vẫn có thể xuất hiện khi callback chạy. Trình biên dịch biết kiểu trả về và checked exception nhưng không bảo đảm logic bên trong không thất bại ở runtime.

## 12. Những lỗi thường gặp và cách sửa

| Triệu chứng | Mã minh họa | Cách xử lý |
| --- | --- | --- |
| Thiếu target type | var f = x -> x + 1; | Khai báo IntUnaryOperator f hoặc cast một cách có chủ đích |
| Sai kiểu tham số so với SAM | Function<String,Integer> f = (Integer x) -> x; | Tham số của Function này là String |
| Trộn var và suy luận ngầm | (var a, b) -> ... | Dùng (var a, var b) hoặc (a, b) |
| Trộn var và kiểu cụ thể | (var a, Integer b) -> ... | Chọn một phong cách cho mọi tham số |
| Thiếu ngoặc quanh var | var x -> x | Dùng (var x) -> x |
| Java source level quá thấp | (var x) -> ... với Java 8 | Dùng Java 11+ hoặc bỏ var |
| Sai kiểu kết quả | Function<Integer,String> f = n -> n + 1; | Chủ động chuyển n + 1 sang String |
| Thiếu return | n -> { if(n>0) return "yes"; } | Bổ sung đường return/throw phù hợp |
| Trả giá trị cho void SAM | Runnable r = () -> { return 1; }; | Viết body void-compatible hoặc đổi SAM |
| Overload mơ hồ | execute(() -> "hi") | Cung cấp kiểu đích qua biến/cast |
| Capture biến bị gán lại | Dùng local x trong lambda rồi x++ | Giữ x effectively final hoặc thiết kế đầu vào khác |
| Checked exception không phù hợp | Supplier ném IOException | Catch/chuyển đổi hoặc chọn interface khác |
| Đổi kiểu ngữ cảnh không chủ đích | Optional.map trả Optional lồng | Cân nhắc Optional.flatMap |
| Callback sửa trạng thái dùng chung | Gọi list.add trong map/filter | Tách core thuần và vùng tác dụng phụ |

### Checklist chẩn đoán

1. **Kiểu đích của lambda là gì?** Tìm đúng SAM, gồm số tham số và kiểu trả về.
2. **Các tham số có cùng phong cách khai báo không?** Nếu dùng var thì mọi tham số đều dùng var.
3. **Target void hay trả giá trị?** Thân biểu thức/thân khối có tương thích không?
4. **Có đường đi thiếu return hoặc checked exception chưa được xử lý không?**
5. **Có overload/generic làm target bị mơ hồ không?** Thử biến trung gian có kiểu rõ ràng.
6. **Java source level hỗ trợ cú pháp không?** Đặc biệt var lambda cần Java 11+.
7. **Biến capture có bị gán lại không?** Có đối tượng mutable hoặc tác dụng phụ khó quan sát không?

## 13. Ví dụ tổng hợp: lọc và hiển thị đơn hàng

Ta muốn lọc các đơn hàng có tổng tiền đạt ngưỡng, rồi biến đổi thành nhãn hiển thị:

~~~java
import java.util.List;
import java.util.stream.Collectors;

class OrderPipeline {
    static final class Order {
        private final String id;
        private final long totalCents;

        Order(String id, long totalCents) {
            this.id = id;
            this.totalCents = totalCents;
        }

        String getId() {
            return id;
        }

        long getTotalCents() {
            return totalCents;
        }
    }

    static List<String> expensiveOrders(
            List<Order> orders, long minCents) {
        return orders.stream()
            .filter(order -> order.getTotalCents() >= minCents)
            .map(order -> order.getId() + ": " + order.getTotalCents())
            .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("A", 100),
            new Order("B", 500),
            new Order("C", 700)
        );

        System.out.println(expensiveOrders(orders, 500));
        // [B: 500, C: 700]
    }
}
~~~

Phân tích:

- orders.stream() tạo **Stream<Order>**.
- filter cần **Predicate<? super Order>**; tham số order có kiểu Order, kết quả boolean.
- map cần **Function<? super Order,? extends R>**; biểu thức nối chuỗi tạo String và kết quả là Stream<String>.
- collect tạo List<String>.
- minCents là tham số của phương thức bao quanh, bị lambda capture; vì không gán lại, nó là effectively final.

Trong Java 11+, hai lambda có thể viết:

~~~java
// Thay riêng hai bước lambda trong pipeline:
// .filter((var order) -> order.getTotalCents() >= minCents)
// .map((var order) -> order.getId() + ": " + order.getTotalCents())
~~~

Thêm var **không** làm kiểu order thay đổi, không tác động kiểu kết quả và không tự khiến pipeline chạy nhanh hoặc chậm hơn. Khi không dùng annotation hoặc không có lý do về phong cách, dạng ngắn **order -> ...** thường dễ đọc hơn.

### Có nên luôn dùng Stream thay for?

Không. Vòng lặp thường rõ hơn với thuật toán nhiều trạng thái cục bộ, các nhánh cần dừng đặc biệt hoặc quy trình có tác dụng phụ theo thứ tự cụ thể. Java hỗ trợ lập trình theo phong cách hàm như **một công cụ thiết kế**, không phải bắt buộc thay mọi vòng lặp và biến cục bộ bằng lambda.

## 14. Bài tập thực hành

### Bài 1 — Xác định kiểu tham số và kiểu kết quả

Với các dòng sau, xác định kiểu tĩnh của từng tham số và kiểu trả về theo SAM:

~~~java
Function<String, Integer> a = s -> s.length();
Predicate<Integer> b = n -> n > 0;
BiFunction<String, String, String> c = (x, y) -> x + y;
IntUnaryOperator d = n -> n * n;
~~~

Các import từ java.util.function cần có là gì?

### Bài 2 — Đổi cách viết tham số

Cho:

~~~java
BiFunction<Integer, Integer, Integer> sum =
    (left, right) -> left + right;
~~~

Viết lại bằng **kiểu tham số tường minh** và bằng **var Java 11+**. Vì sao (var left, right) không hợp lệ?

### Bài 3 — Var cho biến cục bộ

Giải thích vì sao đoạn sau không biên dịch:

~~~java
// var formatter = value -> value.toString();
~~~

Hãy sửa bằng Function<Integer,String> hoặc phép cast phù hợp.

### Bài 4 — Return và void

Phân loại ví dụ hợp lệ và không hợp lệ:

~~~java
Supplier<Integer> a = () -> 42;
Runnable b = () -> System.out.println("OK");
Function<Integer, String> c = n -> {
    if (n > 0) return "positive";
    return "non-positive";
};
// Runnable d = () -> 42;
// Consumer<String> e = s -> s.length() > 0;
~~~

Giải thích dựa trên kiểu kết quả SAM và statement expression.

### Bài 5 — Mơ hồ khi overload

Một class có execute(Supplier<String>) và execute(Callable<String>). Vì sao execute(() -> "hello") mơ hồ? Hãy đề xuất hai cách cung cấp target type mà không đổi nội dung tính toán.

### Bài 6 — Var với annotation

Định nghĩa một annotation có @Target(ElementType.PARAMETER). Gắn annotation vào tham số đầu của BinaryOperator<String> và dùng var ở cả hai tham số. Vì sao tham số thứ hai phải dùng var dù không gắn annotation?

### Bài 7 — Suy luận generic

Với phương thức transform ở mục 7:

~~~java
List<String> labels = transform(
    List.of(1, 2, 3),
    value -> "Số " + value
);
~~~

Hãy suy luận A, B, kiểu của value và kiểu danh sách kết quả.

### Bài 8 — Captured local variable

~~~java
int bonus = 2;
IntUnaryOperator adjust = n -> n + bonus;
// bonus = 3;
~~~

Tại sao dòng được chú thích gây lỗi nếu bỏ dấu chú thích? Nếu thay bonus bằng một đối tượng mutable, lambda có chắc là pure function không?

### Bài 9 — Interface chuyên biệt

So sánh Function<String,Integer> và ToIntFunction<String> cho phép lấy độ dài chuỗi. Viết hai lambda và nêu một lợi ích tiềm năng của interface chuyên biệt.

### Bài 10 — Method reference

So sánh Function<String,Integer> f = s -> s.length() với Function<String,Integer> g = String::length. Vì sao var h = String::length không biên dịch? Khi nào một lambda dài hơn lại dễ đọc hơn method reference?

### Gợi ý đối chiếu

- **Bài 1:** a nhận String, trả Integer; b nhận Integer, trả boolean; c nhận hai String, trả String; d nhận int, trả int. Import Function, Predicate, BiFunction, IntUnaryOperator.
- **Bài 2:** (Integer left, Integer right) -> left + right và (var left, var right) -> left + right. Một lambda không được trộn kiểu khai báo tham số.
- **Bài 3:** Lambda cần target type trước, trong khi var cục bộ phải suy luận từ initializer. Sửa thành Function<Integer,String> formatter = value -> value.toString(); hoặc var formatter = (Function<Integer,String>) (value -> value.toString());.
- **Bài 4:** a/b/c hợp lệ. d không hợp lệ vì 42 không phải statement expression phù hợp void SAM. e không hợp lệ vì biểu thức boolean so sánh không phải statement expression.
- **Bài 5:** Supplier và Callable cùng nhận 0 tham số, trả String; dùng execute((Supplier<String>) () -> "hello") hoặc khai báo biến Callable<String> job = () -> "hello"; rồi execute(job).
- **Bài 6:** (@ReviewedParameter var first, var second) -> first + second với annotation đã khai báo. Không viết (@ReviewedParameter var first, second) vì trộn var và khai báo ngầm.
- **Bài 7:** A là Integer, B là String, value là Integer, danh sách trả về List<String>.
- **Bài 8:** Local variable được capture phải final/effectively final; gán lại bonus không hợp lệ. Nếu bắt tham chiếu tới đối tượng mutable, callback có thể có tác dụng phụ.
- **Bài 9:** Function<String,Integer> f = s -> s.length(); và ToIntFunction<String> g = s -> s.length();. ToIntFunction trả int trực tiếp và có thể giảm boxing.
- **Bài 10:** Cả lambda và method reference đều cần functional interface đích. Dùng lambda nếu cần thể hiện điều kiện hoặc nhiều phép biến đổi.

## Ghi nhớ

- **Lambda được định kiểu theo target functional interface**, dựa vào SAM để suy luận tham số và kiểm tra kiểu kết quả.
- Từ Java 11 có thể khai báo tham số lambda bằng **var**, nhưng **không trộn var** với tham số suy luận ngầm hoặc ghi kiểu tường minh trong cùng danh sách.
- **Var không tạo dynamic typing** và không thay target type. Var biến cục bộ có từ Java 10; var tham số lambda có từ Java 11.
- **Lambda không khai báo kiểu trả về riêng**. Kiểu kết quả đến từ SAM; biểu thức/thân khối phải tương thích, đặc biệt với void-compatible lambda và các nhánh return.
- Overload, generic, boxing/unboxing, method reference và checked exception đều liên quan đến khả năng biên dịch và hành vi kiểu của lambda.
- Lambda không đồng nghĩa với **pure function**, **lazy evaluation** hoặc **bất đồng bộ**. Hãy xét callback, trạng thái mutable và API sử dụng lambda.

Hiểu được **target typing**, kiểu kết quả SAM và giới hạn của var giúp viết lambda Java ngắn mà vẫn chính xác về kiểu. Đây là nền tảng để sử dụng hàm bậc cao, hợp thành, Stream và thao tác dữ liệu bất biến một cách có chủ đích, thay vì dựa vào những mẹo cú pháp rời rạc.
