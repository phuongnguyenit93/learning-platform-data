# @FunctionalInterface và vai trò kiểm tra hợp đồng

Java hỗ trợ phong cách lập trình hàm thông qua **lambda expression**, **method reference** và các đối tượng đại diện cho hành vi. Để một lambda biết mình cần cung cấp thao tác gì, Java dùng khái niệm **giao diện hàm** (*functional interface*): một interface có đúng **một phương thức trừu tượng cần được thực hiện** theo các quy tắc của ngôn ngữ. Annotation `@FunctionalInterface` giúp trình biên dịch kiểm tra ý định thiết kế ấy.

Điểm cần nhớ ngay từ đầu: **`@FunctionalInterface` kiểm tra hình dạng hợp đồng ở mức khai báo, không chứng minh hàm thuần, an toàn luồng, không ném lỗi hay tuân thủ quy luật đại số**. Một lambda có thể được gán cho một functional interface dù interface không được gắn annotation; ngược lại, annotation không thể biến interface có hai phương thức trừu tượng độc lập thành functional interface.

Bài thuộc chương **Giao diện hàm Java** của module **FUNCTIONAL_PROGRAMMING**. Chúng ta sẽ nhìn chủ đề ở mức mô hình ngôn ngữ để áp dụng đúng hàm bậc cao, hợp thành, dữ liệu bất biến và kiểm soát tác dụng phụ, đồng thời hiểu mối liên hệ với các khái niệm Functor/Monad.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **SAM** (*single abstract method*) và cách Java xác định một functional interface.
2. Phân biệt ý nghĩa của **annotation `@FunctionalInterface`** với việc interface thực sự có thể làm kiểu đích (*target type*) cho lambda.
3. Nhận biết phương thức **abstract**, **default**, **static**, **private** và khai báo trùng chữ ký với phương thức public của `Object` trong phép đếm SAM.
4. Đánh giá các tình huống **kế thừa interface**, các chữ ký override-equivalent, kiểu trả về hiệp biến và xung đột khi mở rộng API.
5. Sử dụng lambda, method reference, kiểu tổng quát và các interface chuẩn trong `java.util.function`.
6. Phân biệt **hợp đồng kiểu** với các hợp đồng hành vi như tính thuần, tính bất biến, thứ tự so sánh, ngoại lệ và thread safety.
7. Thiết kế, sửa đổi và kiểm thử một API dựa trên functional interface sao cho ý định vẫn rõ khi mã nguồn phát triển.

## 2. Tại sao Java cần functional interface?

Trong Java, một lambda không được coi là một hàm tự do có kiểu riêng theo cách diễn đạt đơn giản `A -> B`. Nó được **kiểm tra theo kiểu đích**: một interface hoặc kiểu giao phù hợp, trong đó có một **phương thức chức năng** (*function descriptor*) xác định tham số và kiểu kết quả của lambda.

Ví dụ:

~~~java
@FunctionalInterface
interface IntTransformer {
    int apply(int value);
}

class Example {
    public static void main(String[] args) {
        IntTransformer twice = value -> value * 2;
        IntTransformer plusOne = value -> value + 1;

        System.out.println(twice.apply(5));   // 10
        System.out.println(plusOne.apply(5)); // 6
    }
}
~~~

Ở đây:

- `IntTransformer` là **kiểu của giá trị hành vi**.
- `apply(int)` là phương thức trừu tượng duy nhất phải được thực hiện.
- `value -> value * 2` là một biểu thức lambda tương thích với phương thức ấy.
- `twice.apply(5)` gọi hành vi mà lambda cung cấp.

Java không yêu cầu người viết tự tạo lớp ẩn danh cho mỗi phép biến đổi:

~~~java
IntTransformer twice = new IntTransformer() {
    @Override
    public int apply(int value) {
        return value * 2;
    }
};
~~~

Cả hai cách đều cung cấp hiện thực cho cùng hợp đồng interface. Lambda ngắn hơn và thuận tiện khi dùng các phép biến đổi nhỏ, nhưng vẫn tuân thủ kiểu và quy tắc ngoại lệ của phương thức SAM.

## 3. Functional interface là một đặc tính cấu trúc

Về ý nghĩa thực hành, một functional interface chỉ có **một thao tác trừu tượng độc lập** mà một lambda cần thực hiện. Interface có thể có các thành phần khác không làm tăng số lượng thao tác trừu tượng này.

~~~java
interface StringRule {
    boolean test(String value);
}

class RuleExample {
    public static void main(String[] args) {
        StringRule nonEmpty = s -> !s.isEmpty();
        System.out.println(nonEmpty.test("abc")); // true
    }
}
~~~

`StringRule` **vẫn là functional interface dù không có `@FunctionalInterface`**. Java nhận ra điều đó dựa trên cấu trúc khai báo. Annotation đóng vai trò **cam kết ý định và kiểm tra khi biên dịch**.

### Annotation bổ sung điều gì?

~~~java
@FunctionalInterface
interface StringRule {
    boolean test(String value);
}
~~~

Khi thấy annotation, trình biên dịch phải báo lỗi nếu interface không đạt tiêu chí functional interface. Điều này hữu ích khi một người sửa API mà vô tình thêm một phương thức trừu tượng mới.

| Tình huống | Có phải functional interface? | `@FunctionalInterface` có cần thiết? |
|---|---|---|
| Có đúng một thao tác trừu tượng hợp lệ | Có | Không bắt buộc |
| Một abstract + các default/static | Có | Được phép và nên dùng để thể hiện ý định |
| Không có thao tác trừu tượng cần thực hiện | Không | Nếu gắn annotation sẽ bị lỗi biên dịch |
| Hai phương thức trừu tượng độc lập, không tương đương | Không | Nếu gắn annotation sẽ bị lỗi biên dịch |
| Interface kế thừa và vẫn có một function descriptor hợp lệ | Có | Được phép |

**Không nên nghĩ annotation «bật» tính năng lambda.** Điều kiện hỗ trợ lambda nằm ở luật kiểu của Java; annotation chỉ khiến một phần luật ấy được **kiểm tra tường minh tại nơi khai báo**.

## 4. Đếm SAM như thế nào?

Để hiểu đúng, cần phân biệt **phương thức trừu tượng được tính vào hợp đồng** với các phương thức có sẵn hiện thực hoặc thuộc loại không được tính.

