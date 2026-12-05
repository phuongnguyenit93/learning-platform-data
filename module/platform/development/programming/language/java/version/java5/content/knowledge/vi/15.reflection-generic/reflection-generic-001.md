# Class<T> và quan hệ giữa Class với đối tượng

## 1. `Class<T>` biểu diễn điều gì?

Trong Java, một **đối tượng thông thường** lưu trạng thái và có các hành vi của một kiểu dữ liệu. Còn đối tượng `java.lang.Class` biểu diễn **thông tin kiểu tại thời điểm chạy** (runtime class metadata): tên kiểu, quan hệ kế thừa, các thành viên được khai báo và những khả năng reflection khác.

Từ Java 5, `Class` trở thành một lớp **generic** với dạng `Class<T>`. Tham số kiểu `T` giúp trình biên dịch biểu đạt rằng đối tượng `Class` này là đại diện cho kiểu nào; nhờ đó API reflection có thể an toàn kiểu hơn.

```java
Class<String> stringType = String.class;
Class<Integer> integerType = Integer.class;

System.out.println(stringType.getName());   // java.lang.String
System.out.println(integerType.getName());  // java.lang.Integer
```

Trong đoạn mã này:

- `String.class` tạo ra **class literal** tham chiếu đến đối tượng `Class` biểu diễn `String`.
- `Class<String>` là kiểu biến chứa class token của `String`; **nó không phải một đối tượng `String`**.
- `"Hello"` là **đối tượng String**; `String.class` là **đối tượng mô tả kiểu String**.
- Cùng một kiểu được nạp bởi cùng class loader có một đối tượng `Class` tương ứng; mọi instance của kiểu đó cùng tham chiếu được đến metadata kiểu này.

Ví dụ:

```java
String message = "Hello";

System.out.println(message.length());           // 5: hành vi của String
System.out.println(message.getClass() == String.class); // true: kiểu runtime
System.out.println(String.class.getSimpleName());       // String
```

**Cần nhớ:** `Class<T>` trả lời câu hỏi **“kiểu nào?”**, còn biến `T` hoặc một instance của `T` trả lời **“đối tượng nào?”**. Hai khái niệm liên quan nhưng không thay thế nhau.

Cơ chế này vẫn hữu ích trong Java hiện đại khi viết API nhận class token, kiểm tra kiểu, tạo đối tượng qua constructor reflection, đọc annotation hoặc xây dựng bộ đăng ký thành phần theo kiểu.

## 2. Lấy đối tượng `Class` bằng ba cách chính

### 2.1. `SomeType.class` — biết kiểu từ mã nguồn

Khi tên kiểu đã biết ở lúc biên dịch, cách rõ ràng nhất là dùng class literal:

```java
Class<String> stringType = String.class;
Class<Runnable> interfaceType = Runnable.class;
Class<Thread.State> enumType = Thread.State.class;
Class<String[]> arrayType = String[].class;
```

`Class` không chỉ đại diện cho lớp thông thường mà còn biểu diễn interface, enum, mảng, kiểu nguyên thủy và `void`.

```java
Class<?> primitiveType = int.class;
Class<?> noReturnType = void.class;
Class<String[]> arrayType = String[].class;

System.out.println(primitiveType.isPrimitive()); // true
System.out.println(arrayType.isArray());         // true
System.out.println(arrayType.getComponentType() == String.class); // true
```

Trong trường hợp class literal, **không cần có instance**. Đây là cách tự nhiên để truyền loại dữ liệu vào một phương thức mà không phải tạo một đối tượng mẫu.

### 2.2. `object.getClass()` — lấy kiểu thực tế của một instance

Mọi đối tượng Java kế thừa phương thức `getClass()` từ `Object`. Kết quả là class token của **kiểu runtime thực sự**.

```java
class Animal {
}

class Dog extends Animal {
}

Animal pet = new Dog();
Class<? extends Animal> actualType = pet.getClass();

System.out.println(actualType.getSimpleName()); // Dog
System.out.println(actualType == Dog.class);    // true
```

