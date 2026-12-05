# Phân biệt phương thức generic với phương thức nhận Object

## 1. Vì sao cần phân biệt?

Trong Java, cả `Object` và **tham số kiểu generic** đều có thể giúp một phương thức làm việc với nhiều loại dữ liệu. Nhưng hai cách khai báo mang ý nghĩa khác nhau:

- `Object` là **một kiểu tham chiếu cụ thể**, kiểu cha của các lớp tham chiếu trong Java. Phương thức nhận `Object` chấp nhận nhiều kiểu đối số nhưng thông tin kiểu cụ thể thường không được thể hiện trong kiểu trả về.
- `<T>` trong khai báo phương thức là **tham số kiểu**. Trình biên dịch suy luận hoặc kiểm tra `T` ở mỗi lời gọi; nhờ đó chữ ký có thể diễn đạt quan hệ như “trả về đúng kiểu của đối số” hoặc “mọi phần tử trong kết quả đều có cùng kiểu phần tử đã chọn”.

Đây là kiến thức cốt lõi của chương **Phương thức generic** trong module `JAVA_VERSION_JAVA5`. Generic methods xuất hiện từ Java 5 và vẫn là một công cụ quan trọng để thiết kế API kiểu an toàn trong Java hiện đại. Bài học chỉ tập trung vào những cách dùng vẫn thiết thực ngày nay.

**Mục tiêu:** Sau bài học, bạn có thể nhận diện khi nào `Object` là đủ, khi nào phương thức generic đem lại giá trị, suy luận kết quả biên dịch và tránh các bẫy liên quan đến ép kiểu, wildcard và *type erasure*.

## 2. So sánh trực tiếp: `Object` và `<T>`

Xét hai phương thức có cùng mục đích: nhận một giá trị và trả lại chính giá trị đó.

~~~java
static Object echoObject(Object value) {
    return value;
}

static <T> T echo(T value) {
    return value;
}
~~~

Ở phương thức thứ nhất, tham số và kết quả đều được khai báo là `Object`. Ở phương thức thứ hai, `T` xuất hiện **cả ở tham số lẫn kiểu trả về**, vì vậy trình biên dịch có thể duy trì sự liên hệ giữa chúng.

~~~java
Object first = echoObject("Java");
String text = (String) echoObject("Java"); // Phải ép kiểu.

String second = echo("Java"); // T được suy luận là String.
Integer number = echo(42);   // T được suy luận là Integer (boxing).

// String invalid = echoObject("Java");
// Lỗi biên dịch: Object không thể tự gán cho String.

// Integer invalid2 = echo("Java");
// Lỗi biên dịch: không có T phù hợp với đối số String và kết quả Integer.
~~~

| Tiêu chí | `Object echoObject(Object)` | `<T> T echo(T)` |
| --- | --- | --- |
| Khai báo kiểu đầu vào | Cố định là `Object` | Sử dụng tham số kiểu `T` |
| Kiểu trả về nhìn thấy tại nơi gọi | `Object` | `T` được suy luận/kiểm tra theo lời gọi |
| Liên hệ đầu vào – đầu ra | Chữ ký không bảo toàn kiểu cụ thể | Chữ ký biểu diễn cùng một `T` |
| Khi lấy kết quả về biến `String` | Thường cần ép kiểu | Không cần ép kiểu khi suy luận hợp lệ |
| Nguy cơ sai kiểu | Ép kiểu có thể gây `ClassCastException` | Những gán sai kiểu được chặn sớm nếu triển khai an toàn |
| Khi không dùng kết quả | Có thể phù hợp | Generic có thể không đem lại lợi ích |

**Điểm quan trọng:** Phương thức generic không tự động tốt hơn mọi phương thức nhận `Object`. Giá trị chính nằm ở **quan hệ kiểu được thể hiện trong chữ ký**.

## 3. Ví dụ đầy đủ: nhận và trả dữ liệu

Đoạn sau có thể biên dịch và chạy với JDK hiện đại. Nó minh họa cả trường hợp truyền một đối tượng và lấy phần tử từ danh sách.