| Loại khai báo trong interface | Có được tính là thao tác trừu tượng SAM? | Lý do |
|---|---|---|
| `int apply(int x);` | Có | Abstract, cần implementation |
| `default int twice(int x) { ... }` | Không | Có thân thực hiện mặc định |
| `static void help() { ... }` | Không | Thuộc interface, không phải abstract instance method |
| `private void audit() { ... }` | Không | Có thân, chỉ hỗ trợ mã trong interface |
| `boolean equals(Object o);` | Không, theo ngoại lệ của `Object` | Override-equivalent với phương thức public instance của `Object` |
| Phương thức abstract kế thừa | Có thể được tính | Phải xét chung các chữ ký và quan hệ override |

Mô tả «một abstract method» là cách nhớ nhanh; khi kế thừa, Java áp dụng luật **override-equivalent signatures** và **return-type-substitutability**, không chỉ đếm số dòng khai báo có dấu chấm phẩy.

### Java interface ngầm hiểu public abstract ở đâu?

~~~java
@FunctionalInterface
interface Parser {
    int parse(String text);
}
~~~

Phương thức `parse` ở trên được hiểu là một phương thức `public abstract`. Người viết có thể ghi đầy đủ:

~~~java
@FunctionalInterface
interface ExplicitParser {
    public abstract int parse(String text);
}
~~~

Hai cách mô tả cùng yêu cầu implementation. **Có một phương thức được thực hiện** không có nghĩa phương thức đó nhất thiết được viết bằng từ khóa `abstract` trong source.

## 5. Phương thức default không làm mất tính functional

Java cho phép một interface cung cấp thêm hành vi **đã có implementation** bằng `default`:

~~~java
@FunctionalInterface
interface TextMapper {
    String map(String input);

    default String mapTrimmed(String input) {
        return map(input.trim());
    }

    default String mapOrEmpty(String input) {
        if (input == null) {
            return "";
        }
        return map(input);
    }
}

class TextMapperExample {
    public static void main(String[] args) {
        TextMapper uppercase = String::toUpperCase;

        System.out.println(uppercase.map("hello"));      // HELLO
        System.out.println(uppercase.mapTrimmed("  a ")); // A
        System.out.println(uppercase.mapOrEmpty(null));    // ""
    }
}
~~~

Chỉ `map(String)` là thao tác trừu tượng. `mapTrimmed` và `mapOrEmpty` có thân, nên không cần lambda thực hiện lại chúng.

Default method phù hợp để **xây thêm các tổ hợp hành vi** trên phương thức lõi mà vẫn giữ SAM. Tuy vậy, việc thêm default method vào interface được dùng rộng rãi cũng có thể gây xung đột kế thừa hoặc thay đổi cách chọn overload ở code khác; đừng coi mọi thay đổi default đều tuyệt đối không có rủi ro tương thích.

### Thêm abstract method là chuyện khác

~~~java
// KHÔNG BIÊN DỊCH NẾU GIỮ @FunctionalInterface:
@FunctionalInterface
interface BrokenMapper {
    String map(String input);
    boolean isValid(String input);
}
~~~

`map` và `isValid` là hai thao tác trừu tượng khác nhau. Lambda chỉ có một thân, nên không thể thực hiện cả hai theo hợp đồng này. Annotation giúp nhận ra việc phá vỡ thiết kế ngay ở biên dịch.

Nếu thực sự muốn hai thao tác, hãy cân nhắc **một interface thông thường**, **hai functional interface riêng**, hoặc cung cấp implementation mặc định có ngữ nghĩa đúng cho thao tác bổ trợ.

## 6. Phương thức static và private không tham gia SAM

Interface có thể cung cấp **factory** và **tiện ích** bằng static method:

~~~java
@FunctionalInterface
interface IntRule {
    boolean test(int value);

    static IntRule greaterThan(int minimum) {
        return value -> value > minimum;
    }

    default IntRule negate() {
        return value -> !this.test(value);
    }
}

class RuleDemo {
    public static void main(String[] args) {
        IntRule positive = IntRule.greaterThan(0);
        System.out.println(positive.test(5)); // true
        System.out.println(positive.negate().test(-2)); // true
    }
}
~~~

`greaterThan` thuộc **bản thân interface** và trả một instance hợp đồng `IntRule`; nó không trở thành abstract method thứ hai. `negate` là default method dựng một quy tắc mới dựa trên quy tắc hiện có.

Từ **Java 9**, interface có thể khai báo private method để tái sử dụng logic nội bộ giữa các default hoặc static method:

~~~java
@FunctionalInterface
interface Printable {
    void print(String text);

    default void printNormalized(String text) {
        print(normalize(text));
    }

    private String normalize(String text) {
        return text.trim();
    }
}
~~~

`normalize` là private instance method có thân và **không được tính** vào SAM. Nếu dự án dùng phiên bản Java cũ hơn Java 9, cú pháp private interface method không được hỗ trợ; cần cân nhắc mức phiên bản ngôn ngữ khi thiết kế API.

## 7. Trường hợp đặc biệt: phương thức public của Object

Các interface trong Java có thể khai báo lại chữ ký của phương thức public instance từ `java.lang.Object`, chẳng hạn `equals(Object)`, `hashCode()` hoặc `toString()`. Những khai báo override-equivalent này **không được tính như thao tác độc lập để xác định SAM**.

~~~java
@FunctionalInterface
interface NamedPredicate {
    boolean test(String text);

    // Không được tính là abstract operation thứ hai của SAM.
    boolean equals(Object other);
}

class NamedPredicateDemo {
    public static void main(String[] args) {
        NamedPredicate containsA = text -> text.contains("a");
        System.out.println(containsA.test("java")); // true
    }
}
~~~

Tại sao? Mọi đối tượng Java đều có những phương thức public của `Object`; khai báo lại chúng không yêu cầu lambda cung cấp thêm logic nghiệp vụ tương ứng. Nhưng **không phải mọi phương thức giống tên Object đều bị bỏ qua**: luật ngoại lệ dành cho chữ ký tương đương với **public instance methods** của `Object`, không phải bất kỳ tên nào tình cờ giống.

### Một interface chỉ có equals(Object) có phải functional không?

