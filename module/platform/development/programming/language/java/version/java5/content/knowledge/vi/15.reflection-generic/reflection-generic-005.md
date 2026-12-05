# Vai trò của `Type` trong mô hình reflection Java

## 1. Vì sao reflection cần `Type`?

Generics được giới thiệu từ Java 5, giúp Java kiểm tra kiểu của collection, API và các cấu trúc dữ liệu ngay khi biên dịch. Chúng ta có thể khai báo `List<String>`, `Map<String, List<Integer>>` hoặc một phương thức trả về `Optional<User>` thay vì chỉ làm việc với `List`, `Map` và `Optional` không có tham số kiểu.

Khi cần **đọc mô tả kiểu trong mã đã biên dịch** bằng reflection, riêng `Class<?>` chưa đủ: `List<String>` và `List<Integer>` đều có cùng lớp thô là `List.class`, nhưng hai khai báo có **tham số kiểu khác nhau**. Giao diện `java.lang.reflect.Type` là điểm chung để API reflection biểu diễn các kiểu được khai báo, bao gồm tham số kiểu, wildcard, biến kiểu và mảng generic.

Chủ đề này áp dụng trực tiếp trong mã Java hiện đại khi xây dựng công cụ đọc schema, framework ánh xạ JSON, dependency injection, phân tích cấu hình, bộ tạo tài liệu API hoặc annotation processor kết hợp reflection.

Sau bài học, bạn có thể:

- Giải thích vì sao `Type` là **mô hình mô tả kiểu** và `Class<?>` chỉ là một phần của mô hình đó.
- Nhận diện năm dạng chính: `Class<?>`, `ParameterizedType`, `TypeVariable<?>`, `WildcardType` và `GenericArrayType`.
- Lấy và phân tích `Type` từ field, phương thức, tham số, superclass và interface.
- Hiểu giới hạn do **type erasure**: reflection thường quan sát được chữ ký generic đã khai báo, nhưng không thể tự suy ra mọi đối số kiểu của một đối tượng đang chạy.
- Phân biệt `Type` với `AnnotatedType` khi kiểu được gắn annotation.

## 2. `Type` là giao diện gốc của mô hình kiểu trong reflection

`java.lang.reflect.Type` là một **interface**. Các đối tượng đại diện cho kiểu trong mô hình reflection có thể thuộc các dạng khác nhau:

```text
java.lang.reflect.Type
├── Class<?>              Ví dụ: String.class, int.class, String[].class
├── ParameterizedType     Ví dụ: List<String>, Map<String, Integer>
├── TypeVariable<?>       Ví dụ: T trong class Repository<T>
├── WildcardType          Ví dụ: ? extends Number, ? super Integer
└── GenericArrayType      Ví dụ: T[], List<String>[]
```

**Điểm quan trọng:** `Type` không phải một kiểu dữ liệu chứa trực tiếp các phần tử của `List<String>`. Nó là **đối tượng mô tả cấu trúc kiểu** của một vị trí khai báo. Mã xử lý cần nhận diện dạng thực tế rồi truy vấn các thành phần bên trong.

Phương thức `getTypeName()` của `Type` trả tên mô tả kiểu ở dạng chuỗi, hữu ích khi log hoặc trình bày. Tuy nhiên, đừng phân tích cú pháp chuỗi này để hiểu cấu trúc generic; hãy sử dụng đúng các interface tương ứng.

### `Class<?>` cũng là một `Type`

```java
import java.lang.reflect.Type;

Type stringType = String.class;
Type primitiveType = int.class;
Type arrayType = String[].class;

System.out.println(stringType instanceof Class<?>);    // true
System.out.println(primitiveType instanceof Class<?>); // true
System.out.println(arrayType instanceof Class<?>);     // true
```

`Class<?>` mô tả một lớp, interface, kiểu nguyên thủy, `void` hoặc kiểu mảng tương ứng. Khi kiểu cần mô tả đã là một `Class` cụ thể như `String` hoặc `String[]`, không cần đối tượng `ParameterizedType`.

Ngược lại, **`List<String>` không phải một `Class` riêng biệt**: chỉ có `List.class` là đối tượng `Class` biểu diễn lớp thô, còn tham số `String` có thể được mô tả bằng `ParameterizedType` trong chữ ký generic.

## 3. Năm dạng `Type` và thông tin có thể đọc