Mặc dù biến `pet` có **kiểu khai báo** `Animal`, instance nó đang giữ thuộc kiểu `Dog`. Vì vậy `pet.getClass()` trả đối tượng `Class` của `Dog`.

Điểm phân biệt:

| Biểu thức | Điều thể hiện |
| --- | --- |
| `Animal.class` | Class token của kiểu `Animal`, biết tại biên dịch |
| `Dog.class` | Class token của kiểu `Dog` |
| `pet.getClass()` | Class token của **đối tượng thực** đang nằm trong `pet` |
| `pet instanceof Animal` | Đối tượng có tương thích với kiểu `Animal` hay không |

`getClass()` cần một tham chiếu đối tượng khác `null`; gọi `nullReference.getClass()` sẽ ném `NullPointerException`. Class literal như `Animal.class` không gặp vấn đề đó.

### 2.3. `Class.forName(...)` — tìm kiểu bằng tên tại runtime

Khi tên kiểu chỉ được biết lúc chạy, `Class.forName` có thể tìm và nạp kiểu theo tên nhị phân được cung cấp:

```java
public class LoadClassDemo {
    public static void main(String[] args) throws ClassNotFoundException {
        Class<?> resolved = Class.forName("java.lang.String");

        System.out.println(resolved == String.class); // true
        System.out.println(resolved.getName());       // java.lang.String
    }
}
```

`Class.forName(String)` trả về `Class<?>` vì trình biên dịch không thể biết trước chuỗi sẽ đại diện cho kiểu nào. Phương thức này có thể ném `ClassNotFoundException`; phiên bản nhận một đối số còn yêu cầu khởi tạo lớp tương ứng nếu cần.

Khi thiết kế ứng dụng, nên ưu tiên `MyType.class` nếu kiểu đã được biết tại biên dịch. Nạp kiểu động thích hợp khi đang triển khai một cơ chế có chủ đích như tích hợp, cấu hình plugin hoặc ánh xạ tên kiểu có kiểm soát.

## 3. `Class<T>` là type token có kiểm tra kiểu

Một **type token** là giá trị được truyền vào chương trình để nói rằng một API đang thao tác với kiểu nào. Với `Class<T>`, Java kiểm tra sự liên hệ giữa class token và kiểu `T` ngay tại biên dịch.

```java
Class<String> textType = String.class;
Class<Number> numberType = Number.class;

// Không biên dịch: Integer.class có kiểu Class<Integer>
// Class<Number> invalid = Integer.class;
```

Generic của Java **không hiệp biến**: dù `Integer` là lớp con của `Number`, `Class<Integer>` không phải là `Class<Number>`. Nếu muốn cho phép class token của các lớp con, hãy dùng wildcard có giới hạn:

```java
Class<? extends Number> numericType = Integer.class;
numericType = Double.class;
```

Đó là khác biệt có ích khi thiết kế API:

- `Class<Number>`: class token **chính xác cho kiểu `Number`**.
- `Class<? extends Number>`: class token của `Number` **hoặc một kiểu con**.
- `Class<?>`: class token của **kiểu bất kỳ**, khi chưa biết hoặc không quan trọng tham số `T`.

Ví dụ:

```java
Class<?> unknown = String.class;
unknown = int.class;
unknown = java.util.Map.class;

System.out.println(unknown.getName()); // java.util.Map
```

`Class<?>` vẫn là một kiểu có kiểm tra tốt hơn `Class` dạng raw vì thể hiện rõ rằng tham số kiểu chưa biết. Với reflection mà không biết trước tên lớp, `Class<?>` thường là điểm bắt đầu phù hợp.

## 4. Quan hệ giữa kiểu khai báo, kiểu runtime và đối tượng `Class`

Xét hai đối tượng cùng kiểu runtime nhưng được giữ qua các biến có kiểu khai báo khác nhau:

```java
class Vehicle {
}

class Car extends Vehicle {
}

Vehicle first = new Car();
Car second = new Car();

System.out.println(first.getClass() == second.getClass()); // true
System.out.println(first.getClass() == Car.class);         // true
System.out.println(first.getClass() == Vehicle.class);     // false
```

