# Nhận diện lớp enum và danh sách hằng enum bằng reflection trong Java

Khi viết ứng dụng thông thường, ta biết trước tên của một kiểu `enum` và có thể gọi `OrderStatus.values()` để lấy các hằng. Nhưng một thư viện dùng reflection, trình sinh giao diện hoặc bộ xử lý cấu hình đôi khi chỉ nhận được `Class<?>`. Khi đó, chương trình phải xác định **kiểu được mô tả có phải một enum hay không**, và nếu đúng, **những hằng enum nào đang được khai báo**.

Hai API trọng tâm là:

- `Class.isEnum()`: kiểm tra đối tượng `Class<?>` có đại diện cho **một kiểu enum được khai báo** hay không.
- `Class.getEnumConstants()`: trả về **mảng các hằng enum theo thứ tự khai báo**, hoặc `null` nếu đối tượng `Class` không đại diện cho một kiểu enum.

Bài thuộc chương **Reflection generic** trong module `JAVA_VERSION_JAVA5`. Reflection và enum được hỗ trợ từ Java 5; những API này vẫn hữu ích trong Java hiện đại để tạo form, đọc cấu hình, xây dựng bộ đăng ký và kiểm tra metadata một cách an toàn về kiểu. Các ví dụ tập trung vào kỹ thuật còn áp dụng hiện nay, đồng thời làm rõ những trường hợp dễ nhầm khi enum có thân lớp riêng cho từng hằng.

## 1. Phân biệt enum, hằng enum và đối tượng `Class`

Xét khai báo:

```java
enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
```

Ở đây:

1. `OrderStatus` là **kiểu enum**.
2. `OrderStatus.PAID` là **một hằng enum**, tức một đối tượng của kiểu `OrderStatus`.
3. `OrderStatus.class` là **đối tượng `Class<OrderStatus>`** mô tả kiểu `OrderStatus` tại runtime.

Không nên nhầm việc kiểm tra **kiểu enum** với việc kiểm tra **một giá trị có phải hằng enum**:

```java
Class<OrderStatus> type = OrderStatus.class;
OrderStatus value = OrderStatus.PAID;

System.out.println(type.isEnum());               // true
System.out.println(value instanceof Enum<?>);    // true
System.out.println(value.getDeclaringClass()
    == OrderStatus.class);                        // true
```

`isEnum()` áp dụng cho `Class`; `instanceof Enum<?>` áp dụng cho **đối tượng**; `getDeclaringClass()` áp dụng cho **một hằng enum** và cho biết kiểu enum khai báo hằng đó.

## 2. Nhận diện kiểu enum bằng `Class.isEnum()`

`Class.isEnum()` trả về `true` khi đối tượng `Class` đại diện cho một kiểu enum thực sự, kể cả kiểu enum không có hằng nào. Các kiểu thông thường, interface, array và bản thân `java.lang.Enum` đều không phải **khai báo enum cụ thể**.

```java
public class IsEnumDemo {
    enum Priority {
        LOW, MEDIUM, HIGH
    }

    enum Empty {
    }

    public static void main(String[] args) {
        System.out.println(Priority.class.isEnum()); // true
        System.out.println(Empty.class.isEnum());    // true
        System.out.println(String.class.isEnum());   // false
        System.out.println(Enum.class.isEnum());     // false
        System.out.println(Priority[].class.isEnum()); // false
    }
}
```

Điểm quan trọng là `Enum.class` chính là **lớp cơ sở** của mọi enum, nhưng `Enum.class.isEnum()` vẫn là `false`. Mặt khác, việc một kiểu kế thừa gián tiếp từ `Enum` cũng không nhất thiết có nghĩa đối tượng `Class` đó chính là kiểu enum khai báo, đặc biệt khi có thân lớp riêng của hằng (xem mục 5).

**Đừng thay `isEnum()` bằng `Enum.class.isAssignableFrom(candidate)` nếu mục tiêu là nhận diện kiểu enum khai báo.** `isAssignableFrom` chỉ kiểm tra quan hệ kiểu; phép kiểm tra này còn chấp nhận chính `Enum.class` và các lớp con vô danh của hằng enum.