| Dạng | Ví dụ vị trí khai báo | Cách đọc thông tin |
| --- | --- | --- |
| `Class<?>` | `String name;`, `String[] names;` | `getName()`, `getComponentType()`, `isArray()`, `isPrimitive()`. |
| `ParameterizedType` | `List<String> names;`, `Map<Long, User> users;` | `getRawType()`, `getActualTypeArguments()`, `getOwnerType()`. |
| `TypeVariable<?>` | `T item;` bên trong `class Box<T>` | `getName()`, `getBounds()`, `getGenericDeclaration()`. |
| `WildcardType` | `List<? extends Number> values;` | `getUpperBounds()`, `getLowerBounds()`. |
| `GenericArrayType` | `T[] elements;`, `List<String>[] groups;` | `getGenericComponentType()`. |

Một mô tả kiểu có thể **lồng nhiều lớp**. Ví dụ `Map<String, List<? extends Number>>` có cấu trúc:

```text
ParameterizedType: Map<String, List<? extends Number>>
├── rawType = Map.class
└── actualTypeArguments
    ├── [0] Class: String.class
    └── [1] ParameterizedType: List<? extends Number>
            ├── rawType = List.class
            └── [0] WildcardType
                    └── upperBound = Number.class
```

Muốn kiểm tra ràng buộc `? extends Number`, phải đi qua nhiều tầng. Một lời gọi `getTypeName()` duy nhất cho biết chuỗi dễ đọc nhưng không cung cấp hợp đồng truy vấn từng phần tử của cây kiểu.

## 4. Phân tích `Type` bằng ví dụ Java hoàn chỉnh

Đặt đoạn sau trong tệp `TypeReflectionDemo.java`. Chương trình dùng các API reflection tiêu chuẩn, không cần framework bên ngoài:

```java
import java.lang.reflect.Field;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.lang.reflect.WildcardType;
import java.util.List;
import java.util.Map;

public class TypeReflectionDemo {

    static class Sample<T extends Number & Comparable<T>> {
        Map<String, List<? extends Number>> records;
        List<? super Integer> receiver;
        T current;
        List<String>[] batches;
        String[] labels;
    }

    static void printType(String label, Type type, String indent) {
        System.out.println(indent + label + ": " + type.getTypeName());

        if (type instanceof ParameterizedType) {
            ParameterizedType p = (ParameterizedType) type;
            System.out.println(indent + "  raw: " + p.getRawType());

            Type[] arguments = p.getActualTypeArguments();
            for (int i = 0; i < arguments.length; i++) {
                printType("arg[" + i + "]", arguments[i], indent + "  ");
            }
        } else if (type instanceof WildcardType) {
            WildcardType wildcard = (WildcardType) type;
            for (Type upper : wildcard.getUpperBounds()) {
                System.out.println(indent + "  extends: " + upper.getTypeName());
            }
            for (Type lower : wildcard.getLowerBounds()) {
                System.out.println(indent + "  super: " + lower.getTypeName());
            }
        } else if (type instanceof TypeVariable<?>) {
            TypeVariable<?> variable = (TypeVariable<?>) type;
            System.out.println(indent + "  variable: " + variable.getName());
            for (Type bound : variable.getBounds()) {
                System.out.println(indent + "  bound: " + bound.getTypeName());
            }
        } else if (type instanceof GenericArrayType) {
            GenericArrayType array = (GenericArrayType) type;
            printType(
                    "component", array.getGenericComponentType(), indent + "  ");
        } else if (type instanceof Class<?>) {
            Class<?> clazz = (Class<?>) type;
            System.out.println(indent + "  class: " + clazz.getName());
        }
    }

    public static void main(String[] args) throws NoSuchFieldException {
        for (String fieldName : new String[]{
                "records", "receiver", "current", "batches", "labels"}) {
            Field field = Sample.class.getDeclaredField(fieldName);
            printType(fieldName, field.getGenericType(), "");
        }
    }
}
```

Các điểm cần kiểm chứng từ ví dụ:

1. `records` trả về `ParameterizedType` cho `Map<String, List<? extends Number>>`. Đối số thứ hai lại là `ParameterizedType` chứa một `WildcardType`.
2. `receiver` trả về `ParameterizedType`; đối số `? super Integer` có cận dưới là `Integer.class`. Cận trên mặc định của wildcard này là `Object.class`.
3. `current` có kiểu `T` nên `getGenericType()` trả `TypeVariable<?>` với tên `T`; `getBounds()` chứa `Number` và `Comparable<T>`.
4. `batches` khai báo `List<String>[]` nên kiểu generic là `GenericArrayType` có thành phần là `ParameterizedType`.
5. `labels` là `String[]`, được biểu diễn bởi chính đối tượng `Class<?>` tương ứng với `String[].class`.