Hai lời gọi `getClass()` trả về cùng đối tượng metadata cho kiểu `Car` trong cùng ngữ cảnh nạp lớp. `==` là phép so sánh tự nhiên cho các class token khi cần kiểm tra **đúng cùng kiểu runtime**.

Tuy nhiên, có hai mục tiêu khác nhau:

1. **Đúng cùng kiểu:** `value.getClass() == Expected.class`.
2. **Thuộc kiểu hoặc kiểu con:** `value instanceof Expected` hoặc `Expected.class.isInstance(value)`.

Nếu một `Car` phải được chấp nhận ở nơi yêu cầu `Vehicle`, so sánh class token bằng `==` là quá chặt vì `Car.class != Vehicle.class`.

Một chi tiết của hệ thống class loading: **định danh kiểu runtime bao gồm cả class loader đã định nghĩa kiểu**. Hai kiểu cùng tên nhị phân nhưng do class loader khác nhau định nghĩa có thể không phải cùng một đối tượng `Class` và không có cùng danh tính kiểu. Đây là lý do các hệ thống plugin có thể gặp `ClassCastException` dù tên lớp trên log giống nhau.

## 5. Các phương thức kiểm tra quan hệ kiểu

`Class<T>` cung cấp nhiều API dùng được ngay trên metadata kiểu.

| API | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| `type.isInstance(value)` | Một đối tượng khác `null` có tương thích với kiểu này không? | `Number.class.isInstance(12)` |
| `type.cast(value)` | Ép kiểu đối tượng theo class token, kiểm tra ở runtime | `String.class.cast("abc")` |
| `parent.isAssignableFrom(child)` | Một giá trị kiểu `child` có thể gán cho biến kiểu `parent` không? | `Number.class.isAssignableFrom(Integer.class)` |
| `type.asSubclass(parent)` | Class token này có phải kiểu con/hậu duệ của `parent` không, và trả về token có giới hạn kiểu? | `Integer.class.asSubclass(Number.class)` |
| `type.getSuperclass()` | Lớp cha trực tiếp của kiểu | `Integer.class.getSuperclass()` |
| `type.getInterfaces()` | Các interface được khai báo trực tiếp phù hợp với kiểu | Mảng `Class<?>[]` |

### `isInstance` kiểm tra một đối tượng

```java
Object value = Integer.valueOf(42);

System.out.println(Number.class.isInstance(value));  // true
System.out.println(Integer.class.isInstance(value)); // true
System.out.println(String.class.isInstance(value));  // false
System.out.println(Number.class.isInstance(null));   // false
```

Khi class token được biết ngay trong mã, `instanceof` thường ngắn và rõ hơn. `isInstance` đặc biệt hữu ích khi **class token là tham số**:

```java
static boolean matches(Object value, Class<?> type) {
    return type.isInstance(value);
}
```

### `isAssignableFrom` kiểm tra hai kiểu

```java
System.out.println(Number.class.isAssignableFrom(Integer.class)); // true
System.out.println(Integer.class.isAssignableFrom(Number.class)); // false
System.out.println(Object.class.isAssignableFrom(String.class));  // true
```

Hãy đọc từ trái sang phải theo câu hỏi: **“Biến có kiểu bên trái có nhận được giá trị thuộc kiểu bên phải không?”** Trật tự tham số rất quan trọng.

### `asSubclass` ràng buộc class token với kiểu cha

```java
Class<?> candidate = Integer.class;
Class<? extends Number> accepted = candidate.asSubclass(Number.class);

System.out.println(accepted.getSimpleName()); // Integer

// candidate = String.class;
// candidate.asSubclass(Number.class); // ClassCastException
```

`asSubclass` kiểm tra quan hệ kế thừa/triển khai tại runtime rồi trả về class token có kiểu generic hẹp hơn. Đây là công cụ hữu ích khi nạp một kiểu động rồi phải bảo đảm kiểu đó thuộc giao diện hoặc lớp nền đã quy định.

## 6. `Class<T>.cast`: ép kiểu được kiểm tra theo token

Khi chỉ biết kiểu đích trong một biến `Class<T>`, ta không thể viết một cách tổng quát `(T) value` mà vẫn có kiểm tra runtime theo chính tham số kiểu `T`, vì thông tin generic của `T` bị erasure. `Class.cast` dùng class token để thực hiện kiểm tra tương ứng.

