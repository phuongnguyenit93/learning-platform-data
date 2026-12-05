# Truyền `Class<T>` để kiểm tra kiểu lúc chạy

> **Chương:** Thiết kế API generic  
> **Phạm vi:** Dùng đối tượng `Class<T>` làm *type token* để kiểm tra kiểu của đối tượng ở runtime và trả kết quả có kiểu an toàn. Đây là một kỹ thuật xuất phát từ hệ thống generics của Java 5 và vẫn rất thiết thực trong Java hiện đại.

Một phương thức generic như `<T> T get(String key)` trông có vẻ biết kiểu `T` mà người gọi mong muốn. Tuy nhiên, **type erasure** khiến phương thức không thể tự kiểm tra `T` tùy ý tại runtime. Khi đọc dữ liệu từ `Map<String, Object>`, một kho chứa đối tượng hoặc API reflection, chúng ta thường cần **truyền thêm `Class<T>`** để cung cấp thông tin kiểu có thể kiểm tra lúc chạy.

Ví dụ về API đích:

```java
String name = readRequired(properties, "name", String.class);
Integer retries = readRequired(properties, "retries", Integer.class);
```

Ở đây, `String.class` và `Integer.class` vừa giúp trình biên dịch suy luận `T`, vừa cho phương thức biết lớp nào phải được kiểm tra khi chạy. Bài tập trung vào thiết kế API dùng được trên JDK hiện đại; không yêu cầu chạy một JDK đời cũ và không khuyến khích các API reflection đã lỗi thời.

## 1. Kết quả học tập

Sau bài này, bạn sẽ có thể:

1. Phân biệt `T` (tham số kiểu dùng khi biên dịch) với `Class<T>` (đối tượng mô tả một lớp/kiểu có thể kiểm tra ở runtime).
2. Sử dụng đúng `Class.isInstance(Object)`, `Class.cast(Object)` và `Class.isAssignableFrom(Class<?>)`.
3. Viết phương thức generic `<T> T readRequired(..., Class<T> type)` có kiểm tra kiểu rõ ràng.
4. Thiết kế kho lưu giá trị theo khóa kiểu `Map<Class<?>, Object>` mà vẫn giữ an toàn kiểu tại ranh giới API.
5. Dùng `Class<? extends T>` và `asSubclass(...)` khi xử lý các lớp triển khai interface hoặc kế thừa một lớp cha.
6. Nhận diện giới hạn: `Class<T>` chỉ mô tả **kiểu có thể tái hiện ở runtime**; nó không kiểm tra đầy đủ `List<String>`, `Map<String, Integer>` hay các kiểu tham số hóa khác.

## 2. Tại sao phương thức `<T> T` chưa đủ để kiểm tra kiểu?

Xét một phương thức chỉ thực hiện cast generic:

```java
@SuppressWarnings("unchecked")
static <T> T uncheckedRead(Object value) {
    return (T) value;
}
```

Nếu `T` không có bound, erasure của `T` là `Object`. Phép `(T) value` ở trên không tạo ra một kiểm tra runtime độc lập rằng giá trị là `String`, `Integer` hay bất kỳ lớp nào người gọi tự suy luận:

```java
Object raw = Integer.valueOf(42);

// Kiểu T có thể được suy luận là String.
// Phép cast String cần thiết thường được chèn ở nơi nhận kết quả.
// String text = uncheckedRead(raw); // ClassCastException khi chạy
```

Vấn đề là phương thức không có thông tin runtime xác định `T` phải là gì. **Truyền `Class<T>`** giúp bổ sung thông tin đó:

```java
static <T> T checkedRead(Object value, Class<T> expectedType) {
    return expectedType.cast(value);
}

String text = checkedRead("Java", String.class);
Integer number = checkedRead(42, Integer.class);
// String wrong = checkedRead(42, String.class); // ClassCastException trong checkedRead
```

Ở mã nguồn, `Class<T>` có mối liên hệ kiểu với kết quả `T`. Ở runtime, `expectedType` vẫn là một đối tượng `Class` thực sự đại diện cho lớp cụ thể, chẳng hạn `java.lang.String`. Vì vậy `Class.cast` có thể thực hiện một kiểm tra có ý nghĩa trước khi trả kết quả.

**Lưu ý:** `Class.cast(null)` trả về `null`. Nếu API yêu cầu một giá trị thật sự tồn tại, cần bổ sung chính sách xử lý `null`; chỉ gọi `cast` chưa đủ.

## 3. `Class<T>` là gì?

