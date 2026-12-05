# Kiểm tra và chuyển kiểu bằng `Class.cast` và `Class.asSubclass` trong Java

Trong Java, nhiều API biết trước **kiểu dữ liệu qua tham số generic**, chẳng hạn `List<String>` hoặc `Optional<Integer>`. Nhưng ở ranh giới với reflection, cấu hình động, registry hay cơ chế tìm kiếm dịch vụ, chương trình có thể chỉ nhận một `Object` hoặc `Class<?>`. Khi đó, cần kiểm tra kiểu tại thời điểm chạy và trả về kết quả có kiểu phù hợp cho phía gọi.

Hai phương thức có từ Java 5 và **vẫn được sử dụng trong Java hiện đại** là:

- `Class<T>.cast(Object)`: kiểm tra rồi chuyển **một giá trị đối tượng** thành kiểu đại diện bởi `Class<T>`.
- `Class<T>.asSubclass(Class<U>)`: kiểm tra rồi chuyển **một đối tượng mô tả kiểu (`Class`)** thành kiểu `Class<? extends U>`, khi lớp/interface được mô tả thực sự là kiểu con của `U`.

Bài thuộc chương **Reflection generic** của module `JAVA_VERSION_JAVA5`. Trọng tâm là áp dụng hai API này một cách chính xác với generics, reflection và registry mà không giả định chúng có thể khắc phục mọi giới hạn của *type erasure*.

## 1. Hiểu `Class<T>` như một type token

`Class<T>` là đối tượng đại diện cho một kiểu Java tại runtime; `T` cho phép trình biên dịch liên hệ đối tượng `Class` với kiểu kết quả mong đợi.

```java
Class<String> stringType = String.class;
Class<Integer> integerType = Integer.class;
Class<?> unknownType = String.class;
```

`String.class` có kiểu `Class<String>`. Trong khi đó `Class<?>` diễn đạt rằng chương trình đang giữ một kiểu nhưng **chưa biết** nó là kiểu cụ thể nào. Đây là tình huống thường gặp khi nhận kiểu từ `Class.forName(...)` hoặc từ một bộ đăng ký động.

| Biểu thức | Kiểu tại thời điểm biên dịch | Ý nghĩa |
| --- | --- | --- |
| `String.class` | `Class<String>` | Type token của `String` |
| `Number.class` | `Class<Number>` | Type token của `Number` |
| `someObject.getClass()` | `Class<? extends ...>` tùy ngữ cảnh | Lớp runtime của đối tượng |
| `Class.forName("java.lang.String")` | `Class<?>` | Tìm lớp theo tên, chưa có ràng buộc generic cụ thể |

Generic ở đây giúp bảo toàn thông tin kiểu trong **mã nguồn**. Nó không biến mọi kiểu tham số hóa thành đối tượng `Class` riêng tại runtime: không có `List<String>.class` và `List<Integer>.class`. Với hai danh sách đó, token thông thường chỉ là `List.class`.

## 2. `Class.cast(Object)`: kiểm tra một giá trị tại runtime

Chữ ký khái niệm:

```java
public T cast(Object obj)
```

Khi gọi `type.cast(value)`, JVM kiểm tra xem `value` có phải thực thể của kiểu do `type` đại diện hay không. Nếu đúng, phương thức trả về chính tham chiếu đó với kiểu trả về là `T`; nếu sai, nó ném `ClassCastException`.

**Ví dụ chạy độc lập:**

```java
public class ClassCastDemo {
    public static void main(String[] args) {
        Object input = Integer.valueOf(42);

        Number number = Number.class.cast(input);
        Integer integer = Integer.class.cast(input);

        System.out.println(number);   // 42
        System.out.println(integer);  // 42
        System.out.println(number == integer); // true

        try {
            String invalid = String.class.cast(input);
            System.out.println(invalid);
        } catch (ClassCastException e) {
            System.out.println("Không thể chuyển Integer thành String");
        }
    }
}
```

Lời gọi `Number.class.cast(input)` thành công vì đối tượng `Integer` là một `Number`; lời gọi `String.class.cast(input)` thất bại vì đối tượng đó không phải `String`.

`cast` **không chuyển đổi giá trị** như `Integer.parseInt("42")` hay `String.valueOf(42)`. Nó chỉ kiểm tra quan hệ kiểu của **đối tượng hiện có** và trả lại cùng đối tượng nếu hợp lệ.

