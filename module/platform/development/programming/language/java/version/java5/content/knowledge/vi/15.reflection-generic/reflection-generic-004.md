# Đọc kiểu generic của trường, tham số và giá trị trả về

## 1. Vì sao cần reflection cho generic?

`Generics` được đưa vào Java 5 để trình biên dịch kiểm tra kiểu của các cấu trúc như `List<String>`, `Map<Long, Order>` và phương thức tổng quát. Trong Java hiện đại, thư viện xử lý JSON, công cụ ánh xạ dữ liệu, bộ kiểm tra API và các framework vẫn thường đọc **khai báo kiểu generic** của trường hoặc phương thức để quyết định cách xử lý metadata.

Ví dụ:

```java
import java.util.List;

class UserProfile {
    List<String> tags;
}
```

Thông thường, `UserProfile.class.getDeclaredField("tags").getType()` chỉ trả về `List.class`. Nếu muốn biết trường được **khai báo** là `List<String>`, ta phải sử dụng `getGenericType()` và giao diện `java.lang.reflect.Type`.

Java vẫn sử dụng **type erasure**: phần lớn tham số kiểu không được giữ trên từng đối tượng ở runtime. Reflection có thể đọc thông tin generic được lưu trong chữ ký khai báo của lớp, trường và phương thức, nhưng điều đó không đồng nghĩa có thể truy vấn chính xác kiểu tham số mà mọi đối tượng generic đã được tạo với nó.

Bài này hướng tới các thao tác thực tế:

- Đọc kiểu khai báo generic của một **trường** bằng `Field.getGenericType()`.
- Đọc kiểu generic của **tham số phương thức** bằng `Method.getGenericParameterTypes()`.
- Đọc kiểu generic của **giá trị trả về** bằng `Method.getGenericReturnType()`.
- Phân tích các cấu trúc `Type` như `ParameterizedType`, `TypeVariable`, `WildcardType` và `GenericArrayType`.
- Phân biệt metadata generic của khai báo với kiểu thực tế của phần tử dữ liệu, xử lý các kiểu chưa xác định và bảo đảm an toàn khi dùng reflection.

## 2. Hai nhóm API: kiểu đã xóa và kiểu khai báo generic

Giả sử có lớp:

```java
import java.util.List;
import java.util.Map;

class ProductService {
    List<String> names;

    Map<String, Integer> countByName(List<String> input, int limit) {
        return java.util.Collections.emptyMap();
    }
}
```

Các API reflection cơ bản và generic phản ánh **hai cách nhìn khác nhau** về cùng một khai báo:

| Nơi đọc | API xem kiểu đã xóa (erased/raw) | API xem kiểu khai báo generic |
| --- | --- | --- |
| Trường | `Field.getType()` → `Class<?>` | `Field.getGenericType()` → `Type` |
| Tham số phương thức | `Method.getParameterTypes()` → `Class<?>[]` | `Method.getGenericParameterTypes()` → `Type[]` |
| Giá trị trả về | `Method.getReturnType()` → `Class<?>` | `Method.getGenericReturnType()` → `Type` |
| Một tham số riêng lẻ (Java 8+) | `Parameter.getType()` | `Parameter.getParameterizedType()` |

Với ví dụ trên:

- Trường `names` có kiểu đã xóa là `java.util.List`; kiểu generic được khai báo là `java.util.List<java.lang.String>`.
- Tham số đầu tiên `input` có kiểu đã xóa là `List`; khai báo generic của nó là `List<String>`.
- Tham số `limit` có kiểu `int` trong cả hai cách nhìn, vì bản thân nó không phải kiểu tham số hóa.
- Giá trị trả về `Map<String, Integer>` có kiểu đã xóa là `Map`, nhưng `getGenericReturnType()` vẫn thấy hai đối số kiểu.

**Chỉ dùng `getType()` hoặc `getReturnType()` khi cần `Class` ở runtime; dùng bản `getGeneric...()` khi phải phân tích khai báo có tham số kiểu.**

### 2.1. `Type` không phải lúc nào cũng là `Class`

Một lỗi thường gặp là ép kiểu trực tiếp:

```java
import java.lang.reflect.Field;
import java.lang.reflect.Type;
import java.util.List;

class Sample {
    List<String> values;
}

Field field = Sample.class.getDeclaredField("values");
Type declaredType = field.getGenericType();

// Class<?> cls = (Class<?>) declaredType;
// Có thể ném ClassCastException: declaredType là ParameterizedType.
```

Đoạn lệnh đọc `Field` ở trên là **minh họa đặt bên trong một phương thức** có khai báo `throws NoSuchFieldException` hoặc xử lý ngoại lệ tương ứng. Khi trường có kiểu tham số hóa như `List<String>`, `Type` thường là `ParameterizedType`, không phải `Class<?>`.

Để xử lý đúng, cần kiểm tra loại `Type` trước khi ép kiểu.

## 3. Hệ phân loại `java.lang.reflect.Type`

`Type` là giao diện chung đại diện cho các dạng kiểu trong metadata reflection. Những loại thường gặp:

| Loại | Ví dụ trong khai báo Java | Ý nghĩa khi đọc |
| --- | --- | --- |
| `Class<?>` | `String`, `int`, `String[]`, `List` dạng raw | Kiểu có thể biểu diễn trực tiếp bằng `Class` |
| `ParameterizedType` | `List<String>`, `Map<String, Long>` | Kiểu có đối số kiểu được khai báo |
| `TypeVariable<?>` | `T` trong `class Box<T>` | Biến kiểu được khai báo ở lớp hoặc phương thức |
| `WildcardType` | `? extends Number`, `? super Integer` | Đối số kiểu có ký hiệu đại diện và giới hạn |
| `GenericArrayType` | `T[]`, `List<String>[]` | Kiểu mảng có thành phần là kiểu generic không thể biểu diễn toàn bộ bằng `Class` |

Một kiểu phức tạp có thể lồng các loại này. Chẳng hạn:

```java
Map<String, List<? extends Number>>
```

được hiểu thành cây:

```text
ParameterizedType: Map<String, List<? extends Number>>
  raw type: Map
  argument[0]: Class String
  argument[1]: ParameterizedType List<? extends Number>
    raw type: List
    argument[0]: WildcardType ? extends Number
      upper bound: Class Number
```

Mấu chốt là **không chỉ đọc `getTypeName()` rồi phân tích chuỗi bằng cách cắt ký tự**. Khi cần logic đáng tin cậy, dùng các giao diện con của `Type` để truy vấn cấu trúc khai báo.

## 4. Đọc kiểu generic của trường bằng `Field.getGenericType()`

Ví dụ có trường khai báo thường, generic lồng nhau và biến kiểu:

```java
import java.util.List;
import java.util.Map;

class Inventory<T extends Number> {
    List<String> tags;
    Map<String, List<? extends Number>> quantities;
    T currentQuantity;
    List<String>[] batches;
    String[] codes;
}
```

Sử dụng reflection:

```java
import java.lang.reflect.Field;
import java.lang.reflect.Type;

Field tags = Inventory.class.getDeclaredField("tags");

Class<?> erased = tags.getType();
Type generic = tags.getGenericType();

System.out.println(erased.getTypeName());
// java.util.List

System.out.println(generic.getTypeName());
// java.util.List<java.lang.String>
```

Các câu lệnh trên là đoạn minh họa trong phương thức có xử lý `NoSuchFieldException`.

`Field.getGenericType()` trả về metadata **được khai báo trên trường**, kể cả tham số kiểu lồng nhau khi chữ ký generic có sẵn. Với kiểu đơn giản không tham số hóa như `int` hoặc `String`, kết quả có thể chính là một đối tượng `Class`.

### 4.1. Đọc đối số kiểu từ `ParameterizedType`

Để biết `List<String>` có phần tử khai báo là `String`:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