`java.lang.Class<T>` là lớp chuẩn biểu diễn một lớp, interface, enum, annotation, kiểu mảng hoặc kiểu nguyên thủy/void tại runtime. Một *class literal* như `String.class` cho bạn đối tượng `Class<String>` tương ứng.

```java
Class<String> textType = String.class;
Class<Integer> integerType = Integer.class;
Class<Number> numberType = Number.class;
Class<String[]> stringArrayType = String[].class;

System.out.println(textType.getName()); // java.lang.String
System.out.println(integerType == Integer.class); // true
```

Ở đây, đối số kiểu `String` trong `Class<String>` cho trình biên dịch thông tin rằng token này đại diện cho `String`. Bản thân token có giá trị cụ thể ở runtime; đây là điều còn thiếu nếu chỉ có type variable `T`.

### So sánh ba kiểu khai báo thông dụng

| Khai báo | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| `Class<T>` | Token cho đúng kiểu tham số `T` | Generic method nhận một loại kết quả: `<T> T read(Class<T>)` |
| `Class<?>` | Token của một kiểu nào đó chưa biết | Duyệt các lớp, nhận kiểu tải động, chưa có ràng buộc |
| `Class<? extends Number>` | Token cho `Number` hoặc lớp con của `Number` | Xử lý những lớp thuộc cùng một hệ phân cấp |
| `Class<? super Integer>` | Token cho `Integer` hoặc lớp cha của nó | Các API cần tham chiếu kiểu cha hợp lệ, thường ít gặp hơn |

Ví dụ:

```java
Class<? extends Number> numericType = Integer.class; // Hợp lệ
// Class<Number> exactType = Integer.class;           // Không biên dịch
Class<?> unknownType = String.class;
```

Đối số kiểu của `Class<T>` có tính **invariant**: dù `Integer` kế thừa `Number`, `Class<Integer>` không phải subtype của `Class<Number>`. Wildcard `? extends Number` diễn tả mong muốn cho phép các token của lớp con.

### Kiểu nguyên thủy và kiểu bao

`int.class` là `Class` đại diện cho kiểu nguyên thủy `int`, còn `Integer.class` đại diện cho lớp bao `Integer`. Chúng không phải cùng một token:

```java
System.out.println(int.class == Integer.TYPE); // true
System.out.println(Integer.class.isInstance(7)); // true: 7 được boxing thành Integer
System.out.println(int.class.isInstance(7));     // false
```

`isInstance` kiểm tra đối tượng; không thể có một đối tượng mà chính lớp runtime của nó là kiểu nguyên thủy `int`. Khi làm API generic `Class<T>`, hãy dùng `Integer.class`, `Long.class`... để biểu thị giá trị được đóng hộp, không dùng primitive token để kiểm tra một đối tượng wrapper.

## 4. Ba thao tác kiểm tra kiểu cần phân biệt

### 4.1. `isInstance(Object)`: giá trị có thuộc kiểu này không?

```java
System.out.println(String.class.isInstance("hello"));       // true
System.out.println(Number.class.isInstance(Integer.valueOf(3))); // true
System.out.println(String.class.isInstance(3));            // false
System.out.println(String.class.isInstance(null));         // false
```

`Class.isInstance` tương ứng về ý nghĩa với kiểm tra `instanceof` dùng lớp đã biết. Điểm khác là lớp cần kiểm tra được truyền như **dữ liệu**:

```java
static boolean accepts(Class<?> token, Object value) {
    return token.isInstance(value);
}
```

Bạn có thể truyền `String.class`, `Number.class` hoặc token nhận từ nơi khác. Điều này hữu ích trong generic utility, hệ thống plugin và các API mapping dữ liệu.

### 4.2. `cast(Object)`: kiểm tra và trả về đúng kiểu `T`

```java
String name = String.class.cast("An");
Number amount = Number.class.cast(Integer.valueOf(9));

// String.class.cast(9); // ClassCastException
System.out.println(String.class.cast(null) == null); // true
```

Với `Class<T>`, chữ ký `T cast(Object obj)` cho phép kết quả tiếp tục có kiểu `T` trong mã nguồn. Nếu giá trị không phải instance phù hợp, phương thức ném `ClassCastException`. Nếu giá trị là `null`, phương thức trả về `null` mà không ném lỗi.

Thường nên dùng:

- `isInstance` trước khi cast nếu dữ liệu không khớp kiểu là **một khả năng bình thường** của nghiệp vụ.
- `cast` trực tiếp nếu giá trị **phải** đúng kiểu theo hợp đồng, và việc không khớp là lỗi cần báo.

### 4.3. `isAssignableFrom(Class<?>)`: so sánh hai kiểu

