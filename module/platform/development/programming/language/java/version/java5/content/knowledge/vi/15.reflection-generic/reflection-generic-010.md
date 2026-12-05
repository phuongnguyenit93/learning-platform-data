# Phân biệt getType() với getGenericType() trong Java Reflection

## 1. Bài toán: cùng một trường nhưng có hai cách nhìn kiểu

Giả sử một lớp Java khai báo các trường:

```java
import java.util.List;
import java.util.Map;

class ProductCatalog {
    private String name;
    private List<String> tags;
    private Map<String, List<Integer>> quantitiesByWarehouse;
}
```

Nếu dùng Reflection để đọc kiểu trường `tags`, hai lời gọi dưới đây trả về những loại thông tin khác nhau:

```java
import java.lang.reflect.Field;
import java.lang.reflect.Type;

Field field = ProductCatalog.class.getDeclaredField("tags");

Class<?> rawType = field.getType();  // java.util.List
Type genericType = field.getGenericType(); // java.util.List<java.lang.String>
```

- **`Field.getType()`** trả về một `Class<?>` mô tả kiểu trường sau khi Java áp dụng **type erasure**. Với `List<String>`, kiểu đó là `List.class`; tham số `String` không còn trong kết quả.
- **`Field.getGenericType()`** trả về một `java.lang.reflect.Type` mô tả **kiểu được khai báo**, bao gồm thông tin generic nếu trường có thông tin đó. Với `List<String>`, giá trị trả về thường là một đối tượng `ParameterizedType` có raw type là `List` và type argument là `String`.

Hai API này là nền tảng để xây dựng công cụ kiểm tra mô hình dữ liệu, serializer, dependency injection và mapper có xử lý kiểu generic. Cơ chế generic và các API reflection tương ứng xuất hiện từ Java 5, và các quy tắc cốt lõi vẫn hữu ích trong Java hiện đại.

Bài thuộc chương **Reflection generic** của module `JAVA_VERSION_JAVA5`. Trọng tâm là đọc **thông tin kiểu khai báo một cách an toàn**, hiểu các giới hạn do erasure và phân biệt kết quả reflection với kiểu thực tế của đối tượng trong lúc chạy.

## 2. Khác biệt cốt lõi giữa hai phương thức

Cả `getType()` và `getGenericType()` đều được định nghĩa trên `java.lang.reflect.Field`.

| Tiêu chí | `Field.getType()` | `Field.getGenericType()` |
| --- | --- | --- |
| Kiểu trả về | `Class<?>` | `Type` |
| Góc nhìn | Kiểu Java ở mức erasure | Kiểu đã khai báo, giữ cấu trúc generic khi có |
| Trường `String name` | `String.class` | `String.class` |
| Trường `List<String> tags` | `List.class` | `ParameterizedType` biểu diễn `List<String>` |
| Trường `T value` với `T extends Number` | `Number.class` | `TypeVariable` đại diện `T` |
| Trường `List<? extends Number> data` | `List.class` | `ParameterizedType` chứa `WildcardType` |
| Trường `List<String>[] groups` | Kiểu lớp mảng `List[]` | `GenericArrayType` biểu diễn `List<String>[]` |
| Khi nên dùng | Kiểm tra kiểu thô, `isAssignableFrom`, loại primitive/mảng | Đọc các type argument, type variable, wildcard và cấu trúc lồng nhau |

`getGenericType()` **không bảo đảm luôn trả về `ParameterizedType`**. Nếu trường chỉ có kiểu `String`, `int`, `String[]` hoặc một kiểu raw không tham số hóa, phương thức có thể trả về chính đối tượng `Class<?>`.

Một điểm dễ nhầm: `Type` là **giao diện biểu diễn kiểu**, không phải superclass của `Class<?>` theo nghĩa kế thừa lớp; thực tế `Class` triển khai `Type`. Một số cấu trúc generic không thể mô tả bằng một `Class<?>` đơn lẻ.

### 2.1. Erasure là gì?