```java
import java.util.Objects;

public class CheckedCastDemo {
    static <T> T checkedCast(Object value, Class<T> expectedType) {
        Objects.requireNonNull(expectedType, "expectedType");
        return expectedType.cast(value);
    }

    public static void main(String[] args) {
        Object text = "Java";

        String name = checkedCast(text, String.class);
        System.out.println(name.toUpperCase()); // JAVA

        // checkedCast(text, Integer.class);
        // Ném ClassCastException: String không phải Integer
    }
}
```

Với `Class<T>` chính xác, phương thức trả về `T` để mã gọi có kiểu phù hợp mà không cần ép kiểu không được kiểm soát. Các trường hợp đặc biệt:

- `String.class.cast(null)` **trả về `null`**; `Class.cast` không có nghĩa là giá trị bắt buộc khác `null`.
- `Integer.class.cast("12")` **ném `ClassCastException`**, không tự chuyển chuỗi `"12"` thành số `12`.
- `Class.cast` vẫn kiểm tra theo **kiểu runtime có thể biểu diễn bằng class token**; nó không phục hồi các đối số generic đã bị xóa như `List<String>`.

Để yêu cầu đầu vào không được `null`, kết hợp `Objects.requireNonNull(value, ...)` với `expectedType.cast(value)`. Đó là hai điều kiện khác nhau: **có dữ liệu** và **đúng kiểu**.

## 7. Truyền `Class<T>` vào API generic: tạo đối tượng đúng kiểu

`Class<T>` thường xuất hiện trong API cần tạo, truy xuất hoặc kiểm tra instance dựa trên kiểu do mã gọi cung cấp. Ví dụ tạo đối tượng bằng **constructor reflection** (không cần import `ReflectiveOperationException` vì kiểu ngoại lệ này thuộc `java.lang`):

```java
public class FactoryDemo {
    public static final class Job {
        public Job() {
        }

        public String title() {
            return "job-ready";
        }
    }

    public static <T> T create(Class<T> type)
            throws ReflectiveOperationException {
        return type.getDeclaredConstructor().newInstance();
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Job job = create(Job.class);
        System.out.println(job.title()); // job-ready
    }
}
```

Trong `create`:

1. `Class<T> type` ràng buộc kiểu trả về là `T`.
2. `getDeclaredConstructor()` tìm constructor không tham số được khai báo trực tiếp trên kiểu đó.
3. `newInstance()` của đối tượng `Constructor<T>` tạo một instance và trả về `T` nếu thành công.

**Điều kiện thực tế:** kiểu cần tạo phải là kiểu có thể khởi tạo, có constructor phù hợp và cho phép truy cập trong ngữ cảnh gọi. Interface, abstract class, kiểu không có constructor không tham số, hoặc constructor không truy cập được có thể khiến thao tác thất bại. Constructor có thể ném lỗi, và reflection sẽ báo ngoại lệ tương ứng.

Ưu tiên `type.getDeclaredConstructor().newInstance()` thay cho `Class.newInstance()`, phương thức đã bị đánh dấu deprecated trong các bản Java hiện đại. Khi mục tiêu chỉ là gọi constructor được biết ở thời điểm biên dịch, `new Job()` hoặc một factory tường minh thường đơn giản hơn reflection.

## 8. Ví dụ ứng dụng: kho giá trị được định danh bằng `Class<T>`