## 3. Lấy danh sách hằng bằng `getEnumConstants()`

Chữ ký của phương thức:

```java
public T[] getEnumConstants()
```

Khi có `Class<T>` là kiểu enum, `getEnumConstants()` trả về một mảng `T[]`. Với class không phải enum, kết quả là `null`, **không phải mảng rỗng**.

**Ví dụ chạy độc lập:**

```java
import java.util.Arrays;

public class EnumConstantsDemo {
    enum OrderStatus {
        NEW, PAID, SHIPPED, CANCELLED
    }

    enum Empty {
    }

    public static void main(String[] args) {
        Class<OrderStatus> type = OrderStatus.class;
        OrderStatus[] constants = type.getEnumConstants();

        System.out.println(Arrays.toString(constants));
        // [NEW, PAID, SHIPPED, CANCELLED]

        System.out.println(Empty.class.isEnum()); // true
        System.out.println(Empty.class.getEnumConstants().length); // 0

        System.out.println(String.class.getEnumConstants() == null);
        // true
    }
}
```

Mảng kết quả có các tính chất:

- Chứa **tất cả hằng enum được khai báo**, theo **thứ tự xuất hiện trong khai báo**.
- Khi enum không có hằng nào, mảng có độ dài **`0`**.
- Khi kiểu không phải enum, phương thức trả về **`null`**.
- Có kiểu `OrderStatus[]` nếu type token có kiểu `Class<OrderStatus>`; với `Class<?>`, kiểu biên dịch của các phần tử thường chưa đủ cụ thể cho mục đích nghiệp vụ.
- Đây là một mảng kết quả dành cho bên gọi; việc thay đổi phần tử trong mảng này không tạo hoặc xóa các hằng của kiểu enum.

Thứ tự khai báo giúp trình bày danh sách nhất quán trong giao diện, nhưng **không nên sử dụng thứ tự/`ordinal()` làm định danh bền vững trong cơ sở dữ liệu**: thêm hoặc sắp xếp lại hằng có thể làm thứ tự thay đổi.

## 4. Khi chỉ có `Class<?>`: kiểm tra trước, rồi xử lý các hằng

Một công cụ tổng quát thường nhận `Class<?>` thay cho `Class<MyEnum>`. Hãy bảo vệ lệnh đọc mảng bằng `isEnum()`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class EnumInspector {
    private EnumInspector() {
    }

    public static List<String> constantNames(Class<?> candidate) {
        Objects.requireNonNull(candidate, "candidate");
        if (!candidate.isEnum()) {
            throw new IllegalArgumentException(
                "Kiểu không phải enum: " + candidate.getName()
            );
        }

        Object[] constants = candidate.getEnumConstants();
        List<String> names = new ArrayList<>(constants.length);

        for (Object constant : constants) {
            Enum<?> value = (Enum<?>) constant;
            names.add(value.name());
        }
        return List.copyOf(names);
    }

    enum Priority {
        LOW, MEDIUM, HIGH
    }

    public static void main(String[] args) {
        System.out.println(constantNames(Priority.class));
        // [LOW, MEDIUM, HIGH]

        // constantNames(String.class);
        // -> IllegalArgumentException
    }
}
```

Vì `isEnum()` đã xác nhận kiểu là enum, từng đối tượng trong mảng có thể được xử lý qua `Enum<?>` mà không cần giả định một kiểu enum nghiệp vụ cụ thể. Các phương thức `name()` và `ordinal()` được định nghĩa chung trên `java.lang.Enum`.

Trả về `List.copyOf(names)` tạo danh sách không thể sửa qua tham chiếu nhận được; cách này phù hợp khi muốn cung cấp danh sách tên enum như **metadata chỉ đọc**. `List.copyOf` có từ Java 10, và mã này hướng tới Java hiện đại; cách nhận diện enum vẫn dựa trên API đã có từ Java 5.

Không nên dùng `candidate.getEnumConstants().length` trực tiếp khi chưa kiểm tra kiểu, vì class không phải enum trả về `null` và sẽ gây `NullPointerException`.

## 5. Trường hợp đặc biệt: thân lớp riêng của từng hằng enum

Một hằng enum có thể có **thân lớp riêng** (*constant-specific class body*) để triển khai hành vi khác những hằng còn lại:

```java
public class EnumSubclassDemo {
    enum Operation {
        ADD {
            @Override
            int apply(int left, int right) {
                return left + right;
            }
        },
        MULTIPLY {
            @Override
            int apply(int left, int right) {
                return left * right;
            }
        };