~~~java
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public class GenericVsObjectDemo {

    static Object echoObject(Object value) {
        return value;
    }

    static <T> T echo(T value) {
        return value;
    }

    static Object firstObject(List<?> values) {
        Objects.requireNonNull(values, "values");
        if (values.isEmpty()) {
            throw new NoSuchElementException("Danh sách rỗng");
        }
        return values.get(0);
    }

    static <T> T firstTyped(List<T> values) {
        Objects.requireNonNull(values, "values");
        if (values.isEmpty()) {
            throw new NoSuchElementException("Danh sách rỗng");
        }
        return values.get(0);
    }

    public static void main(String[] args) {
        String typedText = echo("Java");
        String castText = (String) echoObject("Java");

        List<String> languages = List.of("Java", "Kotlin");
        String firstTyped = firstTyped(languages);
        String firstCast = (String) firstObject(languages);

        List<Integer> numbers = List.of(10, 20);
        Integer firstNumber = firstTyped(numbers);

        System.out.println(typedText);   // Java
        System.out.println(castText);    // Java
        System.out.println(firstTyped);  // Java
        System.out.println(firstCast);   // Java
        System.out.println(firstNumber); // 10
    }
}
~~~

Lưu tệp thành `GenericVsObjectDemo.java` và chạy:

~~~bash
javac GenericVsObjectDemo.java
java GenericVsObjectDemo
~~~

Trong ví dụ:

1. `firstObject(List<?> values)` dùng **wildcard** để chấp nhận danh sách có kiểu phần tử bất kỳ. Nó có thể đọc phần tử nhưng chỉ hứa trả về `Object`.
2. `firstTyped(List<T> values)` giữ mối liên hệ: danh sách có phần tử `T` thì giá trị lấy ra có kiểu `T`.
3. Với `List<String>`, trình biên dịch xác định `T = String`, nên `String firstTyped = firstTyped(languages)` hợp lệ, không cần ép kiểu.
4. Với `List<Integer>`, nó xác định `T = Integer`. Một phương thức duy nhất đáp ứng cả hai trường hợp, mỗi lời gọi vẫn được kiểm tra kiểu.
5. Cả hai phương thức đều cần một quy ước cho danh sách rỗng. Việc sử dụng generic **không** quyết định thay chính sách xử lý lỗi hay giá trị `null`.

`List.of(...)` được bổ sung ở Java 9; chỉ sử dụng nó để tạo dữ liệu ví dụ ngắn gọn. Cơ chế generic trong chữ ký phương thức đã có từ Java 5.

## 4. Generic diễn đạt quan hệ giữa các kiểu

### 4.1. Trả lại cùng một kiểu

~~~java
static <T> T requireValue(T value) {
    return java.util.Objects.requireNonNull(value, "value");
}

String name = requireValue("Lan");
Long id = requireValue(12L);
~~~

Ở đây, dùng `<T> T` có ý nghĩa: giá trị trả về cùng kiểu tĩnh với dữ liệu được truyền vào. Nếu khai báo kết quả `Object`, người gọi sẽ mất thông tin kiểu này.

### 4.2. Quan hệ giữa phần tử đầu vào và collection đầu ra

~~~java
static <T> List<T> twice(T value) {
    return List.of(value, value);
}

List<String> words = twice("xin chào");
List<Integer> ids = twice(7);
~~~

`T` đồng thời xuất hiện ở tham số và trong `List<T>`. Do đó, người gọi nhận được đúng kiểu collection mong muốn.

Nếu phương thức được khai báo:

~~~java
static List<Object> twiceObject(Object value) {
    return List.of(value, value);
}

List<Object> result = twiceObject("xin chào");
// List<String> strings = twiceObject("xin chào"); // Lỗi biên dịch.
~~~

thì kết quả mang kiểu `List<Object>`, bất kể nội dung thực tế là chuỗi.

**Vì sao không gán `List<Object>` cho `List<String>`?** Vì generic của Java mặc định **bất biến** (*invariant*). `List<String>` và `List<Object>` là hai kiểu tham số hóa khác nhau; quan hệ `String extends Object` không làm hai kiểu danh sách trở thành quan hệ kế thừa tương ứng.

### 4.3. Giữ quan hệ nguồn – đích bằng generic và wildcard

~~~java
import java.util.Collection;

static <T> void copyAll(
        Iterable<? extends T> source,
        Collection<? super T> destination) {
    for (T item : source) {
        destination.add(item);
    }
}
~~~

Ví dụ sử dụng:

~~~java
List<Integer> source = List.of(1, 2, 3);
List<Number> destination = new java.util.ArrayList<>();

copyAll(source, destination);
System.out.println(destination); // [1, 2, 3]
~~~