### Một số tình huống biên

| Lời gọi | Kết quả |
| --- | --- |
| `Number.class.cast(Integer.valueOf(5))` | Thành công, kiểu trả về `Number` |
| `Integer.class.cast(Integer.valueOf(5))` | Thành công, kiểu trả về `Integer` |
| `String.class.cast(Integer.valueOf(5))` | Ném `ClassCastException` |
| `String.class.cast(null)` | Trả về `null` |
| `Object.class.cast("abc")` | Thành công, kiểu trả về `Object` |
| `int.class.cast(Integer.valueOf(5))` | Ném `ClassCastException` |

Điểm cuối dễ gây bất ngờ: `Class.cast` là phép kiểm tra **tham chiếu tại runtime**, không tự động boxing/unboxing để đổi giữa `int` và `Integer` như một số ngữ cảnh ngôn ngữ khác. Hãy dùng các type token tham chiếu như `Integer.class` khi xử lý giá trị đối tượng.

## 3. `isInstance` và `cast` bổ trợ nhau như thế nào?

`Class.isInstance(Object)` trả về `boolean`, tương tự ý nghĩa của `instanceof` nhưng kiểu kiểm tra được quyết định bởi một đối tượng `Class<?>` tại runtime.

```java
Object value = Integer.valueOf(12);

System.out.println(Number.class.isInstance(value)); // true
System.out.println(String.class.isInstance(value)); // false
System.out.println(Number.class.isInstance(null));  // false
```

Trong khi đó `Class.cast` trực tiếp trả về giá trị đã được kiểm tra hoặc ném lỗi. Nên dùng:

- `isInstance` khi cần **lọc hoặc rẽ nhánh** theo một kiểu động mà không muốn phát sinh ngoại lệ cho trường hợp không khớp.
- `cast` khi **đã chọn kiểu đích** và muốn nhận kết quả `T`, đồng thời xem việc không khớp kiểu là lỗi.
- `instanceof` khi kiểu kiểm tra được viết cố định trong mã và không cần một type token động. Trong Java hiện đại, pattern matching for `instanceof` còn có thể giúp mã ngắn và rõ.

**Ví dụ generic: tìm giá trị đầu tiên thuộc kiểu cần tìm**

```java
import java.util.List;
import java.util.Optional;

public final class ValueFinder {
    private ValueFinder() {
    }

    public static <T> Optional<T> firstOfType(
            List<?> values, Class<T> type) {
        return values.stream()
            .filter(type::isInstance)
            .map(type::cast)
            .findFirst();
    }

    public static void main(String[] args) {
        List<Object> values = List.of("start", 17, 2.5, "end");

        Optional<Integer> number =
            firstOfType(values, Integer.class);
        Optional<String> word =
            firstOfType(values, String.class);

        System.out.println(number.orElse(-1)); // 17
        System.out.println(word.orElse(""));    // start
    }
}
```

`<T>` được suy ra từ tham số `Class<T>`. Do đó, phương thức trả về `Optional<Integer>` hoặc `Optional<String>` phù hợp với type token truyền vào mà không cần ép kiểu thủ công ở phía gọi. `isInstance(null)` trả về `false`; trong ví dụ `List.of(...)` cũng không chứa phần tử null.

**Không cần kiểm tra hai lần nếu không cần rẽ nhánh:** nếu đầu vào được cam kết phải đúng kiểu, gọi trực tiếp `type.cast(input)` là đủ; đừng thêm `isInstance` rồi `cast` chỉ vì thói quen.

## 4. `Class.asSubclass`: kiểm tra chính kiểu lớp tại runtime

`cast` nhận một **đối tượng cần chuyển kiểu**. `asSubclass` nhận một `Class<U>` làm giới hạn, và kiểm tra xem **kiểu do đối tượng `Class` hiện tại mô tả** có phải `U` hoặc kiểu con của `U` hay không.

Chữ ký khái niệm:

```java
public <U> Class<? extends U> asSubclass(Class<U> clazz)
```

Ví dụ:

```java
Class<?> unknown = Integer.class;

Class<? extends Number> numericType =
    unknown.asSubclass(Number.class);

System.out.println(numericType == Integer.class); // true

try {
    Class<? extends CharSequence> textType =
        unknown.asSubclass(CharSequence.class);
    System.out.println(textType);
} catch (ClassCastException e) {
    System.out.println("Integer không phải CharSequence");
}
```