```java
System.out.println(Number.class.isAssignableFrom(Integer.class)); // true
System.out.println(Integer.class.isAssignableFrom(Number.class)); // false
System.out.println(CharSequence.class.isAssignableFrom(String.class)); // true
```

Biểu thức `A.class.isAssignableFrom(B.class)` hỏi: *giá trị của kiểu B có thể gán cho biến kiểu A bằng chuyển đổi tham chiếu phù hợp hay không?* Nhìn chiều so sánh từ **kiểu đích A** sang **kiểu nguồn B**.

| Câu hỏi | API | Đầu vào |
| --- | --- | --- |
| Đối tượng `value` có thuộc kiểu được truyền không? | `type.isInstance(value)` | Đối tượng |
| Kiểm tra và trả đối tượng dưới kiểu `T`? | `type.cast(value)` | Đối tượng |
| Lớp `candidate` có phải subtype/phù hợp với `base`? | `base.isAssignableFrom(candidate)` | Hai token `Class` |

`isAssignableFrom` không kiểm tra dữ liệu của một instance cụ thể và không thay thế cho `Class.cast`.

## 5. Viết generic API nhận `Class<T>` để đọc dữ liệu an toàn

Đây là ví dụ tự chứa có thể lưu thành `TypedPropertiesDemo.java`. Giả sử ứng dụng nhận thuộc tính với giá trị là `Object` do dữ liệu đầu vào có nhiều loại:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class TypedPropertiesDemo {
    static <T> T readRequired(
            Map<String, ?> source, String key, Class<T> expectedType) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(expectedType, "expectedType");

        Object value = source.get(key);
        if (value == null) {
            throw new IllegalArgumentException(
                    "Missing or null property: " + key);
        }

        if (!expectedType.isInstance(value)) {
            throw new IllegalArgumentException(
                    "Property " + key + " must be " + expectedType.getTypeName()
                    + ", actual: " + value.getClass().getTypeName());
        }
        return expectedType.cast(value);
    }

    public static void main(String[] args) {
        Map<String, Object> properties = new HashMap<>();
        properties.put("username", "Lan");
        properties.put("maxRetries", 3);

        String username =
                readRequired(properties, "username", String.class);
        Integer maxRetries =
                readRequired(properties, "maxRetries", Integer.class);

        System.out.println(username);   // Lan
        System.out.println(maxRetries); // 3

        // readRequired(properties, "maxRetries", String.class);
        // Nếu mở chú thích: IllegalArgumentException mô tả kiểu không khớp.
    }
}
```

**Điểm thiết kế đáng học:**

1. `<T>` trước kiểu trả về là tham số kiểu của **phương thức**, không phải của `Map`.
2. `Class<T> expectedType` ràng buộc kiểu trả về với token. Lời gọi `readRequired(..., String.class)` có kết quả kiểu `String` ngay tại compile time.
3. `Map<String, ?>` cho phép hàm đọc bất kỳ map có khóa `String` mà không cần quyền thêm giá trị vào map.
4. `isInstance` kiểm tra runtime, sau đó `cast` trả về giá trị với kiểu `T`; mã không cần unchecked cast.
5. Hợp đồng của ví dụ quy định **khóa thiếu hoặc giá trị null là lỗi**. Với `HashMap`, muốn phân biệt hai trường hợp này có thể dùng thêm `containsKey`.

### Điều gì xảy ra nếu giá trị là `Long` còn API yêu cầu `Integer`?

```java
Map<String, Object> properties = new HashMap<>();
properties.put("attempts", Long.valueOf(5));

// readRequired(properties, "attempts", Integer.class);
// Lỗi kiểu lúc chạy: Long không phải instance của Integer.
```

`Class.cast` **không** tự chuyển đổi `Long` thành `Integer` hay parse chuỗi thành số. Đây là **kiểm tra kiểu**, không phải trình chuyển đổi dữ liệu. Muốn chuyển đổi kiểu, hãy định nghĩa riêng quy tắc nghiệp vụ và xác thực miền giá trị.

## 6. Tạo một API lọc danh sách theo lớp runtime

Truyền `Class<T>` cũng giúp xây dựng hàm trả `List<T>` từ các đối tượng thuộc nhiều kiểu khác nhau:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.Objects;

public class FilterByClassDemo {
    static <T> List<T> filterByClass(
            Collection<?> source, Class<T> expectedType) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(expectedType, "expectedType");

        List<T> result = new ArrayList<>();
        for (Object value : source) {
            if (expectedType.isInstance(value)) {
                result.add(expectedType.cast(value));
            }
        }
        return result;
    }

    public static void main(String[] args) {
        List<Object> mixed = Arrays.asList(
                "Java", 10, 2.5, "Generics", null);

        List<String> texts = filterByClass(mixed, String.class);
        List<Number> numbers = filterByClass(mixed, Number.class);

        System.out.println(texts);   // [Java, Generics]
        System.out.println(numbers); // [10, 2.5]
    }
}
```

