# Giao diện hàm và ý nghĩa của một phương thức trừu tượng duy nhất

Trong Java, ta có thể truyền **hành vi** vào một phương thức, lưu nó trong biến và kết hợp nhiều phép biến đổi. Ví dụ, một bộ lọc nhận quy tắc chọn sản phẩm, một pipeline nhận quy tắc đổi dữ liệu và một bộ lập lịch nhận hành động cần chạy. Java biểu diễn các hành vi ấy bằng **functional interface** (*giao diện hàm*) — một interface có một **phương thức trừu tượng chức năng** duy nhất (*single abstract method*, viết tắt **SAM**).

Ý nghĩa của SAM không chỉ là “interface ngắn”. Nó cung cấp một **hợp đồng kiểu** cho lambda và method reference: hành vi nhận những tham số gì, trả kết quả gì và có thể ném checked exception nào. Nhờ đó, Java hỗ trợ hàm bậc cao mà vẫn giữ được kiểm tra kiểu tĩnh và hệ thống interface quen thuộc.

Bài thuộc chương **Giao diện hàm Java** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ học từ mô hình ngôn ngữ đến ứng dụng: hàm thuần, phép biến đổi bất biến, hợp thành callback, quản lý tác dụng phụ và những đánh đổi khi dùng phong cách hàm trong Java.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phát biểu chính xác **functional interface** và **SAM** là gì, đồng thời biết vì sao số lượng *phương thức trừu tượng chức năng* quan trọng hơn tổng số phương thức trong interface.
2. Phân biệt phương thức **abstract**, **default**, **static** và phương thức tương ứng với các phương thức công khai của `Object` khi xác định một functional interface.
3. Giải thích vai trò của annotation `@FunctionalInterface` và những trường hợp annotation phát hiện lỗi thiết kế.
4. Tạo và dùng functional interface qua **lambda**, **method reference**, **anonymous class** và biến có kiểu tường minh.
5. Chọn đúng các interface chuẩn `Predicate`, `Function`, `Consumer`, `Supplier`, `UnaryOperator`, `Comparator`, `Runnable` và những biến thể tương ứng.
6. Giải thích **target typing**, kiểu tham số, kiểu kết quả, quy tắc checked exception và một số lỗi overload thường gặp.
7. Sử dụng hàm bậc cao và hợp thành các callback mà không nhầm việc có lambda với tính thuần.
8. Thiết kế callback dễ đọc, dễ kiểm thử và tránh tạo interface riêng hoặc abstraction tổng quát không cần thiết.

## 2. Vấn đề: làm sao truyền hành vi như một tham số?

Giả sử có danh sách giá sản phẩm. Ta muốn dùng cùng một hàm xử lý danh sách nhưng thay đổi **quy tắc** tính giá ở từng trường hợp.

Cách viết không dùng callback thường phải gắn cứng quy tắc:

```java
import java.util.ArrayList;
import java.util.List;

class HardCodedPricing {
    static List<Integer> addFee(List<Integer> prices) {
        List<Integer> result = new ArrayList<>();
        for (int price : prices) {
            result.add(price + 10_000);
        }
        return result;
    }
}
```

Nếu lần khác cần giảm giá, nhân hệ số hoặc chuyển sang nhãn hiển thị, ta lại viết một vòng lặp tương tự. Tư duy **hàm bậc cao** là tách hai vấn đề:

- **Duyệt danh sách:** việc cố định, có thể tái sử dụng.
- **Đổi từng phần tử:** hành vi được cung cấp từ bên ngoài.

Java có sẵn `Function<T,R>` cho mục tiêu này:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