Type t = Inventory.class.getDeclaredField("tags").getGenericType();
if (t instanceof ParameterizedType) {
    ParameterizedType pt = (ParameterizedType) t;
    System.out.println(pt.getRawType().getTypeName());
    // java.util.List

    for (Type argument : pt.getActualTypeArguments()) {
        System.out.println(argument.getTypeName());
        // java.lang.String
    }
}
```

Ba phương thức cần nhớ:

- `getRawType()`: kiểu gốc khai báo dạng tham số hóa, ví dụ `java.util.List`.
- `getActualTypeArguments()`: mảng các đối số kiểu, ví dụ `String` đối với `List<String>`, hoặc `String` và `Integer` đối với `Map<String, Integer>`.
- `getOwnerType()`: kiểu sở hữu khi làm việc với một số kiểu thành viên lồng nhau; giá trị có thể là `null` đối với kiểu cấp cao nhất như `List<String>`.

Tên phương thức `getActualTypeArguments()` đôi khi gây hiểu nhầm. Trong bối cảnh này, “actual” chỉ **đối số kiểu trong chữ ký đã khai báo**, không phải kiểm tra tất cả đối tượng đang chứa trong một danh sách lúc chạy.

### 4.2. Kiểu generic lồng nhau phải đọc đệ quy

Với trường `quantities` của `Inventory`, lời gọi:

```java
Type type = Inventory.class
        .getDeclaredField("quantities")
        .getGenericType();

ParameterizedType mapType = (ParameterizedType) type;
Type keyType = mapType.getActualTypeArguments()[0];   // String.class
Type valueType = mapType.getActualTypeArguments()[1]; // List<? extends Number>

ParameterizedType listType = (ParameterizedType) valueType;
Type elementType = listType.getActualTypeArguments()[0];

System.out.println(keyType.getTypeName());     // java.lang.String
System.out.println(elementType.getTypeName()); // ? extends java.lang.Number
```

`elementType` ở đây không phải `Number.class`. Nó là `WildcardType` mô tả ký hiệu `? extends Number`. Chỉ ép thành `Class<?>` sau khi kiểm tra loại và khi ngữ nghĩa thật sự cho phép làm như vậy.

## 5. Đọc kiểu của tham số phương thức

`Method.getGenericParameterTypes()` trả về một mảng `Type[]` tương ứng với các tham số trong chữ ký phương thức. Trái lại, `Method.getParameterTypes()` chỉ trả về các `Class<?>` sau khi áp dụng xóa kiểu.

```java
import java.util.List;
import java.util.Map;

class QueryService {
    public Map<String, Long> count(
            List<String> categories,
            Map<String, ? extends Number> weights,
            int limit) {
        return java.util.Collections.emptyMap();
    }
}
```

Tìm phương thức bằng các kiểu tham số **đã xóa**:

```java
import java.lang.reflect.Method;
import java.lang.reflect.Type;
import java.util.List;
import java.util.Map;

Method method = QueryService.class.getDeclaredMethod(
        "count", List.class, Map.class, int.class);

Type[] parameters = method.getGenericParameterTypes();
for (int i = 0; i < parameters.length; i++) {
    System.out.println(i + ": " + parameters[i].getTypeName());
}
```

Kết quả:

```text
0: java.util.List<java.lang.String>
1: java.util.Map<java.lang.String, ? extends java.lang.Number>
2: int
```

Tại lời gọi `getDeclaredMethod(...)`, không thể truyền `List<String>.class` hoặc `Map<String, ? extends Number>.class`. **Java không hỗ trợ class literal cho kiểu tham số hóa**; chỉ có `List.class` và `Map.class`. Sau khi tìm được phương thức, `getGenericParameterTypes()` mới đọc phần kiểu tham số hóa được khai báo.

### 5.1. Phân biệt kiểu tham số và tên tham số

API kiểu generic không phụ thuộc việc tên tham số được giữ trong tệp class. Ví dụ, dù không biên dịch bằng tùy chọn `-parameters`, `getGenericParameterTypes()` vẫn có thể trả về `List<String>` và `Map<String, ? extends Number>` dựa trên chữ ký generic được lưu.

Trong Java 8+, `Method.getParameters()` và `Parameter.getParameterizedType()` cung cấp cách duyệt từng tham số theo đối tượng `Parameter`:

```java
import java.lang.reflect.Parameter;