        abstract int apply(int left, int right);
    }

    public static void main(String[] args) {
        Operation operation = Operation.ADD;

        System.out.println(Operation.class.isEnum()); // true
        System.out.println(operation.getClass().isEnum()); // false
        System.out.println(operation.getClass().getEnumConstants() == null);
        // true

        System.out.println(operation.getDeclaringClass()
            == Operation.class); // true

        System.out.println(operation.getDeclaringClass().isEnum()); // true
        System.out.println(operation.apply(2, 3)); // 5
    }
}
```

Vì `ADD` có thân lớp riêng, `operation.getClass()` mô tả **lớp con vô danh** dùng để triển khai hành vi riêng của hằng. Lớp con đó không phải **kiểu enum được khai báo**, nên `isEnum()` trả `false` và `getEnumConstants()` trả `null`.

Muốn biết **tất cả hằng của cùng một kiểu enum** từ một đối tượng `Enum<?>`, hãy bắt đầu bằng:

```java
Enum<?> value = EnumSubclassDemo.Operation.ADD;
Class<?> enumType = value.getDeclaringClass();
Object[] all = enumType.getEnumConstants();

System.out.println(all.length); // 2
```

**Quy tắc cần nhớ:** `value.getDeclaringClass()` là lựa chọn đúng khi cần kiểu enum khai báo một hằng. `value.getClass()` trả về lớp runtime thực tế, có thể là lớp con vô danh và không phù hợp cho việc lấy danh sách enum.

## 6. `values()` và `getEnumConstants()`: giống nhau ở đâu, khác nhau ở đâu?

Mọi khai báo enum có phương thức `values()` do trình biên dịch cung cấp:

```java
OrderStatus[] values = OrderStatus.values();
```

Trong khi đó, đối tượng `Class<OrderStatus>` có phương thức reflection chung:

```java
OrderStatus[] constants = OrderStatus.class.getEnumConstants();
```

| Tiêu chí | `OrderStatus.values()` | `OrderStatus.class.getEnumConstants()` |
| --- | --- | --- |
| Kiểu enum có biết trước trong mã không? | Có, viết rõ `OrderStatus` | Có thể có hoặc chỉ giữ `Class<?>` ở runtime |
| Phương thức nằm ở đâu? | Phương thức static do compiler sinh cho enum cụ thể | Phương thức thực thể trên `java.lang.Class` |
| Kết quả với enum | Mảng các hằng theo thứ tự khai báo | Mảng các hằng theo thứ tự khai báo |
| Kết quả với kiểu không phải enum | Không có `values()` tương ứng | `null` |
| Tình huống thường dùng | Mã nghiệp vụ biết kiểu enum | Framework, reflection, code dùng kiểu động |

Khi đã biết tên enum trong mã nguồn, `values()` thường đơn giản và dễ đọc hơn. Khi chỉ có `Class<?>`, `getEnumConstants()` tránh phải cố tìm và gọi phương thức `values` bằng reflection.

Không cần gọi `getDeclaredMethod("values")` chỉ để lấy hằng enum. `Class.getEnumConstants()` đã cung cấp API có chủ đích cho nhu cầu này.

## 7. Phương thức generic: giữ được kiểu enum trong API

Khi bên gọi có `Class<E>` với ràng buộc `E extends Enum<E>`, có thể viết một API trả về đúng kiểu phần tử:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public final class EnumCatalog {
    private EnumCatalog() {
    }

    public static <E extends Enum<E>> List<E> constants(
            Class<E> enumType) {
        Objects.requireNonNull(enumType, "enumType");
        E[] constants = enumType.getEnumConstants();

        if (constants == null) {
            throw new IllegalArgumentException(
                "Đối số phải là kiểu enum được khai báo"
            );
        }
        return List.copyOf(Arrays.asList(constants));
    }

    enum Level {
        BASIC, STANDARD, PREMIUM
    }

    public static void main(String[] args) {
        List<Level> levels = constants(Level.class);
        System.out.println(levels); // [BASIC, STANDARD, PREMIUM]
    }
}
```