~~~java
// KHÔNG BIÊN DỊCH VỚI ANNOTATION:
@FunctionalInterface
interface OnlyEquals {
    boolean equals(Object other);
}
~~~

Không. Sau khi bỏ qua khai báo thuộc ngoại lệ `Object`, interface này **không còn phương thức trừu tượng đủ điều kiện** để làm function descriptor. Không thể coi `equals` là chức năng duy nhất mà một lambda phải thực hiện.

**Phân biệt:** việc bỏ qua `equals(Object)` khi xác định SAM không có nghĩa Java tự so sánh hai lambda dựa trên kết quả tính toán. Với reference tới functional object, `==` vẫn kiểm tra danh tính tham chiếu; `equals` tùy implementation, không có luật bắt nó so sánh ngữ nghĩa hàm.

## 8. Kế thừa: nhiều dòng abstract vẫn có thể là một SAM

Trường hợp sau có **hai khai báo ở hai interface cha**, nhưng cùng chữ ký:

~~~java
interface LeftTask {
    void run();
}

interface RightTask {
    void run();
}

@FunctionalInterface
interface CombinedTask extends LeftTask, RightTask {
}

class InheritanceExample {
    public static void main(String[] args) {
        CombinedTask task = () -> System.out.println("done");
        task.run();
    }
}
~~~

Các phương thức kế thừa có **override-equivalent signatures**; một implementation `run()` đáp ứng cùng hợp đồng nên `CombinedTask` vẫn là functional interface.

### Kiểu trả về hiệp biến

~~~java
interface NumberSource {
    Number value();
}

interface IntegerSource {
    Integer value();
}

@FunctionalInterface
interface NumericSource extends NumberSource, IntegerSource {
}

class CovarianceDemo {
    public static void main(String[] args) {
        NumericSource source = () -> 42;
        Integer result = source.value();
        System.out.println(result); // 42
    }
}
~~~

`Integer` là kiểu con của `Number`, nên `Integer value()` có thể thay thế một hợp đồng trả `Number`. Hai khai báo không bắt buộc biến thành hai thao tác độc lập.

**Lưu ý:** việc kế thừa nhiều phương thức với cùng tên nhưng **kiểu trả về không tương thích**, hoặc các default method xung đột, có thể làm interface không hợp lệ từ trước khi xét annotation. Không nên giải thích mọi lỗi kế thừa là «vi phạm SAM»; có lỗi thuộc **quy tắc kế thừa/overriding** chung.

## 9. Khi nào kế thừa làm mất tính functional?

~~~java
interface Reader {
    String read();
}

interface Writer {
    void write(String value);
}

// KHÔNG BIÊN DỊCH VỚI ANNOTATION:
@FunctionalInterface
interface ReadWrite extends Reader, Writer {
}
~~~

`ReadWrite` kế thừa hai thao tác trừu tượng độc lập: `read()` và `write(String)`. Java không thể chọn một function descriptor duy nhất cho lambda.

### Một cách sửa: giữ abstract operation lõi

~~~java
@FunctionalInterface
interface ReadOnly {
    String read();

    default boolean hasContent() {
        String value = read();
        return value != null && !value.isEmpty();
    }
}
~~~

`hasContent` diễn giải `read` mà không thêm phương thức phải được lambda thực hiện. Tuy nhiên, nếu `read()` có I/O hoặc tác dụng phụ, `hasContent()` sẽ gọi lại nó; không thể mặc định đây là hàm thuần hay miễn phí.

### Không sửa bằng cách bỏ annotation đơn thuần

~~~java
interface ReadWriteWithoutAnnotation extends Reader, Writer {
}
~~~

Interface ở trên là **interface thông thường** hợp lệ, nhưng **không phải functional interface**. Xóa annotation chỉ bỏ kiểm tra chủ động tại nơi khai báo; nó không làm một lambda một thân đáp ứng được hai phương thức abstract.

## 10. Lambda cần kiểu đích (*target typing*)

Lambda không phải một kiểu «hàm tự do» được compiler tự suy ra trong mọi ngữ cảnh. Java cần xác định **functional interface đích**:

~~~java
import java.util.function.Function;

class TargetTypingDemo {
    public static void main(String[] args) {
        Function<String, Integer> length = text -> text.length();
        System.out.println(length.apply("java")); // 4

        Integer size = use("hello", text -> text.length());
        System.out.println(size); // 5
    }

    static <A, B> B use(A value, Function<A, B> fn) {
        return fn.apply(value);
    }
}
~~~

Trong dòng gán, `Function<String, Integer>` xác định đầu vào là `String` và đầu ra là `Integer`. Trong lời gọi `use`, phương thức generic và đối số giúp compiler suy luận kiểu đích của lambda.

Phản ví dụ:

~~~java
// KHÔNG BIÊN DỊCH:
// var transform = x -> x + 1;
~~~

`var` cần suy luận kiểu từ biểu thức khởi tạo, nhưng lambda riêng lẻ ở đây **không có target type** để xác định chữ ký. Hãy ghi kiểu đích:

~~~java
java.util.function.IntUnaryOperator transform = x -> x + 1;
~~~

Đây là khác biệt quan trọng giữa **biểu thức lambda** và **functional interface**: interface cung cấp hợp đồng kiểu để lambda được kiểm tra.

## 11. Method reference cũng dựa trên hợp đồng SAM

Ngoài lambda, Java cho phép tham chiếu một phương thức đã có:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

class MethodReferenceDemo {
    public static void main(String[] args) {
        Function<String, Integer> length = String::length;
        Predicate<String> empty = String::isEmpty;

        System.out.println(length.apply("abc")); // 3
        System.out.println(empty.test(""));       // true
    }
}
~~~

`String::length` được kiểm tra theo function descriptor của `Function<String, Integer>`: nhận một `String` và trả độ dài `Integer` qua boxing. `String::isEmpty` tương thích với `Predicate<String>`.

### Dạng phổ biến

| Cú pháp | Ý nghĩa khái niệm | Ví dụ |
|---|---|---|
| `Type::staticMethod` | Tham chiếu phương thức static | `Integer::parseInt` |
| `receiver::method` | Gắn receiver cụ thể | `out::println` |
| `Type::instanceMethod` | Receiver đến từ một tham số | `String::trim` |
| `Type::new` | Tham chiếu constructor | `ArrayList::new` |