for (Parameter parameter : method.getParameters()) {
    System.out.println(parameter.getParameterizedType().getTypeName());
}
```

Nếu cần **tên tham số gốc** để tạo thông báo lỗi hoặc ánh xạ request, hãy lưu ý việc giữ tên trong class file tùy vào cách biên dịch; `Parameter.getName()` có thể trả tên dạng `arg0`, `arg1`. Không suy ra tên tham số nguồn chỉ từ kiểu generic.

### 5.2. Constructor cũng có tham số generic

Một constructor có thể nhận danh sách tham số hóa. Khi cần, có thể dùng `Constructor.getGenericParameterTypes()` với nguyên tắc tương tự. Tuy nhiên, ở bài này ta tập trung vào trường và phương thức vì đó là những nơi thường gặp nhất trong thư viện xử lý metadata.

## 6. Đọc kiểu generic của giá trị trả về

Với phương thức `QueryService.count(...)` ở trên:

```java
import java.lang.reflect.Method;
import java.lang.reflect.Type;

Method method = QueryService.class.getDeclaredMethod(
        "count", java.util.List.class, java.util.Map.class, int.class);

Class<?> erasedReturn = method.getReturnType();
Type genericReturn = method.getGenericReturnType();

System.out.println(erasedReturn.getTypeName());
// java.util.Map

System.out.println(genericReturn.getTypeName());
// java.util.Map<java.lang.String, java.lang.Long>
```

Khi muốn tìm kiểu được khai báo trong phần giá trị của `Map<String, Long>`:

```java
if (genericReturn instanceof ParameterizedType) {
    ParameterizedType mapType = (ParameterizedType) genericReturn;
    Type[] args = mapType.getActualTypeArguments();
    System.out.println(args[0].getTypeName()); // java.lang.String
    System.out.println(args[1].getTypeName()); // java.lang.Long
}
```

Các ví dụ minh họa trên giả định có import `java.lang.reflect.ParameterizedType` và `java.lang.reflect.Type` phù hợp. Đọc kiểu trả về không đòi hỏi gọi phương thức nghiệp vụ `count(...)`; reflection chỉ phân tích khai báo.

Với phương thức trả `void`, `getGenericReturnType()` trả về đối tượng `Class` đại diện cho `void`. Với phương thức trả trực tiếp `String`, kết quả cũng là `Class<String>`. Chỉ khi chữ ký có cấu trúc generic, `Type` mới cần được phân tích thêm.

## 7. `TypeVariable`: tên `T` chưa phải một kiểu cụ thể

Xét:

```java
import java.util.List;

class Box<T extends Number> {
    T value;

    T choose(List<? extends T> candidates, T fallback) {
        return fallback;
    }
}
```

Đọc các kiểu này:

- `Box.class.getDeclaredField("value").getGenericType()` là một `TypeVariable` tên `T`.
- Phần tử thứ hai của `choose(...)` cũng được khai báo là `T`.
- Kiểu trả về của `choose(...)` là `T`.
- `getType()` của trường và kiểu trả về đã xóa của phương thức là `Number.class`, vì `Number` là giới hạn đầu tiên của `T`.

Phân tích biến kiểu:

```java
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;

Type t = Box.class.getDeclaredField("value").getGenericType();
if (t instanceof TypeVariable<?>) {
    TypeVariable<?> variable = (TypeVariable<?>) t;
    System.out.println(variable.getName()); // T

    for (Type bound : variable.getBounds()) {
        System.out.println(bound.getTypeName()); // java.lang.Number
    }
}
```

`TypeVariable.getBounds()` cho biết các **giới hạn trên** (*upper bounds*) được khai báo. Nó **không** cho biết `T` đã được thay bằng `Integer` hay `Long` trong từng instance cụ thể.

Ví dụ:

```java
Box<Integer> intBox = new Box<Integer>();
Box<Long> longBox = new Box<Long>();