Ở đây, `Number.class` nhận được cả `Integer` và `Double` vì cả hai là lớp con của `Number`. Giá trị `null` bị bỏ qua vì `isInstance(null)` trả về `false`. Đây là lựa chọn có chủ đích của hàm lọc; một hàm yêu cầu mọi phần tử đều hợp lệ phải báo lỗi khi có phần tử sai kiểu.

Không thể chỉ dùng một phép cast unchecked từ `List<?>` sang `List<String>` để có bảo đảm tương đương. Việc tạo danh sách mới và kiểm tra **từng phần tử** giúp dữ liệu đầu ra tuân thủ hợp đồng kiểu tại thời điểm tạo.

## 7. Registry định kiểu: `Map<Class<?>, Object>`

Một ứng dụng đôi khi cần giữ nhiều đối tượng thuộc các lớp khác nhau và cho phép truy xuất bằng lớp tương ứng, ví dụ một context chứa cấu hình hoặc thành phần dịch vụ. `Class<T>` có thể đóng vai trò **khóa định kiểu** (*typesafe heterogeneous container*).

Ví dụ độc lập trong `TypedRegistryDemo.java`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class TypedRegistryDemo {
    static final class TypedRegistry {
        private final Map<Class<?>, Object> values = new HashMap<>();

        public <T> void put(Class<T> type, T value) {
            Objects.requireNonNull(type, "type");
            Objects.requireNonNull(value, "value");
            values.put(type, type.cast(value));
        }

        public <T> Optional<T> find(Class<T> type) {
            Objects.requireNonNull(type, "type");
            Object value = values.get(type);
            return Optional.ofNullable(type.cast(value));
        }
    }

    public static void main(String[] args) {
        TypedRegistry registry = new TypedRegistry();
        registry.put(String.class, "learning-platform");
        registry.put(Integer.class, 5);

        String service = registry.find(String.class).orElse("unknown");
        Integer version = registry.find(Integer.class).orElse(0);

        System.out.println(service); // learning-platform
        System.out.println(version); // 5
    }
}
```

**Vì sao cấu trúc này vẫn an toàn kiểu?**

- Map bên trong phải là `Map<Class<?>, Object>` vì các khóa có thể đại diện cho nhiều kiểu khác nhau, và giá trị cũng thuộc nhiều lớp khác nhau.
- Mọi thao tác ghi được đi qua `put(Class<T>, T)`. Ví dụ `put(String.class, 123)` không phù hợp với ràng buộc kiểu cần thiết và bị trình biên dịch từ chối trong mã dùng generics đúng cách.
- `type.cast(value)` tại biên ghi và đọc bảo vệ thêm khi dữ liệu tới từ nơi đã mất an toàn kiểu; map được giữ `private` nên người dùng không thể sửa trực tiếp.
- `find(String.class)` có kiểu `Optional<String>`; không cần cast ở mã gọi.

`Optional` xuất hiện trong Java 8, thích hợp làm kiểu trả về khi khóa có thể không có. Nếu API phải phân biệt “không có giá trị” và “có giá trị null”, thiết kế cần thêm quy ước riêng; ví dụ này **không cho ghi null** nên `Optional.empty()` đồng nghĩa chưa đăng ký lớp đó.

**Giới hạn của ví dụ:** mỗi lớp chỉ có **một** giá trị vì khóa map là `Class<?>`. Nếu cần nhiều dịch vụ cùng lớp, hãy tạo một kiểu khóa có thêm định danh rõ ràng. Việc lưu chung vào registry không tự biến các đối tượng có trạng thái thành thread-safe; nếu nhiều luồng truy cập đồng thời và có ghi, cần thiết kế đồng bộ hoặc collection đồng thời phù hợp.

## 8. `Class<? extends T>` và `asSubclass` trong hệ thống plugin

Khi một API nhận một lớp triển khai interface, ta thường muốn cho phép các lớp con của kiểu cơ sở:

```java
interface Formatter {
    String format(String input);
}