`? extends T` mô tả **nguồn cung cấp** phần tử đọc được dưới dạng `T`; `? super T` mô tả **đích nhận** được phần tử kiểu `T`. Đây là nguyên tắc **PECS** (*Producer Extends, Consumer Super*). Một API nhận `Object` riêng lẻ không thể tự diễn đạt quan hệ phần tử kiểu này giữa hai collection. Việc lựa chọn wildcard phải dựa trên hành vi thực tế của phương thức, không dùng theo thói quen.

## 5. Khi nào dùng `Object` là hợp lý?

Nếu phương thức **chỉ thực hiện thao tác có thể áp dụng cho mọi đối tượng**, và không cần giữ mối liên hệ kiểu nào giữa các tham số hoặc kết quả, dùng `Object` thường là lựa chọn đơn giản, rõ ràng.

~~~java
static void logValue(Object value) {
    System.out.println(String.valueOf(value));
}

logValue("Java");
logValue(100);
logValue(null);
~~~

Viết thành:

~~~java
static <T> void logGeneric(T value) {
    System.out.println(String.valueOf(value));
}
~~~

thường **không đem lại lợi ích về kiểu**: `T` chỉ xuất hiện một lần ở đầu vào, không ràng buộc kiểu trả về hoặc tham số khác. `logValue(Object)` cũng diễn đạt chính xác yêu cầu: phương thức có thể in chuỗi biểu diễn của một đối tượng bất kỳ.

Một ví dụ quen thuộc là `Objects.equals(Object a, Object b)`: thao tác so sánh theo ngữ nghĩa `equals` chấp nhận hai đối tượng có thể khác lớp. Việc khai báo `<T> boolean same(T a, T b)` không có nghĩa hai đối số buộc phải có cùng lớp runtime.

### Một tham số kiểu `T` dùng hai lần chưa chắc bắt buộc cùng lớp

~~~java
static <T> T chooseFirst(T left, T right) {
    return left;
}

String sameKind = chooseFirst("Java", "Kotlin");

// Vẫn hợp lệ: trình biên dịch suy luận một kiểu chung cho String và Integer.
Object mixed = chooseFirst("Java", 42);
~~~

Trình biên dịch có thể suy luận một **kiểu cha/kiểu chung** thỏa cả hai đối số. Vì vậy `<T>` diễn đạt sự thống nhất ở **mức kiểu tĩnh được suy luận**, chứ không kiểm tra “cùng lớp chính xác” ở runtime. Muốn yêu cầu hai giá trị có cùng loại ở runtime thì phải thiết kế và kiểm tra điều kiện đó riêng.

### Với collection chỉ cần đọc

Hãy chú ý ba cách khai báo khác nhau:

~~~java
// Không nhận List<String>; chỉ nhận đúng List<Object>.
static void printObjects(List<Object> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}

// Nhận List<String>, List<Integer>...; mỗi phần tử đọc ra là Object.
static void printAny(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}

// Cũng có thể nhận List<String>, List<Integer>..., nhưng T không tạo
// thêm quan hệ kiểu hữu ích trong ví dụ chỉ in phần tử.
static <T> void printGeneric(List<T> values) {
    for (T value : values) {
        System.out.println(value);
    }
}
~~~

Nếu chỉ đọc để in, `List<?>` diễn đạt ý định gọn hơn `<T> List<T>`. Nếu cần dùng cùng kiểu `T` ở đầu ra hoặc với tham số khác, phương thức generic mới phát huy tác dụng.

**Cần phân biệt:** `Object` là kiểu của **một phần tử/đối tượng**; `List<Object>` là danh sách mà kiểu phần tử được khai báo chính xác là `Object`; còn `List<?>` là danh sách có kiểu phần tử **chưa biết**. Ba cách khai báo này không thay thế nhau tùy ý.

## 6. Bounded generic: mô tả năng lực cần có của kiểu

Phương thức nhận `Object` chỉ có thể trực tiếp sử dụng những thao tác có trên `Object` (hoặc cần kiểm tra/ép kiểu trước khi dùng API chuyên biệt). Với generic, có thể đặt ràng buộc `extends` để yêu cầu một năng lực cụ thể.

~~~java
static <T extends Comparable<? super T>> T greaterOf(T a, T b) {
    java.util.Objects.requireNonNull(a, "a");
    java.util.Objects.requireNonNull(b, "b");
    return a.compareTo(b) >= 0 ? a : b;
}

String word = greaterOf("Java", "Kotlin");
Integer number = greaterOf(10, 20);
~~~

Ràng buộc `T extends Comparable<? super T>` có hai tác dụng: trình biên dịch cho phép gọi `a.compareTo(b)`, đồng thời trả lại kết quả có kiểu `T`. `Comparable<? super T>` linh hoạt hơn `Comparable<T>` khi một kiểu triển khai khả năng so sánh với kiểu cha phù hợp.

