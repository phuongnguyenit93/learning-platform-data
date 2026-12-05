# Quan hệ giữa kiểu đầu vào và kiểu trả về của phương thức generic

Trong Java, **phương thức generic** (*generic method*) có thể khai báo một hoặc nhiều **tham số kiểu** để biểu diễn mối liên hệ giữa dữ liệu được truyền vào và giá trị trả về. Đây là một trong những giá trị quan trọng nhất của generics từ Java 5 đến Java hiện đại: trình biên dịch kiểm tra sự nhất quán của các kiểu ngay tại nơi gọi phương thức, giúp tránh ép kiểu thủ công và giảm lỗi chỉ phát hiện khi chạy.

Ví dụ, `String` được truyền vào một phương thức `identity` có thể dẫn đến kết quả được nhận dưới kiểu `String`; `Map<String, Integer>` được truyền vào phương thức tra cứu có thể dẫn đến kết quả kiểu `Integer`. Quan hệ này xuất phát từ **chữ ký phương thức**, không phải do phương thức tự động chuyển đổi kiểu của đối tượng.

## 1. Đọc quan hệ kiểu trong chữ ký phương thức

Một phương thức generic khai báo các tham số kiểu trong cặp dấu `<...>` **trước kiểu trả về**:

```java
public static <T> T identity(T value) {
    return value;
}
```

Trong chữ ký trên:

- `<T>` **khai báo** tham số kiểu của phương thức. `T` là một tên đại diện cho kiểu được xác định khi gọi.
- `T value` nói rằng đối số `value` có kiểu tương ứng với `T`.
- `T` đứng trước tên `identity` nói rằng kết quả có cùng kiểu `T` đã được xác định cho lời gọi đó.
- Từ khóa `static` chỉ xác định phương thức thuộc lớp. **Phương thức generic có thể là `static` hoặc phương thức của đối tượng**; đặc điểm generic nằm ở phần khai báo `<T>`.

Ví dụ gọi phương thức (giả sử `identity` nằm trong lớp `GenericMethods`):

```java
String name = GenericMethods.identity("An");
Integer count = GenericMethods.identity(Integer.valueOf(12));

// Lỗi biên dịch: kết quả của identity(12) không phù hợp với String.
// String wrong = GenericMethods.identity(12);
```

Trình biên dịch **suy luận đối số kiểu** (*type inference*) từ thông tin của lời gọi. Trong lần gọi đầu, `T` được xác định phù hợp với `String`; lần gọi sau, `T` phù hợp với `Integer`. Một phương thức duy nhất có thể phục vụ nhiều kiểu tham chiếu mà vẫn giữ kiểm tra kiểu tĩnh.

**Chú ý:** `T` mô tả mối quan hệ **kiểu**, không bảo đảm phương thức luôn trả lại đúng đối tượng đầu vào. Chỉ riêng phần thân `return value;` của `identity` mới bảo đảm kết quả là chính tham chiếu được truyền vào.

## 2. Các dạng quan hệ đầu vào – đầu ra thường gặp

| Chữ ký | Quan hệ được mô tả | Khi nào hữu ích |
| --- | --- | --- |
| `<T> T identity(T value)` | Đầu vào kiểu `T`, đầu ra kiểu `T` | Giữ nguyên kiểu khi đi qua một thao tác |
| `<T> List<T> singleton(T value)` | Một `T` trở thành tập hợp chứa `T` | Đóng gói giá trị vào cấu trúc generic |
| `<T> T first(List<T> values)` | Danh sách phần tử `T` trả về một `T` | Lấy phần tử mà không cần ép kiểu |
| `<K, V> V find(Map<K, V> map, K key)` | Kiểu khóa `K` và kiểu giá trị `V` gắn với kiểu của `Map` | Truy xuất dữ liệu có kiểu |
| `<I, O> O map(I input, Converter<I, O> converter)` | Kiểu vào `I`, kiểu ra `O` được nối bởi bộ chuyển đổi | Biến đổi dữ liệu giữa hai kiểu |

Các tên `T` (*type*), `K` (*key*), `V` (*value*), `I` (*input*) và `O` (*output*) chỉ là quy ước. Có thể đặt tên khác, nhưng phải dùng nhất quán trong các vị trí liên quan.

### 2.1. Từ một giá trị sang tập hợp của cùng kiểu