Java generic phần lớn được hiện thực thông qua *type erasure*. Khi biên dịch, nhiều cách khai báo generic có cùng kiểu thô ở mức liên kết phương thức và đối tượng runtime.

Ví dụ:

```java
List<String> names;
List<Integer> ids;
```

Cả hai trường đều có kết quả `getType() == List.class`. Thông tin `String` và `Integer` vẫn có thể nằm trong **chữ ký generic của khai báo trường** trong file `.class` và được `getGenericType()` đọc lại; điều đó không đồng nghĩa mỗi instance của `ArrayList` mang theo tham số kiểu riêng ở runtime.

## 3. Chương trình hoàn chỉnh: nhìn trực tiếp kết quả

Tạo tệp `GenericFieldTypesDemo.java`:

```java
import java.lang.reflect.Field;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.lang.reflect.WildcardType;
import java.util.List;
import java.util.Map;

public class GenericFieldTypesDemo {

    static class Model<T extends Number> {
        int count;
        String title;
        List<String> tags;
        Map<String, List<Integer>> countsByKey;
        T threshold;
        List<? extends Number> samples;
        List<String>[] groups;
        String[] codes;

        @SuppressWarnings("rawtypes")
        List rawItems;
    }

    static String kindOf(Type type) {
        if (type instanceof ParameterizedType) {
            return "ParameterizedType";
        }
        if (type instanceof TypeVariable<?>) {
            return "TypeVariable";
        }
        if (type instanceof WildcardType) {
            return "WildcardType";
        }
        if (type instanceof GenericArrayType) {
            return "GenericArrayType";
        }
        if (type instanceof Class<?>) {
            return "Class";
        }
        return "Other Type";
    }

    public static void main(String[] args) throws NoSuchFieldException {
        String[] names = {
            "count", "title", "tags", "countsByKey",
            "threshold", "samples", "groups", "codes", "rawItems"
        };

        for (String name : names) {
            Field field = Model.class.getDeclaredField(name);
            Class<?> erased = field.getType();
            Type declared = field.getGenericType();

            System.out.println(name);
            System.out.println("  getType:        " + erased.getTypeName());
            System.out.println("  getGenericType: " + declared.getTypeName());
            System.out.println("  kind:           " + kindOf(declared));
        }
    }
}
```

Biên dịch và chạy với JDK 8 trở lên (ví dụ sử dụng `Type.getTypeName()`, có từ Java 8):

```bash
javac GenericFieldTypesDemo.java
java GenericFieldTypesDemo
```

Các dòng quan trọng trong kết quả:

```text
count
  getType:        int
  getGenericType: int
  kind:           Class
title
  getType:        java.lang.String
  getGenericType: java.lang.String
  kind:           Class
tags
  getType:        java.util.List
  getGenericType: java.util.List<java.lang.String>
  kind:           ParameterizedType
countsByKey
  getType:        java.util.Map
  getGenericType: java.util.Map<java.lang.String, java.util.List<java.lang.Integer>>
  kind:           ParameterizedType
threshold
  getType:        java.lang.Number
  getGenericType: T
  kind:           TypeVariable
samples
  getType:        java.util.List
  getGenericType: java.util.List<? extends java.lang.Number>
  kind:           ParameterizedType
groups
  getType:        java.util.List[]
  getGenericType: java.util.List<java.lang.String>[]
  kind:           GenericArrayType
codes
  getType:        java.lang.String[]
  getGenericType: java.lang.String[]
  kind:           Class
rawItems
  getType:        java.util.List
  getGenericType: java.util.List
  kind:           Class
```

Nhận xét:

1. `count` và `title` không có tham số kiểu, vì vậy hai phương thức cho thông tin tương đương.
2. `tags` và `countsByKey` có kiểu generic cụ thể; `getGenericType()` giữ được các type argument đã khai báo.
3. `threshold` là `T extends Number`: kiểu sau erasure là `Number`, nhưng kiểu khai báo vẫn là biến kiểu `T`.
4. `samples` có wildcard ở **bên trong** `List`; đối tượng `Type` ngoài cùng là `ParameterizedType`, còn đối số kiểu của nó là `WildcardType`.
5. `groups` minh họa một mảng có thành phần kiểu generic; `getGenericType()` trả về `GenericArrayType`. Với mảng `String[]` thông thường, kết quả là `Class<?>`.
6. `rawItems` dùng raw type `List`, không có type argument để truy xuất.

**Lưu ý:** kết quả ví dụ phản ánh **kiểu trường khai báo trong source/bytecode**. Chúng không đọc các đối tượng `List` hiện đang chứa phần tử gì.

## 4. Hệ kiểu java.lang.reflect.Type

`Type` là giao diện chung; khi đọc dữ liệu thực, cần kiểm tra kiểu con phù hợp trước khi ép kiểu.

| Kiểu phản chiếu | Biểu diễn | Ví dụ |
| --- | --- | --- |
| `Class<?>` | Kiểu không tham số hóa ở vị trí đó, primitive, kiểu mảng thông thường hoặc raw type | `String`, `int`, `List`, `String[]` |
| `ParameterizedType` | Kiểu có type argument | `List<String>`, `Map<String, List<Integer>>` |
| `TypeVariable<?>` | Biến kiểu được khai báo tại lớp hoặc phương thức | `T` trong `class Box<T>` |
| `WildcardType` | Đối số kiểu đại diện `?`, `? extends ...` hoặc `? super ...` | `List<? extends Number>` |
| `GenericArrayType` | Mảng có thành phần là kiểu generic không biểu diễn trực tiếp bằng `Class` | `List<String>[]`, `T[]` |

Các kiểu này có thể **lồng nhau**. Ví dụ, một `ParameterizedType` mô tả `Map<String, List<Integer>>` có hai type argument: `String.class` và một `ParameterizedType` khác cho `List<Integer>`.

### 4.1. Lấy raw type và actual type arguments

Giả sử trường:

```java
Map<String, List<Integer>> countsByKey;
```

Dùng API của `ParameterizedType`:

```java
Field field = Model.class.getDeclaredField("countsByKey");
Type type = field.getGenericType();

if (type instanceof ParameterizedType) {
    ParameterizedType parameterized = (ParameterizedType) type;

    Type raw = parameterized.getRawType();
    Type[] args = parameterized.getActualTypeArguments();

    System.out.println(raw.getTypeName());     // java.util.Map
    System.out.println(args[0].getTypeName()); // java.lang.String
    System.out.println(args[1].getTypeName());
    // java.util.List<java.lang.Integer>
}
```

Trong ví dụ này, `args[1]` cũng là một `ParameterizedType`. Muốn truy xuất `Integer` cần tiếp tục đi vào `getActualTypeArguments()` của nó.

`getRawType()` có kiểu trả về `Type`, dù với các khai báo lớp/giao diện Java thường gặp nó biểu diễn một `Class<?>`. Hãy kiểm tra kiểu phản chiếu trước khi ép, nhất là khi viết công cụ chung cho nhiều dạng chữ ký.

### 4.2. Phân tích wildcard

Xét trường:

```java
List<? extends Number> samples;
```

Cách tìm wildcard:

```java
Field field = Model.class.getDeclaredField("samples");
Type declared = field.getGenericType();

if (declared instanceof ParameterizedType) {
    ParameterizedType listType = (ParameterizedType) declared;
    Type argument = listType.getActualTypeArguments()[0];

    if (argument instanceof WildcardType) {
        WildcardType wildcard = (WildcardType) argument;

        for (Type upper : wildcard.getUpperBounds()) {
            System.out.println(upper.getTypeName()); // java.lang.Number
        }
        System.out.println(wildcard.getLowerBounds().length); // 0
    }
}
```

Với `List<? super Integer>`, `getLowerBounds()` cho biết ràng buộc dưới `Integer`, còn giới hạn trên thường là `Object`. Với wildcard `?` không ràng buộc tường minh, giới hạn trên là `Object`.