Những điểm quan trọng:

- `<E extends Enum<E>>` diễn đạt quan hệ generic của các kiểu enum trong Java.
- `Class<E>` đóng vai trò **type token**, giúp trình biên dịch suy ra kiểu `List<Level>` từ `Level.class`.
- `getEnumConstants()` có kiểu trả về `E[]` nhờ thông tin generic của `Class<E>`.
- `List.copyOf(...)` trả về danh sách chỉ đọc theo hợp đồng và không cho phép sửa các phần tử trong danh sách.
- Việc kiểm tra kết quả `null` vẫn hữu ích ở ranh giới với mã dùng raw type hoặc thao tác phản chiếu không kiểm soát đầy đủ kiểu.

Không có kiểu `Class<List<Level>>` thông qua literal `List<Level>.class`. Reflection của enum cho phép biết **tập hằng của enum cụ thể**, nhưng không làm biến mất giới hạn *type erasure* của generics.

## 8. Đọc thêm metadata từ hằng bằng `Field.isEnumConstant()`

`getEnumConstants()` là cách phù hợp nhất nếu chỉ cần **danh sách hằng**. Khi cần kiểm tra metadata trên từng **khai báo hằng** (ví dụ annotation `@Deprecated` hoặc một annotation nghiệp vụ), có thể dùng `Field` và `Field.isEnumConstant()`.

```java
import java.lang.reflect.Field;

public class EnumFieldsDemo {
    enum PaymentState {
        CREATED,
        CONFIRMED,
        CANCELLED;

        private final String group = "payment";
    }

    public static void main(String[] args) {
        for (Field field : PaymentState.class.getDeclaredFields()) {
            if (field.isEnumConstant()) {
                System.out.println(field.getName());
            }
        }
    }
}
```

Kết quả gồm ba tên `CREATED`, `CONFIRMED`, `CANCELLED`. Trường `group` không phải một hằng enum nên `isEnumConstant()` là `false`.

Phân biệt:

| API | Dùng để làm gì? |
| --- | --- |
| `Class.getEnumConstants()` | Lấy đối tượng của mọi hằng enum, đúng thứ tự khai báo |
| `Field.isEnumConstant()` | Nhận diện một field có phải khai báo hằng enum hay không |
| `Field.getAnnotation(...)` | Đọc annotation gắn vào một khai báo field, gồm hằng enum |
| `Enum.name()` | Lấy tên khai báo của một hằng enum |
| `Enum.getDeclaringClass()` | Lấy kiểu enum khai báo hằng |

Thứ tự trả về của `getDeclaredFields()` **không có cam kết theo thứ tự khai báo**. Nếu cần thứ tự enum để hiển thị, sử dụng `getEnumConstants()`; chỉ dùng `Field` để bổ sung metadata của hằng tương ứng.

Ví dụ ghép **hằng và annotation**:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.reflect.Field;