System.out.println(intBox.getClass() == longBox.getClass()); // true
```

Cả hai đối tượng có cùng runtime class `Box.class`. Việc thay thế `T` trong mã nguồn không tự tạo hai lớp chạy khác nhau.

### 7.1. Generic method có biến kiểu riêng

```java
class GenericHelper {
    public static <E extends CharSequence> E identity(E value) {
        return value;
    }
}
```

Reflection trên `identity` cho `getGenericReturnType()` là biến kiểu `E`, và `Method.getTypeParameters()` cung cấp khai báo `E extends CharSequence`. Dữ liệu này mô tả chữ ký của **phương thức**, không phải kiểu cụ thể của mỗi lần gọi như `identity("abc")`.

## 8. `WildcardType`: đọc `extends` và `super`

Với `List<? extends Number>` hoặc `List<? super Integer>`, đối số kiểu bên trong `ParameterizedType` là một `WildcardType`.

```java
import java.util.List;

class RangeData {
    List<? extends Number> producers;
    List<? super Integer> consumers;
}
```

Cách đọc giới hạn:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.WildcardType;

Type listType = RangeData.class
        .getDeclaredField("consumers")
        .getGenericType();

ParameterizedType parameterized = (ParameterizedType) listType;
WildcardType wildcard =
        (WildcardType) parameterized.getActualTypeArguments()[0];

for (Type upper : wildcard.getUpperBounds()) {
    System.out.println("upper = " + upper.getTypeName());
}
for (Type lower : wildcard.getLowerBounds()) {
    System.out.println("lower = " + lower.getTypeName());
}
```

Với `? super Integer`, giới hạn dưới chứa `Integer`; giới hạn trên mặc định là `Object`. Với `? extends Number`, giới hạn trên chứa `Number` và không có giới hạn dưới được khai báo.

| Kiểu wildcard | `getUpperBounds()` | `getLowerBounds()` |
| --- | --- | --- |
| `?` | `Object` | Rỗng |
| `? extends Number` | `Number` | Rỗng |
| `? super Integer` | `Object` | `Integer` |

Một wildcard thể hiện **ràng buộc**, không chỉ định một kiểu phần tử duy nhất. Vì thế một bộ đọc metadata không nên tự chuyển `? extends Number` thành `Number.class` rồi tuyên bố mọi phần tử runtime đều có class đúng bằng `Number`.

## 9. `GenericArrayType`: mảng chứa thành phần generic

Trường kiểu `String[]` thường có `getGenericType()` là `Class` đại diện cho mảng. Nhưng với `T[]` hoặc `List<String>[]`, reflection dùng `GenericArrayType` vì kiểu thành phần không phải một `Class` đơn giản.

```java
import java.util.List;

class ArrayFields<T> {
    String[] ordinary;
    List<String>[] grouped;
    T[] values;
}
```

Đọc kiểu thành phần:

```java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;

Type groupedType = ArrayFields.class
        .getDeclaredField("grouped")
        .getGenericType();

if (groupedType instanceof GenericArrayType) {
    GenericArrayType arrayType = (GenericArrayType) groupedType;
    Type component = arrayType.getGenericComponentType();
    System.out.println(component.getTypeName());
    // java.util.List<java.lang.String>
}
```

Điều này không có nghĩa có thể tạo trực tiếp `new List<String>[10]`. Việc **khai báo** trường dạng mảng generic và việc **tạo mảng của kiểu không reifiable** là hai vấn đề khác nhau; Java không cho phép tạo mảng trực tiếp với component type như `List<String>`.

## 10. Chương trình tổng hợp có thể chạy

Ví dụ hoàn chỉnh sau minh họa đọc trường, tham số và giá trị trả về của cùng một lớp generic. Lưu thành `GenericReflectionDemo.java`.