Đừng hiểu `? extends Number` là “kiểu phần tử chính xác bằng `Number`”. Nó mô tả một tập kiểu được phép ở nơi khai báo, không xác định một type argument cụ thể của mọi đối tượng `List` tại runtime.

### 4.3. Phân tích biến kiểu

Trường:

```java
class Bucket<T extends Number> {
    T value;
}
```

Khi dùng `Bucket.class.getDeclaredField("value")`:

```java
Field field = Bucket.class.getDeclaredField("value");
Type declared = field.getGenericType();

if (declared instanceof TypeVariable<?>) {
    TypeVariable<?> variable = (TypeVariable<?>) declared;
    System.out.println(variable.getName()); // T
    for (Type bound : variable.getBounds()) {
        System.out.println(bound.getTypeName()); // java.lang.Number
    }
}
```

`getType()` ở đây trả `Number.class` vì `Number` là bound đầu tiên và erasure của `T`. Nếu khai báo `T` không có bound tường minh, erasure là `Object`.

`TypeVariable.getBounds()` mô tả các bound **được khai báo**, chứ không phải một type argument cụ thể mà từng đối tượng đã dùng để tạo `Bucket<T>`.

### 4.4. Phân tích mảng generic

Trường:

```java
List<String>[] groups;
```

Có thể đọc kiểu thành phần bằng:

```java
Type type = Model.class.getDeclaredField("groups").getGenericType();

if (type instanceof GenericArrayType) {
    GenericArrayType arrayType = (GenericArrayType) type;
    Type component = arrayType.getGenericComponentType();

    System.out.println(component.getTypeName());
    // java.util.List<java.lang.String>
}
```

Đối với `String[]`, phương thức `getGenericType()` trả về một `Class<?>` biểu diễn kiểu mảng, và dùng `Class.getComponentType()` nếu cần lấy kiểu thành phần.

Mảng có kiểu thành phần generic có thể được **khai báo làm trường**, nhưng Java không cho phép tạo mảng trực tiếp bằng biểu thức như `new List<String>[5]` vì generic array creation bị hạn chế. Khi thao tác với generic array, cần hiểu thêm sự khác nhau giữa kiểu phần tử tại lúc biên dịch và kiểm tra phần tử mảng tại runtime.

## 5. Vì sao getGenericType() không cho biết type argument của đối tượng?

Xét:

```java
List<String> names = new java.util.ArrayList<>();
List<Integer> numbers = new java.util.ArrayList<>();

System.out.println(names.getClass() == numbers.getClass()); // true
```

Hai đối tượng đều do `ArrayList` tạo ra; bản thân `getClass()` không nhớ rằng biến `names` được khai báo là `List<String>` còn `numbers` là `List<Integer>`.

Điểm khác biệt:

- **Field reflection** đọc kiểu được ghi ở **khai báo trường** (`Field`), ví dụ `List<String> names;`.
- **Class reflection của một object** đọc lớp thực tế của object, chẳng hạn `ArrayList.class`, không suy ra generic argument từ biến đang tham chiếu tới nó.
- **Generic signature** được lưu trong metadata của lớp/phương thức/trường khi có khai báo generic; nó không biến mọi giá trị runtime thành một đối tượng chứa `String` hoặc `Integer` làm tham số kiểu có thể đọc bằng `getClass()`.

Vì vậy, đoạn mã sau không thể tự khám phá “`String`” từ đối tượng `names`:

```java
Class<?> runtimeClass = names.getClass();  // ArrayList
Type genericSuperclass = runtimeClass.getGenericSuperclass();
// Với ArrayList thông thường, kiểu cha phản ánh khai báo
// của ArrayList, không phải List<String> của biến names.
```