public class EnumAnnotationDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @interface Label {
        String value();
    }

    enum State {
        @Label("Mới tạo") NEW,
        @Label("Đã xử lý") DONE
    }

    public static void main(String[] args)
            throws NoSuchFieldException {
        for (State constant : State.class.getEnumConstants()) {
            Field field = State.class.getDeclaredField(constant.name());
            Label label = field.getAnnotation(Label.class);
            System.out.println(constant.name() + ": " + label.value());
        }
    }
}
```

Trong trường hợp này, annotation `@Label` có retention `RUNTIME` nên reflection đọc được. Cần kiểm tra `label != null` nếu không thể bảo đảm mọi hằng đều có annotation. Với metadata bắt buộc, thiếu annotation nên được xử lý thành lỗi cấu hình rõ ràng, tránh `NullPointerException` khi gọi `label.value()`.

## 9. Tìm hằng theo tên: `Enum.valueOf` và quy tắc đặt tên

Để tìm một hằng khi **đã biết kiểu enum**, không cần tự duyệt mảng:

```java
enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}

OrderStatus status =
    Enum.valueOf(OrderStatus.class, "PAID");

System.out.println(status == OrderStatus.PAID); // true
```

`Enum.valueOf(Class<T>, String)` nhận một type token `Class<T>` với `T extends Enum<T>` và tìm hằng theo **tên khai báo chính xác**, phân biệt chữ hoa/chữ thường. Nếu tên không tồn tại hoặc rỗng, nó ném `IllegalArgumentException`; nếu tên truyền vào là `null` thì ném `NullPointerException`.

```java
// Không tìm thấy "paid" vì tên đúng là "PAID":
// Enum.valueOf(OrderStatus.class, "paid");
```

Có thể bọc logic xử lý dữ liệu đầu vào:

```java
import java.util.Optional;

public final class EnumParser {
    private EnumParser() {
    }

    public static <E extends Enum<E>> Optional<E> find(
            Class<E> enumType, String name) {
        if (enumType == null || name == null) {
            return Optional.empty();
        }
        try {
            return Optional.of(Enum.valueOf(enumType, name));
        } catch (IllegalArgumentException ignored) {
            return Optional.empty();
        }
    }
}
```

Phương thức trên giữ **so khớp chính xác**, không tự chuyển chữ hoa/thường. Nếu hệ thống có quy tắc chấp nhận `paid` hay `Paid`, việc chuẩn hóa dữ liệu đầu vào phải được xác định rõ. Trong hệ thống có mã bên ngoài cần giữ tương thích lâu dài, nên dùng **mã định danh tường minh cho từng hằng** hoặc bảng ánh xạ riêng thay vì mặc định lưu `ordinal()` hoặc dựa mãi vào tên enum có thể bị đổi khi refactor.

### `name()` khác `toString()`

`name()` trả về **tên khai báo** của hằng. `toString()` có thể được override để trả về nhãn thân thiện:

```java
enum Result {
    SUCCESS {
        @Override
        public String toString() {
            return "Thành công";
        }
    },
    FAILED
}

System.out.println(Result.SUCCESS.name());     // SUCCESS
System.out.println(Result.SUCCESS.toString()); // Thành công
```

`Enum.valueOf(Result.class, "Thành công")` sẽ **không** tìm thấy hằng, vì nó sử dụng tên khai báo `SUCCESS` chứ không dùng kết quả `toString()`. Khi hiển thị cho người dùng, nhãn có thể được quốc tế hóa riêng; khi nhận diện hằng trong Java, dùng `name()` hoặc mã ổn định mà API quy định.

## 10. Lớp enum được nạp động: kiểm tra trước khi sử dụng

Trong một số ứng dụng, tên lớp được đọc từ một cấu hình **đáng tin cậy**. Có thể nhận `Class<?>` bằng `Class.forName(...)` rồi kiểm tra:

```java
public final class ConfiguredEnumInspector {
    private ConfiguredEnumInspector() {
    }