Một pattern hữu ích là dùng class token như khóa để lưu các giá trị có kiểu khác nhau, nhưng vẫn lấy ra bằng API generic đúng kiểu. Đây là **typed heterogeneous container**.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class TypedStoreDemo {
    static final class TypedStore {
        private final Map<Class<?>, Object> values = new HashMap<>();

        public <T> void put(Class<T> type, T value) {
            Objects.requireNonNull(type, "type");
            Objects.requireNonNull(value, "value");
            values.put(type, type.cast(value));
        }

        public <T> T get(Class<T> type) {
            Objects.requireNonNull(type, "type");
            if (!values.containsKey(type)) {
                throw new IllegalArgumentException(
                        "Chưa có giá trị cho kiểu: " + type.getName()
                );
            }
            return type.cast(values.get(type));
        }
    }

    public static void main(String[] args) {
        TypedStore store = new TypedStore();
        store.put(String.class, "Hà Nội");
        store.put(Integer.class, 2026);

        String city = store.get(String.class);
        Integer year = store.get(Integer.class);

        System.out.println(city.toUpperCase());
        System.out.println(year + 1); // 2027

        // store.put(Integer.class, "wrong");
        // Lỗi kiểu khi biên dịch: Integer.class không đi cùng String
    }
}
```

Ở đây:

- `Map<Class<?>, Object>` chứa các giá trị khác nhau, vì bản thân map không có một kiểu `T` duy nhất.
- Tham số `Class<T>` liên kết **khóa kiểu** và **kiểu giá trị** trong mỗi lời gọi `put`/`get`.
- `type.cast(...)` là bước kiểm tra runtime để tránh ép kiểu không kiểm soát.
- Ví dụ từ chối giá trị `null` và báo lỗi khi chưa đăng ký; đó là **quy tắc của kho**, không phải quy tắc bắt buộc của `Class<T>`.
- Kho chỉ hỗ trợ **một giá trị cho mỗi class token**, và không tự giải quyết việc tìm theo quan hệ kế thừa. Tìm bằng `Number.class` sẽ không tự lấy dữ liệu đã lưu dưới `Integer.class`.

Trong hệ thống thực, pattern này có thể dùng cho context nhỏ, dependency registry hoặc thông số cấu hình được phân biệt theo kiểu. Nếu cần lưu `List<String>` và `List<Integer>` như hai khóa riêng, class token đơn thuần là không đủ, như phần tiếp theo.

## 9. Giới hạn quan trọng: type erasure và `Class<T>`

Generics của Java sử dụng **type erasure**: phần lớn đối số kiểu generic không được giữ như một phần của danh tính kiểu đối tượng khi chương trình chạy.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

public class ErasureDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        List<Integer> scores = new ArrayList<>();

        System.out.println(names.getClass() == scores.getClass()); // true
        System.out.println(names.getClass() == ArrayList.class);   // true
    }
}
```

Cả hai danh sách là instance của cùng một **lớp runtime `ArrayList`**. Thông tin đối số `String` hoặc `Integer` ở cách khai báo biến không biến thành hai đối tượng `Class` riêng.

**Những điều không thể suy ra bằng `Class<T>` đơn thuần:**

- Không có class literal `List<String>.class`. Có thể viết `List.class`, nhưng nó đại diện cho **kiểu thô `List`**.
- Không dùng `instanceof List<String>` để phân biệt `List<String>` và `List<Integer>`; phép kiểm tra runtime phải hướng tới kiểu có thể kiểm tra được, ví dụ `instanceof List<?>`.
- `List.class.isInstance(value)` chỉ xác nhận đối tượng là một `List`, không kiểm tra kiểu của từng phần tử.
- `Class<T>.cast` không đảm bảo phần tử bên trong collection thỏa mãn một tham số generic đã bị erasure.

Do đó, `Class<T>` phù hợp khi cần nhận diện một **kiểu runtime có class token riêng**. Để mô tả chính xác một kiểu có cấu trúc như `Map<String, List<Integer>>`, cần xem xét hệ thống `java.lang.reflect.Type` hoặc một cơ chế **type token giữ thông tin generic** của thư viện tương ứng.

### Generic vẫn có thể hiện diện ở khai báo

Dù kiểu đối số thường bị erasure khỏi đối tượng, reflection có thể đọc **thông tin generic đã khai báo** trên trường hoặc phương thức, nếu metadata chữ ký generic tương ứng còn trong class file:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;

public class DeclaredGenericDemo {
    static class Settings {
        List<String> labels;
    }