static void register(Class<? extends Formatter> implementation) {
    // Chỉ chấp nhận Formatter hoặc một lớp triển khai Formatter.
}
```

`Class<? extends Formatter>` cho phép `UppercaseFormatter.class`, nhưng **không tự chứng minh** lớp có constructor phù hợp để khởi tạo hay đang thỏa mọi ràng buộc nghiệp vụ. Khi nhận tên lớp được tải động, ta thường bắt đầu bằng `Class<?>`:

```java
Class<?> loaded = Class.forName(className);
Class<? extends Formatter> formatterType =
        loaded.asSubclass(Formatter.class);
```

`asSubclass(Formatter.class)` **kiểm tra tại runtime** rằng lớp `loaded` tương thích với `Formatter` rồi trả một token có kiểu `Class<? extends Formatter>`. Nếu không tương thích, nó ném `ClassCastException`.

### Ví dụ hoàn chỉnh: tạo implementation từ tên lớp

Tệp `PluginClassDemo.java`:

```java
import java.util.Locale;

public class PluginClassDemo {
    interface Formatter {
        String format(String input);
    }

    public static final class UppercaseFormatter implements Formatter {
        public UppercaseFormatter() {
        }

        @Override
        public String format(String input) {
            return input.toUpperCase(Locale.ROOT);
        }
    }

    static Formatter createFormatter(String className)
            throws ReflectiveOperationException {
        Class<?> loaded = Class.forName(className);
        Class<? extends Formatter> compatible =
                loaded.asSubclass(Formatter.class);

        return compatible.getDeclaredConstructor().newInstance();
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        String className = UppercaseFormatter.class.getName();
        Formatter formatter = createFormatter(className);
        System.out.println(formatter.format("java")); // JAVA
    }
}
```

Phần ví dụ sử dụng `getDeclaredConstructor().newInstance()`, một cách khởi tạo có kiểm soát rõ ràng hơn so với `Class.newInstance()` đã bị đánh dấu deprecated. Reflection có thể gây `ReflectiveOperationException`, ví dụ không tìm được lớp/constructor, constructor không truy cập được hoặc khi gọi constructor thất bại. `asSubclass` có thể ném `ClassCastException`, đây là unchecked exception nên không nằm trong `throws ReflectiveOperationException`.

Trong ứng dụng thực tế, không nên tự động nạp và khởi tạo **bất kỳ** tên lớp nào nhận từ đầu vào không đáng tin cậy. `asSubclass` xác nhận *quan hệ kiểu*, không xác thực nguồn gốc hoặc mức độ tin cậy của mã sẽ được khởi tạo; một danh sách implementation được cho phép và cơ chế quản lý plugin rõ ràng thường phù hợp hơn.

### Khi nào dùng `isAssignableFrom` thay vì `asSubclass`?

Nếu chỉ cần biết một lớp có tương thích với interface không:

```java
boolean supported = Formatter.class.isAssignableFrom(loaded);
```

Nếu cần **token đã thu hẹp kiểu** để tiếp tục gọi các API generic nhận `Class<? extends Formatter>`, dùng `loaded.asSubclass(Formatter.class)` tiện và rõ hơn. Hai cách có mục đích khác nhau: một trả kết quả boolean, một trả token đã được kiểm tra kiểu hoặc ném lỗi.

## 9. Giới hạn quan trọng: `Class<T>` không kiểm tra đầy đủ `List<String>`

Type erasure vẫn tồn tại ngay cả khi truyền `Class<T>`. `Class` mô tả những lớp hoặc kiểu **có biểu diễn runtime thích hợp**, không phải toàn bộ các đối số kiểu generic:

```java
Class<String> textType = String.class;       // Hợp lệ
Class<String[]> arrayType = String[].class; // Hợp lệ
Class<?> listType = java.util.List.class;    // Chỉ biết đây là List

// Không có cú pháp Java tương ứng:
// Class<List<String>> typedList = List<String>.class;
```

`List<String>.class` không tồn tại vì các đối số kiểu `String` không được tạo thành một lớp riêng tại runtime. `List.class` chỉ đại diện cho bản thân interface `List`:

```java
Object unknown = java.util.List.of(1, 2, 3);