Method reference không tự làm phương thức được gọi trở thành hàm thuần. `out::println` vẫn ghi I/O; `List::add` vẫn có thể thay đổi danh sách mutable. **Hình thức truyền hành vi không quyết định bản chất hiệu ứng**.

## 12. Khi hai overload nhận functional interface khác nhau

Tính năng target typing cũng có thể tạo ra **lời gọi mơ hồ**:

~~~java
@FunctionalInterface
interface CleanAction {
    String run(String input);
}

@FunctionalInterface
interface FormatAction {
    String run(String input);
}

class Overloads {
    static void execute(CleanAction action) {
        System.out.println(action.run(" hello "));
    }

    static void execute(FormatAction action) {
        System.out.println(action.run(" hello "));
    }

    static void demo() {
        // KHÔNG BIÊN DỊCH: lambda phù hợp cả hai overload.
        // execute(text -> text.trim());

        CleanAction trim = text -> text.trim();
        execute(trim);

        execute((FormatAction) text -> text.toUpperCase());
    }
}
~~~

Hai functional interface có cùng function descriptor nhưng **không cùng kiểu**. Khi truyền lambda mà không có thông tin phân biệt, compiler không biết chọn overload nào. Một biến có kiểu rõ hoặc ép kiểu có chủ đích giúp xác định API cần gọi.

**Khuyến nghị:** nếu overload làm API trở nên khó dự đoán, ưu tiên tên phương thức khác nhau hoặc kiểu đích rõ ràng, thay vì bắt người dùng ép kiểu nhiều lần.

## 13. Kiểu tổng quát giúp giữ hợp đồng A → B

Functional interface có thể mô hình hóa phép chuyển đổi giữa hai kiểu:

~~~java
@FunctionalInterface
interface Mapper<A, B> {
    B map(A value);
}

class GenericDemo {
    static <A, B> B apply(A value, Mapper<A, B> mapper) {
        return mapper.map(value);
    }

    public static void main(String[] args) {
        Mapper<String, Integer> length = String::length;
        Mapper<Integer, String> label = n -> "#" + n;

        System.out.println(apply("functional", length)); // 10
        System.out.println(apply(5, label));             // #5
    }
}
~~~

`Mapper<A, B>` chỉ có một abstract method `map(A)`, vì vậy phù hợp cho lambda. Interface tổng quát được **chuyên biệt hóa theo kiểu đích** tại nơi dùng: `Mapper<String, Integer>` và `Mapper<Integer, String>` mô tả hai hợp đồng cụ thể.

### Functional interface không đồng nghĩa hàm phải thuần

~~~java
import java.util.concurrent.atomic.AtomicInteger;

@FunctionalInterface
interface Action {
    void run();
}

class StatefulActionExample {
    public static void main(String[] args) {
        AtomicInteger counter = new AtomicInteger();

        Action action = () -> counter.incrementAndGet();
        action.run();
        action.run();

        System.out.println(counter.get()); // 2
    }
}
~~~

Lambda trên thay đổi trạng thái qua `AtomicInteger`. Nó là implementation hợp lệ của `Action` nhưng **không phải pure function**. `AtomicInteger` giúp việc tăng đếm là thao tác nguyên tử trong ngữ cảnh phù hợp; nó không biến hành vi thành bất biến hay loại bỏ tác dụng phụ.

## 14. Các interface chuẩn trong java.util.function

Java cung cấp nhiều functional interface để tránh tạo interface mới không cần thiết:

| Interface | Function descriptor | Dùng khi |
|---|---|---|
| `Function<T,R>` | `R apply(T)` | Biến đổi giá trị \(T\) sang \(R\) |
| `UnaryOperator<T>` | `T apply(T)` | Biến đổi cùng kiểu |
| `BiFunction<T,U,R>` | `R apply(T,U)` | Hàm hai đầu vào |
| `Predicate<T>` | `boolean test(T)` | Kiểm tra điều kiện |
| `Consumer<T>` | `void accept(T)` | Nhận giá trị, thường thực hiện hiệu ứng |
| `Supplier<T>` | `T get()` | Tạo hoặc cung cấp giá trị |
| `Runnable` | `void run()` | Tác vụ không có tham số/kết quả |
| `Comparator<T>` | `int compare(T,T)` | Định nghĩa thứ tự sắp xếp |
| `Callable<V>` | `V call() throws Exception` | Tác vụ có kết quả và khả năng ném checked exception |
| `IntUnaryOperator` | `int applyAsInt(int)` | Phép biến đổi kiểu primitive `int`, tránh boxing không cần thiết |

Phần lớn các trường hợp biến đổi, lọc và tiêu thụ giá trị có thể dùng trực tiếp các kiểu chuẩn này. Dùng interface riêng khi cần:

- Tên miền nghiệp vụ giúp API dễ đọc hơn (`DiscountPolicy`, `RetryDecision`).
- Quy tắc exception, kiểu tham số hoặc kết quả khác với các interface chuẩn.
- Default method có ý nghĩa nghiệp vụ rõ.
- Tài liệu và phiên bản API cần ràng buộc mạnh hơn một callback chung.

### Ví dụ pipeline dùng các interface chuẩn

~~~java
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

class PipelineDemo {
    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;
        Function<String, Integer> normalizedLength =
            trim.andThen(length);

        Predicate<String> longEnough =
            text -> normalizedLength.apply(text) >= 3;

        List<String> selected = List.of(" a ", " Java ", "FP")
            .stream()
            .filter(longEnough)
            .map(trim)
            .toList();

        System.out.println(selected); // [Java]
    }
}
~~~

`Function.andThen` biểu diễn **hợp thành hàm**: áp dụng `trim` rồi `length`. `Predicate` biểu diễn điều kiện. `Stream.filter` và `Stream.map` nhận các functional interface chuẩn. Ví dụ dùng `Stream.toList()` của Java 16 trở lên; nếu môi trường cần Java 8, có thể thay bằng `collect(java.util.stream.Collectors.toList())`.

## 15. Checked exception là một phần của hợp đồng SAM

Trong Java, checked exception là một phần quan trọng khi triển khai callback:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