    public static void main(String[] args) throws NoSuchFieldException {
        Field field = Settings.class.getDeclaredField("labels");
        Type declaredType = field.getGenericType();

        System.out.println(declaredType.getTypeName());
        // java.util.List<java.lang.String>

        if (declaredType instanceof ParameterizedType) {
            ParameterizedType p = (ParameterizedType) declaredType;
            Type itemType = p.getActualTypeArguments()[0];

            System.out.println(itemType.getTypeName());
            // java.lang.String
        }
    }
}
```

Sự khác nhau nằm ở **nơi reflection nhìn vào**:

| Nơi quan sát | Có thể lấy gì? |
| --- | --- |
| `object.getClass()` | Kiểu runtime thực tế của đối tượng, ví dụ `ArrayList` |
| `field.getType()` | Class token kiểu trường sau erasure, ví dụ `List.class` |
| `field.getGenericType()` | Khai báo generic của trường, ví dụ `List<String>` nếu có metadata tương ứng |

**Không nhầm:** đọc được khai báo `List<String>` trên trường không có nghĩa mọi đối tượng `List` được truyền vào runtime đều được JVM tự kiểm tra từng phần tử là `String`.

## 10. Các trường hợp đặc biệt của quan hệ `Class` và đối tượng

### 10.1. Kiểu nguyên thủy và `void`

`int.class`, `boolean.class`, `void.class` đều là class literal hợp lệ. Tuy nhiên, không có một instance Java thông thường kiểu nguyên thủy mà ta gọi trực tiếp `getClass()` như đối tượng tham chiếu:

```java
Class<?> intType = int.class;
Class<?> boxedType = Integer.class;

System.out.println(intType == boxedType);          // false
System.out.println(intType.isPrimitive());         // true
System.out.println(boxedType.isPrimitive());       // false
```

**Autoboxing** có thể chuyển một giá trị `int` thành `Integer`, nhưng việc đó không làm `int.class` và `Integer.class` trở thành cùng một class token. Chọn `Integer.class` khi API đang xử lý đối tượng wrapper, và `int.class` khi cần mô tả chữ ký dùng kiểu nguyên thủy.

### 10.2. Mảng có class token riêng

```java
Class<String[]> stringsType = String[].class;