```java
import java.util.Collections;
import java.util.List;

public final class CollectionHelpers {
    private CollectionHelpers() {
    }

    public static <T> List<T> singleton(T value) {
        return Collections.singletonList(value);
    }
}
```

```java
List<String> names = CollectionHelpers.singleton("An");
String firstName = names.get(0);

List<Integer> ids = CollectionHelpers.singleton(42);
Integer firstId = ids.get(0);
```

Trong `<T> List<T> singleton(T value)`, tham số `T` xuất hiện **bên trong** `List<T>` ở kiểu trả về. Điều này ràng buộc kiểu phần tử của danh sách với kiểu của `value`. `Collections.singletonList` tạo danh sách một phần tử không cho phép thêm hoặc bớt phần tử; đó là đặc điểm của API được chọn, không phải quy tắc chung của generics.

### 2.2. Từ tập hợp kiểu `T` về một phần tử `T`

```java
import java.util.List;
import java.util.NoSuchElementException;

public final class ListHelpers {
    private ListHelpers() {
    }

    public static <T> T first(List<T> values) {
        if (values.isEmpty()) {
            throw new NoSuchElementException("Danh sach rong");
        }
        return values.get(0);
    }
}
```

```java
import java.util.Arrays;

String title = ListHelpers.first(Arrays.asList("Java", "Generics"));
Integer quantity = ListHelpers.first(Arrays.asList(10, 20, 30));
```

`List<String>` cung cấp phần tử kiểu `String`, do đó kết quả của `first` có thể nhận bằng biến `String`. Tương tự, `List<Integer>` trả về `Integer`. Việc xử lý danh sách rỗng là **hành vi riêng của phương thức**, không được suy ra từ `T`: ở đây phương thức chủ động ném `NoSuchElementException` khi không có phần tử.

## 3. Nhiều tham số kiểu: từ `Map<K, V>` suy ra kiểu kết quả `V`

Một phương thức có thể sử dụng nhiều tham số kiểu để thể hiện các vai trò khác nhau:

```java
import java.util.Map;

public final class MapHelpers {
    private MapHelpers() {
    }

    public static <K, V> V find(Map<K, V> map, K key) {
        return map.get(key);
    }
}
```

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> inventory = new HashMap<String, Integer>();
inventory.put("BOOK-001", 25);

Integer available = MapHelpers.find(inventory, "BOOK-001");

Map<Long, String> users = new HashMap<Long, String>();
users.put(1001L, "An");

String displayName = MapHelpers.find(users, 1001L);
```

Ở lời gọi đầu, `Map<String, Integer>` ràng buộc `K` với `String`, `V` với `Integer`; vì thế kết quả là `Integer`. Ở lời gọi sau, `K` là `Long` còn `V` là `String`. Nếu một kiểu dữ liệu trong `Map` thay đổi, chữ ký phương thức vẫn bảo đảm kiểu kết quả đi cùng kiểu giá trị của bản đồ.

Lưu ý: `Map.get` có tham số khai báo là `Object` trong thư viện Java để hỗ trợ tra cứu linh hoạt, nhưng chữ ký `find` **chủ động yêu cầu `K key`** để thể hiện quan hệ kiểu khóa rõ hơn ở API này. Giá trị trả về vẫn có thể là `null` khi không tìm thấy khóa, hoặc khi khóa được ánh xạ đến `null`; generics không mặc nhiên bảo đảm giá trị khác `null`.

## 4. Đầu vào và đầu ra khác kiểu: phải có quy tắc chuyển đổi

Không phải lúc nào đầu vào và đầu ra cũng cùng một kiểu. Có thể biểu diễn quan hệ **đầu vào `I` → đầu ra `O`** bằng một interface generic làm bộ chuyển đổi:

```java
public interface Converter<I, O> {
    O convert(I input);
}
```

Sau đó viết phương thức nhận cả dữ liệu đầu vào và bộ chuyển đổi tương ứng:

```java
public final class ConversionHelpers {
    private ConversionHelpers() {
    }

    public static <I, O> O convert(I input, Converter<I, O> converter) {
        return converter.convert(input);
    }
}
```

Ví dụ Java 5, dùng anonymous class để chuyển chuỗi thành độ dài của chuỗi:

```java
Converter<String, Integer> lengthConverter =
        new Converter<String, Integer>() {
            public Integer convert(String input) {
                return input.length();
            }
        };