**Vì sao `printType` không tự đệ quy qua mọi cận của biến kiểu?** Một số cận có thể tự tham chiếu, ví dụ `E extends Enum<E>`. Một trình duyệt cây `Type` tổng quát cần cơ chế phát hiện chu trình nếu muốn phân tích đệ quy toàn bộ cận, superclass và owner.

## 5. Phân biệt `getType()` và `getGenericType()`

Với field, hai API có ý nghĩa khác nhau:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;

public class FieldTypeDemo {
    static class UserFields {
        List<String> tags;
    }

    public static void main(String[] args) throws NoSuchFieldException {
        Field field = UserFields.class.getDeclaredField("tags");
        Class<?> raw = field.getType();
        Type declared = field.getGenericType();

        System.out.println(raw == List.class); // true
        System.out.println(declared instanceof ParameterizedType); // true
    }
}
```

Trong các API tương tự:

| Vị trí cần phân tích | Kiểu thông thường (erasure) | Thông tin generic |
| --- | --- | --- |
| Field | `Field.getType()` | `Field.getGenericType()` |
| Kiểu trả về phương thức | `Method.getReturnType()` | `Method.getGenericReturnType()` |
| Kiểu tham số phương thức | `Method.getParameterTypes()` | `Method.getGenericParameterTypes()` |
| Ngoại lệ được khai báo | `Method.getExceptionTypes()` | `Method.getGenericExceptionTypes()` |
| Superclass | `Class.getSuperclass()` | `Class.getGenericSuperclass()` |
| Interface triển khai | `Class.getInterfaces()` | `Class.getGenericInterfaces()` |

Khi mục tiêu là phân tích schema của `List<String>`, lựa chọn `getType()` rồi gọi `getTypeName()` **không thể khôi phục `String`**; phải lấy thông tin generic qua `getGenericType()` và phân rã `ParameterizedType`.

Với phương thức, cần chú ý phân biệt hai thứ:

```java
import java.util.List;
import java.util.Map;

class Directory {
    Map<String, List<Integer>> find(List<Long> ids) {
        throw new UnsupportedOperationException();
    }
}
```

`Method.getGenericReturnType()` của `find` mô tả `Map<String, List<Integer>>`; `Method.getGenericParameterTypes()[0]` mô tả `List<Long>`. Nhưng `Method.getReturnType()` chỉ trả `Map.class` và `getParameterTypes()[0]` chỉ trả `List.class`.

## 6. Type erasure: `Type` không khôi phục mọi kiểu runtime

Java generics dùng cơ chế **type erasure**. Khi chạy, hai biến đối tượng được tạo bằng `new ArrayList<String>()` và `new ArrayList<Integer>()` không mang hai đối tượng `Class` khác nhau.

```java
import java.util.ArrayList;
import java.util.List;

// Đặt các câu lệnh trong một phương thức hoặc khối thực thi.
List<String> words = new ArrayList<>();
List<Integer> numbers = new ArrayList<>();

System.out.println(words.getClass() == numbers.getClass()); // true
System.out.println(words.getClass().getTypeParameters().length); // 1: E
```

Lệnh `getTypeParameters()` trên lớp `ArrayList` mô tả **biến kiểu được khai báo** (ví dụ `E`), không trả lời đối tượng `words` có `String` còn `numbers` có `Integer`.

Thông tin generic mà reflection quan sát được chủ yếu đến từ **chữ ký khai báo** còn lưu trong class file. Ví dụ:

```java
class Metadata {
    List<String> names;
}
```

`Metadata.class.getDeclaredField("names").getGenericType()` cho biết field được **khai báo** là `List<String>`. Nó không kiểm tra hoặc chứng minh rằng tất cả đối tượng thực tế được gán vào field trong quá trình chạy đều chỉ chứa `String`, nhất là khi chương trình sử dụng raw type hoặc unchecked conversion.

**Kết luận thực dụng:** `Type` giúp mô tả chữ ký generic; không phải bằng chứng rằng dữ liệu runtime đã được kiểm tra đúng kiểu phần tử. Khi xử lý dữ liệu ngoài hệ thống, vẫn cần validation và conversion phù hợp.

## 7. `TypeVariable` và kiểu được ràng buộc qua kế thừa

Một nguồn nhầm lẫn thường gặp là nghĩ rằng field `T` của một lớp cha generic sẽ tự biến thành `String.class` nếu phản chiếu qua một lớp con đã gán `T = String`.

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

class Repository<T> {
    T value;
}

class StringRepository extends Repository<String> {
}

public class InheritedGenericDemo {
    public static void main(String[] args) throws NoSuchFieldException {
        Field field = Repository.class.getDeclaredField("value");
        System.out.println(field.getGenericType().getTypeName()); // T

        Type parent = StringRepository.class.getGenericSuperclass();
        ParameterizedType actualParent = (ParameterizedType) parent;
        System.out.println(actualParent.getActualTypeArguments()[0]);
        // class java.lang.String
    }
}
```