Tất nhiên, kiểu tĩnh hợp lệ không tự bảo đảm logic sắp xếp là điều người dùng muốn. Với so sánh do người gọi quyết định, một API nhận `Comparator<? super T>` thường thích hợp hơn.

~~~java
static <T> T greaterBy(
        T a, T b, java.util.Comparator<? super T> comparator) {
    java.util.Objects.requireNonNull(comparator, "comparator");
    return comparator.compare(a, b) >= 0 ? a : b;
}

String longer = greaterBy(
        "A", "Java", java.util.Comparator.comparingInt(String::length));
System.out.println(longer); // Java
~~~

Đây là mô hình phổ biến trong Java hiện đại: **giữ kiểu phần tử bằng generic**, còn hành vi chuyên biệt được cung cấp qua interface có tham số kiểu như `Comparator<T>`, `Function<T, R>` và `Predicate<T>`.

## 7. Bẫy: phương thức trông generic nhưng thực chất ép kiểu không an toàn

Không phải cứ đặt `<T>` vào chữ ký là phương thức đã trở nên an toàn kiểu. Hãy xem ví dụ **cần tránh**:

~~~java
@SuppressWarnings("unchecked")
static <T> T unsafeCast(Object value) {
    return (T) value;
}

// Biên dịch được, nhưng ném ClassCastException khi chạy:
// String wrong = unsafeCast(123);
~~~

Hàm này không có mối liên hệ đáng tin cậy giữa kiểu thực của `value` và `T`. Trình biên dịch không thể kiểm chứng việc ép kiểu bên trong. Chú thích `@SuppressWarnings` chỉ ẩn cảnh báo chứ không làm phép ép kiểu an toàn.

Trong API cần kiểm tra kiểu ở runtime, hãy yêu cầu người gọi cung cấp thông tin kiểu một cách **tường minh**:

~~~java
static <T> T checkedCast(Object value, Class<T> type) {
    return java.util.Objects.requireNonNull(type, "type").cast(value);
}

String correct = checkedCast("Java", String.class);

// String invalid = checkedCast(123, String.class);
// Biên dịch được, nhưng Class.cast kiểm tra và ném ClassCastException.
~~~

`Class<T>.cast` giúp kiểm tra giá trị ở runtime, nhưng vẫn có thể ném `ClassCastException`. Vì vậy cần phân biệt **kiểm tra kiểu tại biên dịch** và **xác thực kiểu tại runtime**; đây là hai nhu cầu khác nhau.

Khi thiết kế phương thức generic:

- Nên để `T` được **ràng buộc bởi đầu vào thực tế** hoặc bởi quan hệ kiểu kiểm chứng được, ví dụ `<T> T echo(T)` hoặc `<T> List<T> twice(T)`.
- Tránh chữ ký `<T> T method(Object input)` nếu `T` không liên hệ với dữ liệu nhập hoặc tham số mô tả kiểu.
- Hạn chế ép kiểu unchecked; xử lý kiểm tra kiểu ngay tại ranh giới nhận dữ liệu không có thông tin kiểu (ví dụ dữ liệu đọc từ nguồn ngoài).

## 8. Type erasure: vì sao generic không tạo kiểu mới ở runtime?

Java thực hiện **type erasure**: phần lớn tham số kiểu được dùng để kiểm tra lúc biên dịch và bị xóa/biến đổi khi sinh bytecode. Với tham số kiểu không có ràng buộc, dạng xóa kiểu thường là `Object`.

Ví dụ:

~~~java
static <T> T identity(T value) {
    return value;
}
~~~

Sau erasure, phần chữ ký liên quan đến `T` tương ứng với `Object` ở mức bytecode; trình biên dịch có thể chèn ép kiểu tại nơi cần bảo đảm kiểu tĩnh cho bên gọi. Điều đó dẫn đến các quy tắc:

1. `<T>` không bảo đảm một phiên bản phương thức riêng ở runtime cho từng `T`. `identity("a")` và `identity(1)` dùng cùng triển khai.
2. Không thể tạo `new T()`, `new T[10]` hoặc kiểm tra `value instanceof T` khi `T` không phải kiểu có thể xác định đầy đủ tại runtime.
3. Không thể phân biệt hai overload chỉ khác kiểu generic sau erasure.

Ví dụ **không hợp lệ** nếu đặt hai khai báo trong cùng một lớp:

~~~java
// static Object normalize(Object value) { return value; }
// static <T> T normalize(T value) { return value; }
// Lỗi name clash: cả hai có danh sách tham số (Object) sau erasure.
~~~

Chỉ thay kiểu trả về cũng không tạo ra overload hợp lệ trong Java. Khi `T extends Number`, erasure của `T` là `Number` (giới hạn đầu tiên), không phải luôn luôn `Object`.

**Đừng hiểu nhầm:** Vì erasure, hai phương thức có thể giống nhau ở phần chữ ký mức JVM, nhưng **không tương đương với người viết mã Java**. Chữ ký generic còn chứa thông tin để trình biên dịch kiểm tra ràng buộc kiểu và bảo vệ mã phía gọi.

## 9. Cách chọn giữa generic và Object khi thiết kế API

| Nhu cầu | Khai báo nên cân nhắc | Lý do |
| --- | --- | --- |
| In/ghi log giá trị bất kỳ, không trả lại kiểu cụ thể | `void log(Object value)` | `T` không mang thêm thông tin kiểu hữu ích |
| Trả lại đúng kiểu đầu vào | `<T> T identity(T value)` | Bảo toàn quan hệ kiểu đầu vào – đầu ra |
| Lấy phần tử từ `List<T>` | `<T> T first(List<T> list)` | Kết quả giữ kiểu phần tử |
| Duyệt collection bất kỳ chỉ để đọc dưới dạng `Object` | `void inspect(List<?> values)` | Wildcard thể hiện kiểu phần tử chưa biết |
| Sao chép từ collection con sang collection cha thích hợp | `<T> void copy(Iterable<? extends T>, Collection<? super T>)` | Ràng buộc tương thích kiểu nguồn – đích |
| So sánh các giá trị cùng kiểu tĩnh và trả về một giá trị | `<T extends Comparable<? super T>> T greaterOf(T, T)` | Chỉ cho phép kiểu hỗ trợ so sánh |
| Kiểm tra kiểu do dữ liệu ngoài cung cấp tại runtime | `<T> T checkedCast(Object, Class<T>)` | Có token kiểu để kiểm tra thực tế |

Khi đánh giá chữ ký, hãy tự hỏi:

1. **Có quan hệ kiểu nào cần giữ không?** Nếu cùng `T` xuất hiện ở nhiều vị trí trong chữ ký và giúp trình biên dịch bảo đảm ràng buộc, generic thường hữu ích.
2. **Dữ liệu chỉ được quan sát, hay cần trả lại/sao chép theo kiểu xác định?** Chỉ quan sát thì `Object` hoặc wildcard có thể gọn hơn.
3. **Ràng buộc kiểm tra được tại compile time hay phải kiểm tra lúc chạy?** Với dữ liệu không biết kiểu từ bên ngoài, có thể cần `Class<T>`/kiểm tra runtime.
4. **Có cảnh báo unchecked hoặc phép ép kiểu không thể chứng minh không?** Hãy xem xét lại API và nguồn dữ liệu; tránh để việc ép kiểu lan sang nhiều nơi gọi.

## 10. Những hiểu lầm thường gặp

### “Generic làm mã chạy nhanh hơn Object”

Không có bảo đảm như vậy. Generic được xây dựng chủ yếu để tăng **an toàn kiểu, khả năng diễn đạt API và giảm ép kiểu bằng tay**. Do erasure, cả hai cách có thể dẫn đến thao tác runtime gần giống nhau. Hiệu năng phải được đánh giá theo công việc cụ thể, không suy ra chỉ từ việc khai báo `<T>`.

### “Phương thức generic chấp nhận mọi kiểu, còn Object thì không”

`Object` cũng chấp nhận mọi giá trị của kiểu tham chiếu thông qua chuyển kiểu tham chiếu; đối với giá trị nguyên thủy như `int`, Java có thể boxing thành `Integer`. Một `<T>` không có bound cũng suy luận kiểu tham chiếu, không nhận trực tiếp `T = int`. Khác biệt quan trọng là **khả năng liên kết các vị trí kiểu trong chữ ký**.

### “Có cùng T nghĩa là hai đối số phải cùng lớp”

Không nhất thiết. Trình biên dịch có thể chọn một kiểu chung rộng hơn cho hai đối số khác lớp, như `chooseFirst("Java", 42)`. Nếu yêu cầu thực sự là cùng loại logic, hãy thể hiện yêu cầu ở mô hình dữ liệu hoặc kiểm tra bổ sung.