Integer length = ConversionHelpers.convert("Generics", lengthConverter);
// length == 8
```

Ở đây, `I` là `String`, `O` là `Integer`. **Hai tham số kiểu độc lập về tên**, nhưng `Converter<I, O>` cung cấp quy tắc và ràng buộc giúp trình biên dịch nối chúng với nhau. Java không tự chuyển `String` thành `Integer` chỉ vì phương thức có `<I, O>`. Công việc chuyển đổi phải được thực hiện bởi `convert` của `Converter`.

Với Java 8 trở lên, interface chuẩn `java.util.function.Function<T, R>` và biểu thức lambda giúp viết cùng ý tưởng ngắn gọn hơn:

```java
import java.util.function.Function;

public static <I, O> O convertModern(
        I input, Function<? super I, ? extends O> converter) {
    return converter.apply(input);
}

Integer length = convertModern("Generics", text -> text.length());
```

Đoạn này là **cú pháp Java 8+**, không biên dịch trên Java 5. `Function` và lambda vẫn là cách phổ biến trong Java hiện đại; ý tưởng về quan hệ giữa kiểu đầu vào và đầu ra được giữ nguyên.

## 5. Giữ kiểu trả về chính xác bằng ràng buộc `extends`

Nếu phương thức cần gọi một hành vi mà không phải kiểu nào cũng có, ta thêm **cận trên** (*upper bound*) cho tham số kiểu. Ví dụ tìm giá trị lớn hơn theo `Comparable`:

```java
public final class CompareHelpers {
    private CompareHelpers() {
    }

    public static <T extends Comparable<? super T>> T max(T a, T b) {
        return a.compareTo(b) >= 0 ? a : b;
    }
}
```

```java
String later = CompareHelpers.max("apple", "banana"); // "banana"
Integer bigger = CompareHelpers.max(10, 20);            // 20
```

Chữ ký trên đồng thời đưa ra hai thông tin:

1. Kiểu `T` phải hỗ trợ so sánh thông qua `Comparable<? super T>`, để thân phương thức có thể gọi `compareTo` an toàn.
2. Kết quả vẫn là `T`, nên người gọi nhận được `String`, `Integer` hoặc kiểu cụ thể phù hợp đã dùng, thay vì chỉ nhận `Object` hay `Comparable`.

Phần `? super T` cho phép kiểu `T` triển khai `Comparable` với chính `T` **hoặc một kiểu cha của `T`**, giúp ràng buộc linh hoạt hơn `Comparable<T>` trong những hệ phân cấp kiểu phù hợp.

Ví dụ không dùng generic như `Object max(Object a, Object b)` sẽ làm mất thông tin kiểu ở kết quả và không cho phép gọi `compareTo` trực tiếp mà không kiểm tra/ép kiểu. Ràng buộc generic làm rõ cả khả năng cần thiết và quan hệ đầu ra trong API.

**Không nên suy diễn:** `<T> T pick(T a, T b)` không buộc `a` và `b` phải là cùng một **lớp runtime**. Trình biên dịch có thể suy luận một kiểu cha chung thích hợp cho nhiều đối số. `T` là ràng buộc tại thời điểm biên dịch, không phải phép so sánh `getClass()`.

## 6. Khi nào dùng `T`, khi nào dùng wildcard `?`

Một nguyên tắc thiết kế quan trọng là **dùng tham số kiểu có tên khi cần diễn đạt mối liên hệ giữa nhiều vị trí trong chữ ký**. Nếu chỉ cần nhận dữ liệu và không cần giữ lại kiểu phần tử cụ thể ở đầu ra, wildcard có thể phù hợp hơn.

Ví dụ với danh sách các số:

```java
import java.util.List;

public static Number firstAsNumber(List<? extends Number> values) {
    return values.get(0);
}

public static <T extends Number> T firstPreservingType(List<T> values) {
    return values.get(0);
}
```

```java
import java.util.Arrays;

Number n = firstAsNumber(Arrays.asList(10, 20));
Integer exact = firstPreservingType(Arrays.asList(10, 20));
```

Ở `firstAsNumber`, API chỉ cam kết trả về `Number`; thông tin `Integer` cụ thể không được diễn đạt bằng kiểu trả về. Ở `firstPreservingType`, `T` xuất hiện cả trong `List<T>` và kiểu trả về nên mối liên hệ này vẫn được duy trì.

Wildcard cũng có thể kết hợp với `T` để nối các **nguồn dữ liệu** và **nơi nhận dữ liệu**, ví dụ phương thức thêm tất cả phần tử từ danh sách nguồn vào danh sách đích:

```java
import java.util.List;