```java
import java.lang.reflect.Field;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Method;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.lang.reflect.WildcardType;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class GenericReflectionDemo {
    static class Repository<T extends Number> {
        List<String> labels;
        Map<String, List<? extends Number>> metrics;
        T current;
        List<String>[] batches;
        String[] ordinaryArray;

        public List<? super T> merge(List<? extends T> input, T value) {
            List<T> result = new ArrayList<T>();
            result.addAll(input);
            result.add(value);
            return result;
        }
    }

    private static void showType(Type type, String indent) {
        System.out.println(indent + type.getTypeName());

        if (type instanceof ParameterizedType) {
            ParameterizedType parameterized = (ParameterizedType) type;
            showType(parameterized.getRawType(), indent + "  raw: ");

            Type[] arguments = parameterized.getActualTypeArguments();
            for (int i = 0; i < arguments.length; i++) {
                showType(arguments[i], indent + "  arg[" + i + "]: ");
            }
        } else if (type instanceof TypeVariable<?>) {
            TypeVariable<?> variable = (TypeVariable<?>) type;
            // Không phân tích đệ quy bounds vì có thể tự tham chiếu.
            for (Type bound : variable.getBounds()) {
                System.out.println(indent + "  bound: " + bound.getTypeName());
            }
        } else if (type instanceof WildcardType) {
            WildcardType wildcard = (WildcardType) type;
            for (Type upper : wildcard.getUpperBounds()) {
                System.out.println(indent + "  upper: " + upper.getTypeName());
            }
            for (Type lower : wildcard.getLowerBounds()) {
                System.out.println(indent + "  lower: " + lower.getTypeName());
            }
        } else if (type instanceof GenericArrayType) {
            GenericArrayType array = (GenericArrayType) type;
            showType(array.getGenericComponentType(), indent + "  component: ");
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        String[] fieldNames = {
            "labels", "metrics", "current", "batches", "ordinaryArray"
        };

        for (String name : fieldNames) {
            Field field = Repository.class.getDeclaredField(name);
            System.out.println("FIELD " + name
                    + " | erased=" + field.getType().getTypeName());
            showType(field.getGenericType(), "  generic: ");
        }

        // T extends Number nên tham số T bị xóa thành Number.
        Method merge = Repository.class.getDeclaredMethod(
                "merge", List.class, Number.class);

        Type[] genericParameters = merge.getGenericParameterTypes();
        Class<?>[] erasedParameters = merge.getParameterTypes();
        for (int i = 0; i < genericParameters.length; i++) {
            System.out.println("PARAM " + i
                    + " | erased=" + erasedParameters[i].getTypeName());
            showType(genericParameters[i], "  generic: ");
        }

        System.out.println("RETURN | erased="
                + merge.getReturnType().getTypeName());
        showType(merge.getGenericReturnType(), "  generic: ");
    }
}
```

Những dòng đáng chú ý trong kết quả:

```text
FIELD labels | erased=java.util.List
  generic: java.util.List<java.lang.String>
FIELD current | erased=java.lang.Number
  generic: T
FIELD ordinaryArray | erased=java.lang.String[]
  generic: java.lang.String[]
PARAM 0 | erased=java.util.List
  generic: java.util.List<? extends T>
PARAM 1 | erased=java.lang.Number
  generic: T
RETURN | erased=java.util.List
  generic: java.util.List<? super T>
```

Chương trình còn in các dòng chi tiết cho `raw`, đối số kiểu, giới hạn wildcard và mảng generic. Đây là **cấu trúc metadata của khai báo**, không phải dữ liệu đọc từ một đối tượng `Repository<Integer>` hay `Repository<Long>` cụ thể.

Điểm kỹ thuật của mã ví dụ:

- Không giả định thứ tự `getDeclaredFields()`; chương trình truy cập các trường theo tên đã chọn.
- Tìm phương thức bằng kiểu erased `List.class` và `Number.class`.
- Kiểm tra `instanceof` trước khi chuyển `Type` về giao diện con.
- Với `TypeVariable`, chỉ in tên giới hạn thay vì phân tích đệ quy không kiểm soát. Những kiểu như `T extends Comparable<T>` có thể tạo chu trình nếu tiện ích duyệt kiểu không lưu các nút đã thăm.

## 11. Giới hạn quan trọng: metadata không loại bỏ type erasure

Reflection đọc được khai báo:

```java
List<String> labels;
```

nhưng **không thể từ mọi đối tượng `ArrayList` bất kỳ mà suy ra chắc chắn đối số kiểu lúc tạo đối tượng là `String`**:

```java
List<String> names = new ArrayList<String>();
List<Integer> counts = new ArrayList<Integer>();

System.out.println(names.getClass() == counts.getClass()); // true
```