### “Dùng List<Object> sẽ tổng quát hơn List<?>”

`List<Object>` chỉ nhận một danh sách có tham số kiểu là `Object`; nó không trực tiếp nhận `List<String>`. `List<?>` cho phép tiếp nhận nhiều kiểu danh sách hơn khi không cần biết kiểu phần tử. Tuy nhiên, với `List<?>` thường không thể tùy tiện thêm phần tử khác `null` vì kiểu phần tử thực chưa biết.

### “Đã có generic thì không còn ClassCastException”

Sai. Dữ liệu không đáng tin, raw type, unchecked cast, reflection hoặc việc kiểm tra kiểu runtime vẫn có thể gây `ClassCastException`. Generic giảm đáng kể lỗi kiểu ở mã được khai báo và sử dụng an toàn, không thay thế kiểm tra dữ liệu.

## 11. Bài tập tự luyện

### Bài 1 — Đoán kết quả biên dịch

Giả sử có các hàm `echoObject` và `echo` từ mục 2:

~~~java
Object a = echoObject("hello");     // (1)
String b = (String) echoObject("hello"); // (2)
String c = echo("hello");           // (3)
// String d = echoObject("hello");  // (4)
// Integer e = echo("hello");       // (5)
~~~

**Đáp án:** (1), (2), (3) hợp lệ. (4) không thể gán trực tiếp kết quả `Object` cho `String`. (5) không có cách suy luận `T` thỏa đồng thời việc nhận `String` và trả về `Integer`.

### Bài 2 — Phân biệt kiểu collection

~~~java
List<String> names = List.of("An", "Bình");

// printObjects(names); // (1)
printAny(names);         // (2)
printGeneric(names);     // (3)
~~~

**Đáp án:** (1) không hợp lệ vì `List<String>` không phải `List<Object>`. (2) và (3) hợp lệ; với tác vụ chỉ in, (2) thường đơn giản hơn.

### Bài 3 — Thiết kế hàm tạo danh sách

Viết hai phương thức:

~~~java
static List<Object> asObjectList(Object first, Object second) { /* ... */ }
static <T> List<T> asTypedList(T first, T second) { /* ... */ }
~~~

Hãy thử `List<String> strings = asTypedList("A", "B")` và `Object mixed = asTypedList("A", 1).get(0)`. Giải thích vì sao trường hợp thứ hai vẫn biên dịch được; `T` có thể là kiểu chung, không buộc các đối số cùng lớp.

### Bài 4 — Chọn kiểu cho API

Bạn cần viết phương thức xử lý tập giá trị để:

1. Chỉ in từng giá trị ra màn hình.
2. Lấy phần tử đầu tiên nhưng giữ đúng kiểu của danh sách.
3. Sao chép `List<Integer>` vào `List<Number>`.
4. Chuyển `Object` nhận từ một nguồn ngoài thành `String` với kiểm tra kiểu runtime.

Hãy chọn và giải thích trong số `Object`, `List<?>`, `<T> T first(List<T>)`, `<T> copy(Iterable<? extends T>, Collection<? super T>)` và `Class<T>.cast`. **Gợi ý:** lần lượt cân nhắc `List<?>`, `first` generic, `copy` generic với wildcard và `Class<String>.cast`.

## 12. Ghi nhớ

- **`Object`** phù hợp khi một phương thức thao tác trên giá trị bất kỳ mà không cần bảo toàn kiểu cụ thể trong kết quả.
- **`<T>`** hữu ích khi chữ ký cần ràng buộc kiểu giữa các tham số, kiểu trả về hoặc các collection.
- **Wildcard (`?`, `? extends T`, `? super T`)** diễn đạt khả năng đọc/ghi và sự tương thích khi làm việc với kiểu phần tử chưa biết hoặc có quan hệ kế thừa.
- **Suy luận kiểu** diễn ra ở compile time; cùng một `T` không nhất thiết đồng nghĩa các đối số cùng lớp runtime.
- **Type erasure** không làm mất giá trị của generic: trình biên dịch vẫn kiểm tra quan hệ kiểu, giúp API Java hiện đại rõ ràng và an toàn hơn.

Khi viết phương thức mới, hãy bắt đầu từ **hợp đồng kiểu thực sự cần bảo đảm cho người gọi**. Nếu hợp đồng có quan hệ kiểu, thể hiện bằng generic; nếu chỉ cần nhận một đối tượng bất kỳ, `Object` thường chính xác và dễ hiểu.