`Repository.value` được **khai báo** với biến kiểu `T`, nên `getGenericType()` của field đó vẫn trả một `TypeVariable`. Bên cạnh đó, `StringRepository` khai báo extends `Repository<String>`, nên `getGenericSuperclass()` mô tả phần gán cụ thể là `String`.

Để suy ra kiểu hiệu dụng của `T` khi xét ngữ cảnh `StringRepository`, một thư viện thường phải **xây ánh xạ từ `TypeVariable` sang `Type` cụ thể**, rồi áp dụng ánh xạ dọc theo các tầng kế thừa. Reflection chuẩn cung cấp các thành phần của thông tin đó nhưng không tự động thay thế `T` trong kết quả `Field.getGenericType()`.

`TypeVariable.getGenericDeclaration()` giúp xác định `T` thuộc khai báo lớp, phương thức hay constructor nào. Điều này quan trọng vì hai biến kiểu có cùng tên `T` nhưng được khai báo ở hai nơi khác nhau **không phải cùng một biến kiểu**.

## 8. `Type` khi đọc generic array, wildcard và owner type

### Mảng với thành phần generic

| Khai báo | Kiểu có thể nhận được từ `getGenericType()` |
| --- | --- |
| `String[] names;` | `Class<?>` đại diện `String[].class`. |
| `List<String>[] groups;` | `GenericArrayType`, thành phần là `ParameterizedType`. |
| `T[] items;` với `T` là biến kiểu | `GenericArrayType`, thành phần là `TypeVariable<?>`. |

Không nên ép mọi `Type` có dấu `[]` thành `Class<?>`. Nếu muốn tìm thành phần của một kiểu mảng bất kỳ, cần kiểm tra hai nhánh: `Class.isArray()` cho mảng có thành phần reifiable và `GenericArrayType.getGenericComponentType()` cho trường hợp generic.

### Wildcard có cận trên hoặc cận dưới

```java
class BoundsExample {
    List<? extends Number> producers;
    List<? super Integer> consumers;
    List<?> unknown;
}
```

Đối số kiểu của cả ba field là `WildcardType`. Quy tắc khi đọc:

- `? extends Number` có cận trên `Number.class` và không có cận dưới tường minh.
- `? super Integer` có cận dưới `Integer.class` và cận trên `Object.class`.
- `?` có cận trên mặc định `Object.class`, không có cận dưới.

`WildcardType.getUpperBounds()` và `getLowerBounds()` trả về mảng `Type[]`; do đó một cận cũng có thể là kiểu có tham số, không nhất thiết là `Class<?>`.

### Owner type cho kiểu lồng nhau

`ParameterizedType.getOwnerType()` mô tả **kiểu chứa** khi kiểu hiện tại là member type của một kiểu khác. Ví dụ với `Outer<String>.Inner<Integer>`, việc phản chiếu kiểu này có thể cần cả các đối số kiểu của `Inner` và owner `Outer<String>`.

Khi xây bộ phân tích generic đầy đủ cho kiểu lồng nhau, đừng chỉ đọc `getRawType()` và `getActualTypeArguments()` rồi bỏ qua `getOwnerType()`. Với các kiểu đứng độc lập ở top level, owner thường là `null`.

## 9. Khi cần giữ đối số kiểu: ý tưởng type token

Do `new ArrayList<String>().getClass()` không giữ được `String` như một đối số kiểu của đối tượng, nhiều thư viện Java hiện đại sử dụng **type token**: tạo một subclass ẩn danh có superclass được khai báo với đối số kiểu cụ thể rồi đọc `getGenericSuperclass()`.

Mẫu cơ bản:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;
import java.util.Map;

abstract class TypeRef<T> {
    private final Type type;