Khi một API cần nhận đúng kiểu generic ở runtime, nên thiết kế nguồn thông tin rõ ràng: lấy từ khai báo `Field` hoặc `Method`, truyền `Type`/`Class<?>` từ caller, hoặc sử dụng cơ chế giữ kiểu thông qua một khai báo có chữ ký generic thích hợp. Đừng suy đoán type argument của một tập hợp dựa trên phần tử đầu tiên hoặc tên class runtime.

## 6. Điểm tinh tế: getGenericType() không tự thay thế T trong lớp con

Một lỗi thường gặp trong mapper/serializer là giả định `getGenericType()` sẽ tự trả về kiểu đã chuyên biệt hóa trong một lớp con.

Xét:

```java
class Box<T> {
    T value;
}

class StringBox extends Box<String> {
}
```

Khi đọc trường `value` từ lớp khai báo:

```java
Field field = Box.class.getDeclaredField("value");

System.out.println(field.getType().getTypeName());        // java.lang.Object
System.out.println(field.getGenericType().getTypeName()); // T
```

Lý do là trường **được khai báo trong `Box<T>`**, nên chữ ký generic của trường vẫn chứa `T`. Việc lớp con `StringBox` cố định `T = String` **không sửa metadata của trường trong `Box`**.

Muốn tìm ánh xạ kiểu từ lớp con, xem chữ ký của quan hệ kế thừa:

```java
Type superclass = StringBox.class.getGenericSuperclass();

if (superclass instanceof ParameterizedType) {
    ParameterizedType parent = (ParameterizedType) superclass;

    System.out.println(parent.getRawType().getTypeName());
    // Box

    System.out.println(parent.getActualTypeArguments()[0].getTypeName());
    // java.lang.String
}
```

Một thư viện cần **giải kiểu `T` theo ngữ cảnh lớp con** phải kết hợp thông tin từ `TypeVariable` của `Box` với type argument trong quan hệ `StringBox extends Box<String>`. Với nhiều tầng kế thừa, interface, wildcard hoặc generic lồng nhau, thuật toán này cần xử lý nhiều phép ánh xạ hơn một lần gọi `getGenericType()`.

Ví dụ trên không khẳng định có một phương thức chuẩn trên `Field` tự làm toàn bộ phép thế biến kiểu; Java Reflection cung cấp dữ liệu cấu trúc để ứng dụng hoặc thư viện thực hiện việc đó.

## 7. Các API liên quan trên Method, Constructor, Class và RecordComponent

Đối với `Field`, cặp tên trực tiếp là `getType()` / `getGenericType()`. Với các phần tử khác, ý tưởng vẫn tương tự nhưng tên phương thức có khác biệt:

| Phần tử phản chiếu | Kiểu sau erasure | Thông tin generic |
| --- | --- | --- |
| `Field` | `getType()` | `getGenericType()` |
| `Method` – kiểu trả về | `getReturnType()` | `getGenericReturnType()` |
| `Method` – tham số | `getParameterTypes()` | `getGenericParameterTypes()` |
| `Constructor<?>` – tham số | `getParameterTypes()` | `getGenericParameterTypes()` |
| `Class<?>` – lớp cha | `getSuperclass()` | `getGenericSuperclass()` |
| `Class<?>` – giao diện | `getInterfaces()` | `getGenericInterfaces()` |
| `RecordComponent` (Java 16+) | `getType()` | `getGenericType()` |

Ví dụ:

```java
import java.util.List;

class ReportService {
    List<String> load(List<Integer> identifiers) {
        return java.util.List.of();
    }
}
```

Dùng Reflection:

```java
Method method =
    ReportService.class.getDeclaredMethod("load", List.class);

System.out.println(method.getReturnType().getTypeName());
// java.util.List

System.out.println(method.getGenericReturnType().getTypeName());
// java.util.List<java.lang.String>

System.out.println(method.getParameterTypes()[0].getTypeName());
// java.util.List

System.out.println(method.getGenericParameterTypes()[0].getTypeName());
// java.util.List<java.lang.Integer>
```

`getDeclaredMethod("load", List.class)` yêu cầu **kiểu tham số đã erasure**, chứ không phải `List<Integer>.class`; biểu thức class literal `List<Integer>.class` không hợp lệ trong Java.