@FunctionalInterface
interface IoReader {
    String read(Path path) throws IOException;
}

class FileDemo {
    public static void main(String[] args) {
        IoReader reader = Files::readString;
        try {
            String content = reader.read(Path.of("settings.txt"));
            System.out.println(content);
        } catch (IOException error) {
            System.err.println("Không đọc được: " + error.getMessage());
        }
    }
}
~~~

Function descriptor của `IoReader` cho phép `IOException`, nên method reference tới `Files.readString` hợp lệ (Java 11 trở lên).

Ngược lại, `java.util.function.Function<Path, String>` có phương thức `apply(Path)` **không khai báo checked exception**, vì vậy không thể trực tiếp gán `Files::readString` nếu method reference có thể ném `IOException`:

~~~java
// KHÔNG BIÊN DỊCH do checked exception IOException:
// Function<Path, String> reader = Files::readString;
~~~

Lựa chọn thiết kế:

1. Tạo functional interface riêng với `throws` thích hợp.
2. Bắt exception trong lambda và **chuyển thành kiểu kết quả có lỗi** (`Result`/`Either` do dự án định nghĩa).
3. Để exception được xử lý tại ranh giới I/O có hợp đồng rõ.

Không nên tùy tiện **nuốt lỗi** rồi trả `null`: làm vậy khiến người gọi không phân biệt «không có dữ liệu» với «đọc thất bại». Đồng thời, annotation `@FunctionalInterface` **không chứng minh** việc xử lý exception là đúng; nó chỉ kiểm tra interface có một function descriptor hợp lệ.

## 16. Kiểm tra hợp đồng kiểu không phải kiểm chứng luật hành vi

Một functional interface có thể có chữ ký hợp lệ nhưng mang implementation **sai ngữ nghĩa nghiệp vụ**.

~~~java
import java.util.Comparator;

class ComparatorExample {
    public static void main(String[] args) {
        Comparator<Integer> wrong = (a, b) -> 1;
        System.out.println(wrong.compare(4, 4)); // 1
    }
}
~~~

`Comparator<T>` là một functional interface; lambda trên phù hợp về số tham số và kiểu trả về. Nhưng nó vi phạm hợp đồng hành vi của comparator: khi so sánh cùng một giá trị với chính nó, kết quả phải bằng `0` trong một quan hệ thứ tự nhất quán.

Các thư viện sắp xếp thường dựa vào những tính chất như tính phản đối xứng theo dấu và tính bắc cầu. Một comparator tùy tiện có thể khiến kết quả sắp xếp không đáng tin cậy hoặc gây lỗi khi thuật toán kiểm tra vi phạm hợp đồng.

### Hợp đồng kiểu và hợp đồng đại số là hai tầng

| Điều gì? | Compiler kiểm tra bằng `@FunctionalInterface`? | Cần cách khác? |
|---|---|---|
| Có một abstract operation hợp lệ | Có | — |
| Lambda có số tham số và kiểu kết quả tương thích | Kiểm tra bằng hệ kiểu Java | — |
| Checked exception phù hợp function descriptor | Kiểm tra khi biên dịch | — |
| Hàm thuần, không sửa trạng thái ngoài | Không | Thiết kế/kiểm thử/đánh giá hiệu ứng |
| Comparator thỏa luật thứ tự | Không | Property-based tests/chứng minh/đánh giá miền |
| Hai bước hợp thành có cùng hành vi quan sát | Không | Các luật đại số và kiểm thử hành vi |
| Thread-safe, không rò rỉ tài nguyên | Không | Thiết kế đồng thời, ownership và test |

Đối với các khái niệm **Functor** hoặc **Monad**, việc một API cung cấp phương thức `map` hay `flatMap` và dùng functional interface làm tham số **chưa chứng minh** các luật identity, composition hoặc associativity. Hệ kiểu hỗ trợ chữ ký; **luật đại số là hợp đồng ngữ nghĩa riêng**.

## 17. Lambda có thể mang tác dụng phụ và trạng thái bị capture

Java chỉ cho phép lambda capture **biến cục bộ final hoặc effectively final**. Nhưng điều này **không làm object mà biến ấy trỏ tới trở thành bất biến**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

class CaptureExample {
    public static void main(String[] args) {
        List<String> events = new ArrayList<>();

        Consumer<String> record = text -> events.add(text);
        record.accept("A");
        record.accept("B");

        System.out.println(events); // [A, B]
    }
}
~~~

Binding `events` không bị gán lại, nhưng **nội dung list bị thay đổi**. Do đó `record` có tác dụng phụ; gọi lại sẽ làm trạng thái bên ngoài khác đi.

Ví dụ dưới đây không hợp lệ vì cố gán lại biến cục bộ đã bị capture:

~~~java
// KHÔNG BIÊN DỊCH:
// int count = 0;
// Runnable r = () -> count++;
~~~

Tuy nhiên, nếu thay `count` bằng mutable object như `AtomicInteger` thì lambda biên dịch được và có thể thay đổi state. Đây là lý do không thể đồng nhất **effectively final capture** với **hàm thuần**.

### Tác dụng phụ làm thay đổi khả năng tái cấu trúc

~~~java
import java.util.List;
import java.util.ArrayList;
import java.util.function.Function;

class EffectsDemo {
    public static void main(String[] args) {
        List<String> log = new ArrayList<>();

        Function<Integer, Integer> f = n -> {
            log.add("f" + n);
            return n + 1;
        };
        Function<Integer, Integer> g = n -> {
            log.add("g" + n);
            return n * 2;
        };

        List<Integer> values = List.of(1, 2);
        List<Integer> first = values.stream()
            .map(f)
            .toList();
        List<Integer> second = first.stream()
            .map(g)
            .toList();

        System.out.println(second); // [4, 6]
        System.out.println(log); // [f1, f2, g2, g3]
    }
}
~~~

Đoạn minh họa dùng pipeline tuần tự, có terminal operation `toList()` sau mỗi lượt. Khi gộp hai hàm vào cùng một lượt `map(f.andThen(g))`, các lần ghi log có thể **xen kẽ theo từng phần tử** thay vì toàn bộ lượt `f` rồi `g`. Với stream, thứ tự thực thi có thể còn chịu ảnh hưởng của tính lười và chiến lược tối ưu; không dựa vào side effect của callback để suy luận về thuật toán xử lý. Trong pipeline thuần, phép hợp thành đơn giản và an toàn hơn nhiều.