public static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T item : source) {
        destination.add(item);
    }
}
```

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(1, 2, 3);
List<Number> output = new ArrayList<Number>();
appendAll(numbers, output); // output chứa 1, 2, 3
```

- `? extends T`: nguồn cung cấp phần tử có thể đọc như `T`.
- `? super T`: đích chấp nhận giá trị kiểu `T` để thêm vào.

Mẫu này thường được nhớ bằng quy tắc **PECS** (*Producer Extends, Consumer Super*). Tuy `appendAll` trả về `void`, nó vẫn là phương thức generic hữu ích vì ràng buộc **kiểu giữa hai tham số đầu vào**. Điều đó cho thấy việc dùng generics không giới hạn ở việc trả về `T`.

## 7. Những bẫy thường gặp khi suy luận kiểu trả về

### 7.1. Khai báo `<T>` không có nghĩa là tự chuyển đổi được kiểu

Nếu một phương thức nhận `Object` nhưng tuyên bố trả về `<T> T`, người gọi sẽ khó biết từ đâu có bảo đảm rằng dữ liệu thực sự là `T`. Ép kiểu không kiểm tra có thể dẫn đến `ClassCastException` khi chạy. Khi API cần chuyển đổi, hãy nhận bộ chuyển đổi có kiểu như `Converter<I, O>`; khi cần **kiểm tra ép kiểu runtime**, có thể nhận `Class<T>`:

```java
public static <T> T checkedCast(Object value, Class<T> expectedType) {
    return expectedType.cast(value);
}

Object raw = "Java";
String text = checkedCast(raw, String.class);
```

`Class<T>.cast` kiểm tra kiểu đối tượng tại thời điểm chạy và ném `ClassCastException` nếu không phù hợp (giá trị `null` được phép). Đối số `Class<T>` là thông tin kiểu runtime mà phương thức dùng để kiểm tra; bản thân tham số kiểu `T` không cung cấp đối tượng `Class<T>` tự động.

### 7.2. `null`, tập hợp rỗng và ngoại lệ không được generics giải quyết

Kiểu trả về `T` chỉ bảo đảm kết quả **tương thích kiểu**; nó không bảo đảm giá trị khác `null`, có phần tử hoặc phép biến đổi thành công. Một phương thức tra cứu `<K, V> V find(...)` có thể trả về `null` khi thiếu khóa. Với Java 8+, `Optional<T>` là một công cụ có thể dùng để biểu đạt sự vắng mặt của kết quả khi thiết kế API mới, nhưng vẫn cần chọn hợp đồng xử lý dữ liệu cụ thể.

### 7.3. `T` không thể là kiểu nguyên thủy

Đối số kiểu phải là kiểu tham chiếu: dùng `Integer`, `Long`, `Double` thay vì `int`, `long`, `double`. Java 5 hỗ trợ *autoboxing/unboxing*, nên `max(10, 20)` có thể suy luận kiểu bao `Integer`, nhưng không tạo ra phiên bản generic `<int>`.

### 7.4. Kiểu generic không tạo thành các lớp runtime khác nhau

Java triển khai generics bằng **type erasure**. Vì vậy, không thể kiểm tra `value instanceof T`, tạo `new T()` hay dùng `T.class` trong thân phương thức. Kiểu generic được kiểm tra chủ yếu ở thời điểm biên dịch; nếu cần kiểm tra lớp của một đối tượng trong runtime, truyền `Class<T>` hoặc dùng một cơ chế kiểm tra phù hợp khác.

### 7.5. Không mặc định phép suy luận nào cũng cho đúng kiểu mong muốn

Suy luận kiểu dựa trên các ràng buộc từ đối số, kiểu tham số, vị trí dùng kết quả và quy tắc của phiên bản Java. Với trường hợp phức tạp, có thể **chỉ định đối số kiểu tường minh** trước tên phương thức:

```java
String text = GenericMethods.<String>identity("Java");
List<String> empty = java.util.Collections.<String>emptyList();
```