`List.of()` có từ Java 9, được dùng ở đây chỉ để có thân phương thức ngắn gọn. Nếu mã nguồn cần nhắm tới mức thấp hơn, có thể thay bằng `java.util.Collections.emptyList()`. Ý nghĩa reflection của ví dụ không thay đổi.

### 7.1. Đọc annotation trên vị trí sử dụng kiểu

Từ Java 8, annotation có `@Target(ElementType.TYPE_USE)` có thể gắn lên vị trí sử dụng kiểu. `Field.getGenericType()` chỉ cung cấp **cấu trúc kiểu**; nếu cần cả annotation trên chính vị trí kiểu, dùng thêm `Field.getAnnotatedType()` và các dạng `AnnotatedType` tương ứng.

Điều này hữu ích trong công cụ kiểm tra nullability hoặc phân tích hợp đồng API. Không nên suy rằng chỉ gọi `getGenericType()` sẽ lấy đủ metadata của type-use annotations.

## 8. Các sai lầm dễ gặp

### 8.1. Ép mọi Type thành ParameterizedType

Sai:

```java
Field field = Model.class.getDeclaredField("title");
// ParameterizedType type = (ParameterizedType) field.getGenericType();
// ClassCastException: title là String, generic type là Class<?>.
```

Đúng:

```java
Type type = field.getGenericType();
if (type instanceof ParameterizedType) {
    ParameterizedType parameterized = (ParameterizedType) type;
    // Đọc các type argument ở đây.
} else if (type instanceof Class<?>) {
    Class<?> clazz = (Class<?>) type;
    // Kiểu thường, mảng thường hoặc raw type.
}
```

**Phải kiểm tra loại `Type` trước khi ép.** Kể cả một `ParameterizedType` bên ngoài cũng có thể chứa type argument không phải `Class<?>`.

### 8.2. Cho rằng List<String> và List<Integer> là hai Class khác nhau

```java
System.out.println(
    Model.class.getDeclaredField("tags").getType() == List.class
); // true
```

`List<String>` không có một đối tượng `Class` riêng; class literal `List<String>.class` không tồn tại. Dùng `getGenericType()` nếu cần tham số kiểu ở cấp khai báo.

### 8.3. Xem T là String chỉ vì lớp con đã gắn String

`Box.class.getDeclaredField("value").getGenericType()` trả `T`, ngay cả khi ứng dụng đang xử lý một instance `StringBox`. Muốn giải `T` cần đọc ngữ cảnh generic của chuỗi kế thừa và thực hiện phép thế biến kiểu.

### 8.4. Nhầm kiểu phần tử của mảng

`List<String>[]` có thể trả `GenericArrayType`, trong khi `String[]` trả `Class<?>`. Không dùng phép ép kiểu `(Class<?>) field.getGenericType()` nếu chưa kiểm tra kiểu thực tế.

### 8.5. Cho rằng metadata đảm bảo giá trị runtime tuân thủ generic

Generic metadata mô tả **kiểu được khai báo**, không kiểm tra mọi phần tử của đối tượng collection được gán vào trường. Do raw type, cast không an toàn, reflection hoặc tương tác với dữ liệu bên ngoài, vẫn có thể có dữ liệu không tuân thủ kỳ vọng.

Một serializer hoặc validator dùng `getGenericType()` cần kết hợp **kiểm tra dữ liệu thực**, chiến lược chuyển đổi và xử lý lỗi phù hợp; metadata không tự bảo đảm rằng một `List<String>` đang chứa toàn chuỗi hợp lệ.

### 8.6. Lẫn getGenericType với getAnnotatedType

`getGenericType()` cho cấu trúc generic; `getAnnotatedType()` dành cho metadata annotation gắn với vị trí sử dụng kiểu. Chọn đúng API theo mục tiêu phân tích.

### 8.7. Dùng tên hiển thị làm căn cứ kiểm tra kiểu