## 18. @FunctionalInterface như «hàng rào» khi bảo trì API

Giả sử một thư viện công bố:

~~~java
@FunctionalInterface
public interface EligibilityRule {
    boolean test(Customer customer);
}

record Customer(int age, boolean verified) {}
~~~

Ứng dụng bên ngoài có thể viết:

~~~java
EligibilityRule adult = customer -> customer.age() >= 18;
EligibilityRule verified = Customer::verified;
~~~

Nếu tác giả thư viện vô tình thêm:

~~~java
// KHÔNG BIÊN DỊCH KHI GIỮ ANNOTATION:
@FunctionalInterface
public interface EligibilityRule {
    boolean test(Customer customer);
    String description();
}
~~~

compiler báo interface không còn functional. Điều này cảnh báo **thay đổi phá hợp đồng dành cho lambda** và các implementation trước đây có thể không cung cấp phương thức mới.

### Mở rộng mà không thêm abstract operation

~~~java
@FunctionalInterface
public interface EligibilityRule {
    boolean test(Customer customer);

    default EligibilityRule and(EligibilityRule other) {
        return customer ->
            this.test(customer) && other.test(customer);
    }

    default EligibilityRule negate() {
        return customer -> !this.test(customer);
    }
}
~~~

Người dùng vẫn có thể cung cấp lambda cho `test`; các phương thức `and` và `negate` chỉ **tổ hợp hành vi sẵn có**. Với callback thuần, cách viết này hỗ trợ xây dựng biểu thức điều kiện có cấu trúc.

**Lưu ý:** `&&` đánh giá ngắn mạch; nếu quy tắc đầu tiên trả `false`, quy tắc thứ hai không chạy. Điều này là một phần của hợp đồng của `and`; không được tự ý thay bằng cách bắt buộc chạy cả hai khi callback có tác dụng phụ.

### Không phải bản sửa API nào cũng an toàn

Thêm default method thường dễ duy trì SAM hơn thêm abstract method, nhưng vẫn cần xem **xung đột với interface khác, khả năng quá tải tên phương thức và hợp đồng hành vi**. Annotation là một phần của bảo trì API chứ không thay thế kiểm thử tương thích mã nguồn và runtime.

## 19. Thiết kế một API callback có hợp đồng dễ hiểu

Một API dùng functional interface tốt thường trả lời được:

- Hàm được gọi **khi nào**, **bao nhiêu lần** và **theo thứ tự nào**?
- Hàm có được phép **ném checked exception** không?
- Có yêu cầu **không có tác dụng phụ**, **không trả null** hoặc **thread-safe** không?
- Lambda được lưu để dùng sau hay gọi ngay? Nếu lưu, **vòng đời** của dependency bị capture là gì?
- Có cho phép hủy hoặc đóng tài nguyên khi hoàn tất không?

Ví dụ một chính sách giảm giá được đặc tả rõ:

~~~java
@FunctionalInterface
interface DiscountPolicy {
    long discountCents(long subtotalCents);
}

record Quote(long subtotalCents, long discountCents, long totalCents) {}

class Pricing {
    static Quote quote(long subtotalCents, DiscountPolicy policy) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Subtotal must be >= 0");
        }

        long proposed = policy.discountCents(subtotalCents);
        long discount = Math.max(0, Math.min(proposed, subtotalCents));

        return new Quote(
            subtotalCents,
            discount,
            subtotalCents - discount
        );
    }

    public static void main(String[] args) {
        DiscountPolicy fixed = subtotal -> 2_000;
        Quote result = quote(10_000, fixed);

        System.out.println(result); // Quote[... totalCents=8000]
    }
}
~~~

Trong ví dụ, `DiscountPolicy` có một SAM, còn `quote` áp giới hạn chiết khấu theo quy tắc nghiệp vụ. **Annotation không chứng minh `policy` luôn đưa ra con số hợp lệ**; chính `quote` kiểm tra và áp bất biến.

Ví dụ dùng `record` có từ Java 16. Nếu dự án cần Java 8, có thể thay bằng class có field final và getter; ý tưởng functional interface không thay đổi.

### Khi nào nên chọn interface riêng?

Nếu hợp đồng nghiệp vụ sẽ có tài liệu, default method đặc thù hoặc chính sách lỗi riêng, `DiscountPolicy` có thể dễ hiểu hơn `LongUnaryOperator`. Nếu chỉ viết một phép biến đổi số đơn giản trong phạm vi nhỏ, `LongUnaryOperator` chuẩn có thể gọn hơn.

Không nên tạo hàng chục interface một phương thức chỉ để trang trí bằng annotation; tên, chữ ký và chính sách sử dụng phải tạo **giá trị thiết kế thực sự**.

## 20. Kiểm thử: compiler kiểm tra cấu trúc, test kiểm tra hành vi

Một ví dụ ngắn hoàn chỉnh có thể được lưu trong file `FunctionalInterfaceDemo.java`:

~~~java
import java.util.function.IntUnaryOperator;

public class FunctionalInterfaceDemo {
    @FunctionalInterface
    interface Operation {
        int apply(int value);

        default Operation andThen(Operation next) {
            return value -> next.apply(this.apply(value));
        }
    }

    public static void main(String[] args) {
        Operation addOne = value -> value + 1;
        Operation doubleIt = value -> value * 2;

        Operation combined = addOne.andThen(doubleIt);
        assert combined.apply(3) == 8;

        IntUnaryOperator standard = value -> value * 2;
        assert standard.applyAsInt(4) == 8;
    }
}
~~~

Có thể kiểm tra bằng:

~~~sh
javac FunctionalInterfaceDemo.java
java -ea FunctionalInterfaceDemo
~~~

`javac` kiểm cấu trúc interface và tính tương thích của lambda. Tham số `-ea` bật Java assertions để những dòng `assert` được thực hiện. Các khẳng định này mới kiểm **hai ví dụ cụ thể**, chưa chứng minh mọi luật của phép hợp thành hay mọi trường hợp tràn số `int`.

### Kiểm thử luật có hệ thống

Với callback được thiết kế như hàm thuần, ta có thể kiểm:

1. **Đầu vào biên:** số âm, `0`, số lớn, `null` nếu API cho phép.
2. **Không đổi dữ liệu:** các cấu trúc đầu vào quan trọng không bị sửa ngoài hợp đồng.
3. **Hợp thành:** `f.andThen(g)` cho cùng kết quả với `g(f(x))` trên miền kiểm thử.
4. **Ngoại lệ:** lỗi được truyền/biến đổi đúng chính sách; không nuốt lỗi bất ngờ.
5. **Hiệu ứng và concurrency:** kiểm số lượt gọi, trạng thái shared, hành vi hủy và thứ tự nếu API cam kết.

Với `Comparator`, các property test nên kiểm nhất quán dấu `compare(a,b)` và `compare(b,a)`, tính bắc cầu và trường hợp `compare(a,a)==0`. Với `Predicate`, kiểm cả trường hợp ngắn mạch nếu hành vi callback quan trọng.

**Không nên dùng `f.equals(g)` hay so sánh tham chiếu của hai lambda mới để chứng minh các luật đại số**: hợp đồng ở mức chức năng liên quan đến giá trị và hành vi, không bắt buộc hai đối tượng hàm có cùng danh tính.

## 21. Phân biệt Java lambda và biểu thức hàm trong mô hình ngôn ngữ

| Chủ đề | Java | Ý nghĩa cho người học |
|---|---|---|
| Giá trị hành vi | Instance của functional interface | Lambda được gắn với hợp đồng kiểu đích |
| Hàm bậc cao | Nhận `Function`, `Predicate` hoặc SAM riêng | Truyền hành vi như dữ liệu |
| Lambda | `x -> x + 1` | Thực hiện function descriptor |
| Method reference | `String::trim` | Tái sử dụng method có sẵn qua SAM |
| Phép hợp thành | `Function.andThen`, `compose` | Kết hợp những phép biến đổi |
| Tính thuần | Không được SAM đảm bảo | Cần kỷ luật thiết kế/kiểm thử |
| Dữ liệu bất biến | `final`/`record`/copy hợp lý | Giảm trạng thái có thể thay đổi |
| Kiểu lỗi | Checked exception hoặc kiểu `Result` tự định nghĩa | Không đánh đồng lỗi với giá trị thiếu |
| Functor/Monad | Thư viện và abstraction có thể xây dựng từ callback | Luật đại số không được annotation chứng minh |

Trong Java, hai lần đánh giá lambda **không được dùng để suy luận rằng phải tạo hai object khác nhau hoặc chắc chắn tái sử dụng một object**. Chi tiết tạo/caching instance có thể phụ thuộc runtime và ngữ cảnh. Nếu cần so sánh **chức năng**, hãy kiểm tra theo hợp đồng đầu ra hoặc mô hình dữ liệu; nếu cần danh tính callback, giữ tham chiếu đã nhận thay vì dựa vào việc runtime có tái sử dụng lambda hay không.

## 22. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| «Không gắn `@FunctionalInterface` thì lambda không dùng được» | Interface có cấu trúc SAM hợp lệ vẫn là target type |
| «Gắn annotation thì interface có hai abstract method sẽ trở thành SAM» | Compiler báo lỗi; annotation không biến đổi cấu trúc |
| «Một interface có default method không thể là functional» | Default không làm tăng số abstract operation |
| «Mọi khai báo abstract trong interface đều được đếm» | Phải xét phương thức kế thừa, override-equivalent và ngoại lệ `Object` |
| «Thêm abstract method không sao nếu giữ tên interface» | Có thể phá hợp đồng lambda và các implementation |
| «Hai interface có SAM cùng chữ ký là cùng kiểu» | Chúng vẫn là hai interface khác nhau, có thể gây overload mơ hồ |
| «`@FunctionalInterface` bảo đảm callback là pure function» | Lambda có thể đọc/ghi trạng thái hoặc gọi I/O |
| «Lambda không thể tạo tác dụng phụ vì biến capture là effectively final» | Có thể thay đổi nội dung object bị capture |
| «Thêm default method luôn tương thích tuyệt đối» | Còn xung đột kế thừa và hợp đồng hành vi |
| «Method reference làm hàm đang gọi trở thành thuần» | Nó chỉ là cách tham chiếu method |
| «Compiler sẽ kiểm hết luật Comparator/Functor/Monad» | Hệ kiểu kiểm chữ ký, không chứng minh mọi quy luật hành vi |
| «Hai lambda giống nhau luôn có cùng hoặc khác tham chiếu» | Không nên dựa vào chi tiết caching/identity của lambda |

## 23. Bài tập vận dụng

**Bài 1 — Annotation có bắt buộc không?** Cho `interface Mapper { int map(int x); }`. Có thể viết `Mapper m = x -> x * 2;` không? Thêm `@FunctionalInterface` thay đổi điều gì?

**Bài 2 — Đếm SAM.** Interface sau có hợp lệ với annotation không?

~~~java
@FunctionalInterface
interface Worker {
    void work();
    default void stop() {}
    static Worker noop() { return () -> {}; }
}
~~~

**Bài 3 — Hai abstract method.** Cho `interface Check { boolean valid(String x); int score(String x); }`. Vì sao không thể dùng lambda một thân làm instance của `Check`? Đề xuất cách thiết kế thay thế.

**Bài 4 — Ngoại lệ Object.** Cho `interface Named { boolean equals(Object x); String name(); }`. Gắn `@FunctionalInterface` có hợp lệ không? Vì sao?

**Bài 5 — Kế thừa.** Hai interface cha đều khai báo `void run();`. Một interface con `extends` cả hai có thể là functional interface không? Thay một phương thức thành `void stop();` thì sao?

**Bài 6 — Hiệp biến.** Một interface trả `Number get();`, interface khác trả `Integer get();`. Nếu interface con kế thừa cả hai, kiểu kết quả nào có thể được chọn làm function descriptor? Giải thích.

**Bài 7 — Target typing.** Tại sao `var f = x -> x + 1;` không biên dịch? Viết một khai báo hợp lệ dùng `IntUnaryOperator`.

**Bài 8 — Method reference.** Viết một `Function<String, Integer>` dùng `String::length` và một `Predicate<String>` dùng `String::isBlank` (Java 11+). Kết quả trên `"abc"` và `"  "` là gì?