Cú pháp chỉ định tham số kiểu tường minh đã có từ Java 5 và vẫn hợp lệ hiện nay. Java 8 cải thiện suy luận kiểu, đặc biệt với ngữ cảnh gọi hàm và lambda. Vì vậy, cần phân biệt **mô hình quan hệ kiểu** được giới thiệu ở Java 5 với **khả năng suy luận cú pháp** được cải thiện ở các phiên bản sau.

## 8. Ví dụ Java 5 hoàn chỉnh: kiểm tra quan hệ kiểu khi biên dịch

Đoạn mã sau có thể đặt trong file `GenericMethodRelations.java`. Nó minh họa ba quan hệ: `T → T`, `(Map<K, V>, K) → V` và `(I, Converter<I, O>) → O` mà không cần cú pháp chỉ có từ Java 7 hoặc Java 8.

```java
import java.util.HashMap;
import java.util.Map;

public class GenericMethodRelations {
    public interface Converter<I, O> {
        O convert(I input);
    }

    public static <T> T identity(T value) {
        return value;
    }

    public static <K, V> V find(Map<K, V> values, K key) {
        return values.get(key);
    }

    public static <I, O> O convert(I input, Converter<I, O> converter) {
        return converter.convert(input);
    }

    public static void main(String[] args) {
        String label = identity("Java 5");

        Map<String, Integer> inventory = new HashMap<String, Integer>();
        inventory.put("A01", 15);
        Integer quantity = find(inventory, "A01");

        Converter<String, Integer> countCharacters =
                new Converter<String, Integer>() {
                    public Integer convert(String input) {
                        return input.length();
                    }
                };
        Integer length = convert(label, countCharacters);

        System.out.println(label);    // Java 5
        System.out.println(quantity); // 15
        System.out.println(length);   // 6

        // Lỗi biên dịch nếu bỏ dấu //:
        // String invalid = identity(99);
        // Integer invalidLength = convert(10, countCharacters);
    }
}
```

Những dòng bị chú thích ở cuối minh họa tác dụng của quan hệ kiểu: `identity(99)` không trả về `String`, còn `countCharacters` nhận `String` chứ không nhận `Integer`. Cả hai trường hợp đều được trình biên dịch phát hiện trước khi chạy.

## 9. Cách chọn chữ ký generic khi thiết kế API

1. **Xác định quan hệ cần bảo toàn:** nếu đầu vào và đầu ra cùng vai trò kiểu, dùng chung `T`; nếu biến đổi sang kiểu khác, khai báo các vai trò riêng `I`, `O` và cung cấp quy tắc chuyển đổi.
2. **Cho tham số kiểu xuất hiện ở các vị trí liên quan:** `<T> T first(List<T>)` nói nhiều hơn `<T> T first(List<?>)` vì chữ ký đầu tiên thể hiện nguồn gốc của kiểu trả về.
3. **Thêm cận kiểu khi phương thức cần hành vi cụ thể:** `<T extends Comparable<? super T>>` cho phép gọi `compareTo` đồng thời giữ kiểu `T` trong kết quả.
4. **Ưu tiên wildcard khi không cần cố định kiểu chính xác:** `List<? extends Number>` diễn tả nguồn phần tử số; `List<? super T>` diễn tả nơi nhận `T`.
5. **Tách kiểm tra kiểu và xử lý nghiệp vụ:** generics giúp kiểm tra tương thích kiểu ở thời điểm biên dịch; việc tìm thấy dữ liệu, xử lý `null` và lựa chọn phép chuyển đổi vẫn phải được định nghĩa riêng.

**Bài tập thực hành:** Viết phương thức `<T> T last(List<T> values)` trả về phần tử cuối và ném `NoSuchElementException` nếu danh sách rỗng. Tiếp theo viết `<K, V> V getOrDefault(Map<K, V> map, K key, V fallback)`; xác định rõ hợp đồng khi khóa có mặt nhưng giá trị là `null`. Cuối cùng, viết `<I, O> List<O> transformAll(List<I> inputs, Converter<I, O> converter)` để chuyển một danh sách đầu vào thành danh sách đầu ra. Với mỗi phương thức, giải thích **vị trí nào của chữ ký ràng buộc kiểu đầu ra với đầu vào**, sau đó thử các lời gọi đúng và sai kiểu để quan sát lỗi biên dịch.