`Type.getTypeName()` rất hữu ích để **hiển thị hoặc ghi log**, nhưng không nên dùng `String.contains("List")` hay so sánh chuỗi kiểu để quyết định logic. Khi cần biết kiểu, dùng `instanceof ParameterizedType`, `getRawType()`, `getActualTypeArguments()` và so sánh `Class<?>` phù hợp.

## 9. Xử lý lỗi và dữ liệu bytecode không hợp lệ

Trong mã bình thường được biên dịch hợp lệ, `getGenericType()` đọc thông tin khai báo đã có sẵn. Nhưng các chữ ký generic trong bytecode có thể **không hợp lệ**, tham chiếu tới kiểu không tồn tại hoặc mô tả tham số hóa không thể tạo đối tượng kiểu tương ứng.

Tùy trường hợp, các API generic reflection có thể phát sinh:

- `GenericSignatureFormatError` nếu generic signature trong class file không đúng định dạng.
- `TypeNotPresentException` nếu một kiểu được nhắc tới trong chữ ký generic không thể phân giải.
- `MalformedParameterizedTypeException` nếu chữ ký mô tả một kiểu tham số hóa không thể được khởi tạo theo hợp đồng reflection.

Các trường hợp này chủ yếu đáng quan tâm trong thư viện phân tích bytecode, hệ thống plugin, ứng dụng nạp class động hoặc khi mã nguồn và thư viện được biên dịch/đóng gói không đồng nhất.

Không cần biến mọi đoạn reflection thành hàng loạt `catch` rộng, nhưng nếu đang xây một framework phục vụ dữ liệu không tin cậy hoặc nhiều nguồn bytecode, hãy định nghĩa cách báo lỗi metadata rõ ràng.

## 10. Khi nào nên dùng phương thức nào trong ứng dụng?

| Nhu cầu | Ưu tiên | Vì sao |
| --- | --- | --- |
| Kiểm tra trường là `int`, `String`, enum hay kiểu mảng thông thường | `getType()` | `Class<?>` đủ cho kiểm tra kiểu cơ bản |
| Kiểm tra trường có thực thi hoặc kế thừa `List` | `getType()` với `isAssignableFrom` | So sánh kiểu thô theo quan hệ kế thừa |
| Biết `List<String>` khác `List<Integer>` trong mô hình dữ liệu | `getGenericType()` | Giữ thông tin type argument của khai báo |
| Phân tích `Map<String, List<User>>` | `getGenericType()` và phân tích đệ quy `Type` | Có generic lồng nhau |
| Đọc giới hạn của `T extends Number` | `getGenericType()` và `TypeVariable.getBounds()` | Kiểu thô chỉ cho biết erasure |
| Phân tích `List<? super Integer>` | `getGenericType()` với `WildcardType` | Cần lower/upper bounds |
| Đọc kiểu mảng `List<String>[]` | `getGenericType()` với `GenericArrayType` | Cần giữ type argument của phần tử |
| Đọc annotation trên vị trí sử dụng kiểu | `getAnnotatedType()` | Metadata annotation của type-use là thông tin khác |
| Chọn cách chuyển đổi dựa trên lớp thực tế của giá trị | `value.getClass()` cùng chính sách kiểu | Không thể dựa vào generic signature để biết toàn bộ dữ liệu runtime |

### 10.1. Ví dụ kiểm tra kiểu thô an toàn

```java
Field field = Model.class.getDeclaredField("tags");
Class<?> type = field.getType();

if (List.class.isAssignableFrom(type)) {
    System.out.println("Đây là một trường có kiểu List hoặc kiểu con.");
}
```

### 10.2. Ví dụ kiểm tra List<String> ở cấp khai báo

```java
Field field = Model.class.getDeclaredField("tags");
Type type = field.getGenericType();

if (type instanceof ParameterizedType) {
    ParameterizedType listType = (ParameterizedType) type;

    if (listType.getRawType() == List.class) {
        Type[] arguments = listType.getActualTypeArguments();
        if (arguments.length == 1 && arguments[0] == String.class) {
            System.out.println("Trường khai báo chính xác List<String>.");
        }
    }
}
```