    public static String[] enumNames(String className)
            throws ClassNotFoundException {
        Class<?> candidate = Class.forName(className);

        if (!candidate.isEnum()) {
            throw new IllegalArgumentException(
                "Không phải kiểu enum: " + className
            );
        }

        Object[] values = candidate.getEnumConstants();
        String[] names = new String[values.length];
        for (int i = 0; i < values.length; i++) {
            names[i] = ((Enum<?>) values[i]).name();
        }
        return names;
    }
}
```

`Class.forName(String)` có thể kích hoạt khởi tạo lớp khi class được nạp. Không nên để người dùng tùy ý chỉ định tên class để ứng dụng tải và khởi tạo mà không có quy tắc giới hạn rõ ràng. Đối với cấu hình nội bộ, có thể đăng ký trước những enum cho phép sử dụng bằng `Map<String, Class<? extends Enum<?>>>` hoặc một registry tương đương, rồi thao tác trên type token đã được xác thực.

**Không nhầm kiểm tra enum với xác minh dữ liệu đầu vào.** Biết một class là enum chưa bảo đảm một chuỗi cấu hình khớp tên hằng, một hằng có annotation bắt buộc hoặc một thao tác nghiệp vụ có quyền sử dụng hằng đó. Những kiểm tra bổ sung phải được thực hiện theo hợp đồng của ứng dụng.

## 11. Liên hệ với `EnumSet` và `EnumMap`

Khi một kiểu enum đã biết ở compile time, các collection chuyên biệt là lựa chọn tự nhiên:

```java
import java.util.EnumMap;
import java.util.EnumSet;

enum Permission {
    READ, WRITE, DELETE
}

EnumSet<Permission> all = EnumSet.allOf(Permission.class);

EnumMap<Permission, String> descriptions =
    new EnumMap<>(Permission.class);
descriptions.put(Permission.READ, "Đọc dữ liệu");
descriptions.put(Permission.WRITE, "Ghi dữ liệu");
descriptions.put(Permission.DELETE, "Xóa dữ liệu");
```

`EnumSet.allOf(Permission.class)` cũng tạo tập chứa mọi hằng enum, nhưng kết quả là **một `EnumSet<Permission>` có thể thay đổi**, trong khi `Permission.class.getEnumConstants()` trả về **mảng `Permission[]`**. Chọn API theo mục đích: **metadata**, **tập quyền**, hay **ánh xạ khóa enum**.

Nếu chỉ có `Class<?>` từ reflection và cần tạo `EnumSet`/`EnumMap` có kiểu cụ thể, hãy thiết kế API generic phù hợp hoặc chuyển việc tạo collection cho thành phần biết rõ kiểu enum. Tránh ép kiểu unchecked chỉ để làm vừa chữ ký.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `getEnumConstants()` trả `null` rồi gọi `length` | Kiểu truyền vào không phải enum | Kiểm tra `isEnum()` trước |
| `getClass().isEnum()` là `false` dù đang cầm một hằng enum | Hằng có thân lớp riêng, runtime class là lớp con vô danh | Dùng `getDeclaringClass()` |
| `Enum.class.isEnum()` là `false` | `Enum` là lớp cơ sở, không phải khai báo enum | Dùng token của enum cụ thể |
| `Enum.class.isAssignableFrom(type)` trả `true` cho trường hợp không mong muốn | Chỉ kiểm tra quan hệ kế thừa | Dùng `Class.isEnum()` để nhận diện enum khai báo |
| `getDeclaredFields()` xuất hiện cả field thường hoặc field nội bộ | Quét toàn bộ field của class | Lọc bằng `Field.isEnumConstant()`; nếu chỉ cần hằng, dùng `getEnumConstants()` |
| Không tìm thấy hằng bằng `Enum.valueOf` | Sai tên, khác chữ hoa/thường hoặc dùng nhãn `toString()` | So khớp `name()` hoặc mã ánh xạ rõ ràng |
| Tên hằng/`ordinal()` đã lưu bị thay đổi ý nghĩa | Sửa thứ tự hoặc đổi tên hằng | Dùng mã ngoài ổn định khi cần lưu trữ lâu dài |
| Cố truyền `Class<?>` vào API đòi `Class<E extends Enum<E>>` | Không đủ thông tin kiểu tại compile time | Dùng API generic/type token đúng giới hạn hoặc duyệt `Enum<?>` |
| Reflection đọc thiếu annotation trên hằng | Annotation không dùng `RUNTIME` hoặc field không có annotation | Khai báo retention đúng và xử lý trường hợp thiếu |
| Duyệt theo thứ tự `getDeclaredFields()` | Reflection không cam kết thứ tự field | Duyệt `getEnumConstants()` khi cần thứ tự khai báo |

## 13. Bài tự luyện: nhận diện đúng enum

Xét mã sau:

```java
enum Mode {
    BASIC,
    CUSTOM {
        @Override
        String label() {
            return "Tùy chỉnh";
        }
    };