Trong ví dụ, đối tượng `Class` vẫn đại diện cho `Integer`, nhưng **kiểu generic nhìn từ phía Java** được thu hẹp từ `Class<?>` thành `Class<? extends Number>` sau khi kiểm tra. `asSubclass` **không tạo một lớp con mới**, không ép kiểu một instance, không thay đổi class đang được mô tả.

`Number.class.asSubclass(Number.class)` cũng hợp lệ vì giới hạn cho phép chính kiểu `Number`. Ngược lại, `Object.class.asSubclass(Number.class)` ném `ClassCastException`: việc **một số đối tượng `Object` có thể là `Number`** không khiến bản thân kiểu `Object` trở thành kiểu con của `Number`.

## 5. Đừng nhầm `asSubclass` với `isAssignableFrom`

`Class.isAssignableFrom(Class<?>)` kiểm tra quan hệ có thể gán giữa **hai kiểu**, không kiểm tra một instance cụ thể.

```java
System.out.println(
    Number.class.isAssignableFrom(Integer.class)
); // true

System.out.println(
    Integer.class.isAssignableFrom(Number.class)
); // false

System.out.println(
    Runnable.class.isAssignableFrom(Thread.class)
); // true
```

Cách đọc `Target.class.isAssignableFrom(Candidate.class)`: một biến có kiểu `Target` **có thể nhận tham chiếu đến instance** của `Candidate` hay không?

Từ đó, hai cách kiểm tra có liên hệ:

```java
Class<?> candidate = Thread.class;

boolean compatible =
    Runnable.class.isAssignableFrom(candidate);

Class<? extends Runnable> runnableType =
    candidate.asSubclass(Runnable.class);
```

Cả hai cùng kiểm tra quan hệ `Thread implements Runnable`. Khác biệt là:

| API | Đầu vào cần kiểm tra | Trả về khi hợp lệ | Khi không hợp lệ |
| --- | --- | --- | --- |
| `type.isInstance(value)` | Một instance | `boolean` | `false` |
| `type.cast(value)` | Một instance | `T` | `ClassCastException` |
| `base.isAssignableFrom(candidate)` | Hai kiểu | `boolean` | `false` |
| `candidate.asSubclass(base)` | Một kiểu so với kiểu cơ sở | `Class<? extends U>` | `ClassCastException` |

**Thứ tự gọi quan trọng:** `Number.class.isAssignableFrom(Integer.class)` là `true`, còn `Integer.class.isAssignableFrom(Number.class)` là `false`. Với `asSubclass`, bên trái là **kiểu ứng viên** và tham số là **kiểu cơ sở mong muốn**.

## 6. Ví dụ ứng dụng: kiểm tra lớp plugin được tải động

Một trường hợp sử dụng phổ biến của `asSubclass` là khi ứng dụng nhận tên class từ cấu hình **đáng tin cậy**, tải class, kiểm tra nó có thực thi một interface hay không, rồi đưa nó vào hệ thống với kiểu đã được ràng buộc.

Ví dụ chạy độc lập:

```java
public class TaskPluginDemo {
    public interface Task {
        void execute();
    }

    public static class CleanupTask implements Task {
        public CleanupTask() {
        }

        @Override
        public void execute() {
            System.out.println("Dọn dữ liệu tạm");
        }
    }

    public static Class<? extends Task> findTaskType(
            String className) throws ClassNotFoundException {
        Class<?> discovered = Class.forName(className);
        return discovered.asSubclass(Task.class);
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        String configuredClass = CleanupTask.class.getName();

        Class<? extends Task> taskType =
            findTaskType(configuredClass);

        Task task = taskType.getDeclaredConstructor().newInstance();
        task.execute(); // Dọn dữ liệu tạm
    }
}
```

Diễn giải:

1. `Class.forName(className)` trả về `Class<?>`; chưa có ràng buộc nó phải triển khai `Task`.
2. `discovered.asSubclass(Task.class)` kiểm tra quan hệ kế thừa/interface. Nếu class không tương thích, bước này ném `ClassCastException`.
3. Biến `taskType` có kiểu `Class<? extends Task>`, nên kết quả tạo đối tượng bằng constructor phản ánh giới hạn `Task` trong hệ thống kiểu.
4. `getDeclaredConstructor().newInstance()` tìm hàm tạo không tham số và tạo instance; ví dụ dùng lớp và hàm tạo `public` để không cần phá vỡ kiểm tra quyền truy cập.
5. Nếu class không tồn tại, có thể nhận `ClassNotFoundException`; nếu thiếu constructor, constructor không truy cập được hoặc việc khởi tạo thất bại, có thể phát sinh các exception reflection phù hợp. `asSubclass` chỉ kiểm tra **quan hệ kiểu**, không bảo đảm class có constructor dùng được.