Hai đối tượng cùng thuộc lớp runtime `ArrayList`; tham số kiểu `String` hay `Integer` thường không được lưu thành một trường kiểu runtime riêng cho mỗi instance.

Một ngoại lệ **có điều kiện** hữu ích là một lớp con **khai báo cụ thể** tham số kiểu trên superclass/interface:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.ArrayList;

class StringList extends ArrayList<String> {
}

Type parent = StringList.class.getGenericSuperclass();
ParameterizedType parameterized = (ParameterizedType) parent;
System.out.println(parameterized.getActualTypeArguments()[0].getTypeName());
// java.lang.String
```

Thông tin `String` ở đây xuất phát từ **chữ ký superclass được khai báo trong `StringList`**, không phải vì một đối tượng `ArrayList<String>` tự mang đủ thông tin tham số kiểu. `getGenericSuperclass()` và `getGenericInterfaces()` có thể giúp phân tích các chữ ký khai báo ở chuỗi kế thừa; nếu cần giải quyết các `TypeVariable` qua nhiều tầng kế thừa, phải xây dựng ánh xạ biến kiểu giữa các tầng chứ không chỉ đọc một trường rồi ép thành `Class`.

### 11.1. Reflection không xác thực dữ liệu trong collection

Nếu một trường khai báo `List<String>`, `getGenericType()` cho biết **ý định về kiểu trong mã nguồn**. Nó không duyệt hay kiểm tra mọi phần tử list ở runtime. Mã dùng raw type hoặc unchecked cast có thể khiến collection thực tế chứa dữ liệu sai kiểu và gây lỗi khi sử dụng.

Vì vậy, công cụ chuyển đổi JSON, ánh xạ database hay framework nhận dữ liệu bên ngoài vẫn phải kiểm tra/giải mã dữ liệu hợp lệ. Metadata generic giúp thiết kế quy tắc xử lý, nhưng không phải chứng nhận rằng giá trị hiện tại đáp ứng tất cả ràng buộc.

## 12. Xử lý lỗi và dùng reflection an toàn

API reflection có thể ném các ngoại lệ tùy vào điểm truy cập và chữ ký kiểu:

| Tình huống | Phản ứng nên có |
| --- | --- |
| Trường không tồn tại | `getDeclaredField(...)` ném `NoSuchFieldException`; kiểm tra tên và xử lý rõ ràng |
| Phương thức không tìm được | `getDeclaredMethod(...)` ném `NoSuchMethodException`; nhớ dùng các kiểu tham số đã xóa |
| Ép mọi `Type` sang `Class<?>` | Có thể ném `ClassCastException`; phân nhánh theo loại `Type` |
| Chữ ký generic trong class file không hợp lệ | Có thể phát sinh `GenericSignatureFormatError` khi đọc metadata |
| Kiểu được tham chiếu trong chữ ký không còn tồn tại | Có thể phát sinh `TypeNotPresentException` |
| Kiểu tham số hóa không thể được biểu diễn hợp lệ | Có thể phát sinh `MalformedParameterizedTypeException` |
| Dùng reflection để truy cập dữ liệu private | Có thể gặp giới hạn truy cập, đặc biệt khi có Java modules; phân biệt đọc metadata với truy cập dữ liệu |

Không nên bắt mọi lỗi reflection rồi giả định “không có generic thì mặc nhiên là `Object`”. Khi thiếu metadata hoặc có chữ ký không tương thích, thư viện cần trả về kết quả có phân loại rõ ràng, hoặc báo lỗi tại ranh giới nơi dữ liệu được tin cậy.

### 12.1. Có nên dùng `getTypeName()` để xử lý?

`Type.getTypeName()` hữu ích khi ghi log và hiển thị kiểu như `java.util.Map<java.lang.String, java.lang.Integer>`. Phương thức này có từ Java 8 và vẫn được dùng trên Java hiện đại.

Không nên so sánh chuỗi `type.getTypeName().equals("java.util.List<java.lang.String>")` để quyết định kiểu. Hãy kiểm tra `ParameterizedType.getRawType()`, `getActualTypeArguments()`, `WildcardType.getUpperBounds()` và các loại `Type` tương ứng. Chuỗi chỉ là cách trình bày; cấu trúc `Type` mới là giao diện cần dùng cho logic.

### 12.2. Khi nào dùng `getGeneric...()`?

| Nhu cầu | API phù hợp |
| --- | --- |
| Kiểm tra trường có kiểu runtime `List` hay không | `field.getType()`, rồi kiểm tra với `List.class` |
| Biết trường khai báo `List<String>` hay `List<Integer>` | `field.getGenericType()` |
| Tìm overload của phương thức qua reflection | `getDeclaredMethod(name, erasedParameterTypes...)` |
| Phân tích khai báo tham số `List<? extends Number>` | `method.getGenericParameterTypes()` |
| Biết phương thức khai báo trả `Map<String, Integer>` | `method.getGenericReturnType()` |
| Kiểm tra đối số kiểu của một superclass được khai báo cụ thể | `getGenericSuperclass()` và phân tích `Type` |
| Kiểm tra class của từng phần tử dữ liệu ở runtime | Kiểm tra từng giá trị thực tế; metadata generic không thay thế bước này |

## 13. Bài tập tự luyện

1. Tạo lớp có các trường `List<Long> ids`, `Map<String, List<Integer>> index`, `String title` và `List<? super Integer> receivers`. Dùng reflection in `getType()` và `getGenericType()`; giải thích vì sao kết quả khác nhau.
2. Viết phương thức `Map<String, Double> calculate(List<String> names, int limit)`. Tìm phương thức bằng `getDeclaredMethod`; in từng `Type` của tham số và kiểu trả về.
3. Lấy đối số kiểu bên trong `List<? super Integer>` và kiểm tra `getLowerBounds()`. So sánh với `List<? extends Number>`.
4. Tạo lớp `Holder<T extends Number>` với trường `T value`. So sánh `getType()` và `getGenericType()`. Thử tạo `Holder<Integer>` và `Holder<Long>` rồi giải thích vì sao reflection không tự cho biết đối số kiểu của hai instance.
5. Viết hàm phân tích `Type` theo từng nhánh `Class`, `ParameterizedType`, `TypeVariable`, `WildcardType`, `GenericArrayType`. Thử dữ liệu có cấu trúc lồng nhau và giới hạn kiểu tự tham chiếu, đảm bảo không duyệt đệ quy vô hạn.

## 14. Quy tắc áp dụng trong dự án hiện đại

Khi đọc metadata generic, hãy bắt đầu từ **khai báo đang cần phân tích**: `Field` cho trường, `Method` cho tham số và kiểu trả về. Sử dụng `getGenericType()`, `getGenericParameterTypes()` và `getGenericReturnType()` để nhận các đối tượng `Type`; sau đó phân loại theo giao diện cụ thể trước khi truy xuất cấu trúc.

Giữ rõ ranh giới giữa **kiểu khai báo** và **giá trị runtime**. Metadata generic hỗ trợ framework hiểu hợp đồng kiểu của code, nhưng type erasure vẫn tồn tại và không loại bỏ nhu cầu xác thực dữ liệu. Với utility reflection dùng chung, cần xử lý kiểu lồng nhau, wildcard, biến kiểu và chữ ký lỗi một cách tường minh, thay vì giả định mọi kiểu đều chuyển được thành `Class<?>`.

## Tài liệu tham khảo

- [Java SE API – `Field.getGenericType()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html#getGenericType()) — đọc kiểu khai báo generic của trường.
- [Java SE API – `Method.getGenericParameterTypes()` và `Method.getGenericReturnType()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html) — đọc tham số và giá trị trả về theo khai báo generic.
- [Java SE API – `java.lang.reflect.Type`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html), [`ParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html), [`TypeVariable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html), [`WildcardType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html), [`GenericArrayType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/GenericArrayType.html) — các loại metadata generic.
- [Java Language Specification – §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6) — quy tắc xóa kiểu của Java generics.
- [Java Language Specification – §8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4) — biến kiểu và giới hạn kiểu của phương thức tổng quát.