String[] values = {"A", "B"};
System.out.println(values.getClass() == stringsType); // true
System.out.println(stringsType.isArray());             // true
System.out.println(stringsType.getComponentType());    // class java.lang.String
```

`String[].class` khác `String.class`. Với mảng đa chiều, `getComponentType()` trả về kiểu của một chiều ít hơn.

### 10.3. Class token không phụ thuộc vào việc có instance hay không

Một kiểu có thể chỉ tồn tại như metadata để mô tả tham số, annotation hoặc class được tải, ngay cả khi chưa tạo đối tượng nào của kiểu đó. Đây là lý do API có thể nhận `Class<SomeService>` để kiểm tra hoặc đăng ký kiểu trước khi có instance.

## 11. Những lỗi thường gặp

| Lỗi | Vì sao xảy ra? | Cách khắc phục |
| --- | --- | --- |
| Cho rằng `String.class` là một instance `String` | `String.class` có kiểu `Class<String>`, biểu diễn metadata kiểu | Phân biệt instance và class token |
| Cho rằng `pet.getClass()` luôn là `Animal.class` vì `pet` khai báo `Animal` | `getClass()` trả về **kiểu runtime**, có thể là `Dog` | Phân biệt kiểu khai báo và kiểu runtime |
| Gán `Integer.class` cho `Class<Number>` | Generic là bất biến, không hiệp biến | Dùng `Class<? extends Number>` |
| So sánh `obj.getClass() == Base.class` khi muốn chấp nhận lớp con | `==` chỉ kiểm tra cùng kiểu runtime | Dùng `Base.class.isInstance(obj)` hoặc `instanceof` |
| Đảo thứ tự `isAssignableFrom` | Phương thức kiểm tra khả năng gán từ lớp phải sang lớp trái | Đọc `Target.class.isAssignableFrom(Source.class)` |
| Dùng `Class.cast` để chuyển chuỗi thành số | `cast` chỉ kiểm tra ép kiểu, không phân tích chuỗi | Dùng API parse như `Integer.parseInt` khi đó là nhu cầu |
| Mong `List<String>.class` tồn tại | Erasure và giới hạn của class literal | Dùng `List.class` cho kiểu raw runtime hoặc `Type` để mô tả khai báo generic |
| Gọi `getClass()` trên biến `null` | Không thể gọi phương thức trên tham chiếu `null` | Kiểm tra null hoặc dùng class literal khi biết kiểu |
| Dùng `Class.newInstance()` cho mã mới | API này đã deprecated, xử lý ngoại lệ và constructor kém rõ ràng | Dùng `getDeclaredConstructor().newInstance()` |
| Tự động nạp và khởi tạo bất cứ tên lớp nào từ đầu vào tự do | Khó kiểm soát kiểu và quá trình khởi tạo | Chọn kiểu qua registry/allowlist và kiểm tra quan hệ với interface mong đợi |

Một số lỗi phản ánh **hợp đồng kiểu không rõ ràng** hơn là vấn đề của reflection. Với API thông thường, nếu đã biết kiểu và hành vi ở biên dịch, dùng generic, interface, constructor hoặc factory trực tiếp sẽ dễ bảo trì hơn việc nạp lớp bằng tên chuỗi.

## 12. Bài tập thực hành

**Bài 1 — Phân biệt kiểu khai báo và kiểu runtime.** Khai báo `Animal a = new Dog();`. In `Animal.class.getName()`, `a.getClass().getName()` và kiểm tra `Animal.class.isInstance(a)`. Giải thích vì sao kết quả hai tên kiểu khác nhau.

**Bài 2 — Chọn generic token.** Viết hàm `boolean isNumber(Object value, Class<? extends Number> type)` sử dụng `type.isInstance(value)`. Truyền `Integer.class` và `Double.class`; vì sao `Class<Number> type = Integer.class` không hợp lệ?

**Bài 3 — Tạo đối tượng.** Viết phương thức `<T> T create(Class<T> type)` bằng `getDeclaredConstructor().newInstance()`. Thử với lớp có constructor `public` không tham số, rồi với lớp chỉ có constructor nhận tham số. Giải thích lỗi reflection khi không có constructor phù hợp.

**Bài 4 — Kiểm tra ép kiểu.** Cho `Object value = "42";`. Thử `String.class.cast(value)`, `Integer.class.isInstance(value)` và `Integer.class.cast(value)`. Vì sao `cast` không giống một hàm parse?

**Bài 5 — Erasure.** Tạo `List<String>` và `List<Integer>` đều bằng `new ArrayList<>()`. So sánh `getClass()` của hai đối tượng. Sau đó khai báo trường `List<String> names` và dùng `Field.getGenericType()` để đọc thông tin kiểu generic từ **khai báo trường**. Diễn giải sự khác nhau giữa hai kết quả reflection.

## 13. Ghi nhớ

- **`Class<T>` là đối tượng mô tả một kiểu runtime**, không phải instance của kiểu `T`. Tính generic của `Class<T>` giúp liên kết class token với tham số và giá trị trả về trong API.
- **`TypeName.class`** dùng khi biết kiểu từ mã nguồn; **`obj.getClass()`** lấy kiểu runtime thực tế của một đối tượng; **`Class.forName`** dùng tên kiểu tại runtime và trả `Class<?>`.
- **`Class<T>` không hiệp biến**: `Class<Integer>` không phải `Class<Number>`. Dùng `Class<? extends Number>` hoặc `Class<?>` khi cần biểu đạt phạm vi kiểu phù hợp.
- `isInstance`, `cast`, `isAssignableFrom` và `asSubclass` phục vụ những câu hỏi khác nhau về **đối tượng, kiểu và kế thừa**.
- `Class<T>` có thể dùng làm **type token** để tạo đối tượng, tìm thành phần hoặc đọc/ghi dữ liệu có kiểu; khi khởi tạo bằng reflection, dùng `getDeclaredConstructor().newInstance()` với kiểm soát ngoại lệ phù hợp.
- **Type erasure** khiến `List<String>` và `List<Integer>` không có class token runtime riêng. Khi cần xem khai báo generic của trường/phương thức, sử dụng `Type` và các API reflection generic tương ứng.