**Lưu ý vận hành:** việc tải và khởi tạo class từ tên động là một hành vi mạnh. `Class.forName(String)` có thể khởi tạo class và kích hoạt tác dụng phụ khi tải. Hãy chỉ cho phép tên class từ nguồn cấu hình đáng tin cậy, giới hạn các lớp được sử dụng và cân nhắc cơ chế đăng ký tường minh hoặc `ServiceLoader` cho plugin theo hợp đồng công khai. `asSubclass` **không phải ranh giới bảo mật** để chạy class tùy ý.

Tính năng có từ Java 5 này vẫn hữu ích khi kết hợp với công cụ và cơ chế nạp lớp của Java hiện đại; với constructor reflection, nên dùng `getDeclaredConstructor().newInstance()` thay cho API `Class.newInstance()` đã bị deprecated.

## 7. Dùng `Class.cast` trong registry có kiểu

Một ứng dụng có thể lưu các giá trị theo kiểu class để tránh nhiều getter riêng. Ví dụ sau giữ `Object` ở bên trong nhưng cung cấp API generic ở bên ngoài.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class TypedRegistry {
    private final Map<Class<?>, Object> values = new HashMap<>();

    public <T> void put(Class<T> type, T value) {
        Objects.requireNonNull(type, "type");
        values.put(type, type.cast(value));
    }

    public <T> T get(Class<T> type) {
        Objects.requireNonNull(type, "type");
        return type.cast(values.get(type));
    }

    public static void main(String[] args) {
        TypedRegistry registry = new TypedRegistry();
        registry.put(String.class, "ready");
        registry.put(Integer.class, 2026);

        String state = registry.get(String.class);
        Integer year = registry.get(Integer.class);

        System.out.println(state); // ready
        System.out.println(year);  // 2026
    }
}
```

Điểm chính:

- `Map<Class<?>, Object>` lưu các giá trị có kiểu khác nhau ở cùng một nơi.
- `Class<T>` làm **khóa định danh kiểu** và giúp trình biên dịch suy ra kiểu trả về của `get`.
- `type.cast(...)` kiểm tra lúc chạy nếu giá trị đi qua ranh giới không có thông tin kiểu, ví dụ một đường đưa dữ liệu từ mã dùng raw type.
- Với lớp này, `get` trả về `null` nếu chưa đăng ký khóa, vì `Class.cast(null)` cũng trả `null`. Nếu cần phân biệt không có khóa và giá trị null, thiết kế API bổ sung `contains` hoặc chính sách không cho đăng ký null.

Ví dụ này chưa thiết kế cho truy cập đồng thời: `HashMap` ở đây dành cho một registry được sử dụng tuần tự hoặc cần cơ chế phối hợp bổ sung. Nếu registry được xây dựng một lần rồi chia sẻ nhiều luồng, nên tạo snapshot chỉ đọc và công bố an toàn; nếu cần cập nhật đồng thời, chọn collection hoặc cơ chế đồng bộ phù hợp.

## 8. Giới hạn quan trọng: `Class.cast` không khôi phục generic đã bị xóa

Do **type erasure**, phần lớn thông tin đối số kiểu generic không nằm trong type token `Class` lúc chạy. Vì vậy:

```java
import java.util.List;

List<Integer> numbers = List.of(10, 20);
Object unknown = numbers;

List<?> checked = List.class.cast(unknown);
System.out.println(checked); // [10, 20]

// Class.cast xác minh đây là List, KHÔNG xác minh các phần tử là String.
// String text = (String) checked.get(0); // ClassCastException
```

`List.class.cast(unknown)` thành công vì đối tượng là một `List`. Nó không thể xác định danh sách chứa `Integer` hay `String`. Không có biểu thức hợp lệ `List<String>.class` và không thể lấy `Class<List<String>>` bằng literal như vậy.

### Nếu cần bảo đảm kiểu phần tử, hãy kiểm tra từng phần tử

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class CheckedLists {
    private CheckedLists() {
    }

    public static <T> List<T> checkedCopy(
            List<?> source, Class<T> elementType) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(elementType, "elementType");

        List<T> result = new ArrayList<>();
        for (Object item : source) {
            result.add(elementType.cast(
                Objects.requireNonNull(item, "item")
            ));
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<?> unknown = List.of("a", "b");
        List<String> names = checkedCopy(unknown, String.class);

        System.out.println(names); // [a, b]
    }
}
```