**Bài 9 — Checked exception.** Vì sao `Function<Path, String> f = Files::readString;` không hợp lệ? Định nghĩa một SAM mới để dùng method reference này.

**Bài 10 — Tính thuần.** Một `Consumer<String>` ghi vào `List<String>` mutable bên ngoài. Annotation có phát hiện tác dụng phụ không? Làm sao tách bước tạo thông điệp thuần khỏi bước ghi log?

**Bài 11 — Bảo trì API.** Một `@FunctionalInterface EligibilityRule` ban đầu chỉ có `boolean test(Customer c);`. Viết một phương thức `default negate()` để không phá SAM và giải thích ưu điểm.

**Bài 12 — Luật hành vi.** `Comparator<Integer> bad = (a,b) -> 1;` có thể biên dịch không? Vì sao implementation này không đáng tin khi sắp xếp?

**Bài 13 — Overload.** Hai method cùng tên, một nhận `CleanAction`, một nhận `FormatAction`, cả hai có SAM `String run(String)`. Vì sao `execute(x -> x.trim())` có thể mơ hồ? Nêu hai cách sửa.

**Bài 14 — Lựa chọn interface.** Một bước xử lý nhận số nguyên và trả số nguyên; một bước khác đọc tệp có thể ném `IOException`. Khi nào dùng interface chuẩn, khi nào tạo interface có `throws` riêng?

### Gợi ý đáp án

1. **Có thể.** `Mapper` có một abstract method nên là functional interface về cấu trúc. Annotation chỉ giúp compiler bảo vệ ý định nếu sau này khai báo thay đổi.
2. **Hợp lệ.** Chỉ `work()` là abstract operation. `stop` có thân default; `noop` là static method trả một lambda.
3. Có hai thao tác abstract độc lập. Có thể tách thành `Predicate<String>` và `ToIntFunction<String>` hoặc dùng interface thường với implementation hai method; cũng có thể cung cấp default method nếu có ngữ nghĩa phù hợp.
4. **Hợp lệ.** `equals(Object)` thuộc ngoại lệ Object; `name()` là abstract operation cần thực hiện.
5. Có nếu hai khai báo `run()` override-equivalent; không nếu một interface có thêm `stop()` trừ khi có implementation hoặc thiết kế khác giải quyết.
6. Có thể dùng `Integer get()` vì `Integer` thay thế hợp lệ cho `Number` theo quan hệ kiểu trả về hiệp biến.
7. Lambda cần target type. Dùng `IntUnaryOperator f = x -> x + 1;` hoặc một interface SAM riêng.
8. `Function<String,Integer> length = String::length;` cho `3` trên `"abc"`. `Predicate<String> blank = String::isBlank;` trả `true` trên chuỗi hai dấu cách.
9. `Function.apply` không khai báo `IOException`; dùng `@FunctionalInterface interface IoReader { String read(Path p) throws IOException; }`.
10. Không. Có thể viết hàm thuần `format(String data) -> String` và tách một cổng `Consumer<String> logger` chỉ thực hiện hiệu ứng tại biên.
11. `default EligibilityRule negate() { return c -> !this.test(c); }`. Chỉ `test` còn là abstract operation; lambda của người dùng vẫn có một hợp đồng lõi.
12. Biên dịch được vì đúng chữ ký `compare(T,T)`. Nhưng `compare(a,a)` trả `1`, vi phạm luật của comparator và làm quan hệ thứ tự không nhất quán.
13. Hai kiểu đích khác nhau có chữ ký lambda tương thích nên overload không rõ. Có thể gán lambda vào biến `CleanAction` trước, ép kiểu tường minh hoặc đặt tên phương thức khác nhau.
14. Với biến đổi số đơn giản, `IntUnaryOperator` là đủ và giảm boilerplate. Với đọc tệp có checked exception, tạo SAM có `throws IOException` hoặc mô hình hóa lỗi như một giá trị riêng.

## 24. Checklist khi viết hoặc sửa một functional interface

1. **Mục đích:** Interface diễn đạt một hành vi duy nhất có tên và ý nghĩa rõ không?
2. **SAM:** Sau khi xét default/static/private, Object và kế thừa, còn đúng một abstract operation hợp lệ không?
3. **Annotation:** Đã dùng `@FunctionalInterface` để compiler bảo vệ ý định thiết kế chưa?
4. **Target typing:** Lambda và method reference có kiểu tham số/kết quả phù hợp không?
5. **Overload:** API có tạo mơ hồ khi nhiều SAM khác nhau cùng tương thích lambda không?
6. **Exception:** Phương thức có khai báo những checked exception người gọi cần xử lý không?
7. **Hành vi:** Có tài liệu về null, số lần gọi, thứ tự, short-circuit, purity hoặc thread safety không?
8. **Kế thừa:** Chữ ký abstract từ nhiều interface có override-equivalent, kiểu trả về và throws tương thích không?
9. **Mở rộng:** Thêm default method có đủ ý nghĩa hay đang cố che sự phát triển thành interface nhiều trách nhiệm?
10. **Tài nguyên:** Callback có giữ handle, listener hoặc state mutable cần cleanup rõ ràng không?
11. **Kiểm thử:** Đã kiểm logic nghiệp vụ và các luật ngữ nghĩa ngoài những điều compiler có thể kiểm chưa?
12. **Phiên bản Java:** Có dùng tính năng như private interface method (Java 9), `Files.readString` (Java 11), `record`/`Stream.toList` (Java 16) phù hợp mục tiêu không?

**Kết luận:** `@FunctionalInterface` là một **cam kết thiết kế được Java kiểm tra ở thời điểm biên dịch**: interface phải có một phương thức chức năng trừu tượng hợp lệ để lambda hoặc method reference có thể cung cấp implementation. Annotation giúp người bảo trì API phát hiện những thay đổi làm mất hợp đồng SAM, nhưng **không thay thế kiểm chứng tính thuần, quy luật hợp thành, xử lý lỗi, đồng thời hay tác dụng phụ**. Hiểu chính xác ranh giới đó cho phép dùng Java functional interfaces như những khối xây dựng rõ ràng, có kiểu và dễ hợp thành trong thiết kế phần mềm theo phong cách hàm.