    protected TypeRef() {
        Type parent = getClass().getGenericSuperclass();
        if (!(parent instanceof ParameterizedType)) {
            throw new IllegalStateException("Thiếu đối số kiểu");
        }
        this.type = ((ParameterizedType) parent)
                .getActualTypeArguments()[0];
    }

    public final Type getType() {
        return type;
    }
}

public class TypeTokenDemo {
    public static void main(String[] args) {
        Type type = new TypeRef<Map<String, List<Integer>>>() {}
                .getType();
        System.out.println(type.getTypeName());
        // java.util.Map<java.lang.String, java.util.List<java.lang.Integer>>
    }
}
```

Đây là cơ chế được dùng trong các thư viện thao tác dữ liệu có generic phức tạp, nhưng nó **không xóa bỏ type erasure**. Nếu type token khai báo bằng biến kiểu chưa được gán, ví dụ một `TypeRef<List<T>>` bên trong phương thức generic, kết quả reflection vẫn có thể chứa `T`. Đồng thời, đây là mẫu **giữ chữ ký trong superclass**, không phải chứng minh các phần tử của một đối tượng runtime đã đúng kiểu.

Với ứng dụng thực tế, hãy ưu tiên công cụ đọc kiểu có sẵn của thư viện đang dùng khi nó hỗ trợ type token, thay vì tự xây toàn bộ bộ giải cấu trúc `Type` chỉ để ánh xạ dữ liệu đơn giản.

## 10. `Type` và `AnnotatedType` là hai góc nhìn khác nhau

`Type` biểu diễn **cấu trúc kiểu**. Từ Java 8, `AnnotatedType` bổ sung khả năng đọc **annotation tại vị trí sử dụng kiểu** (`TYPE_USE`), kể cả annotation gắn vào đối số generic.

Ví dụ:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.Field;
import java.util.List;

public class AnnotatedGenericDemo {
    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.RUNTIME)
    @interface Important {}

    List<@Important String> labels;

    public static void main(String[] args) throws NoSuchFieldException {
        Field field = AnnotatedGenericDemo.class.getDeclaredField("labels");

        AnnotatedParameterizedType annotated =
                (AnnotatedParameterizedType) field.getAnnotatedType();

        boolean marked = annotated
                .getAnnotatedActualTypeArguments()[0]
                .isAnnotationPresent(Important.class);

        System.out.println(marked); // true
        System.out.println(field.getGenericType().getTypeName());
        // java.util.List<java.lang.String>
    }
}
```

Trong ví dụ này, `field.getGenericType()` mô tả `List<String>` nhưng bản thân `Type` không chứa đầy đủ vị trí của `@Important`. Muốn lấy annotation trên đối số kiểu `String`, sử dụng `Field.getAnnotatedType()` và `AnnotatedParameterizedType`.

Không nhầm annotation gắn trên **field** (`field.getAnnotations()`) với annotation gắn trên **kiểu được khai báo của field** (`field.getAnnotatedType()`). Hai nhóm API có mục đích riêng.

## 11. Những lỗi thường gặp khi làm việc với `Type`

| Cách làm | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| Ép mọi `Type` thành `Class<?>` | `ClassCastException` nếu gặp `ParameterizedType`, `WildcardType`, `TypeVariable` hoặc `GenericArrayType`. | Kiểm tra dạng bằng `instanceof` trước khi ép kiểu. |
| Dùng `field.getType()` để tìm `String` trong `List<String>` | `getType()` chỉ trả `List.class`. | Dùng `getGenericType()` rồi truy vấn `getActualTypeArguments()`. |
| Tin rằng `list.getClass()` biết `String` trong `List<String>` | Type erasure không lưu đối số kiểu cho từng thể hiện thông thường. | Đọc chữ ký khai báo hoặc truyền một `Type`/type token riêng. |
| Chỉ dùng `type.getTypeName()` rồi tách chuỗi dấu `<`, `>` | Dễ sai với kiểu lồng nhau, wildcard, owner và mảng. | Đi theo cây `Type` thông qua các interface tương ứng. |
| Giả định `T` trong lớp cha tự đổi thành `String` khi xem subclass | `Field.getGenericType()` mô tả khai báo gốc. | Lập ánh xạ biến kiểu từ generic superclass/interface. |
| Coi `GenericArrayType` là `Class<?>` | Mảng có thành phần generic không nhất thiết là `Class`. | Dùng `getGenericComponentType()`. |
| Bỏ qua `getOwnerType()` | Có thể mất thông tin generic của kiểu chứa. | Xem owner khi xử lý member type. |
| Dùng `Type` để tìm `@TYPE_USE` annotation | `Type` không cung cấp vị trí annotation trên kiểu. | Dùng `AnnotatedType` và các kiểu con. |