Hàm trên kiểm tra từng phần tử theo `Class<T>` rồi tạo bản sao không thể sửa bằng `List.copyOf`. Nó **chủ ý không cho phép phần tử null**, vì `Objects.requireNonNull` từ chối null trước khi thêm. Với phần tử sai kiểu, `Class.cast` ném `ClassCastException`. Tùy hợp đồng API, có thể thay lỗi này bằng ngoại lệ mô tả dữ liệu đầu vào.

Khi cần mô tả kiểu lồng nhau như `Map<String, List<Integer>>`, một `Class<?>` đơn lẻ không đủ. API có thể cần thêm thông tin kiểu dưới dạng `java.lang.reflect.Type` và các dạng như `ParameterizedType`, nhưng **mô tả generic** cũng không đồng nghĩa tự động xác minh mọi phần tử lúc chạy. Cần cơ chế kiểm tra hoặc chuyển đổi dữ liệu phù hợp với hợp đồng.

## 9. Cách xử lý lỗi và những trường hợp cần lưu ý

### 9.1. Kiểm tra sai kiểu

`cast` và `asSubclass` đều có thể ném `ClassCastException`, nhưng lỗi đến từ hai ngữ cảnh khác nhau:

```java
Object value = 10;

// Lỗi vì instance Integer không phải String:
// String text = String.class.cast(value);

Class<?> candidate = String.class;

// Lỗi vì kiểu String không triển khai Runnable:
// Class<? extends Runnable> type =
//     candidate.asSubclass(Runnable.class);
```

Nếu class đến từ cấu hình, có thể bắt `ClassCastException` tại ranh giới cấu hình và chuyển nó thành một thông báo phù hợp, chẳng hạn “lớp được chỉ định phải triển khai interface Task”. Đừng bắt ngoại lệ rồi âm thầm bỏ qua một lỗi cấu hình cần được xử lý.

### 9.2. Giá trị null và class token null

`String.class.cast(null)` trả về `null`. Đây là kết quả hợp lệ cho phép ép kiểu tham chiếu, nhưng không chứng minh rằng đầu vào bắt buộc có dữ liệu. Nếu nghiệp vụ không chấp nhận null, kiểm tra riêng:

```java
import java.util.Objects;

Object candidate = "ready";
String validated = String.class.cast(
    Objects.requireNonNull(candidate, "candidate")
);
```

Đối với các API nhận `Class<?>` làm tham số, nên kiểm tra token không null bằng `Objects.requireNonNull(type, "type")` khi cần trả lỗi rõ ràng. Tránh coi `null` là một kiểu hợp lệ.

### 9.3. `cast` không chuyển kiểu số và không ép kiểu nguyên thủy

`Number.class.cast(Integer.valueOf(5))` thành công nhờ quan hệ kế thừa. Nhưng `Long.class.cast(Integer.valueOf(5))` ném `ClassCastException`: `Integer` và `Long` không cùng một kiểu instance, dù đều là `Number`. Muốn chuyển giá trị `Integer` sang `long`, dùng các thao tác số thích hợp như `Number.longValue()` và tự kiểm tra yêu cầu về phạm vi/độ chính xác.

### 9.4. `asSubclass` không xác minh điều kiện khởi tạo

`SomeType.class.asSubclass(Service.class)` chỉ xác minh quan hệ `SomeType extends/implements Service`. Nó **không** xác minh lớp cụ thể, constructor public, khả năng inject phụ thuộc hoặc chi phí khởi tạo. Những điều kiện này cần được kiểm tra riêng nếu có yêu cầu sử dụng reflection để tạo đối tượng.

### 9.5. Không biến reflection thành đường tắt cho unchecked cast

`Class<T>` vẫn có giới hạn của generic runtime. Nếu dùng raw `Class`, bỏ qua cảnh báo `unchecked` hoặc cố ép `Class<?>` thành `Class<T>` mà không kiểm tra quan hệ, các lỗi có thể dịch chuyển sang bước xử lý tiếp theo. Ưu tiên `cast` khi kiểm tra **giá trị**, `asSubclass` khi kiểm tra **loại lớp** và một hợp đồng API đủ rõ.