System.out.println(java.util.List.class.isInstance(unknown)); // true
// Kết quả true không có nghĩa unknown là List<String>.
```

Điều đó có nghĩa:

- Có thể xác nhận một đối tượng thuộc `List`, `Set`, `Map` hoặc kiểu mảng cụ thể như `String[]`.
- **Không thể** chỉ truyền `List.class` rồi khẳng định an toàn kiểu rằng phần tử là `String` hoặc giá trị map là `Integer`.
- Một cast kiểu `(List<String>) unknown` có thể phát cảnh báo *unchecked*. Tại runtime, việc đối tượng thuộc `List` chưa xác minh toàn bộ phần tử.

### 9.1. Kiểm tra từng phần tử khi cần `List<T>`

Một API có thể nhận `Class<T>` của **phần tử** rồi kiểm tra lần lượt:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class TypedListCopyDemo {
    static <T> List<T> checkedCopy(Object source, Class<T> elementType) {
        Objects.requireNonNull(elementType, "elementType");

        if (!(source instanceof List<?>)) {
            throw new IllegalArgumentException("Expected List");
        }

        List<?> raw = (List<?>) source;
        List<T> result = new ArrayList<>(raw.size());
        for (Object element : raw) {
            if (!elementType.isInstance(element)) {
                throw new IllegalArgumentException(
                        "Invalid element: " + element);
            }
            result.add(elementType.cast(element));
        }
        return result;
    }

    public static void main(String[] args) {
        Object input = List.of("A", "B");
        List<String> names = checkedCopy(input, String.class);
        System.out.println(names); // [A, B]

        // checkedCopy(List.of("A", 10), String.class);
        // Lỗi khi gặp phần tử Integer.
    }
}
```

Ví dụ đặt ra hợp đồng **không chấp nhận null** vì `isInstance(null)` trả về `false`. Khi hàm trả danh sách mới đã kiểm tra từng phần tử, nó không bị thay đổi gián tiếp bởi việc người khác sửa collection nguồn sau đó. Tuy nhiên, bản thân các **đối tượng phần tử** vẫn là những tham chiếu gốc; nếu chúng có trạng thái có thể sửa, đây chưa phải bản sao sâu của từng đối tượng.

### 9.2. Các kiểu tham số hóa lồng nhau thì sao?

Với `Map<String, List<Integer>>`, cần kiểm tra nhiều tầng: đối tượng ngoài phải là `Map<?, ?>`, từng khóa phải là `String`, từng giá trị phải là `List<?>`, và mỗi phần tử trong list phải là `Integer`. Token `String.class` và `Integer.class` có thể hỗ trợ kiểm tra các thành phần, nhưng riêng `Map.class` không đủ.

Nếu hệ thống cần biểu diễn cấu trúc generic phức tạp như `List<Map<String, Integer>>` dưới dạng một đối tượng mô tả kiểu, có thể sử dụng mô hình dựa trên `java.lang.reflect.Type`, `ParameterizedType` hoặc type reference/token do thư viện cung cấp. **Chỉ giữ một `Type` không tự động làm JVM kiểm tra dữ liệu**; vẫn cần cơ chế chuyển đổi hoặc xác thực theo cấu trúc đó.

### 9.3. Reflection có thể đọc khai báo generic

```java
import java.lang.reflect.Type;
import java.util.List;

public class GenericMetadataDemo {
    static final class Holder {
        List<String> names;
    }

    public static void main(String[] args) throws NoSuchFieldException {
        Type declaredType =
                Holder.class.getDeclaredField("names").getGenericType();
        System.out.println(declaredType.getTypeName());
        // java.util.List<java.lang.String>
    }
}
```

Thông tin kiểu ở đây xuất phát từ **khai báo field**, có thể được lưu trong metadata của class file. Nó không có nghĩa một đối tượng `new ArrayList<String>()` mang theo một tham số kiểu `String` có thể kiểm tra trực tiếp bằng `List.class` lúc chạy.

## 10. Xử lý `null`, kiểu con và dữ liệu không tin cậy

Một API generic tốt cần mô tả rõ kết quả khi đầu vào là `null` hoặc thuộc một subclass.

| Tình huống | Hành vi có thể quan sát | Quyết định thiết kế |
| --- | --- | --- |
| `String.class.isInstance(null)` | `false` | Với hàm *filter*, thường bỏ qua null |
| `String.class.cast(null)` | Trả `null` | Với hàm *required*, phải kiểm tra và báo lỗi nếu null không hợp lệ |
| `Number.class.isInstance(Integer.valueOf(5))` | `true` | Cho phép subtype nếu hợp đồng cần nhận mọi `Number` |
| `Integer.class.isInstance(Long.valueOf(5))` | `false` | Không tự chuyển đổi kiểu số |
| `List.class.isInstance(List.of(1))` | `true` | Chỉ xác nhận bản thân cấu trúc là một `List` |
| `String[].class.isInstance(new String[0])` | `true` | Mảng có kiểu phần tử runtime cụ thể |

**Đừng nhầm type checking với validation:** `String.class.cast(value)` chỉ kiểm tra đây là `String`; nó không chứng minh chuỗi là email hợp lệ, không rỗng hoặc có độ dài được phép. `Integer.class.cast(value)` cũng không chứng minh số thuộc một khoảng hợp lệ. Kiểm tra kiểu là một bước của xác thực dữ liệu, không thay cho hợp đồng nghiệp vụ.