    String label() {
        return name();
    }
}

Class<?> first = Mode.class;
Class<?> second = Mode.CUSTOM.getClass();
Class<?> third = Mode.CUSTOM.getDeclaringClass();
```

Hãy dự đoán kết quả của:

1. `first.isEnum()`.
2. `second.isEnum()`.
3. `third.isEnum()`.
4. `second.getEnumConstants() == null`.
5. `third.getEnumConstants().length`.
6. `Mode.CUSTOM.toString()` và `Mode.CUSTOM.name()`.

**Đáp án:**

| Câu | Kết quả | Giải thích |
| --- | --- | --- |
| 1 | `true` | `Mode.class` đại diện cho khai báo enum |
| 2 | `false` | `CUSTOM` có lớp con vô danh do thân lớp riêng tạo ra |
| 3 | `true` | `getDeclaringClass()` trả `Mode.class` |
| 4 | `true` | Lớp con vô danh không phải một kiểu enum khai báo |
| 5 | `2` | Enum `Mode` có hai hằng `BASIC` và `CUSTOM` |
| 6 | `CUSTOM` và `CUSTOM` | `toString()` không bị override trong ví dụ, nên dùng tên mặc định; `label()` mới trả "Tùy chỉnh" |

**Bài mở rộng:** viết hàm `List<String> names(Class<?> candidate)` dùng `isEnum()` và `getEnumConstants()`, trả danh sách tên không thể sửa khi kiểu hợp lệ. Kiểm tra lần lượt với `Mode.class`, `String.class`, `Mode.CUSTOM.getClass()` và `Mode.CUSTOM.getDeclaringClass()`. Giải thích vì sao hai giá trị cuối dẫn tới kết quả khác nhau.

## 14. Ghi nhớ khi áp dụng trong Java hiện đại

1. **Kiểm tra kiểu enum khai báo:** dùng `Class.isEnum()` với type token đang có.
2. **Lấy tất cả hằng:** dùng `Class.getEnumConstants()`; kiểm tra `null` cho kiểu không phải enum, và dùng độ dài `0` để nhận biết enum rỗng.
3. **Đang có một hằng enum:** dùng `Enum.getDeclaringClass()` để lấy kiểu enum gốc; không dựa vào `getClass()` nếu hằng có thân lớp riêng.
4. **Kiểu enum đã biết trong mã:** ưu tiên `MyEnum.values()`; với type token động, dùng `getEnumConstants()`.
5. **Cần metadata trên khai báo hằng:** dùng `Field.isEnumConstant()` và `Field.getAnnotation(...)`; không dựa vào thứ tự của `getDeclaredFields()`.
6. **Tìm một hằng theo tên:** dùng `Enum.valueOf(MyEnum.class, name)` và xử lý tên sai; phân biệt `name()` với `toString()` và tránh lưu `ordinal()` làm định danh bền vững.
7. **Xây dựng API generic:** truyền `Class<E>` với `E extends Enum<E>` để trình biên dịch bảo toàn kiểu phần tử, chỉ dùng reflection khi cần làm việc với kiểu chưa biết trước.

Hiểu rõ sự khác biệt giữa **kiểu enum được khai báo**, **đối tượng hằng enum** và **lớp runtime của một hằng có thân lớp riêng** là nền tảng để dùng reflection chính xác. `isEnum()` và `getEnumConstants()` cung cấp cách nhận diện và liệt kê enum trực tiếp, rõ ràng, vẫn phù hợp cho các công cụ Java hiện nay.