class HigherOrderExample {
    static <A, B> List<B> mapList(
            List<A> source,
            Function<? super A, ? extends B> transform) {
        List<B> result = new ArrayList<>();
        for (A item : source) {
            result.add(transform.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> prices = java.util.Arrays.asList(
            100_000, 200_000
        );

        List<Integer> withFee =
            mapList(prices, price -> price + 10_000);

        List<String> labels =
            mapList(prices, price -> price + " VND");

        System.out.println(withFee); // [110000, 210000]
        System.out.println(labels);  // [100000 VND, 200000 VND]
    }
}
```

Phương thức `mapList` **nhận một hành vi** thông qua `Function`. Đây là ứng dụng trực tiếp của lập trình hàm trong Java, dù ngôn ngữ vẫn sử dụng các interface và đối tượng.

Trong các ứng dụng thông thường, nên dùng trực tiếp `List`/`Stream.map` khi phù hợp, không cần tự cài `mapList`. Ví dụ trên chỉ nhằm làm lộ ra cơ chế callback.

## 3. SAM là hợp đồng của một hành vi

Xét interface riêng:

```java
@FunctionalInterface
interface PriceRule {
    int apply(int originalPrice);
}
```

Phương thức `apply` mô tả một ánh xạ:

\[
\text{PriceRule}: int \rightarrow int
\]

Ta có thể tạo giá trị của `PriceRule` bằng lambda:

```java
PriceRule addFee = price -> price + 10_000;
PriceRule tenPercentOff = price ->
    price - price / 10;

int first = addFee.apply(100_000);       // 110000
int second = tenPercentOff.apply(100_000); // 90000
```

**SAM** ở đây là `int apply(int originalPrice)`. Java nhìn vào nó để xác định:

1. Lambda cần **một tham số**.
2. Tham số là `int`.
3. Kết quả cần tương thích với `int`.
4. Lambda sẽ được gọi qua phương thức `PriceRule.apply`.

Một interface có nhiều phương thức trừu tượng độc lập sẽ **không thể** cho Java một hợp đồng hành vi duy nhất tương ứng với lambda.

```java
interface NotFunctional {
    int calculate(int price);
    boolean isEligible(int price);
}

// Không hợp lệ: NotFunctional có hai abstract methods khác nhau.
// NotFunctional rule = price -> price + 1;
```

Tại sao cùng một đối tượng không thể biểu diễn cả `calculate` và `isEligible` chỉ bằng một biểu thức lambda? Không có quy tắc nào cho biết thân lambda phải triển khai phương thức nào.

### Một điểm chính xác về định nghĩa

Thuật ngữ “một phương thức trừu tượng duy nhất” là cách nhớ rất tiện, nhưng **không có nghĩa chỉ đếm từng dòng khai báo `abstract`**. Java xác định một *functional method* theo quy tắc về các phương thức trừu tượng, phương thức kế thừa, tính tương đương chữ ký (*override-equivalent*) và các phương thức công khai của `Object`.

Ví dụ hai interface cha cùng khai báo phương thức tương đương vẫn có thể tạo một functional interface:

```java
interface CanRunA {
    void run();
}

interface CanRunB {
    void run();
}

@FunctionalInterface
interface CombinedRun extends CanRunA, CanRunB {
    // Hai khai báo kế thừa tương đương về chữ ký.
}

class Demo {
    static void example() {
        CombinedRun action = () -> System.out.println("OK");
        action.run();
    }
}
```

Thay vì chỉ đếm số dòng, hãy xác định **hợp đồng trừu tượng chức năng cuối cùng** mà một lambda phải thực hiện.

## 4. Default và static: có nhiều phương thức vẫn là functional interface

Functional interface có thể chứa các phương thức đã có triển khai.

```java
@FunctionalInterface
interface TextRule {
    String apply(String input);

    default String applyTrimmed(String input) {
        return apply(input.trim());
    }

    static TextRule identity() {
        return text -> text;
    }
}
```

Trong ví dụ này:

- `String apply(String input)` là **phương thức trừu tượng chức năng**.
- `applyTrimmed` là phương thức `default` đã có thân.
- `identity` là phương thức `static` thuộc interface.
- Interface vẫn được dùng với lambda.

```java
TextRule uppercase = text -> text.toUpperCase();

System.out.println(uppercase.apply("java"));          // JAVA
System.out.println(uppercase.applyTrimmed(" java ")); // JAVA

TextRule unchanged = TextRule.identity();
System.out.println(unchanged.apply("abc"));            // abc
```

Điểm cần nhớ:

| Loại phương thức | Có đóng góp thêm SAM độc lập không? | Vai trò |
| --- | --- | --- |
| Abstract có chữ ký chức năng khác biệt | Có | Hợp đồng mà lambda cần triển khai |
| Default | Không | Cung cấp hành vi dùng chung |
| Static | Không | Hàm tiện ích hoặc factory gắn với interface |
| Private có thân trong interface (Java 9+) | Không | Chia sẻ logic triển khai nội bộ |
| Phương thức tương ứng với `Object` công khai | Được xét đặc biệt, không tính như SAM độc lập | Hành vi đối tượng cơ bản |

### Với private method trong interface

Từ **Java 9**, interface có thể chứa phương thức `private` có thân để hỗ trợ triển khai của các phương thức khác.

```java
// Yêu cầu Java 9+.
@FunctionalInterface
interface MessageRule {
    String transform(String input);

    default String transformNormalized(String input) {
        return transform(normalize(input));
    }

    private String normalize(String input) {
        return input.trim();
    }
}
```

Phương thức `normalize` không thêm một hợp đồng trừu tượng nên không phá tính chất functional interface.

**Phân biệt phiên bản:** Lambda và default/static methods trong interface có từ **Java 8**; private interface methods được hỗ trợ từ **Java 9**. Khi dự án dùng Java 8, không sao chép ví dụ `private` này mà chưa đổi thiết kế.

## 5. Các phương thức của `Object` không làm tăng số SAM

Một chi tiết thường gây ngạc nhiên: `Comparator<T>` là functional interface dù trong API có khai báo phương thức `equals(Object)` bên cạnh `compare`.

Các phương thức tương ứng với **phương thức public của `Object`**, chẳng hạn `equals(Object)`, không được tính là phương thức trừu tượng chức năng riêng khi xác định functional interface.

```java
@FunctionalInterface
interface Describer {
    String describe(int value);

    boolean equals(Object another);
    int hashCode();
    String toString();
}
```

Interface trên vẫn là functional interface vì **phương thức chức năng** là `String describe(int value)`. Các khai báo về `equals`, `hashCode` và `toString` tương ứng với những phương thức public của `Object`.

```java
Describer asText = value -> "Số: " + value;
System.out.println(asText.describe(5)); // Số: 5
```

Ngược lại:

```java
interface ObjectMethodsOnly {
    boolean equals(Object other);
}

// Không được coi là functional interface:
// ObjectMethodsOnly x = other -> true;
```

Vì `equals(Object)` không đóng góp SAM độc lập, interface này không có phương thức trừu tượng chức năng để lambda triển khai.

**Không mở rộng quy tắc quá mức:** Một phương thức mới như `boolean equals(String s)` không phải cùng chữ ký với `Object.equals(Object)`. Đó là hợp đồng khác và có thể làm interface mất tính functional nếu thêm vào cạnh một abstract method khác.

## 6. `@FunctionalInterface` làm gì và không làm gì?

Annotation này là một **ràng buộc đối với người thiết kế interface**:

```java
@FunctionalInterface
interface Validator<T> {
    boolean isValid(T value);
}
```

Trình biên dịch xác minh interface có đúng hợp đồng phương thức chức năng. Nếu sau này ai đó thêm abstract method mới không tương thích:

```java
// Không hợp lệ khi @FunctionalInterface được bật.
@FunctionalInterface
interface BrokenValidator<T> {
    boolean isValid(T value);
    String explanation(T value);
}
```

trình biên dịch sẽ báo lỗi. Đây là lợi ích bảo trì quan trọng: người sửa interface được cảnh báo rằng thay đổi đang phá hợp đồng dùng lambda.

### Annotation không bắt buộc

```java
interface Checker {
    boolean test(String text);
}

Checker nonEmpty = text -> !text.isEmpty(); // Hợp lệ.
```

`Checker` vẫn là functional interface dù không có annotation. Ngược lại, thêm `@FunctionalInterface` không thể “biến” một interface có hai SAM độc lập thành interface hợp lệ.

### Annotation không làm callback thuần

`@FunctionalInterface` không:

- Tự làm đối tượng bất biến.
- Ngăn lambda ghi log, cập nhật biến hay gọi mạng.
- Bảo đảm callback có tính kết hợp hoặc đồng nhất đại số.
- Tự sinh hàm `map`, `flatMap` hay `compose`.
- Thay thế việc kiểm thử các điều kiện nghiệp vụ.

Nó bảo vệ **hình dạng hợp đồng kiểu** của callback. Tính thuần và các định luật chức năng vẫn là trách nhiệm thiết kế riêng.

## 7. Từ anonymous class đến lambda

Trước Java 8, người viết Java thường truyền hành vi bằng anonymous class:

```java
import java.util.function.Predicate;

Predicate<String> nonBlank = new Predicate<String>() {
    @Override
    public boolean test(String text) {
        return text != null && !text.trim().isEmpty();
    }
};
```

Khi dùng lambda:

```java
Predicate<String> nonBlank =
    text -> text != null && !text.trim().isEmpty();
```

Cả hai đều cung cấp một `Predicate<String>` có phương thức `test(String)`. Lambda bỏ phần mã lặp về tên lớp và tên phương thức, giúp nhấn mạnh **quy tắc cần thực hiện**.

Tuy nhiên, lambda và anonymous class **không hoàn toàn là cùng một cơ chế**:

- Trong lambda, `this` được hiểu theo **phạm vi bao ngoài**, không là đối tượng lớp vô danh mới.
- Lambda có quy tắc capture biến và đặc điểm runtime riêng.
- Không nên dựa vào tên lớp triển khai hay tính đồng nhất tham chiếu của các giá trị lambda để suy luận nghiệp vụ.

### Lambda chỉ là cú pháp ngắn hơn?

Không chỉ vậy. Khi hành vi trở thành một **giá trị có kiểu interface**, ta có thể:

- Truyền nó vào phương thức khác.
- Trả nó từ một phương thức.
- Lưu làm một trường trong đối tượng hoặc cấu hình.
- Hợp thành hoặc thay thế nó bằng một hành vi khác.
- Kiểm thử riêng quy tắc khỏi nơi thực thi.

Nhưng việc ứng dụng các khả năng đó phải cân đối với yêu cầu đọc hiểu và quản lý tác dụng phụ.

## 8. Target typing: Java dùng SAM làm kiểu đích cho lambda

Lambda Java không có một kiểu hàm độc lập luôn suy ra được trước ngữ cảnh. Nó là một **poly expression**, được kiểm tra theo **kiểu đích** (*target type*) là một functional interface phù hợp.

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

IntUnaryOperator plusOne = x -> x + 1;
Function<Integer, Integer> boxedPlusOne = x -> x + 1;
```

Trong trường hợp đầu:

- `x` có kiểu `int`.
- Phương thức cần triển khai là `applyAsInt(int)`.
- Kết quả là `int`.

Trong trường hợp thứ hai:

- `x` có kiểu `Integer`.
- Phương thức cần triển khai là `apply(Integer)`.
- Biểu thức `x + 1` cần unboxing `Integer` và kết quả được boxing về `Integer`.

Cú pháp lambda gần như giống nhau nhưng **hợp đồng gọi và đặc điểm boxing** khác nhau.

### Không có target type thì không đủ thông tin

```java
// Không hợp lệ: không có functional-interface target.
// var f = x -> x + 1;

// Không hợp lệ: Object không phải functional interface.
// Object f = () -> 10;

// Hợp lệ:
java.util.function.Supplier<Integer> ten = () -> 10;
Object asObject = ten;
```

`Object` có thể giữ tham chiếu đến một đối tượng callback đã được tạo, nhưng **không thể trực tiếp cung cấp SAM** cho lambda khi gán.

Từ Java 11, `var` có thể xuất hiện trong **danh sách tham số lambda** nếu có target type:

```java
import java.util.function.BiFunction;

// Java 11+.
BiFunction<Integer, Integer, Integer> sum =
    (var left, var right) -> left + right;
```

Đây khác với việc dùng `var` để khai báo biến cục bộ không có kiểu đích. `(var left, var right)` vẫn được kiểm tra theo `BiFunction<Integer,Integer,Integer>`.

### Kiểu đích có thể đến từ nhiều ngữ cảnh

```java
import java.util.function.Supplier;

class TargetContexts {
    static void run(Runnable action) {
        action.run();
    }

    static Supplier<String> factory() {
        return () -> "Hello"; // Target từ kiểu return.
    }

    static void demo() {
        Runnable assigned = () -> System.out.println("A");
        run(() -> System.out.println("B")); // Target từ tham số.
        Runnable casted =
            (Runnable) () -> System.out.println("C");
    }
}
```

Hãy luôn hỏi: “**Interface nào được yêu cầu tại vị trí lambda này? Phương thức SAM của nó ra sao?**” Đây thường là bước đầu tiên để đọc lỗi biên dịch trong các API dùng callback.

## 9. Kiểu kết quả SAM quyết định ý nghĩa của thân lambda

Cùng một method invocation có thể phù hợp cả interface trả giá trị và interface trả `void`.

```java
import java.util.function.Consumer;
import java.util.function.Function;

Function<String, String> trimAsValue =
    text -> text.trim();

Consumer<String> trimAsAction =
    text -> text.trim();

System.out.println(trimAsValue.apply("  Java  ")); // Java
trimAsAction.accept("  Java  "); // Không trả giá trị.
```

Vì sao dòng thứ hai vẫn hợp lệ?

- `Function<String,String>.apply` yêu cầu trả `String`, nên giá trị `text.trim()` được dùng.
- `Consumer<String>.accept` trả `void`. Một **method invocation** là *statement expression*, nên biểu thức `text.trim()` có thể được gọi rồi **bỏ qua kết quả**.

`String` bất biến; lời gọi `trim` mà không dùng kết quả không sửa chuỗi đầu vào. Do đó `trimAsAction` hợp cú pháp nhưng ít ý nghĩa về nghiệp vụ.

Ngược lại, không phải bất kỳ biểu thức trả số nào cũng dùng làm lambda trả `void`:

```java
import java.util.function.Supplier;

// Hợp lệ: Supplier<Integer>.get() trả giá trị.
Supplier<Integer> three = () -> 1 + 2;

// Không hợp lệ: phép cộng thuần không phải statement expression.
// Runnable bad = () -> 1 + 2;
```

### Expression body và block body

```java
import java.util.function.Function;

Function<String, Integer> lengthA = text -> text.length();

Function<String, Integer> lengthB = text -> {
    return text.length();
};
```

Với block lambda:

- Nếu SAM cần giá trị, các đường thực thi hoàn tất bình thường phải tạo kết quả tương thích.
- Nếu SAM trả `void`, không thể `return` kèm giá trị.
- Block chỉ chứa `throw` có thể phù hợp một số dạng SAM vì không hoàn tất bình thường, nhưng checked exception vẫn phải tương thích.

Phân biệt **kiểu kết quả SAM** với **kiểu của một biểu thức bên trong thân lambda** để tránh dự đoán sai hành vi.

## 10. Bộ functional interface chuẩn thường gặp

Java cung cấp nhiều interface trong `java.util.function`. Chọn đúng interface giúp API tự nói lên **mục đích** của callback.

| Interface | SAM | Ý nghĩa |
| --- | --- | --- |
| `Predicate<T>` | `boolean test(T value)` | Kiểm tra điều kiện |
| `Function<T,R>` | `R apply(T value)` | Biến đổi giá trị |
| `Consumer<T>` | `void accept(T value)` | Tiêu thụ/thi hành với giá trị |
| `Supplier<T>` | `T get()` | Cung cấp giá trị |
| `UnaryOperator<T>` | `T apply(T value)` | Biến đổi giữ nguyên kiểu |
| `BinaryOperator<T>` | `T apply(T left, T right)` | Gộp hai giá trị cùng kiểu |
| `BiFunction<T,U,R>` | `R apply(T left, U right)` | Biến đổi hai đầu vào |
| `BiPredicate<T,U>` | `boolean test(T left, U right)` | Điều kiện trên hai đầu vào |
| `BiConsumer<T,U>` | `void accept(T left, U right)` | Tiêu thụ hai đầu vào |

Ngoài package đó, cũng có các interface dùng rộng rãi:

| Interface | SAM | Mục đích |
| --- | --- | --- |
| `Runnable` | `void run()` | Chạy hành động không tham số |
| `Callable<V>` | `V call() throws Exception` | Chạy phép tính có kết quả và checked exception |
| `Comparator<T>` | `int compare(T a, T b)` | So sánh thứ tự hai giá trị |
| `java.util.concurrent.Executor` | `void execute(Runnable command)` | Nhận nhiệm vụ để thực thi |

### Ví dụ dùng bốn interface cơ bản

```java
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;

class CommonInterfaces {
    static void demo() {
        Predicate<Integer> positive = n -> n > 0;
        Function<Integer, String> label = n -> "Số: " + n;
        Consumer<String> print = System.out::println;
        Supplier<Integer> defaultAmount = () -> 100;

        int amount = defaultAmount.get();
        if (positive.test(amount)) {
            print.accept(label.apply(amount)); // Số: 100
        }
    }
}
```

Cần phân biệt **mục đích ngữ nghĩa** và **sự bảo đảm của compiler**. Compiler kiểm tra đúng chữ ký SAM; nó không chứng minh `Supplier` là thuần, `Consumer` bắt buộc phải gây tác dụng phụ, hay `Predicate` không đọc biến mutable.

## 11. Primitive specialization: chọn đúng kiểu để tránh boxing

Những interface generic như `Function<Integer,Integer>` làm việc với **wrapper object `Integer`**, không trực tiếp là `int` nguyên thủy. Trong luồng xử lý nhiều phần tử, boxing/unboxing có thể tạo chi phí đáng kể.

Java có các interface chuyên biệt:

```java
import java.util.function.IntPredicate;
import java.util.function.IntUnaryOperator;
import java.util.function.IntConsumer;
import java.util.function.IntSupplier;
import java.util.function.ToIntFunction;

class PrimitiveInterfaces {
    static void demo() {
        IntPredicate even = n -> n % 2 == 0;
        IntUnaryOperator doubleIt = n -> n * 2;
        IntConsumer printNumber = System.out::println;
        IntSupplier zero = () -> 0;
        ToIntFunction<String> countChars = String::length;

        printNumber.accept(doubleIt.applyAsInt(5)); // 10
        System.out.println(even.test(zero.getAsInt())); // true
        System.out.println(countChars.applyAsInt("java")); // 4
    }
}
```

| Kiểu generic | Một lựa chọn nguyên thủy |
| --- | --- |
| `Predicate<Integer>` | `IntPredicate` |
| `Function<Integer,Integer>` | `IntUnaryOperator` |
| `Consumer<Integer>` | `IntConsumer` |
| `Supplier<Integer>` | `IntSupplier` |
| `Function<String,Integer>` | `ToIntFunction<String>` |

Không phải lúc nào chuyên biệt hóa cũng tốt hơn: API đang dùng `Stream<Integer>` khác với `IntStream`, và việc chuyển qua lại có thể tạo boxing. Hãy dùng biến thể nguyên thủy khi **hợp với dữ liệu thật và đường xử lý nóng**, sau khi cân nhắc hiệu năng và khả năng đọc hiểu.

### Lưu ý về số học

`IntUnaryOperator` xử lý `int`; phép cộng/nhân có thể **tràn số nguyên 32 bit** theo ngữ nghĩa Java. Dùng interface nguyên thủy không tự tăng độ chính xác hoặc kiểm tra lỗi nghiệp vụ.

## 12. Functional interface cho phép hợp thành hàm

`Function<T,R>` có các phương thức `andThen` và `compose` để kết hợp phép biến đổi.

```java
import java.util.function.Function;

class CompositionExample {
    static void demo() {
        Function<String, String> normalize =
            text -> text.trim().toUpperCase();

        Function<String, Integer> size = String::length;

        Function<String, Integer> normalizeThenLength =
            normalize.andThen(size);

        Function<String, Integer> lengthAfterNormalize =
            size.compose(normalize);

        System.out.println(normalizeThenLength.apply("  java ")); // 4
        System.out.println(lengthAfterNormalize.apply("  java ")); // 4
    }
}
```

Hai cách trên đều diễn đạt:

\[
\operatorname{size}(\operatorname{normalize}(x))
\]

Khác biệt là cách đọc:

- `normalize.andThen(size)`: chạy `normalize` trước rồi `size`.
- `size.compose(normalize)`: cũng chạy `normalize` trước rồi `size`, nhưng viết từ hàm kết quả trở về trước.

### Predicate cũng có phép kết hợp

```java
import java.util.function.Predicate;

Predicate<String> notEmpty = s -> !s.isEmpty();
Predicate<String> shortText = s -> s.length() <= 12;

Predicate<String> acceptable =
    notEmpty.and(shortText);

System.out.println(acceptable.test("Java")); // true
System.out.println(acceptable.test(""));     // false
```

`Predicate.and` sử dụng **đánh giá ngắn mạch**: nếu điều kiện đầu là false, điều kiện sau không cần chạy. Nếu callback có tác dụng phụ hoặc có thể ném exception, việc thay đổi thứ tự có thể làm thay đổi hành vi quan sát được.

### Consumer có thể ghép hành động

```java
import java.util.function.Consumer;

Consumer<String> first = value -> System.out.println("A: " + value);
Consumer<String> second = value -> System.out.println("B: " + value);
Consumer<String> both = first.andThen(second);

both.accept("item");
// A: item
// B: item
```

`Consumer.andThen` thể hiện **tuần tự hành động**, không phải một phép biến đổi thuần. Nếu hành động đầu ném exception, hành động sau không chạy. Đây là một ví dụ rõ rằng **API hàm không có nghĩa mọi hành vi đều không có tác dụng phụ**.

## 13. Hàm bậc cao và custom functional interface theo nghiệp vụ

Một functional interface có thể cung cấp **ngôn ngữ miền** thay vì một chữ ký chung.

Giả sử hệ thống có quy tắc kiểm tra đơn hàng:

```java
final class Order {
    private final int quantity;
    private final int unitPrice;

    Order(int quantity, int unitPrice) {
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    int quantity() { return quantity; }
    int unitPrice() { return unitPrice; }
}

@FunctionalInterface
interface OrderRule {
    boolean test(Order order);

    default OrderRule and(OrderRule other) {
        return order -> test(order) && other.test(order);
    }

    default OrderRule or(OrderRule other) {
        return order -> test(order) || other.test(order);
    }
}
```

Tạo và kết hợp quy tắc:

```java
OrderRule quantityPositive =
    order -> order.quantity() > 0;

OrderRule nonNegativePrice =
    order -> order.unitPrice() >= 0;

OrderRule validOrder = quantityPositive.and(nonNegativePrice);

System.out.println(validOrder.test(new Order(2, 100)));  // true
System.out.println(validOrder.test(new Order(0, 100)));  // false
```

Ở đây, custom `OrderRule` giúp đặt tên đúng khái niệm **quy tắc đơn hàng**. Nhưng nếu không cần hành vi hoặc hợp đồng riêng, có thể dùng trực tiếp `Predicate<Order>` và `Predicate.and` mà không phải định nghĩa thêm một interface.

### Chọn custom interface khi nào?

Nên tạo khi một hoặc nhiều điều kiện đúng:

- Cần **tên và ý nghĩa nghiệp vụ** rõ hơn interface chuẩn.
- Cần **checked exception** được khai báo riêng.
- Có **phương thức mặc định** mang ý nghĩa miền, được dùng nhiều nơi.
- Muốn một hợp đồng độc lập, dễ kiểm thử, được các module khác cung cấp.
- Cần phân biệt hai vai trò không nên bị truyền nhầm, dù chữ ký chức năng giống nhau.

Không nên tạo `MyFunction`, `CustomPredicate` hoặc `AwesomeCallback` chỉ để đổi tên interface chuẩn mà không bổ sung ý nghĩa. Số lượng kiểu tăng lên cũng là chi phí bảo trì.

## 14. Suy luận kiểu generic và wildcard trong callback

Một phương thức generic thường khai báo callback bằng wildcard để chấp nhận nhiều biến thể kiểu an toàn.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

class GenericMapping {
    static <A, B> List<B> map(
            List<A> source,
            Function<? super A, ? extends B> converter) {
        List<B> result = new ArrayList<>();
        for (A item : source) {
            result.add(converter.apply(item));
        }
        return result;
    }

    static void demo() {
        List<String> words =
            java.util.Arrays.asList("Java", "FP");

        List<Integer> sizes =
            map(words, String::length);

        System.out.println(sizes); // [4, 2]
    }
}
```

Giải thích kiểu:

- `? super A` cho phép callback **nhận kiểu `A` hoặc một kiểu cha phù hợp**.
- `? extends B` cho phép callback trả `B` hoặc một kiểu con của `B`.
- `String::length` được kiểm tra theo ngữ cảnh hàm từ `String` đến kết quả số tương thích.

Đây là biến thể của nguyên tắc **consumer nhận kiểu rộng, producer trả kiểu hẹp** (*PECS*), áp dụng cho vị trí tham số của `Function`.

### Một lỗi kiểu rất phổ biến

```java
import java.util.function.Function;

Function<Object, String> stringify = Object::toString;
Function<String, String> normalize =
    s -> s.trim().toUpperCase();

// Cả hai có thể dùng cho chuỗi.
// Nhưng nếu một pipeline trước đó chuyển Stream<String> thành
// Stream<Object>, callback sau không thể tự giả định phần tử là String.
```

Trong pipeline Java, kiểu tham số lambda có thể được suy ra từ **kiểu generic ở bước trước**. Nếu gặp lỗi “cannot find symbol” trong lambda, hãy kiểm tra cả kiểu của collection, stream hoặc phương thức generic bao quanh.

## 15. Overload và hai SAM cùng hình dạng

Một phương thức có hai overload nhận hai functional interface khác nhau nhưng cùng hợp đồng SAM có thể khiến lời gọi lambda **mơ hồ**.

```java
@FunctionalInterface
interface UserCheck {
    boolean test(String value);
}

@FunctionalInterface
interface OrderCheck {
    boolean test(String value);
}

class OverloadExample {
    static void verify(UserCheck check) {
        System.out.println("UserCheck");
    }

    static void verify(OrderCheck check) {
        System.out.println("OrderCheck");
    }

    static void demo() {
        // Mơ hồ: hai overload đều phù hợp.
        // verify(text -> !text.isEmpty());

        UserCheck userRule = text -> !text.isEmpty();
        verify(userRule); // Chọn verify(UserCheck).

        verify((OrderCheck) text -> !text.isEmpty());
    }
}
```

Hai interface có tên nghiệp vụ khác nhau, nhưng **cùng** dạng `String → boolean`. Lambda chưa được gán kiểu riêng nên không thể tự chọn overload.

Các hướng giải quyết:

1. Tạo biến callback với **kiểu interface cụ thể**.
2. Dùng **cast tường minh** tại vị trí cần thiết.
3. Thiết kế **hai tên phương thức khác nhau** thay vì overload nếu chúng biểu thị hai hành vi khác về nghiệp vụ.

### Kiểu tham số tường minh chưa chắc giải quyết được

```java
// Vẫn mơ hồ vì cả hai interface đều nhận String -> boolean.
// verify((String text) -> !text.isEmpty());
```

Việc viết `(String text)` chỉ làm rõ kiểu tham số, không đưa ra quan hệ ưu tiên giữa `UserCheck` và `OrderCheck`.

### Không overload chỉ bằng tham số generic

```java
import java.util.function.Function;

class InvalidOverload {
    // Hai phương thức sau sẽ trùng chữ ký sau type erasure:
    // static void use(Function<String, Integer> rule) {}
    // static void use(Function<Integer, Integer> rule) {}
}
```

Đây là lỗi **name clash do type erasure**, khác với lỗi **gọi overload mơ hồ**. Không nên dùng một phương pháp xử lý cho cả hai. Trong API công khai, ưu tiên tên rõ ràng và kiểu callback phù hợp hơn các overload khó đoán.

## 16. Method reference vẫn cần functional interface đích

Method reference `::` thường được dùng khi một lambda chỉ gọi lại một phương thức sẵn có.

```java
import java.util.function.Function;
import java.util.function.ToIntFunction;

ToIntFunction<String> lengthAsInt = String::length;
Function<String, Integer> lengthBoxed = String::length;

System.out.println(lengthAsInt.applyAsInt("Java")); // 4
System.out.println(lengthBoxed.apply("Java"));      // 4
```

Cùng `String::length` nhưng hai kiểu đích có khác biệt: `ToIntFunction<String>` trả `int`, còn `Function<String,Integer>` trả wrapper `Integer`.

Một số dạng method reference:

| Cú pháp | Ví dụ | Diễn giải đơn giản |
| --- | --- | --- |
| Phương thức static | `Integer::parseInt` | Gọi hàm static với tham số |
| Phương thức instance của receiver có sẵn | `System.out::println` | Receiver đã xác định |
| Phương thức instance của receiver là tham số | `String::length` | Tham số đầu đóng vai receiver |
| Constructor reference | `ArrayList::new` | Tạo giá trị qua constructor phù hợp |

Constructor reference cũng phụ thuộc SAM:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

Supplier<List<String>> listFactory = ArrayList::new;

List<String> items = listFactory.get();
items.add("Java");
```

`Supplier<List<String>>` có `get()` không tham số; constructor `new ArrayList<>()` tương thích với yêu cầu này. Nhưng target type và constructor overload vẫn có thể ảnh hưởng đến việc chọn phương thức.

**Lưu ý:** Method reference không tự loại tác dụng phụ. `System.out::println` vẫn là hành động I/O, dù cú pháp trông như một giá trị hàm.

## 17. Checked exception thuộc hợp đồng SAM

Java dùng checked exception; interface đích có thể giới hạn các lỗi checked mà thân lambda được phép ném.

```java
import java.io.IOException;
import java.util.concurrent.Callable;

class ThrowsExample {
    static void demo() {
        Callable<String> callable = () -> {
            throw new IOException("Không đọc được dữ liệu");
        };

        // Runnable.run() không khai báo throws IOException:
        // Runnable invalid = () -> {
        //     throw new IOException("Không đọc được dữ liệu");
        // };
    }
}
```

`Callable<V>.call()` khai báo `throws Exception` nên chấp nhận lambda có thể ném `IOException`. `Runnable.run()` không khai báo checked exception nào; không thể để `IOException` thoát trực tiếp từ thân lambda đó.

### Custom functional interface cho I/O có checked exception

```java
import java.io.IOException;

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
```

Dùng trong lớp điều phối:

```java
import java.io.IOException;

class IOExecutor {
    static void perform(IOAction action) throws IOException {
        action.run();
    }

    static void demo() throws IOException {
        perform(() -> {
            System.out.println("Đọc dữ liệu");
            // Có thể gọi phương thức ném IOException ở đây.
        });
    }
}
```

Interface riêng làm **hợp đồng lỗi** rõ ràng hơn. Nhưng nếu ứng dụng đã dùng `Callable` hoặc một trừu tượng xử lý lỗi đáng tin cậy, không cần tạo kiểu mới chỉ vì muốn đặt tên khác.

### Exception và Result

Một phương thức có thể dùng **kiểu kết quả** để biểu diễn lỗi nghiệp vụ dự kiến, chẳng hạn `Result<T,E>` tự định nghĩa; đó là một chiến lược khác với `throws`. Functional interface chỉ định hình **cách callback được gọi** — không tự quyết định chương trình sẽ throw hay trả lỗi dưới dạng dữ liệu.

## 18. Capture, bất biến và tác dụng phụ

Java cho phép lambda capture biến cục bộ **final hoặc effectively final**:

```java
import java.util.function.IntUnaryOperator;

class CaptureExample {
    static IntUnaryOperator addOffset(int offset) {
        return value -> value + offset;
    }

    static void demo() {
        IntUnaryOperator addFive = addOffset(5);
        System.out.println(addFive.applyAsInt(10)); // 15
    }
}
```

`offset` không bị gán lại, nên được capture hợp lệ. Ví dụ không hợp lệ:

```java
int offset = 5;
offset = 6;

// Không hợp lệ: biến cục bộ đã bị gán lại.
// java.util.function.IntUnaryOperator add = n -> n + offset;
```

Tuy nhiên, **không gán lại tham chiếu** khác với **không sửa trạng thái của đối tượng**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> log = new ArrayList<>();
Consumer<String> record = value -> log.add(value);

record.accept("A");
record.accept("B");
System.out.println(log); // [A, B]
```

Biến `log` effectively final, nhưng lambda vẫn **thay đổi nội dung danh sách**. Đây là tác dụng phụ quan sát được.

Phân biệt:

- **Functional interface:** hợp đồng kiểu có một SAM.
- **Lambda:** biểu thức cung cấp cách triển khai SAM.
- **Tính thuần:** cùng đầu vào và các phụ thuộc bất biến cho cùng kết quả, không gây tác dụng phụ quan sát được.
- **Bất biến:** dữ liệu không bị thay đổi sau khi tạo, theo hợp đồng đang dùng.

Một callback nhận qua functional interface **có thể là hàm thuần hoặc có hiệu ứng**. Muốn áp dụng các định luật hợp thành như thay đổi nhóm, gộp phép biến đổi hoặc đánh giá song song, cần kiểm tra tính thuần và thứ tự tác dụng phụ, không chỉ nhìn tên `Function`.

## 19. Functional interface trong Stream, Optional và bất đồng bộ

Các API Java thường truyền callback qua functional interface chuẩn. Nhìn vào chữ ký callback sẽ hiểu một pipeline dễ hơn.

### Stream: lọc, biến đổi, tiêu thụ

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class StreamPipeline {
    static void demo() {
        List<String> words =
            Arrays.asList("a", "java", "functional", "fp");

        List<Integer> lengths = words.stream()
            .filter(word -> word.length() >= 3)
            .map(String::length)
            .collect(Collectors.toList());

        System.out.println(lengths); // [4, 10]
    }
}
```

- `filter` nhận `Predicate<String>`: giữ hoặc bỏ một giá trị.
- `map` nhận `Function<String,Integer>` theo ngữ cảnh generic: chuyển phần tử sang kiểu mới.
- `collect` thực hiện tổng hợp kết quả theo collector tương ứng.

Không nên dùng `map` chỉ để ghi log rồi bỏ kết quả, hoặc giả định Stream là một danh sách đã được tính sẵn. Stream pipeline có cơ chế đánh giá riêng; các thao tác trung gian thường là **lười** và chỉ thực thi khi có terminal operation.

### Optional: biến đổi nếu có giá trị

```java
import java.util.Optional;

Optional<String> nickname = Optional.of("  An  ");

Optional<Integer> length = nickname
    .map(String::trim)
    .map(String::length);

System.out.println(length); // Optional[2]
```

`Optional.map` nhận một `Function<? super T, ? extends U>`. Nếu callback trả `Optional<U>` thì `flatMap` phù hợp để tránh một lớp lồng khác.

Đây là liên hệ với tư duy **Functor/Monad**, nhưng chủ đề hiện tại là hợp đồng **functional interface** làm cho `map` và `flatMap` nhận được callback có kiểu.

### CompletableFuture: chọn cách hợp thành đúng

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> input =
    CompletableFuture.completedFuture("java");

CompletableFuture<Integer> length =
    input.thenApply(String::length);

System.out.println(length.join()); // 4
```

`thenApply` nhận `Function<? super T,? extends U>`. Nếu callback trả về một `CompletionStage<U>` khác, `thenCompose` thường thích hợp để tránh cấu trúc bất đồng bộ lồng nhau.

Tương tự, callback `thenApply` có thể chạy ở một thời điểm khác với lúc code định nghĩa nó; việc Java kiểm tra SAM **không bảo đảm** callback không tạo tác dụng phụ hay được chạy trên một thread cụ thể.

## 20. Thiết kế API dựa trên vai trò và ranh giới hiệu ứng

Khi một phương thức nhận callback, hãy làm cho người đọc biết **callback dùng để làm gì**, **khi nào được gọi** và **có thể bị gọi bao nhiêu lần**.

Ví dụ API nhận `Function` thuần cho phần tính giá:

```java
import java.util.function.IntUnaryOperator;

class Pricing {
    static int adjustPrice(int amount, IntUnaryOperator rule) {
        return rule.applyAsInt(amount);
    }

    static void demo() {
        int withFee = adjustPrice(100_000, x -> x + 10_000);
        System.out.println(withFee); // 110000
    }
}
```

Nếu thực hiện I/O:

```java
import java.util.function.Consumer;

class NotificationService {
    static void notifyUser(
            String message,
            Consumer<String> delivery) {
        delivery.accept(message);
    }
}
```

`Consumer` gợi ý thao tác tiêu thụ, nhưng không tuyên bố đầy đủ **thời điểm gọi, thứ tự, xử lý lỗi và retry**. API dùng cho hệ thống quan trọng nên tài liệu hóa các điều kiện đó:

- Callback được gọi đồng bộ hay bất đồng bộ?
- Có được gọi lại khi retry không?
- Nếu callback ném exception, phương thức xử lý thế nào?
- Callback có thể ghi vào đối tượng mutable được chia sẻ không?
- Nếu chạy song song, callback có cần thread-safe không?
- Kết quả callback có được dùng, có thể bỏ qua hay có thể gọi nhiều lần?

### Thay vì truyền một callback quá tổng quát

Đôi khi việc có hàng loạt `Function<Object,Object>` làm mọi thứ “trông như hàm” nhưng làm mất hợp đồng kiểu. Dùng tên và kiểu có ý nghĩa theo miền, hoặc một interface riêng nếu cần, thường tốt hơn.

Mặt khác, đừng sinh ra nhiều interface `MyPredicate`/`MyConsumer` nếu các callback chỉ đơn giản phản ánh các vai trò chuẩn và không cần hợp đồng bổ sung.

## 21. Kiểm thử functional interface và những định luật quan trọng

Một functional interface không tự sinh cơ chế kiểm thử. Nhưng vì callback là giá trị có thể thay thế, ta dễ cô lập quy tắc và cung cấp một implementation giả.

```java
import java.util.function.Function;

class TestableFormatter {
    static String buildLabel(int amount, Function<Integer, String> format) {
        return "Giá: " + format.apply(amount);
    }

    static void demo() {
        Function<Integer, String> simple = amount -> amount + " VND";
        String actual = buildLabel(150_000, simple);

        if (!"Giá: 150000 VND".equals(actual)) {
            throw new AssertionError("Sai nhãn");
        }
    }
}
```

Hàm `buildLabel` không cần biết chi tiết locale hay cấu hình format vì quy tắc được cung cấp từ ngoài. Nhưng cần chú ý: callback `format` có thể thay đổi kết quả giữa các lần gọi nếu nó đọc trạng thái mutable.

### Kiểm tra hợp thành đối với hàm thuần

Với `Function` thuần:

\[
(g \circ f)(x) = g(f(x)).
\]

`Function.andThen` và `Function.compose` hỗ trợ xây phép hợp thành theo thứ tự đó. Khi muốn thay:

```java
Function<Integer, Integer> addOne = x -> x + 1;
Function<Integer, Integer> triple = x -> x * 3;

int a = addOne.andThen(triple).apply(4);
int b = triple.apply(addOne.apply(4));

// a == b == 15
```

thì tính tương đương là theo **kết quả và hành vi được phép quan sát**. Nếu `addOne` hoặc `triple` ghi log, đọc đồng hồ, cập nhật trạng thái hoặc ném exception phụ thuộc ngữ cảnh, không nên suy luận mọi phép tái cấu trúc đều bảo toàn dấu vết tác dụng phụ.

### Phân biệt kiểm thử hợp đồng SAM và kiểm thử nghiệp vụ

- **Kiểm tra compile-time:** Java xác định lambda có tương thích chữ ký SAM không.
- **Kiểm thử giá trị:** Callback thực hiện đúng quy tắc nghiệp vụ trên đầu vào.
- **Kiểm thử tương tác:** Callback có bị gọi đúng thời điểm/số lần, với đúng giá trị không?
- **Kiểm thử hiệu ứng:** Các thao tác mạng, log, file, cơ sở dữ liệu được quản lý đúng không?

Annotation và compiler chỉ giúp phần đầu; phần còn lại vẫn cần quy trình kiểm thử phù hợp.

## 22. Những ngộ nhận và lỗi phổ biến

| Ngộ nhận / lỗi | Thực tế | Cách xử lý |
| --- | --- | --- |
| “Functional interface chỉ được có đúng một phương thức” | Có thể có nhiều `default`, `static`, phương thức Object tương ứng | Xác định **SAM chức năng**, không đếm tất cả |
| “Bỏ annotation thì không thể dùng lambda” | Annotation không bắt buộc | Dùng `@FunctionalInterface` để compiler bảo vệ hợp đồng |
| “Thêm annotation sẽ biến interface bất kỳ thành functional” | Interface phải thỏa định nghĩa của Java | Sửa hợp đồng trừu tượng |
| “Lambda có thể gán thẳng cho Object” | Object không cung cấp SAM | Gán cho functional interface trước |
| “`var x = () -> 1` tự suy luận kiểu hàm” | Lambda thiếu target type | Khai báo `Supplier<Integer>` hoặc cast phù hợp |
| “Consumer và Function luôn khác cú pháp lambda” | Method invocation có thể tương thích cả void và value | Xem kiểu kết quả SAM |
| “`Predicate` luôn thuần” | Có thể đọc/ghi trạng thái bên ngoài | Quản lý và kiểm thử hiệu ứng |
| “Capture effectively final nghĩa là immutable” | Đối tượng được capture vẫn có thể bị sửa | Phân biệt tham chiếu và trạng thái |
| “Hai overload nhận interface giống nhau sẽ chọn một cái” | Lambda có thể gây overload mơ hồ | Biến có kiểu, cast, hoặc tên phương thức rõ |
| “Hai overload chỉ khác `Function<String,...>` và `Function<Integer,...>` hợp lệ” | Có thể trùng chữ ký do type erasure | Thay chữ ký hoặc tên API |
| “Functional interface tự bắt checked exception” | Checked exception theo `throws` của SAM | Bắt lỗi hoặc dùng interface tương thích |
| “Method reference không có tác dụng phụ” | Nó chỉ là cú pháp tham chiếu đến phương thức | Xem hành vi phương thức được gọi |
| “Callback được chạy đúng một lần” | Số lần gọi tùy API và điều kiện thực thi | Đọc hợp đồng phương thức nhận callback |
| “Dùng lambda luôn nhanh hơn vòng lặp” | Hiệu năng phụ thuộc tối ưu và dữ liệu | Đo trên workload thực tế |

## 23. Quy trình đọc và thiết kế một functional interface

Gặp một đoạn mã có lambda, hãy làm theo trình tự:

1. **Xác định kiểu đích**: `Predicate<T>`, `Function<T,R>`, custom interface hay overload chưa được giải quyết?
2. **Tìm SAM**: tên phương thức, số tham số, kiểu tham số, kiểu kết quả và checked exception.
3. **Đối chiếu thân lambda**: biểu thức/block, `return`, tương thích `void`/giá trị.
4. **Kiểm tra generic và wildcard**: kiểu phần tử từ `Stream<T>` hay danh sách; callback nhận kiểu gì, trả gì?
5. **Xét capture**: biến cục bộ có effectively final không; đối tượng được capture có mutable không?
6. **Xác định hiệu ứng**: callback có I/O, có lỗi, có thể chạy nhiều lần hoặc song song không?
7. **Kiểm tra ý nghĩa API**: callback được dùng để kiểm tra, biến đổi, cung cấp hay thi hành hành động?
8. **Cân nhắc abstraction**: interface chuẩn đã đủ chưa, hay cần một kiểu miền có tên riêng?
9. **Kiểm thử**: kiểm thử quy tắc thuần riêng và kiểm thử tương tác với ranh giới hiệu ứng nếu có.

Đặc biệt, nếu một lỗi compile xuất hiện **trong thân lambda**, nguyên nhân có thể nằm ở **kiểu đích**, **generic của bước trước** hoặc **overload của phương thức bên ngoài**. Không nên sửa ngẫu nhiên bằng cast trước khi tìm được hợp đồng SAM.

## 24. Bài tập áp dụng

### Bài 1 — Functional interface cơ bản

Cho:

```java
@FunctionalInterface
interface Convert {
    String apply(int value);
}
```

Hãy viết một lambda chuyển `42` thành chuỗi `"Số 42"`, rồi xác định kiểu tham số và kiểu trả về.

**Đáp án:**

```java
Convert convert = number -> "Số " + number;
System.out.println(convert.apply(42)); // Số 42
```

Tham số `number` là `int`, kiểu kết quả là `String` theo `Convert.apply`.

### Bài 2 — Có nhiều phương thức có còn là SAM?

Interface sau có phải functional interface không?

```java
@FunctionalInterface
interface Rule {
    boolean test(String text);

    default boolean testTrimmed(String text) {
        return test(text.trim());
    }

    static Rule alwaysTrue() {
        return value -> true;
    }
}
```

**Đáp án:** Có. Chỉ `test(String)` là phương thức trừu tượng chức năng; `testTrimmed` là `default` và `alwaysTrue` là `static`, không tạo thêm SAM độc lập.

### Bài 3 — Object methods

Interface:

```java
interface Action {
    void execute();
    boolean equals(Object other);
}
```

Có thể dùng `Action a = () -> System.out.println("OK");` không?

**Đáp án:** Có. `execute` là phương thức chức năng; `equals(Object)` tương ứng với phương thức công khai của `Object` nên không được tính là một SAM khác.

### Bài 4 — Không phải mọi biểu thức đều tương thích `void`

Dòng nào hợp lệ?

```java
java.util.function.Supplier<Integer> a = () -> 1 + 2;
// Runnable b = () -> 1 + 2;
```

**Đáp án:** `a` hợp lệ vì `Supplier.get()` cần giá trị `Integer`. `b` không hợp lệ vì phép cộng `1 + 2` không phải *statement expression* được dùng làm thân lambda trả `void`.

### Bài 5 — Chọn interface chuẩn

Ghép vai trò với interface phù hợp: (a) kiểm tra số chẵn, (b) định dạng ngày thành chuỗi, (c) cấp ID mới, (d) ghi một thông điệp vào log, (e) so sánh hai sản phẩm.

**Gợi ý đáp án:** (a) `IntPredicate` hoặc `Predicate<Integer>`; (b) `Function<LocalDate,String>`; (c) `Supplier<String>` hay `Supplier<UUID>`; (d) `Consumer<String>`; (e) `Comparator<Product>`. Việc cấp ID/ghi log có thể có tác dụng phụ, dù sử dụng functional interface.

### Bài 6 — Lambda capture biến mutable

```java
java.util.List<Integer> nums = new java.util.ArrayList<>();
java.util.function.Consumer<Integer> add = n -> nums.add(n);
```

Lambda có hợp lệ không? Có thuần không?

**Đáp án:** Hợp lệ nếu tham chiếu `nums` không bị gán lại (effectively final). Không thuần vì `nums.add` làm thay đổi danh sách bên ngoài.

### Bài 7 — Target typing

Vì sao đoạn sau không biên dịch?

```java
// var f = x -> x + 1;
```

**Đáp án:** Không có functional-interface target để xác định SAM và kiểu `x`. Có thể viết `IntUnaryOperator f = x -> x + 1;` hoặc dùng `Function<Integer,Integer>` theo nhu cầu.

### Bài 8 — Hai overload mơ hồ

Có hai interface:

```java
interface CheckA { boolean test(String s); }
interface CheckB { boolean test(String s); }
```

và hai overload `check(CheckA)` / `check(CheckB)`. Vì sao `check(s -> s.isEmpty())` mơ hồ? Hãy đề xuất cách sửa.

**Đáp án:** Cả hai interface có cùng hình dạng SAM nên lambda phù hợp cả hai; overload không có lựa chọn đủ rõ. Dùng biến có kiểu `CheckA` hoặc cast `(CheckA)`; với API công khai, cân nhắc đặt tên phương thức khác nhau.

### Bài 9 — Checked exception

Lambda ném `IOException` trực tiếp có thể gán cho `Callable<String>` không? Có thể gán cho `Supplier<String>` không?

**Đáp án:** `Callable.call` khai báo `throws Exception` nên phù hợp nếu thân trả kết quả hoặc không hoàn thành do ném lỗi. `Supplier.get` không khai báo checked exception nên không chấp nhận ném `IOException` trực tiếp ra ngoài.

### Bài 10 — Hợp thành phép biến đổi

Cho:

```java
java.util.function.Function<String, String> trim = String::trim;
java.util.function.Function<String, Integer> size = String::length;
```

Viết một hàm `String -> Integer` chạy `trim` rồi `size`, không cần tạo interface mới.

**Đáp án:**

```java
java.util.function.Function<String, Integer> trimThenSize =
    trim.andThen(size);

System.out.println(trimThenSize.apply("  java  ")); // 4
```

### Bài 11 — Hiệu năng và primitive specialization

Một vòng lặp xử lý hàng triệu số `int` bằng `Function<Integer,Integer>`. Có một lựa chọn nào phù hợp hơn trong `java.util.function`?

**Gợi ý đáp án:** `IntUnaryOperator` với `applyAsInt`, hoặc API primitive stream như `IntStream` nếu thích hợp. Điều này có thể tránh boxing/unboxing; vẫn cần đo hiệu năng thực tế và kiểm tra tràn `int`.

### Bài 12 — Phân biệt interface với việc thực thi

Một `Supplier<Order>` được cấp cho API và có thể được gọi lại nhiều lần. Có thể mặc định nó chỉ tạo một đơn duy nhất không?

**Đáp án:** Không. `Supplier<T>.get()` mô tả hợp đồng không tham số/trả `T`, **không bảo đảm số lần gọi**, tính thuần, caching hay đồng nhất kết quả. Chính API nhận callback mới phải quy định khi nào và bao nhiêu lần nó gọi `get()`.

## 25. Tổng kết

**Functional interface là hợp đồng cho phép Java coi hành vi như một giá trị có kiểu.** Cốt lõi của nó là **một phương thức trừu tượng chức năng (SAM)**: lambda và method reference nhận số tham số, kiểu tham số, kiểu kết quả và hợp đồng checked exception từ phương thức đó.

Một interface có thể có `default`, `static` và các phương thức tương ứng với `Object` mà vẫn là functional interface; `@FunctionalInterface` giúp trình biên dịch bảo vệ hợp đồng nhưng không bắt buộc và không tạo ra tính thuần. Khi dùng API, hãy đọc **kiểu đích và SAM trước**, sau đó mới phân tích thân lambda. Chọn `Predicate` để kiểm tra, `Function` để biến đổi, `Consumer` để tiêu thụ, `Supplier` để cấp giá trị; dùng primitive specialization hoặc custom interface khi có lý do rõ ràng.

Trong thiết kế bằng hàm, lợi ích lớn nhất không phải việc thay mọi anonymous class bằng ký hiệu `->`, mà là khả năng **tách quy tắc khỏi nơi sử dụng**, hợp thành các phép biến đổi dễ hiểu và kiểm thử chúng độc lập. Đồng thời, hãy nhớ **functional interface không tự biến một callback thành hàm thuần**: trạng thái mutable, I/O, lỗi và thứ tự thực thi vẫn phải được quản lý bằng hợp đồng và ranh giới rõ ràng.