## 10. Bài tự luyện: dự đoán kết quả

Cho mã sau, hãy dự đoán từng biểu thức **độc lập**:

```java
Object value = Integer.valueOf(8);
Class<?> unknownClass = Integer.class;

// A
Number a = Number.class.cast(value);

// B
// Long b = Long.class.cast(value);

// C
Class<? extends Number> c =
    unknownClass.asSubclass(Number.class);

// D
// Class<? extends Number> d =
//     Object.class.asSubclass(Number.class);

// E
boolean e = Number.class.isAssignableFrom(Integer.class);

// F
String f = String.class.cast(null);
```

**Đáp án:**

| Biểu thức | Kết quả | Lý do |
| --- | --- | --- |
| A | Thành công, `a` tham chiếu tới `Integer(8)` qua kiểu `Number` | `Integer extends Number` |
| B | `ClassCastException` nếu bỏ comment | Đối tượng là `Integer`, không phải `Long` |
| C | Thành công, `c` đại diện cho `Integer.class` | `Integer` là kiểu con của `Number` |
| D | `ClassCastException` nếu bỏ comment | Kiểu `Object` không phải kiểu con của `Number` |
| E | `true` | `Number` có thể nhận instance kiểu `Integer` |
| F | `null` | `Class.cast(null)` hợp lệ |

**Bài mở rộng 1:** thay `unknownClass = Integer.class` bằng `unknownClass = String.class` rồi dùng `asSubclass(CharSequence.class)`. Kết quả hợp lệ vì `String implements CharSequence`.

**Bài mở rộng 2:** sửa `firstOfType` ở mục 3 để trả về `List<T>` chứa mọi phần tử khớp kiểu. Dùng `filter(type::isInstance)` và `map(type::cast)`, rồi chọn cách thu thập kết quả phù hợp với phiên bản Java bạn đang sử dụng.

**Bài mở rộng 3:** thêm một lớp không triển khai `Task` trong ví dụ plugin, truyền tên lớp đó vào `findTaskType` và phân biệt rõ lỗi `ClassNotFoundException` với `ClassCastException`.

## 11. Quy tắc áp dụng trong Java hiện đại

1. Với một **giá trị** `Object` cần kiểm tra theo type token, dùng `Class<T>.cast(value)`. Nó trả `T` nếu đúng kiểu, ném `ClassCastException` nếu sai, và trả `null` nếu đầu vào null.
2. Với một **`Class<?>`** cần kiểm tra có mở rộng hoặc triển khai kiểu cơ sở `U`, dùng `asSubclass(U.class)` để nhận `Class<? extends U>` đã được kiểm chứng.
3. Khi chỉ cần điều kiện `true/false`, dùng `isInstance` cho **đối tượng** và `isAssignableFrom` cho **quan hệ kiểu**. Luôn chú ý thứ tự của `isAssignableFrom`.
4. Dùng generic method nhận `Class<T>` để kết nối kiểu từ runtime với kiểu trả về compile-time; ưu tiên API nhận type token hơn việc ép kiểu unchecked ở phía gọi.
5. Nhớ giới hạn *type erasure*: `Class<List>` chỉ xác minh danh sách là `List`, không chứng minh mọi phần tử thuộc một kiểu generic cụ thể.
6. Khi dùng class name động, kiểm tra độ tin cậy của cấu hình, hạn chế các lớp được phép sử dụng, xác minh constructor và phạm vi truy cập nếu cần khởi tạo. `asSubclass` chỉ kiểm tra quan hệ kiểu, không chứng minh một class an toàn để chạy.
7. Đừng dùng reflection chỉ để làm thay một phép ép kiểu đơn giản khi kiểu đã biết ở thời điểm biên dịch. Chọn nó khi có nhu cầu thực sự về kiểu động, registry hoặc framework.

Hiểu đúng `Class.cast` và `Class.asSubclass` giúp giữ mã **an toàn kiểu ở ranh giới runtime** và diễn đạt rõ chủ đích kiểm tra. Một API kiểm tra **đối tượng**, API còn lại kiểm tra **quan hệ giữa các kiểu**; kết hợp với generics và reflection, chúng vẫn là công cụ cần thiết khi xây dựng ứng dụng Java hiện nay.