Đối với class được tải động từ module hoặc plugin, một số chữ ký generic có thể không phân giải được vì thiếu type phụ thuộc hoặc metadata không hợp lệ. API reflection có thể ném lỗi khi phân tích chữ ký như `TypeNotPresentException` hoặc `MalformedParameterizedTypeException`. Công cụ xử lý class của nguồn không tin cậy cần có chính sách bắt và báo lỗi thích hợp, thay vì giả định mọi generic signature đều đọc được.

## 12. Bài tập tự kiểm tra

**Câu 1.** Với field `Map<String, Integer> counts;`, hai lời gọi `getType()` và `getGenericType()` trả kiểu thông tin nào?

**Đáp án:** `getType()` trả `Map.class` (kiểu thô); `getGenericType()` thường trả `ParameterizedType` chứa đối số `String.class` và `Integer.class`.

**Câu 2.** `List<?>` được biểu diễn bằng `ParameterizedType` hay `WildcardType`?

**Đáp án:** Cả hai ở các tầng khác nhau: `List<?>` là `ParameterizedType`, còn đối số kiểu nằm trong `getActualTypeArguments()[0]` là `WildcardType`.

**Câu 3.** Kiểu field `T[] items;` trong `class Box<T>` thuộc nhánh nào của `Type`?

**Đáp án:** `GenericArrayType`; `getGenericComponentType()` cho một `TypeVariable` tương ứng với `T`.

**Câu 4.** Vì sao `new ArrayList<String>().getClass()` không cho biết `String` là đối số kiểu của đối tượng?

**Đáp án:** Vì type erasure; đối tượng `Class` biểu diễn runtime class `ArrayList` chứ không được chuyên biệt hóa theo `String` cho từng đối tượng.

**Câu 5.** Field `T value` trong `Repository<T>` có tự đổi thành `String.class` khi truy vấn từ `StringRepository extends Repository<String>` không?

**Đáp án:** Không. Field vẫn được khai báo với `T`; phải đọc quan hệ `Repository<String>` từ generic superclass và ánh xạ `T` sang `String` theo ngữ cảnh.

**Câu 6.** Khi cần đọc `@Important` trong `List<@Important String>`, `Field.getGenericType()` có đủ không?

**Đáp án:** Không. Dùng `Field.getAnnotatedType()` rồi duyệt `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()`.

**Câu 7.** Có thể xử lý `Type` bằng cách ép kiểu thẳng thành `ParameterizedType` rồi gọi `getActualTypeArguments()` cho mọi field không?

**Đáp án:** Không. Một field `String name` hoặc `int counter` trả `Class<?>`; `T value` trả `TypeVariable`; `T[] values` có thể trả `GenericArrayType`. Phải phân nhánh theo dạng thực tế.

## Ghi nhớ

`Type` là **giao diện gốc của mô hình kiểu generic trong Java reflection**. `Class<?>` chỉ biểu diễn kiểu thô hoặc kiểu reifiable; `ParameterizedType` giữ đối số kiểu khai báo, `TypeVariable` mô tả biến kiểu, `WildcardType` mô tả cận, và `GenericArrayType` mô tả mảng có thành phần generic. Khi phân tích API Java hiện đại, dùng `getGeneric*()` để giữ metadata generic, kiểm tra chính xác dạng `Type` trước khi truy vấn sâu, và nhớ rằng **type erasure không cho phép suy ra mọi đối số kiểu từ đối tượng runtime**. Đối với annotation trên vị trí sử dụng kiểu, dùng họ `AnnotatedType` riêng.

### Tài liệu tham khảo

- [Java SE API — `Type`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html): giao diện gốc biểu diễn kiểu.
- [Java SE API — `ParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html), [`TypeVariable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html), [`WildcardType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html), [`GenericArrayType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/GenericArrayType.html): các nhánh của mô hình generic reflection.
- [Java SE API — `Field.getGenericType()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html#getGenericType()): đọc kiểu generic khai báo trên field.
- [Java SE API — `AnnotatedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html): đọc annotation trên vị trí sử dụng kiểu.
- [Java Language Specification, mục 4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): nền tảng của giới hạn generic runtime.