Nếu đầu vào đi qua raw types, unchecked casts hoặc API có hợp đồng không đầy đủ, có thể xuất hiện **heap pollution**: một giá trị được sử dụng dưới kiểu generic không đúng với dữ liệu thực tế. `Class<T>` là công cụ tốt để kiểm tra từng đối tượng tại ranh giới API, nhưng không làm cho mọi collection tham số hóa được JVM kiểm tra tự động.

## 11. Khi nào nên và không nên truyền `Class<T>`?

| Nhu cầu | Có nên dùng `Class<T>`? | Lý do |
| --- | --- | --- |
| Đọc `Object` và yêu cầu nó là `String`, `Integer`... | **Có** | Có thể dùng `Class.cast` an toàn tại runtime |
| Lọc `Collection<?>` theo lớp phần tử | **Có** | `Class.isInstance` kiểm tra mỗi phần tử |
| Lấy một giá trị được đăng ký theo lớp | **Có** | `Map<Class<?>, Object>` kết hợp API generic rất phù hợp |
| Kiểm tra lớp tải động có triển khai interface không | **Có** | `asSubclass` hoặc `isAssignableFrom` |
| Xác minh mọi phần tử trong `List<String>` chỉ bằng một token `List.class` | **Không đủ** | Type erasure không giữ đối số kiểu trong token |
| Kiểm tra toàn bộ cây `Map<String, List<Integer>>` | **Không đủ một token** | Cần xác thực từng tầng hoặc biểu diễn cấu trúc kiểu và bộ xác thực |
| Chuyển chuỗi thành ngày, số, đối tượng nghiệp vụ | **Không tự thực hiện** | `Class.cast` không phải parser/converter |
| Kiểm tra điều kiện miền dữ liệu như tuổi dương hay ID đúng mẫu | **Không tự thực hiện** | Cần validation riêng |

**Cần tránh một số cách viết dễ gây hiểu nhầm:**

- `static <T> T get(Object value)` rồi cast thành `T` mà không có thông tin kiểu hoặc hợp đồng bảo đảm.
- Dùng `Class<?>` nhưng cuối phương thức lại ép kiểu unchecked sang `T`; nếu có thể, hãy truyền `Class<T>` để giữ quan hệ với kiểu kết quả.
- Dùng `Class<List<String>>` như thể Java cung cấp `List<String>.class`.
- Bỏ qua `null` hoặc nghĩ rằng `cast` luôn từ chối `null`.
- Dùng `Class.newInstance()` trong mã mới; chọn cách khởi tạo thích hợp bằng constructor hoặc factory, chỉ dùng reflection khi bài toán thực sự cần.
- Chèn `@SuppressWarnings("unchecked")` tại nhiều nơi thay vì kiểm tra dữ liệu ở một ranh giới rõ ràng.

## 12. Bài tập thực hành

### Bài 1 — Viết `requireType`

Viết phương thức:

```java
static <T> T requireType(Object input, Class<T> expectedType)
```

Yêu cầu: kiểm tra `expectedType` khác null; không chấp nhận `input == null`; nếu kiểu sai thì báo `IllegalArgumentException` kèm tên kiểu cần thiết; nếu hợp lệ thì trả về `T`. Thử với `"Java"` / `String.class` và `42` / `String.class`.

**Gợi ý đáp án:**

```java
static <T> T requireType(Object input, Class<T> expectedType) {
    java.util.Objects.requireNonNull(expectedType, "expectedType");
    if (!expectedType.isInstance(input)) {
        throw new IllegalArgumentException(
                "Expected " + expectedType.getTypeName());
    }
    return expectedType.cast(input);
}
```

### Bài 2 — Đọc từ map theo kiểu

Cho `Map<String, Object>` chứa `"count" -> Integer.valueOf(3)` và `"enabled" -> Boolean.TRUE`. Viết hàm `<T> T readRequired(Map<String, ?> map, String key, Class<T> type)`. Hãy trả lời vì sao `readRequired(map, "count", String.class)` cần báo lỗi ở runtime thay vì chuyển 3 sang chuỗi `"3"`.

**Gợi ý:** `Class.cast` chỉ kiểm tra lớp phù hợp; không chuyển đổi giá trị giữa các lớp.

### Bài 3 — Sử dụng `asSubclass`

Viết hàm nhận `Class<?> candidate` và trả về `Class<? extends Runnable>` khi lớp đó là `Runnable`. Nếu không tương thích, cho phép `ClassCastException` xảy ra. Tại sao không thể trả trực tiếp `Class<Runnable>` cho mọi lớp triển khai?