Phép kiểm tra này chỉ nhận **khai báo thô chính xác `List`**, không tự nhận `ArrayList<String>` hay các biến thể khác. Nếu nghiệp vụ cho phép mọi lớp triển khai `List`, cần viết thuật toán phân tích generic qua cây kiểu tương ứng; chỉ so sánh `getRawType() == List.class` sẽ không bao quát hết.

## 11. Bài tập tự kiểm tra

Cho lớp:

```java
import java.util.List;
import java.util.Map;

class Example<T extends CharSequence> {
    String title;
    List<Integer> ids;
    Map<String, List<Long>> mapping;
    T payload;
    List<? super Integer> consumers;
    List<String>[] batches;
    int[] positions;
}
```

Hãy trả lời trước khi xem đáp án:

1. `getType()` và `getGenericType()` của `title` có giống nhau không?
2. `getType()` của `ids` trả về `Class` nào? `getGenericType()` thường thuộc kiểu `Type` nào?
3. Với `mapping`, làm thế nào lấy được đối số kiểu `Long` ở lớp `List<Long>` lồng bên trong?
4. Với `payload`, `getType()` trả về kiểu nào và `getGenericType()` mang thông tin gì?
5. Với `consumers`, wildcard có lower bound nào?
6. Với `batches` và `positions`, kết quả `getGenericType()` có cùng loại đối tượng reflection không?
7. Nếu định nghĩa `class StringExample extends Example<String>`, gọi `Example.class.getDeclaredField("payload").getGenericType()` có tự trả về `String.class` không?

**Đáp án:**

1. Có, cả hai biểu diễn `String.class` vì `title` không có tham số kiểu.
2. `getType() == List.class`; `getGenericType()` là một `ParameterizedType` chứa type argument `Integer.class`.
3. Lấy `ParameterizedType` của `Map`, lấy type argument thứ hai (`List<Long>`), ép có kiểm tra sang `ParameterizedType` rồi lấy type argument đầu tiên (`Long.class`).
4. `getType() == CharSequence.class` do erasure; `getGenericType()` là `TypeVariable` đại diện `T` có bound `CharSequence`.
5. `WildcardType.getLowerBounds()` chứa `Integer.class`; upper bound ngầm định là `Object`.
6. Không. `List<String>[]` thường được biểu diễn bằng `GenericArrayType`; `int[]` trả một `Class<?>` cho kiểu mảng primitive.
7. Không. Chữ ký trường trong `Example<T>` vẫn là `T`. Cần đọc quan hệ `StringExample extends Example<String>` và thực hiện phép thế biến kiểu.

## 12. Tài liệu tham khảo

- [Java SE API — Field](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html): hợp đồng `getType()`, `getGenericType()` và `getAnnotatedType()`.
- [Java SE API — Type](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html): giao diện biểu diễn các kiểu Java, `getTypeName()`.
- [Java SE API — ParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html): `getRawType()` và `getActualTypeArguments()`.
- [Java SE API — TypeVariable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html): tên biến kiểu và các bound.
- [Java SE API — WildcardType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html): `getUpperBounds()` và `getLowerBounds()`.
- [Java SE API — GenericArrayType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/GenericArrayType.html): kiểu thành phần của mảng generic.
- [Java Language Specification, chương 4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html): hệ kiểu Java, parameterized type và type erasure.

**Ghi nhớ:** `Field.getType()` trả một `Class<?>` đã erasure; `Field.getGenericType()` trả `Type` giữ cấu trúc generic **tại khai báo trường** khi có. Hãy phân nhánh theo `Class`, `ParameterizedType`, `TypeVariable`, `WildcardType` và `GenericArrayType`; đừng suy generic argument của từng object từ `getClass()` và đừng tưởng reflection tự thế `T` theo mọi lớp con.