**Gợi ý đáp án:**

```java
static Class<? extends Runnable> requireRunnable(Class<?> candidate) {
    return candidate.asSubclass(Runnable.class);
}
```

`Class<SpecificRunnable>` không phải `Class<Runnable>` vì `Class<T>` invariant; wildcard `? extends Runnable` mới biểu thị nhiều lớp con khác nhau.

### Bài 4 — Giới hạn của `List.class`

Cho `Object input = List.of(1, 2, 3);`. Vì sao `List.class.isInstance(input)` trả `true` nhưng không chứng minh dữ liệu là `List<String>`? Hãy viết hàm kiểm tra từng phần tử trước khi sao chép sang `List<String>`.

**Gợi ý:** Dùng `instanceof List<?>` để kiểm tra cấu trúc ngoài, sau đó duyệt từng phần tử bằng `String.class.isInstance(element)` và `String.class.cast(element)`.

### Bài 5 — Registry có nhiều giá trị cùng lớp

Registry ở mục 7 chỉ lưu một giá trị cho mỗi `Class<?>`. Đề xuất kiểu khóa có cả tên và token, chẳng hạn một lớp `Key<T>` chứa `String name` và `Class<T> type`. Hãy mô tả cần kiểm tra gì ở `put` và `get` để giữ an toàn kiểu nếu map bên trong lưu `Object`.

**Gợi ý:** Kiểm tra và lưu quan hệ giữa định danh, type token và giá trị ngay lúc ghi; khi đọc dùng `key.type().cast(value)`. Hai khóa có tên giống nhau nhưng token khác nhau cần được định nghĩa rõ là hai khóa khác nhau hay một xung đột.

### Bài 6 — Khi nào kiểm tra kiểu không đủ?

Giả sử một thuộc tính là `Integer.class` nhưng số lượng đặt hàng phải lớn hơn 0. Hãy tách hai bước: kiểm tra giá trị là `Integer` bằng `Class<T>`, rồi kiểm tra số dương bằng validation nghiệp vụ. Giải thích vì sao không nên gộp hai khái niệm thành một lời gọi `Class.cast`.

## 13. Checklist thiết kế API generic với type token

- [ ] Tôi phân biệt được `T` khi biên dịch với `Class<T>` tại runtime.
- [ ] Tôi chọn `isInstance` để hỏi về một giá trị, `cast` để trả kiểu `T`, `isAssignableFrom` để so sánh hai lớp.
- [ ] Tôi hiểu `Class.cast(null)` trả null, còn `Class.isInstance(null)` trả false.
- [ ] Tôi quy định rõ API xử lý khóa thiếu, null, kiểu không phù hợp và kiểu con.
- [ ] Tôi dùng `Class<? extends T>` khi cần nhận lớp triển khai/con của kiểu cơ sở, và `asSubclass` để kiểm tra lớp tải động.
- [ ] Tôi không dùng token `List.class` để chứng minh các phần tử là `String`.
- [ ] Tôi tách type checking khỏi parsing, conversion và validation nghiệp vụ.
- [ ] Tôi tránh raw type và unchecked cast ở ranh giới API; nếu xử lý dữ liệu nhiều tầng, tôi xác thực từng tầng.
- [ ] Tôi biết khi nào cần `Type` / `ParameterizedType` hoặc một cơ chế type reference cho cấu trúc generic phức tạp.

## Tài liệu tham khảo

- [Java SE API — `Class<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): `isInstance`, `cast`, `asSubclass`, `isAssignableFrom` và các API reflection khác.
- [Java Language Specification — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): cơ chế xóa kiểu trong Java.
- [Java Language Specification — §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7): những kiểu có thông tin runtime đủ để kiểm tra.
- [Java SE API — `java.lang.reflect.Type`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html): biểu diễn các kiểu tại reflection.
- [Java SE API — `ParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html): biểu diễn kiểu tham số hóa trong metadata của khai báo.
- [Dev.java — Generics](https://dev.java/learn/generics/): nền tảng generics và các giới hạn áp dụng trong Java hiện đại.

> **Ghi nhớ:** `Class<T>` giúp phương thức generic **mang theo thông tin lớp cần kiểm tra lúc chạy**. Nó đặc biệt hữu ích với dữ liệu `Object`, API truy xuất định kiểu, registry và hệ thống plugin. Tuy nhiên, type erasure vẫn áp dụng: để xác nhận `List<String>` hay cấu trúc generic lồng nhau, cần kiểm tra những phần tử và tầng dữ liệu tương ứng.
